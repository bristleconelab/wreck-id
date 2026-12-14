"""Stage 3 analysis: at how many charted UKHO wreck points does open multibeam show a wreck-sized object?

For each cached INFOMAR window around a UKHO 'detected' record in Irish waters, search SEARCH m around the charted point.
'Object present' = a measured footprint (status 'detected') whose peak rises >= H_MIN above the local seabed.
Groups: record has a UKHO sonar length or not; named or not; year of last detection. Wilson 95 % intervals.
For unnamed records without a sonar length but with an object present, the measured L/W/H are written out
(no positions) so they can enter the matching pool.

Blank-seabed control (optional 5th/6th arguments: blank cache dir + blank points csv, see blank_points.py): the same
detector at points 1-2 km away from any charted wreck gives the false-positive rate FP. Known wrecks (records with a
UKHO sonar length) give the detection rate Se. The share of records with a real object is then estimated as
(f - FP) / (Se - FP) (Rogan-Gladen), with a bootstrap 95 % interval over all three samples.

Usage: phantom.py <points.csv> <cache_dir> <out_summary.json> <out_new_lengths.csv> [<blank_cache_dir> <blank_points.csv>]
"""
import csv
import json
import math
import os
import sys

import numpy as np
from affine import Affine

sys.path.insert(0, os.path.dirname(__file__))
import measure  # noqa: E402

PTS, CACHE, OUT, NEWL = sys.argv[1:5]
BLANK_CACHE = sys.argv[5] if len(sys.argv) > 6 else None
RNG = np.random.default_rng(20261215)
# Detector setting chosen on the calibration groups only (known wrecks vs blank seabed, max hit rate minus false-alarm
# rate over search 90/120/180 m x min height 0.6/1.0/1.5 m x edge rejection on/off; work/phantom_cfg.py on roberta):
# search 90 m, height >= 0.6 m, edge rejection on. Override with SEARCH / H_MIN / EDGE_REJECT for sensitivity runs.
SEARCH = float(os.environ.get("SEARCH", 90.0))
H_MIN = float(os.environ.get("H_MIN", 0.6))
measure.SEARCH, measure.CLIP, measure.RING_IN, measure.RING_OUT = SEARCH, SEARCH + 50, SEARCH + 20, SEARCH + 75


def wilson(k, n, z=1.96):
    if not n:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


P = {r["id"]: r for r in csv.DictReader(open(PTS))}
rows = []
for fn in os.listdir(CACHE):
    k = fn[:-4]
    r = P.get(k)
    if not r:
        continue
    d = np.load(os.path.join(CACHE, fn))
    m = measure.measure_window(d["z"].astype("float64"), Affine(*d["t"]), float(d["x"]), float(d["y"]))
    if not m:
        continue
    present = m["status"] == "detected" and m["height"] >= H_MIN
    yr = (r.get("last_detec") or "")[:4]
    rows.append(dict(id=k, named=r["named"] == "1", has_sonar=bool(r["sonar_len"]), present=present,
                     last_detec=int(yr) if yr.isdigit() else None, sensor=r.get("last_senso", ""),
                     L=m["length"], W=m["width"], H=m["height"], res=m["res"]))

groups = {
    "has_sonar_length": lambda x: x["has_sonar"],
    "no_sonar_length": lambda x: not x["has_sonar"],
    "unnamed_no_sonar": lambda x: not x["named"] and not x["has_sonar"],
    "named_no_sonar": lambda x: x["named"] and not x["has_sonar"],
    "no_sonar_last_detec<1990": lambda x: not x["has_sonar"] and x["last_detec"] and x["last_detec"] < 1990,
    "no_sonar_last_detec>=1990": lambda x: not x["has_sonar"] and x["last_detec"] and x["last_detec"] >= 1990,
    "no_sonar_no_detec_year": lambda x: not x["has_sonar"] and not x["last_detec"],
}
summ = dict(h_min_m=H_MIN, search_m=measure.SEARCH, edge_reject=measure.EDGE_REJECT, n_windows=len(rows), groups={})
for g, f in groups.items():
    sel = [x for x in rows if f(x)]
    k = sum(x["present"] for x in sel)
    summ["groups"][g] = dict(n=len(sel), object_present=k, share=(k / len(sel)) if sel else None, ci95=wilson(k, len(sel)))
if BLANK_CACHE:
    blank = []
    for fn in os.listdir(BLANK_CACHE):
        d = np.load(os.path.join(BLANK_CACHE, fn))
        m = measure.measure_window(d["z"].astype("float64"), Affine(*d["t"]), float(d["x"]), float(d["y"]))
        if m:
            blank.append(m["status"] == "detected" and m["height"] >= H_MIN)
    fp_k, fp_n = int(sum(blank)), len(blank)
    known = [x["present"] for x in rows if x["has_sonar"]]
    se = sum(known) / len(known)
    fp = fp_k / fp_n
    summ["blank_control"] = dict(n=fp_n, object_present=fp_k, share=fp, ci95=wilson(fp_k, fp_n))
    summ["known_wreck_detection"] = dict(n=len(known), share=se, ci95=wilson(sum(known), len(known)))

    def rg(f, se_, fp_):
        dd = se_ - fp_
        return float(np.clip((f - fp_) / dd, 0, 1)) if dd > 0.05 else float("nan")

    for g, f in groups.items():
        sel = np.array([x["present"] for x in rows if f(x)], dtype=float)
        if not len(sel):
            continue
        est = rg(sel.mean(), se, fp)
        bs = [rg(RNG.choice(sel, len(sel)).mean(), RNG.choice(known, len(known)).mean(),
                 RNG.choice(blank, len(blank)).mean()) for _ in range(2000)]
        summ["groups"][g]["real_object_share_est"] = est
        summ["groups"][g]["real_object_ci95"] = [round(float(np.nanpercentile(bs, 2.5)), 3), round(float(np.nanpercentile(bs, 97.5)), 3)]
    print("blank control: object present", fp_k, "/", fp_n, "| known-wreck detection", round(se, 3))
json.dump(summ, open(OUT, "w"), indent=1)
with open(OUT.replace(".json", "_rows.csv"), "w", newline="") as fh:   # per record, no positions
    w = csv.writer(fh)
    w.writerow(["id", "named", "has_sonar", "present", "last_detec", "L", "W", "H", "res"])
    for x in rows:
        w.writerow([x["id"], int(x["named"]), int(x["has_sonar"]), int(x["present"]), x["last_detec"] or "",
                    round(x["L"], 1), round(x["W"], 1), round(x["H"], 2), round(x["res"], 2)])
with open(NEWL, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["ukho_wreck_id", "measured_len_m", "measured_wid_m", "peak_relief_m", "grid_res_m"])
    for x in rows:
        if not x["named"] and not x["has_sonar"] and x["present"]:
            w.writerow([x["id"][1:], round(x["L"], 1), round(x["W"], 1), round(x["H"], 2), round(x["res"], 2)])
for g, v in summ["groups"].items():
    print(f"{g:28s} n={v['n']:4d} object present {v['object_present']:4d}  share {v['share'] if v['share'] is None else round(v['share'], 3)}  CI {v['ci95']}"
          f"  corrected {v.get('real_object_share_est')} {v.get('real_object_ci95')}")
