"""Stage 2: rpinho Q3 matching with a size term calibrated on expert identifications.

Runs the upstream Q3 (rpinho/wwi-loss-bearings-2026 @ ca4fbff, MIT) with only the size term replaced, so any change in
split-B accuracy/calibration is due to the size evidence:

  V1 'lr_upstream' : upstream size model (ln L ~ tonnage, sigma 0.49) but as a likelihood RATIO against the background
                     distribution of sonar lengths, so wrecks without a sonar length are not penalised or favoured.
  V2 'lr_clean'    : expected ship length = registered length from the loss's own UKHO record when present (else a
                     tonnage model refit on registered lengths); match density = 2-component mixture fitted on the
                     McCartney pairs whose UKHO name the expert confirms (core ~ UKHO sonar vs ship, tail ~ broken/buried).
                     UPPER BOUND: split-B controls always carry a UKHO record (that is how they are linked), unfound losses
                     never do, so this variant sees better ship lengths in evaluation than in use.
  V3 'lr_clean_ton': as V2 but the expected length always comes from the tonnage model, for controls and unfound
                     losses alike: the setting the method actually runs in.
  'upstream'       : the unmodified upstream model, re-run here only to record the extra calibration diagnostics.

The mixture is fitted without any McCartney pair whose wreck is also a rpinho control (no overlap with evaluation).
Extra diagnostics (not in upstream): per calibration bin the mean predicted probability, and the number of split-B
losses whose wreck was present in each draw (the denominator of top-1 accuracy when q < 1).

Usage: q3b.py <upstream_root> <variant> <q_presence> <draws> <audit_expert_labels.csv> <out_json>
"""
import collections
import csv
import json
import math
import sys

import numpy as np

UP, VAR, QP, DRAWS, LABELS, OUT = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6]
sys.path.insert(0, UP + "/src")
sys.path.insert(0, __import__("os").path.dirname(__file__))
import q3  # noqa: E402
from sizemodel import fit_mixture, norm  # noqa: E402

raw = {str(f["properties"]["wreck_id"]): f["properties"]
       for f in json.load(open(UP + "/data_raw/ukho_wwshipwrecks_all.json"))["features"]}


def num(v):
    try:
        x = float(v)
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None


# ---- expert-calibrated size model (pairs that are also rpinho controls are left out)
CONTROL_WRECKS = {h["wreck_id"] for h in csv.DictReader(open(UP + "/data/losses.csv")) if h.get("wreck_id")}
pairs = [r for r in csv.DictReader(open(LABELS)) if r["wrong"] == "0" and r["wreck_id"] not in CONTROL_WRECKS
         and num(r["registered_len_m"]) and num(r["sonar_len_m"]) and float(r["registered_len_m"]) >= 20]
N_PAIRS_DROPPED = sum(1 for r in csv.DictReader(open(LABELS)) if r["wrong"] == "0" and r["wreck_id"] in CONTROL_WRECKS)
MIX = fit_mixture([math.log(float(r["sonar_len_m"]) / float(r["registered_len_m"])) for r in pairs])
# tonnage -> registered length, all named UK/IE records (ship facts, not wreck facts: no misattribution issue)
xs, ys = [], []
for p in raw.values():
    L, T = num(p.get("length")), num(p.get("tonnage"))
    if L and T and L >= 15 and T >= 20 and p.get("name") not in (None, "n/a"):
        xs.append(math.log(T)); ys.append(math.log(L))
b_t, a_t = np.polyfit(xs, ys, 1)
sd_t = float(np.std(np.array(ys) - (a_t + b_t * np.array(xs))))
TON = dict(a=float(a_t), b=float(b_t), sd=sd_t, n=len(xs))

upstream_size_model = q3.size_model
BG = {}


def size_model_patched(U):
    sm = upstream_size_model(U)
    ls = [math.log(float(u["sonar_len"])) for u in U if u["detected"] == "1" and not u["nname"] and u["sonar_len"]
          and float(u["sonar_len"]) > 0]
    BG.update(m=float(np.mean(ls)), s=float(np.std(ls)), n=len(ls))
    return sm


def expected_len(r, sm):
    """(ln expected length, sd of that expectation) for one loss row."""
    rec = raw.get(r.get("wreck_id") or "")
    L = num(rec.get("length")) if rec else None
    if VAR == "lr_clean" and L and L >= 15:
        return math.log(L), 0.03
    if not r.get("grt"):
        return None, None
    if VAR in ("lr_clean", "lr_clean_ton"):
        return TON["a"] + TON["b"] * math.log(float(r["grt"])), TON["sd"]
    return math.log(sm["a"] * float(r["grt"]) ** sm["b"]), sm["sigma"]


