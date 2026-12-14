"""Stage 2, independent check: does size evidence move the expert-identified wreck up the candidate list?

For every HMSO 1914-18 range/bearing loss that McCartney (2022) identified with a surveyed wreck, score all sensor-detected
UKHO wrecks in the region (named or not: legacy names are not trusted) with the upstream position model (fitted
parameters from rpinho Q3) and three size options, and report where the expert's wreck ranks.

  pos      : position only
  pos+up   : position x upstream size density (ln L ~ tonnage, sigma 0.49), no background ratio (as upstream)
  pos+clean: position x likelihood ratio of a mixture fitted on expert-confirmed pairs; ship length from Lloyd's
             Register as quoted by McCartney when present, else UKHO registered length, else tonnage model

Usage: expert_rank.py <upstream_root> <mccartney_app2.csv> <q3b_lr_clean_q1.json> <q3_summary.json>
"""
import csv
import datetime as dt
import json
import math
import re
import sys

import numpy as np

UP, APP2, CLEAN, Q3S = sys.argv[1:5]
OUTJ = sys.argv[5] if len(sys.argv) > 5 else None
sys.path.insert(0, UP + "/src")
from link import nname, name_match  # noqa: E402
from q1q2 import points             # noqa: E402
import q3                            # noqa: E402

cl = json.load(open(CLEAN))
MIX, TON, BG = cl["mixture"], cl["tonnage_model"], cl["background"]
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


def norm(x, m, s):
    return np.exp(-0.5 * ((x - m) / s) ** 2) / (s * math.sqrt(2 * math.pi))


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
res = {k: [] for k in ("pos", "pos+up", "pos+clean")}
for r, (h, a) in zip(P, cases):
    rng = float(r["range_nm"]); sc = s0c + s1c * rng; st = s0t + s1t * rng
    g = np.zeros(len(U))
    for k, wt in (("mag", pi), ("true", 1 - pi)):
        x, y = q3.enu_km(r["P"][k][0], r["P"][k][1], W_lat, W_lon); d2 = x * x + y * y
        g += wt * (w * np.exp(-d2 / (2 * sc * sc)) / (2 * math.pi * sc * sc)
                   + (1 - w) * np.exp(-d2 / (2 * st * st)) / (2 * math.pi * st * st))
    g[(W_od > 0) & (W_od < int(r["date"][:4]))] = 0.0
    scores = {"pos": g.copy()}
    if r["grt"]:
        ratio = np.exp(W_lnS) / (SM["a"] * float(r["grt"]) ** SM["b"])
        f = np.exp(-(np.log(ratio)) ** 2 / (2 * SM["sigma"] ** 2)) / (ratio * SM["sigma"] * math.sqrt(2 * math.pi))
        scores["pos+up"] = np.where(np.isnan(W_lnS), g, g * np.nan_to_num(f))
    else:
        scores["pos+up"] = g.copy()
    lr_len = float(a["lr_len_m"]) if a["lr_len_m"] else None
    reg = raw.get(r.get("wreck_id") or "", {})
    if lr_len:
        mu, sd = math.log(lr_len), 0.03
    elif reg.get("length") not in (None, "n/a", ""):
        mu, sd = math.log(float(reg["length"])), 0.03
    elif r["grt"]:
        mu, sd = TON["a"] + TON["b"] * math.log(float(r["grt"])), TON["sd"]
    else:
        mu = None
    if mu is not None:
        f = (MIX["w"] * norm(W_lnS, mu + MIX["m1"], math.hypot(MIX["s1"], sd))
             + (1 - MIX["w"]) * norm(W_lnS, mu + MIX["m2"], math.hypot(MIX["s2"], sd)))
        scores["pos+clean"] = np.where(np.isnan(W_lnS), g, g * np.nan_to_num(f / norm(W_lnS, BG["m"], BG["s"])))
    else:
        scores["pos+clean"] = g.copy()
    t = idx[a["ukho_no"]]
    for k, sc_ in scores.items():
        res[k].append(int((sc_ > sc_[t]).sum()) + 1)
n = len(cases)
if OUTJ:
    json.dump(dict(n=n, ranks={k: list(map(int, v)) for k, v in res.items()}), open(OUTJ, "w"), indent=1)
print(f"expert HMSO cases: {n}")
for k, rk in res.items():
    rk = np.array(rk)
    print(f"  {k:10s} top1 {int((rk == 1).sum())}/{n}  top3 {int((rk <= 3).sum())}/{n}  top10 {int((rk <= 10).sum())}/{n}  median rank {int(np.median(rk))}")
