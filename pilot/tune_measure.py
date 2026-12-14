"""Tune measure.py on cached GSI windows (dev legs) and report the chosen setting on held-out windows (test legs).

The objective is the share of wrecks whose measured length is within 20 % of the GSI length; ties broken by robust sd.
Usage: tune_measure.py <gsi.shp> <dev_cache_dir> <test_cache_dir_or_-> <out.json>
"""
import itertools
import json
import math
import os
import sys

import numpy as np
import shapefile
from affine import Affine

sys.path.insert(0, os.path.dirname(__file__))
import measure  # noqa: E402

SHP, DEV, TEST, OUT = sys.argv[1:5]
rd = shapefile.Reader(SHP)
gsi = {}
for rec in rd.records():
    d = dict(zip([f[0] for f in rd.fields[1:]], rec))
    if d["wrecklen_m"] and d["wrecklen_m"] > 0:
        gsi[str(d["gsi_ref"])] = d


def load(cache):
    out = {}
    if cache == "-" or not os.path.isdir(cache):
        return out
    for fn in os.listdir(cache):
        k = fn[:-4]
        if fn.endswith(".npz") and k in gsi:
            d = np.load(os.path.join(cache, fn))
            out[k] = (d["z"].astype("float64"), Affine(*d["t"]), float(d["x"]), float(d["y"]), float(d["res"]))
    return out


def score(wins, params, min_len_cells=3.0):
    for k, v in params.items():
        setattr(measure, k, v)
    v, det, n = [], 0, 0
    for k, (z, t, x, y, res) in wins.items():
        L = float(gsi[k]["wrecklen_m"])
        if L < min_len_cells * res:      # below what this grid can resolve
            continue
        n += 1
        m = measure.measure_window(z, t, x, y, key=k)
        if not m or m["length"] <= 0:
            continue
        det += 1
        v.append(math.log(m["length"] / L))
    if not v:
        return dict(n=n, detected=0)
    v = np.sort(v)
    k = len(v)
    return dict(n=n, detected=det, median=float(v[k // 2]),
                robust_sd=float((v[int(.84 * (k - 1))] - v[int(.16 * (k - 1))]) / 2),
                within20=float(np.mean(np.abs(np.exp(v) - 1) < .2)), within20_of_all=float(np.sum(np.abs(np.exp(v) - 1) < .2) / n))


dev, test = load(DEV), load(TEST)
if len(sys.argv) > 5:  # evaluate fixed defaults only
    p = json.load(open(sys.argv[5]))["best_params"]
    out = dict(params=p, dev=score(dev, p), test=score({k: v for k, v in test.items() if k not in dev}, p),
               n_test=len([k for k in test if k not in dev]))
    for name, sel in (("test_L>=30m", lambda k: float(gsi[k]["wrecklen_m"]) >= 30),
                      ("test_depth>=21m", lambda k: (gsi[k]["h2odepth_m"] or 0) >= 21)):
        out[name] = score({k: v for k, v in test.items() if k not in dev and sel(k)}, p)
    print(json.dumps(out, indent=1))
    sys.exit(0)
test = {k: v for k, v in test.items() if k not in dev}
grid = dict(MODE=["hyst"], BG=["median"], BG_R=[70.0, 100.0], LOW=[0.2, 0.3, 0.5], HIGH_FRAC=[0.2, 0.3, 0.4],
            MIN_H=[0.6, 1.0], GROW=[30.0, 45.0, 60.0, 90.0], DILATE=[0], CLIP=[130.0])
results = []
for combo in itertools.product(*grid.values()):
    p = dict(zip(grid.keys(), combo))
    if p["BG"] == "plane" and p["BG_R"] != 45.0:
        continue
    s = score(dev, p)
    results.append((p, s))
results.sort(key=lambda r: (-r[1].get("within20_of_all", 0), r[1].get("robust_sd", 9)))
best_p, best_s = results[0]
out = dict(n_dev=len(dev), n_test=len(test), best_params=best_p, dev=best_s,
           test=score(test, best_p) if test else None, top5=[dict(p=p, s=s) for p, s in results[:5]])
json.dump(out, open(OUT, "w"), indent=1)
print(json.dumps(out, indent=1))
