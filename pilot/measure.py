"""Stage 3: measure wreck length, width and height from an open multibeam grid around a given point.

Method (per target point), as run with the defaults below (MODE=hyst, BG=median):
  1. Read a window of +-WIN m around the point from the grid (UTM, metres). Depths become elevations (negative down).
  2. Local seabed = median filter of radius BG_R m (computed on a decimated grid, interpolated back);
     relief = elevation - seabed.
  3. Core = connected cells (8-neighbour) holding the highest relief within SEARCH m whose relief exceeds
     max(MIN_H, HIGH_FRAC x peak relief, LOW). Footprint = cells above LOW m within GROW m of the core (hysteresis).
  4. A footprint that reaches the CLIP circle is a seabed feature larger than the window (sand wave, outcrop), not a
     measurable wreck: it is reported as status 'edge' with no dimensions.
  5. Length = extent of the footprint along its principal axis, plus one cell. Width = 10-90 % spread of the CORE
     across that axis divided by 0.8 (the spread of a uniform bar), plus one cell: the footprint's full width
     includes scour and debris and overstates the beam two- to three-fold (checked on dev legs only).
     Height = maximum relief in the footprint.
  Status: 'detected', 'none' (no core above the thresholds) or 'edge'.
The grid's own resolution limits the result: a 5 m grid cannot resolve a 10 m boat.

Usage:
  measure.py gsi <gsi.shp> <zip_dir> <work_dir> <out.csv>          validate against GSI wreck lengths
  measure.py points <points.csv> <zip_dir> <work_dir> <out.csv>     measure arbitrary points (id,lat,lon)
  CACHE=<dir> measure.py ... <zip_dir> ...   store windows only;   CACHE=<dir> measure.py ... @cache ...   measure from them
Zips are opened one TIFF at a time and the extracted TIFF is deleted after use.
"""
import csv
import glob
import math
import os
import subprocess
import sys

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.windows import from_bounds
from scipy import ndimage

WIN, RING_IN, RING_OUT, SEARCH = 260.0, 120.0, 220.0, 70.0
MIN_H = float(os.environ.get("MIN_H", 0.6))        # absolute floor of the footprint threshold (m)
FRAC = float(os.environ.get("FRAC", 0.5))         # footprint threshold as a fraction of the peak relief
BG_R = float(os.environ.get("BG_R", 70.0))         # median-filter radius (m) for the local seabed background
BG = os.environ.get("BG", "median")
DILATE = int(os.environ.get("DILATE", 0))          # 1 = join fragments one cell apart
CLIP = float(os.environ.get("CLIP", 130.0))        # ignore relief farther than this from the point (m)
MODE = os.environ.get("MODE", "hyst")              # 'frac' (single threshold) or 'hyst' (core + limited growth)
LOW = float(os.environ.get("LOW", 0.3))            # hysteresis low threshold (m)
HIGH_FRAC = float(os.environ.get("HIGH_FRAC", 0.3))  # core threshold as fraction of peak relief
GROW = float(os.environ.get("GROW", 30.0))         # max growth distance from the core (m)
EDGE_REJECT = os.environ.get("EDGE_REJECT", "1") == "1"  # footprint reaching the CLIP circle -> status 'edge'


_BG_CACHE = {}


def background(z, xs, ys, x0, y0, ring, res, key=None):
    """Local seabed surface under the wreck. 'median': median filter of radius BG_R, computed on a grid decimated so the
    kernel is <= 11 cells (fast), then interpolated back; 'plane': least-squares plane on the annulus."""
    ck = (key, BG, BG_R) if key is not None else None
    if ck is not None and ck in _BG_CACHE:
        return _BG_CACHE[ck]
    if BG == "plane":
        A = np.c_[xs[ring] - x0, ys[ring] - y0, np.ones(ring.sum())]
        coef, *_ = np.linalg.lstsq(A, z[ring], rcond=None)
        base = coef[0] * (xs - x0) + coef[1] * (ys - y0) + coef[2]
    else:
        filled = np.where(np.isfinite(z), z, np.nanmedian(z))
        k = max(3, int(round(2 * BG_R / res)) | 1)
        step = max(1, int(math.ceil(k / 11)))
        small = filled[::step, ::step]
        ks = max(3, int(round(k / step)) | 1)
        med = ndimage.median_filter(small, size=ks, mode="nearest")
        base = ndimage.zoom(med, (filled.shape[0] / med.shape[0], filled.shape[1] / med.shape[1]), order=1)
        base = base[:filled.shape[0], :filled.shape[1]]
        if base.shape != filled.shape:
            base = np.pad(base, ((0, filled.shape[0] - base.shape[0]), (0, filled.shape[1] - base.shape[1])), mode="edge")
    if ck is not None:
        _BG_CACHE[ck] = base
    return base


