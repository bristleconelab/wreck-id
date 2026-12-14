"""Stage 3 analysis: at how many charted UKHO wreck points does open multibeam show a wreck-sized object?

For each cached INFOMAR window around a UKHO 'detected' record in Irish waters, search 180 m around the charted point.
'Object present' = a hysteresis footprint whose peak rises >= 1 m above the local seabed (measure.py defaults otherwise).
Groups: record has a UKHO sonar length or not; named or not; year of last detection. Wilson 95 % intervals.
For unnamed records without a sonar length but with an object present, the measured L/W/H are written out
(no positions) so they can enter the matching pool.

Usage: phantom.py <points.csv> <cache_dir> <out_summary.json> <out_new_lengths.csv>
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
measure.SEARCH, measure.CLIP, measure.RING_IN, measure.RING_OUT = 180.0, 230.0, 200.0, 255.0
H_MIN = 1.0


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
    present = m["length"] > 0 and m["height"] >= H_MIN
    yr = r.get("last_detec") or ""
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
summ = dict(h_min_m=H_MIN, search_m=measure.SEARCH, n_windows=len(rows), groups={})
for g, f in groups.items():
    sel = [x for x in rows if f(x)]
    k = sum(x["present"] for x in sel)
    summ["groups"][g] = dict(n=len(sel), object_present=k, share=(k / len(sel)) if sel else None, ci95=wilson(k, len(sel)))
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
    print(f"{g:28s} n={v['n']:4d} object present {v['object_present']:4d}  share {v['share'] if v['share'] is None else round(v['share'], 3)}  CI {v['ci95']}")
