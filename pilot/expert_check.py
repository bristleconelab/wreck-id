"""Pilot step A: what do McCartney's 129 expert identifications say about size and position evidence?

1. Size agreement on expert-grade pairs: DTM surveyed length (McCartney) vs Lloyd's Register length.
2. Obstruction vs wreck: UKHO sonar length (EMODnet today) vs McCartney's DTM length, same UKHO number.
3. Declination on expert-grade controls: HMSO 1914-18 range/bearing losses (upstream data/losses.csv, landmark OK)
   whose ship McCartney identified -> distance from the TRUE and MAGNETIC plotted report to the wreck.
Inputs: work/mccartney_app2.csv (parse_mccartney.py), upstream data/ukho.csv + data/losses.csv + data_raw json.
Prints summary only; no positions are written.
"""
import csv
import datetime as dt
import json
import math
import re
import statistics as st
import sys

import numpy as np

UP = sys.argv[1]            # upstream repo root
APP = sys.argv[2]           # mccartney_app2.csv
sys.path.insert(0, UP + "/src")
from link import nname, name_match  # noqa: E402  (upstream, MIT)
from q1q2 import points, G, NM       # noqa: E402

app = list(csv.DictReader(open(APP)))
feats = json.load(open(UP + "/data_raw/ukho_wwshipwrecks_all.json"))["features"]
uk = {str(f["properties"]["wreck_id"]): f for f in feats}


def num(v):
    try:
        x = float(v)
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None


def summ(x):
    x = sorted(x)
    n = len(x)
    if not n:
        return "n=0"
    rsd = (x[int(.84 * (n - 1))] - x[int(.16 * (n - 1))]) / 2
    return f"n={n} median={x[n // 2]:+.3f} robust_sd={rsd:.3f} sd={st.pstdev(x):.3f}"


# 1. expert size agreement
r1 = [math.log(float(a["surveyed_len_m"]) / float(a["lr_len_m"])) for a in app if a["surveyed_len_m"] and a["lr_len_m"]]
print("1. ln(DTM length / Lloyd's length), expert IDs:", summ(r1))
print("   within 10 %:", round(sum(abs(math.exp(v) - 1) < .10 for v in r1) / len(r1), 3),
      "within 20 %:", round(sum(abs(math.exp(v) - 1) < .20 for v in r1) / len(r1), 3))

# 2. obstruction (UKHO sonar) vs wreck (DTM)
r2, r2n, same_name = [], 0, 0
for a in app:
    f = uk.get(a["ukho_no"])
    if not f:
        continue
    p = f["properties"]
    r2n += 1
    s = num(p.get("sonar_leng"))
    if s and a["surveyed_len_m"]:
        r2.append(math.log(s / float(a["surveyed_len_m"])))
    if p.get("name") not in (None, "n/a") and name_match(nname(p["name"]), nname(a["final_name"])):
        same_name += 1
print(f"2. expert wrecks found in EMODnet UKHO by number: {r2n}/{len(app)}; UKHO name now equals expert name: {same_name}")
print("   ln(UKHO sonar length / DTM length):", summ(r2))

# 3. declination on expert controls
L = [h for h in csv.DictReader(open(UP + "/data/losses.csv")) if h["lm_status"] == "OK"]


def pdate(s):
    for fmt in ("%d %b %Y", "%d %B %Y"):
        try:
            return dt.datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            pass
    return None


pairs = []
for a in app:
    d = pdate(a["loss_date"])
    f = uk.get(a["ukho_no"])
    if not d or not f or not (1914 <= d.year <= 1918):
        continue
    an = nname(re.sub(r"^(SS|HMS|HMT|SV|MV|PSS|HMY|HMD)\s+", "", a["final_name"]))
    for h in L:
        hd = dt.date.fromisoformat(h["date"])
        if abs((hd - d).days) <= 3 and name_match(nname(h["name"]), an):
            lon, lat = f["geometry"]["coordinates"][:2]
            pairs.append((h, lat, lon))
            break
print(f"3. expert IDs that are HMSO 1914-18 range/bearing losses with resolved landmark: {len(pairs)}")
if pairs:
    P = points([h for h, _, _ in pairs])
    dt_, dm_ = [], []
    for r, (h, lat, lon) in zip(P, pairs):
        dt_.append(G.inv(r["P"]["true"][1], r["P"]["true"][0], lon, lat)[2] / NM)
        dm_.append(G.inv(r["P"]["mag"][1], r["P"]["mag"][0], lon, lat)[2] / NM)
    dt_, dm_ = np.array(dt_), np.array(dm_)
    print(f"   magnetic closer: {int((dm_ < dt_).sum())}/{len(dm_)}; median miss true {np.median(dt_):.2f} nm, "
          f"magnetic {np.median(dm_):.2f} nm")
    for y in (1914, 1915, 1916, 1917, 1918):
        sel = [i for i, (h, _, _) in enumerate(pairs) if h["date"].startswith(str(y))]
        if sel:
            print(f"   {y}: n={len(sel)} magnetic closer {int((dm_[sel] < dt_[sel]).sum())}")
