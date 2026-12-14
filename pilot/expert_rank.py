"""Stage 2, independent check: does size evidence move the expert-identified wreck up the candidate list?

For every HMSO 1914-18 range/bearing loss that McCartney (2022) identified with a surveyed wreck, score all sensor-detected
UKHO wrecks in the region (named or not: legacy names are not trusted) with the upstream position model (fitted
parameters from rpinho Q3) and three size options, and report where the expert's wreck ranks.

  pos      : position only
  pos+up   : position x upstream size density (ln L ~ tonnage, sigma 0.49), no background ratio (as upstream)
  pos+clean_reg: position x likelihood ratio of a mixture fitted on expert-confirmed pairs; ship length from Lloyd's
             Register as quoted by McCartney when present, else UKHO registered length, else tonnage model
             (upper bound: a register length must first be looked up for every loss)
  pos+clean_ton: same mixture, ship length from the tonnage model only (what is available for every loss)

The mixture is refitted here WITHOUT the wrecks of the evaluated cases (no in-sample evaluation).
Cases whose expert wreck is zeroed by the date rule (UKHO first-reported year before the loss year) are listed.

Usage: expert_rank.py <upstream_root> <mccartney_app2.csv> <q3b_lr_clean_q1.json> <q3_summary.json>
                      <audit_expert_labels.csv> [out.json]
"""
import csv
import datetime as dt
import json
import math
import re
import sys

import numpy as np

UP, APP2, CLEAN, Q3S, LABELS = sys.argv[1:6]
OUTJ = sys.argv[6] if len(sys.argv) > 6 else None
sys.path.insert(0, UP + "/src")
sys.path.insert(0, __import__("os").path.dirname(__file__))
from sizemodel import fit_mixture, norm  # noqa: E402
from link import nname, name_match  # noqa: E402
from q1q2 import points             # noqa: E402
import q3                            # noqa: E402

cl = json.load(open(CLEAN))
TON, BG = cl["tonnage_model"], cl["background"]
qs = json.load(open(Q3S))
pi, w, s0c, s1c, s0t, s1t = (qs["model"][k] for k in ("pi", "core_w", "s0c", "s1c", "s0t", "s1t"))
SM = qs["size_model"]
U = [u for u in csv.DictReader(open(UP + "/data/ukho.csv")) if u["detected"] == "1"]
W_lat = np.array([float(u["lat"]) for u in U]); W_lon = np.array([float(u["lon"]) for u in U])
W_od = np.array([int(u["original_d"]) if u["original_d"] else 0 for u in U])
W_lnS = np.array([math.log(float(u["sonar_len"])) if u["sonar_len"] and float(u["sonar_len"]) > 0 else np.nan for u in U])
idx = {u["wreck_id"]: i for i, u in enumerate(U)}
raw = {str(f["properties"]["wreck_id"]): f["properties"]
       for f in json.load(open(UP + "/data_raw/ukho_wwshipwrecks_all.json"))["features"]}


def pdate(s):
    for fmt in ("%d %b %Y", "%d %B %Y"):
        try:
            return dt.datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            pass


L = [h for h in csv.DictReader(open(UP + "/data/losses.csv")) if h["lm_status"] == "OK"]
cases = []
for a in csv.DictReader(open(APP2)):
    d = pdate(a["loss_date"])
    if not d or not (1914 <= d.year <= 1918) or a["ukho_no"] not in idx:
        continue
    an = nname(re.sub(r"^(SS|HMS|HMT|SV|MV|PSS|HMY|HMD)\s+", "", a["final_name"]))
    for h in L:
        if abs((dt.date.fromisoformat(h["date"]) - d).days) <= 3 and name_match(nname(h["name"]), an):
            cases.append((h, a))
            break
P = points([h for h, _ in cases])
held_out = {a["ukho_no"] for _, a in cases}
pairs = [r for r in csv.DictReader(open(LABELS)) if r["wrong"] == "0" and r["wreck_id"] not in held_out
         and r["registered_len_m"] and r["sonar_len_m"] and float(r["registered_len_m"]) >= 20 and float(r["sonar_len_m"]) > 0]