def measure_window(z, transform, x0, y0, key=None):
    """z: 2-D elevation array (nan = no data), transform: affine of the window."""
    res = abs(transform.a)
    rows, cols = np.indices(z.shape)
    xs = transform.c + (cols + 0.5) * transform.a
    ys = transform.f + (rows + 0.5) * transform.e
    r = np.hypot(xs - x0, ys - y0)
    ring = (r >= RING_IN) & (r <= RING_OUT) & np.isfinite(z)
    if ring.sum() < 30 or not np.isfinite(z[r <= SEARCH]).any():
        return None
    base = background(z, xs, ys, x0, y0, ring, res, key)
    rel = z - base
    peak_h = np.nanmax(np.where(r <= SEARCH, rel, np.nan))
    relf = np.nan_to_num(rel, nan=-1e9)
    if MODE == "hyst" and np.isfinite(peak_h):
        thr = LOW
        core_thr = max(MIN_H, HIGH_FRAC * peak_h, LOW)
        core = (relf > core_thr) & (r <= CLIP)
        labc, _ = ndimage.label(core, structure=np.ones((3, 3)))
        nearc = core & (r <= SEARCH)
        if not nearc.any():
            return dict(res=res, thr=float(core_thr), length=0.0, width=0.0, height=max(float(peak_h), 0.0), ncell=0,
                        status="none")
        pk = np.unravel_index(np.argmax(np.where(nearc, rel, -np.inf)), rel.shape)
        core = labc == labc[pk]
        dist = ndimage.distance_transform_edt(~core) * res
        mask = (relf > LOW) & (dist <= GROW) & (r <= CLIP)
    else:
        thr = max(MIN_H, FRAC * peak_h) if np.isfinite(peak_h) else MIN_H
        mask = (relf > thr) & (r <= CLIP)
    if not mask.any():
        return dict(res=res, thr=thr, length=0.0, width=0.0, height=max(float(np.nanmax(rel[r <= SEARCH])), 0.0), ncell=0,
                    status="none")
    grow = ndimage.binary_dilation(mask, structure=np.ones((3, 3))) if DILATE else mask
    lab, n = ndimage.label(grow, structure=np.ones((3, 3)))
    near = (r <= SEARCH) & mask
    if not near.any():
        return dict(res=res, thr=thr, length=0.0, width=0.0, height=max(float(np.nanmax(rel[r <= SEARCH])), 0.0), ncell=0,
                    status="none")
    peak = np.unravel_index(np.argmax(np.where(near, rel, -np.inf)), rel.shape)
    comp = (lab == lab[peak]) & mask
    if EDGE_REJECT and (comp & (r >= CLIP - 1.5 * res)).any():
        return dict(res=res, thr=float(thr), length=0.0, width=0.0, height=float(np.nanmax(rel[comp])),
                    ncell=int(comp.sum()), status="edge")
    px, py = xs[comp], ys[comp]
    axis = None
    if len(px) < 3:
        L = W = res
    else:
        cx, cy = px.mean(), py.mean()
        c = np.c_[px - cx, py - cy]
        evals, evecs = np.linalg.eigh(np.cov(c.T))
        major = c @ evecs[:, 1]
        L = float(major.max() - major.min() + res)
        core_c = np.c_[xs[core & comp] - cx, ys[core & comp] - cy] if MODE == "hyst" else c
        minor = core_c @ evecs[:, 0]
        lo, hi = np.percentile(minor, [10, 90]) if len(minor) >= 3 else (0.0, 0.0)
        W = float(min((hi - lo) / 0.8 + res, L))
        axis = dict(cx=float(cx), cy=float(cy), ux=float(evecs[0, 1]), uy=float(evecs[1, 1]),
                    vx=float(evecs[0, 0]), vy=float(evecs[1, 0]),
                    major_lo=float(major.min()), major_hi=float(major.max()), minor_lo=float(lo / 0.8), minor_hi=float(hi / 0.8))
    return dict(res=res, thr=float(thr), length=L, width=W, height=float(np.nanmax(rel[comp])), ncell=int(comp.sum()),
                status="detected", axis=axis)


CACHE = os.environ.get("CACHE")  # if set: only store the windows as <id>.npz for fast re-measurement


def eval_cache(targets, cache):
    from affine import Affine
    out = {}
    for tg in targets:
        fp = os.path.join(cache, str(tg["id"]) + ".npz")
        if not os.path.exists(fp):
            continue
        d = np.load(fp)
        z = d["z"].astype("float64")
        m = measure_window(z, Affine(*d["t"]), float(d["x"]), float(d["y"]))
        if m:
            m.pop("axis", None)
            out[tg["id"]] = dict(tg, grid=str(d["grid"]), **m)
    return out