def build_patched(losses, wrecks, model, sm):
    pi, w, s0c, s1c, s0t, s1t = model
    W_lat = np.array([float(u["lat"]) for u in wrecks]); W_lon = np.array([float(u["lon"]) for u in wrecks])
    W_od = np.array([int(u["original_d"]) if u["original_d"] else 0 for u in wrecks])
    W_lnS = np.array([math.log(float(u["sonar_len"])) if u["sonar_len"] and float(u["sonar_len"]) > 0 else np.nan
                      for u in wrecks])
    K = np.zeros((len(losses), len(wrecks)))
    for i, r in enumerate(losses):
        rng = float(r["range_nm"]); sc = s0c + s1c * rng; st = s0t + s1t * rng
        g = np.zeros(len(wrecks))
        for k, wt in (("mag", pi), ("true", 1 - pi)):
            x, y = q3.enu_km(r["P"][k][0], r["P"][k][1], W_lat, W_lon); d2 = x * x + y * y
            g += wt * (w * np.exp(-d2 / (2 * sc * sc)) / (2 * math.pi * sc * sc)
                       + (1 - w) * np.exp(-d2 / (2 * st * st)) / (2 * math.pi * st * st))
        g[(W_od > 0) & (W_od < int(r["date"][:4]))] = 0.0
        mu, sd_ship = expected_len(r, sm)
        if mu is not None:
            if VAR in ("lr_clean", "lr_clean_ton"):
                f = (MIX["w"] * norm(W_lnS, mu + MIX["m1"], math.hypot(MIX["s1"], sd_ship))
                     + (1 - MIX["w"]) * norm(W_lnS, mu + MIX["m2"], math.hypot(MIX["s2"], sd_ship)))
            else:
                f = norm(W_lnS, mu, sd_ship)
            lr = f / norm(W_lnS, BG["m"], BG["s"])
            g = np.where(np.isnan(W_lnS), g, g * np.nan_to_num(lr))
        K[i] = g
    return K


if VAR != "upstream":
    q3.size_model = size_model_patched
    q3.build = build_patched
# keep the last (draws + 1) Sinkhorn results: the split-B calibration matrices (+ the candidate-scoring one)
SK = collections.deque(maxlen=DRAWS + 1)
_sinkhorn = q3.sinkhorn


def sinkhorn_rec(K, eta):
    P = _sinkhorn(K, eta)
    SK.append(P)
    return P


q3.sinkhorn = sinkhorn_rec
captured = {}
_dump = q3.json.dump


def capture(obj, fh, **kw):
    captured.update(obj)
    return _dump(obj, fh, **kw)


q3.json.dump = capture
q3.main(QP, DRAWS, "_" + VAR)
calls = list(SK)
draw_mats = [calls[0]] + calls[2:] if len(calls) == DRAWS + 1 else calls[-DRAWS:]
nU, nP, nB = captured["n_unmatched_losses"], captured["n_unnamed_wrecks"], captured["n_split_B"]
n_present = sum(Pd.shape[1] - nP for Pd in draw_mats)
for c in captured["calibration"]:
    b0, b1 = c["bin"]
    vals = np.concatenate([Pd[nU:nU + nB][(Pd[nU:nU + nB] >= max(b0, 0.01)) & (Pd[nU:nU + nB] < (b1 if b1 < 1 else 1.0001))]
                           for Pd in draw_mats])
    c["mean_p"] = float(vals.mean()) if vals.size else None
    assert vals.size == c["n_pairs"], (vals.size, c["n_pairs"])
captured.update(variant=VAR, mixture=MIX, mixture_pairs_dropped_overlap=N_PAIRS_DROPPED, tonnage_model=TON,
                background=BG, n_splitB_present=int(n_present), n_splitB_trials=nB * DRAWS,
                splitB_top1_share_of_present=captured["splitB_top1"] / n_present if n_present else None)
json.dump(captured, open(OUT, "w"), indent=1, default=float)
print("VARIANT", VAR, "q", QP, "top1", captured.get("splitB_top1"), "listed", captured.get("n_listed"),
      "mix", {k: round(v, 3) if isinstance(v, float) else v for k, v in MIX.items()},
      "ton", {k: round(v, 3) if isinstance(v, float) else v for k, v in TON.items()})