MIX = fit_mixture([math.log(float(r["sonar_len_m"]) / float(r["registered_len_m"])) for r in pairs])
res = {k: [] for k in ("pos", "pos+up", "pos+clean_reg", "pos+clean_ton")}
date_zeroed = []
for r, (h, a) in zip(P, cases):
    rng = float(r["range_nm"]); sc = s0c + s1c * rng; st = s0t + s1t * rng
    g = np.zeros(len(U))
    for k, wt in (("mag", pi), ("true", 1 - pi)):
        x, y = q3.enu_km(r["P"][k][0], r["P"][k][1], W_lat, W_lon); d2 = x * x + y * y
        g += wt * (w * np.exp(-d2 / (2 * sc * sc)) / (2 * math.pi * sc * sc)
                   + (1 - w) * np.exp(-d2 / (2 * st * st)) / (2 * math.pi * st * st))
    g[(W_od > 0) & (W_od < int(r["date"][:4]))] = 0.0
    t = idx[a["ukho_no"]]
    if g[t] == 0.0:
        date_zeroed.append(dict(ukho_no=a["ukho_no"], loss_year=int(r["date"][:4]), ukho_first_reported=int(W_od[t])))
    scores = {"pos": g.copy()}
    if r["grt"]:
        ratio = np.exp(W_lnS) / (SM["a"] * float(r["grt"]) ** SM["b"])
        f = np.exp(-(np.log(ratio)) ** 2 / (2 * SM["sigma"] ** 2)) / (ratio * SM["sigma"] * math.sqrt(2 * math.pi))
        scores["pos+up"] = np.where(np.isnan(W_lnS), g, g * np.nan_to_num(f))
    else:
        scores["pos+up"] = g.copy()
    lr_len = float(a["lr_len_m"]) if a["lr_len_m"] else None
    reg = raw.get(r.get("wreck_id") or "", {})
    ton = (TON["a"] + TON["b"] * math.log(float(r["grt"])), TON["sd"]) if r["grt"] else (None, None)
    if lr_len:
        reg_mu = (math.log(lr_len), 0.03)
    elif reg.get("length") not in (None, "n/a", ""):
        reg_mu = (math.log(float(reg["length"])), 0.03)
    else:
        reg_mu = ton
    for key, (mu, sd) in (("pos+clean_reg", reg_mu), ("pos+clean_ton", ton)):
        if mu is None:
            scores[key] = g.copy()
            continue
        f = (MIX["w"] * norm(W_lnS, mu + MIX["m1"], math.hypot(MIX["s1"], sd))
             + (1 - MIX["w"]) * norm(W_lnS, mu + MIX["m2"], math.hypot(MIX["s2"], sd)))
        scores[key] = np.where(np.isnan(W_lnS), g, g * np.nan_to_num(f / norm(W_lnS, BG["m"], BG["s"])))
    for k, sc_ in scores.items():
        res[k].append(int((sc_ > sc_[t]).sum()) + 1)
n = len(cases)
if OUTJ:
    json.dump(dict(n=n, ranks={k: list(map(int, v)) for k, v in res.items()}, mixture_heldout=MIX,
                   n_pool=len(U), date_zeroed=date_zeroed), open(OUTJ, "w"), indent=1)
print("mixture refit without evaluated wrecks:", {k: round(v, 3) for k, v in MIX.items()})
print("expert wreck zeroed by the date rule:", date_zeroed)
print(f"expert HMSO cases: {n}")
for k, rk in res.items():
    rk = np.array(rk)
    print(f"  {k:10s} top1 {int((rk == 1).sum())}/{n}  top3 {int((rk <= 3).sum())}/{n}  top10 {int((rk <= 10).sum())}/{n}  median rank {int(np.median(rk))}")