def tiffs_in(zpath):
    out = subprocess.run(["unzip", "-Z1", zpath], capture_output=True, text=True).stdout.split()
    return [t for t in out if t.lower().endswith((".tif", ".tiff"))]


def run(targets, zip_dir, work, out_csv):
    """targets: list of dicts with id, lat, lon (+ any extra columns kept in the output)."""
    done = {}
    for zp in sorted(glob.glob(os.path.join(zip_dir, "*.zip"))):
        if not os.path.exists(zp + ".ok"):
            continue
        for t in tiffs_in(zp):
            subprocess.run(["unzip", "-o", "-q", zp, t, "-d", work], check=True)
            tp = os.path.join(work, t)
            try:
                with rasterio.open(tp) as ds:
                    tr = Transformer.from_crs("EPSG:4326", ds.crs, always_xy=True)
                    nod = ds.nodata
                    for tg in targets:
                        x, y = tr.transform(float(tg["lon"]), float(tg["lat"]))
                        b = ds.bounds
                        if not (b.left + WIN <= x <= b.right - WIN and b.bottom + WIN <= y <= b.top - WIN):
                            continue
                        w = from_bounds(x - WIN, y - WIN, x + WIN, y + WIN, ds.transform)
                        z = ds.read(1, window=w, boundless=False).astype("float64")
                        if nod is not None:
                            z[z == nod] = np.nan
                        z[(z < -12000) | (z > 12000)] = np.nan
                        if not np.isfinite(z).any():
                            continue
                        if np.nanmedian(z) > 0:   # positive depths -> elevations
                            z = -z
                        wt = ds.window_transform(w)
                        if CACHE:
                            res_ = abs(wt.a)
                            key = tg["id"]
                            old = os.path.join(CACHE, key + ".npz")
                            if os.path.exists(old) and float(np.load(old)["res"]) <= res_:
                                continue
                            np.savez_compressed(old, z=z.astype("float32"), t=np.array(wt)[:6], x=x, y=y, res=res_,
                                                grid=os.path.basename(t))
                            done[key] = dict(tg, grid=os.path.basename(t), res=res_)
                            continue
                        m = measure_window(z, wt, x, y)
                        if m is None:
                            continue
                        m.pop("axis", None)
                        prev = done.get(tg["id"])
                        if prev is None or m["res"] < prev["res"]:   # keep the finest grid covering the point
                            done[tg["id"]] = dict(tg, grid=os.path.basename(t), **m)
            finally:
                os.remove(tp)
        print("zip done", os.path.basename(zp), "measured so far", len(done), flush=True)
    keys = sorted({k for v in done.values() for k in v})
    with open(out_csv, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=keys)
        wr.writeheader()
        wr.writerows(done.values())
    return done


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "gsi":
        import shapefile
        rd = shapefile.Reader(sys.argv[2])
        tg = []
        for rec in rd.records():
            d = dict(zip([f[0] for f in rd.fields[1:]], rec))
            tg.append(dict(id=str(d["gsi_ref"]), lat=d["latitude"], lon=d["longitude"], gsi_len=d["wrecklen_m"],
                           gsi_wid=d["wreckwid_m"], gsi_depth=d["h2odepth_m"], survey=d["survey_id"]))
    else:
        tg = list(csv.DictReader(open(sys.argv[2])))
    os.makedirs(sys.argv[4], exist_ok=True)
    if sys.argv[3] == "@cache":
        done = eval_cache(tg, os.environ["CACHE"])
        keys = sorted({k for v in done.values() for k in v})
        with open(sys.argv[5], "w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=keys)
            wr.writeheader()
            wr.writerows(done.values())
    else:
        done = run(tg, sys.argv[3], sys.argv[4], sys.argv[5])
        if CACHE:
            print("cached windows", len(done))
            sys.exit(0)
    if mode == "gsi":
        v = [math.log(d["length"] / float(d["gsi_len"])) for d in done.values()
             if d["length"] > 0 and d["gsi_len"] and float(d["gsi_len"]) > 0]
        v.sort()
        n = len(v)
        if n:
            print(f"measured {len(done)}; with GSI length {n}: ln(ours/GSI) median {v[n // 2]:+.3f} "
                  f"robust sd {(v[int(.84 * (n - 1))] - v[int(.16 * (n - 1))]) / 2:.3f}; within 20 % "
                  f"{sum(abs(math.exp(x) - 1) < .2 for x in v) / n:.2f}")
