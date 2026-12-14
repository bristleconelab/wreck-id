"""Stage 2: rpinho Q3 matching with a size term calibrated on expert identifications.

Runs the upstream Q3 (rpinho/wwi-loss-bearings-2026 @ ca4fbff, MIT) with only the size term replaced, so any change in
split-B accuracy/calibration is due to the size evidence:

  V1 'lr_upstream' : upstream size model (ln L ~ tonnage, sigma 0.49) but as a likelihood RATIO against the background
                     distribution of sonar lengths, so wrecks without a sonar length are not penalised or favoured.
  V2 'lr_clean'    : expected ship length = registered length from the loss's own UKHO record when present (else a
                     tonnage model refit on registered lengths); match density = 2-component mixture fitted on the
                     McCartney pairs whose UKHO name the expert confirms (core ~ UKHO sonar vs ship, tail ~ broken/buried).

Usage: q3b.py <upstream_root> <variant> <q_presence> <draws> <audit_expert_labels.csv> <out_json>
"""
import csv
import json
import math
import sys

import numpy as np

UP, VAR, QP, DRAWS, LABELS, OUT = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6]
sys.path.insert(0, UP + "/src")
import q3  # noqa: E402

raw = {str(f["properties"]["wreck_id"]): f["properties"]
       for f in json.load(open(UP + "/data_raw/ukho_wwshipwrecks_all.json"))["features"]}


def num(v):
    try:
        x = float(v)
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None


def norm(x, m, s):
    return np.exp(-0.5 * ((x - m) / s) ** 2) / (s * math.sqrt(2 * math.pi))


def fit_mixture(x, iters=500):
    """Two Gaussians on ln(sonar/registered): core (mean free, small sd) + tail (wide)."""
    x = np.asarray(x)
    w, m1, s1, m2, s2 = 0.8, 0.0, 0.08, -0.2, 0.4
    for _ in range(iters):
        p1 = w * norm(x, m1, s1)
        p2 = (1 - w) * norm(x, m2, s2)
        r = p1 / (p1 + p2)
        w = r.mean()
        m1 = (r * x).sum() / r.sum()
        s1 = max(math.sqrt((r * (x - m1) ** 2).sum() / r.sum()), 0.03)
        m2 = ((1 - r) * x).sum() / (1 - r).sum()
        s2 = max(math.sqrt(((1 - r) * (x - m2) ** 2).sum() / (1 - r).sum()), 0.15)
    return dict(w=float(w), m1=float(m1), s1=float(s1), m2=float(m2), s2=float(s2), n=len(x))


# ---- expert-calibrated size model
pairs = [r for r in csv.DictReader(open(LABELS)) if r["wrong"] == "0"
         and num(r["registered_len_m"]) and num(r["sonar_len_m"]) and float(r["registered_len_m"]) >= 20]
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
    if VAR == "lr_clean":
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
            if VAR == "lr_clean":
                f = (MIX["w"] * norm(W_lnS, mu + MIX["m1"], math.hypot(MIX["s1"], sd_ship))
                     + (1 - MIX["w"]) * norm(W_lnS, mu + MIX["m2"], math.hypot(MIX["s2"], sd_ship)))
            else:
                f = norm(W_lnS, mu, sd_ship)
            lr = f / norm(W_lnS, BG["m"], BG["s"])
            g = np.where(np.isnan(W_lnS), g, g * np.nan_to_num(lr))
        K[i] = g
    return K


q3.size_model = size_model_patched
q3.build = build_patched
captured = {}
_dump = q3.json.dump


def capture(obj, fh, **kw):
    captured.update(obj)
    return _dump(obj, fh, **kw)


q3.json.dump = capture
q3.main(QP, DRAWS, "_" + VAR)
captured.update(variant=VAR, mixture=MIX, tonnage_model=TON, background=BG)
json.dump(captured, open(OUT, "w"), indent=1, default=float)
print("VARIANT", VAR, "q", QP, "top1", captured.get("splitB_top1"), "listed", captured.get("n_listed"),
      "mix", {k: round(v, 3) if isinstance(v, float) else v for k, v in MIX.items()},
      "ton", {k: round(v, 3) if isinstance(v, float) else v for k, v in TON.items()})
