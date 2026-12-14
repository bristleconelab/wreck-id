"""Build the portal's data files from the analysis results (run on the analysis machine, output is small and public).

Nothing here publishes a wreck position at better than H3 resolution 4 (~22 km hexagon edge), except the 3D
seabed views, which carry no coordinates at all (local metres around a GSI-published wreck that is already named).

Usage: build_site_data.py <wreck-id work root> <out_dir>
Writes: summary.json, audit_hex.geojson, phantom_hex.geojson, audit_ratios.json, calibration.json, expert_rank.json,
        measure_validation.json, wrecks3d/index.json + wrecks3d/<slug>.json
"""
import csv
import json
import math
import os
import re
import sys

import h3
import numpy as np
from affine import Affine

ROOT, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(ROOT, "repo", "pilot"))
import measure  # noqa: E402

os.makedirs(os.path.join(OUT, "wrecks3d"), exist_ok=True)
R = lambda *p: os.path.join(ROOT, *p)
HEX_RES = 4
RULE = "long30_short50"


def jdump(name, obj):
    with open(os.path.join(OUT, name), "w") as fh:
        json.dump(obj, fh, separators=(",", ":"), allow_nan=False)


def rnd(x, n=3):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), n)


def hexes(points, props_fn, min_n=3):
    """points: list of (lat, lon, record). Aggregate to H3 cells, drop cells with < min_n records."""
    cells = {}
    for lat, lon, rec in points:
        cells.setdefault(h3.latlng_to_cell(lat, lon, HEX_RES), []).append(rec)
    feats = []
    for c, recs in cells.items():
        if len(recs) < min_n:
            continue
        ring = [[lo, la] for la, lo in h3.cell_to_boundary(c)]
        ring.append(ring[0])
        feats.append(dict(type="Feature", geometry=dict(type="Polygon", coordinates=[ring]), properties=props_fn(recs)))
    return dict(type="FeatureCollection", features=feats)


# ---------------- UKHO positions (only used for binning)
ukho = {}
for f in json.load(open(R("upstream", "data_raw", "ukho_wwshipwrecks_all.json")))["features"]:
    g = f.get("geometry")
    if g:
        ukho[str(f["properties"]["wreck_id"])] = (g["coordinates"][1], g["coordinates"][0])

# ---------------- stage 1
aud = json.load(open(R("results", "audit_summary.json")))
lo_t, sh_t = 0.30, 0.50
flags = list(csv.DictReader(open(R("results", "audit_flags.csv"))))
pts = [(ukho[r["wreck_id"]][0], ukho[r["wreck_id"]][1], r) for r in flags if r["wreck_id"] in ukho and r.get("comparable") == "1"]
jdump("audit_hex.geojson", hexes(pts, lambda rs: dict(
    n=len(rs), flagged=sum(int(r[RULE]) for r in rs),
    share=rnd(sum(int(r[RULE]) for r in rs) / len(rs)),
    possibly=sum(r["qualifier"] == "POSSIBLY" for r in rs))))
lab = list(csv.DictReader(open(R("results", "audit_expert_labels.csv"))))
ratios = {"confirmed": [], "rejected": []}
for e in lab:
    try:
        L, S = float(e["registered_len_m"]), float(e["sonar_len_m"])
    except ValueError:
        continue
    if L >= 20 and S > 0:
        ratios["rejected" if e["wrong"] == "1" else "confirmed"].append(rnd(math.log(S / L)))
national = [float(r["ln_ratio"]) for r in flags]
jdump("audit_ratios.json", dict(expert=ratios, national=[rnd(x) for x in national], rule=dict(long=lo_t, short=sh_t)))
st = aud["rules"][RULE]
strata_keep = ["all", "comparable(depth>=21m,not broken)", "comparable_qual_NONE", "comparable_qual_POSSIBLY",
               "comparable_1914_1918", "comparable_1939_1945", "depth<21m", "broken_text"]
stage1 = dict(rule=RULE, se=rnd(st["se"]), se_ci=[rnd(x) for x in st["se_ci"]], sp=rnd(st["sp"]),
              sp_ci=[rnd(x) for x in st["sp_ci"]], sp_mccartney=rnd(st["sp_mccartney"]), sp_gsi=rnd(st["sp_gsi"]),
              n_named_region=aud["n_named_region"], n_checkable=aud["n_named_usable"],
              n_expert=aud["n_expert_named"], n_expert_wrong=aud["n_expert_wrong"],
              n_expert_usable=aud["n_expert_usable"], n_gsi_negatives=aud["n_gsi_negatives"],
              strata=[dict(name=k, n=st["strata"][k]["n"], flagged=st["strata"][k]["flagged"],
                           est=rnd(st["strata"][k]["misnamed_share_est"]),
                           ci=[rnd(x) for x in st["strata"][k]["misnamed_ci"]],
                           est_sp_mcc=rnd(st["strata"][k]["est_with_sp_mccartney"]),
                           est_sp_gsi=rnd(st["strata"][k]["est_with_sp_gsi"]))
                      for k in strata_keep if k in st["strata"]],
              other_rules={k: dict(se=rnd(v["se"]), sp=rnd(v["sp"]), sp_mcc=rnd(v["sp_mccartney"]), sp_gsi=rnd(v["sp_gsi"]))
                           for k, v in aud["rules"].items()})

# ---------------- stage 2
def q3(path):
    d = json.load(open(path))
    return dict(top1=d["splitB_top1"], n=d["n_split_B"], listed=d["n_listed"], eta=d["eta"],
                calibration=[dict(lo=c["bin"][0], hi=c["bin"][1], n=c["n_pairs"], correct=c["n_correct"]) for c in d["calibration"]],
                q=d["q_presence"])


calib = {}
for name, path in (("upstream_q1", R("upstream", "results", "q3_summary.json")),
                   ("lr_upstream_q1", R("results", "q3b_lr_upstream_q1.json")),
                   ("clean_q1", R("results", "q3b_lr_clean_q1.json")),
                   ("upstream_q31", R("upstream", "results", "q3_summary_q31.json")),
                   ("lr_upstream_q31", R("results", "q3b_lr_upstream_q31.json")),
                   ("clean_q31", R("results", "q3b_lr_clean_q31.json"))):
    if os.path.exists(path):
        calib[name] = q3(path)
clean = json.load(open(R("results", "q3b_lr_clean_q1.json")))
jdump("calibration.json", dict(variants=calib, mixture={k: rnd(v) for k, v in clean["mixture"].items()},
                               tonnage_model={k: rnd(v) for k, v in clean["tonnage_model"].items()}))
er = json.load(open(R("results", "expert_rank.json")))
jdump("expert_rank.json", er)

# ---------------- stage 3: measurement validation
import shapefile  # noqa: E402
rd = shapefile.Reader(R("raw", "gsi", "shp", "IE_GSI_MI_Shipwrecks_IE_Waters_WGS84_LAT.shp"))
gsi = {str(d["gsi_ref"]): d for d in (dict(zip([f[0] for f in rd.fields[1:]], rec)) for rec in rd.records())}
dev_ids = {fn[:-4] for fn in os.listdir(R("work", "cache_dev")) if fn.endswith(".npz")}
val = []
for fn in sorted(os.listdir(R("work", "cache_gsi"))):
    k = fn[:-4]
    g = gsi.get(k)
    if not g or not g["wrecklen_m"]:
        continue
    d = np.load(R("work", "cache_gsi", fn))
    if g["wrecklen_m"] < 3 * float(d["res"]):
        continue
    m = measure.measure_window(d["z"].astype("float64"), Affine(*d["t"]), float(d["x"]), float(d["y"]))
    if not m:
        continue
    val.append(dict(split="dev" if k in dev_ids else "test", gsi_len=rnd(g["wrecklen_m"], 1), len=rnd(m["length"], 1),
                    height=rnd(m["height"], 2), res=rnd(m["res"], 1), depth=rnd(g["h2odepth_m"] or 0, 0)))
jdump("measure_validation.json", dict(rows=val, params=dict(BG=measure.BG, BG_R=measure.BG_R, LOW=measure.LOW,
                                                            HIGH_FRAC=measure.HIGH_FRAC, MIN_H=measure.MIN_H,
                                                            GROW=measure.GROW)))

# ---------------- stage 3: phantom check
ph = json.load(open(R("results", "phantom_summary.json")))
phr = list(csv.DictReader(open(R("results", "phantom_summary_rows.csv"))))
pts = [(ukho[r["id"][1:]][0], ukho[r["id"][1:]][1], r) for r in phr if r["id"][1:] in ukho and r["has_sonar"] == "0"]
jdump("phantom_hex.geojson", hexes(pts, lambda rs: dict(n=len(rs), present=sum(int(r["present"]) for r in rs)), min_n=2))

# ---------------- 3D seabed views: named GSI wrecks with a good measurement (no coordinates written)
picks = []
for v_fn in sorted(os.listdir(R("work", "cache_gsi"))):
    k = v_fn[:-4]
    g = gsi.get(k)
    name = (g or {}).get("vesselname") or ""
    if not g or not name.strip() or re.search(r"unknown|possibl|probabl|part|section|bow|stern", name, re.I):
        continue
    d = np.load(R("work", "cache_gsi", v_fn))
    m = measure.measure_window(d["z"].astype("float64"), Affine(*d["t"]), float(d["x"]), float(d["y"]))
    if not m or m["length"] <= 0 or not g["wrecklen_m"] or g["wrecklen_m"] < 50:
        continue
    err = abs(math.log(m["length"] / g["wrecklen_m"]))
    picks.append((err > 0.2, -g["wrecklen_m"], k, name, g, d, m))
picks.sort(key=lambda p: (p[0], p[1]))
index = []
for bad, _, k, name, g, d, m in picks[:8]:
    z = d["z"].astype("float64")
    t = Affine(*d["t"])
    res = abs(t.a)
    half = int(round(160 / res))
    rows, cols = np.indices(z.shape)
    xs = t.c + (cols + 0.5) * t.a
    ys = t.f + (rows + 0.5) * t.e
    r0, c0 = np.unravel_index(np.argmin(np.hypot(xs - float(d["x"]), ys - float(d["y"]))), z.shape)
    sl = (slice(max(0, r0 - half), r0 + half), slice(max(0, c0 - half), c0 + half))
    zz = z[sl]
    if np.isnan(zz).mean() > 0.2:
        continue
    zz = np.where(np.isfinite(zz), zz, np.nanmedian(zz))
    zmin, zmax = float(zz.min()), float(zz.max())
    q = np.round((zz - zmin) / max(zmax - zmin, 1e-6) * 65535).astype(int)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    jdump(os.path.join("wrecks3d", slug + ".json"), dict(nx=zz.shape[1], ny=zz.shape[0], res=rnd(res, 2),
                                                          zmin=rnd(zmin, 2), zmax=rnd(zmax, 2), q=q.ravel().tolist()))
    index.append(dict(slug=slug, name=name.strip(), lost=str(g["date_loss"]) if g["date_loss"] else "",
                      depth_m=rnd(g["h2odepth_m"], 0), gsi_len=rnd(g["wrecklen_m"], 1), gsi_wid=rnd(g["wreckwid_m"], 1),
                      len=rnd(m["length"], 1), wid=rnd(m["width"], 1), height=rnd(m["height"], 1), res=rnd(res, 1)))
jdump(os.path.join("wrecks3d", "index.json"), index)

# ---------------- headline summary
def frac_within(rows, split):
    v = [abs(r["len"] / r["gsi_len"] - 1) < .2 for r in rows if r["split"] == split and r["len"] > 0]
    n = len([r for r in rows if r["split"] == split])
    return dict(n=n, detected=len(v), within20=sum(v))


ranks = er["ranks"]
jdump("summary.json", dict(
    stage1=stage1,
    stage2=dict(splitB_top1={k: v["top1"] for k, v in calib.items()}, n_splitB=calib["clean_q1"]["n"],
                expert_n=er["n"], expert_top3={k: sum(1 for x in v if x <= 3) for k, v in ranks.items()},
                expert_top10={k: sum(1 for x in v if x <= 10) for k, v in ranks.items()},
                expert_median={k: int(np.median(v)) for k, v in ranks.items()}),
    stage3=dict(validation=dict(dev=frac_within(val, "dev"), test=frac_within(val, "test")),
                phantom=ph["groups"], n_wrecks3d=len(index)),
    sources=dict(ukho="UKHO wrecks via EMODnet Human Activities (OGL v3)", gsi="INFOMAR, Geological Survey Ireland and "
                 "Marine Institute (CC BY 4.0)", expert="McCartney 2022, Echoes from the Deep (Sidestone, open access)",
                 losses="HMSO 1919 British Vessels Lost at Sea, transcribed by naval-history.net (facts only)",
                 upstream="rpinho/wwi-loss-bearings-2026 (MIT), Zenodo 10.5281/zenodo.25127803")))
print("site data written:", sorted(os.listdir(OUT)), "3d:", [i["slug"] for i in index])
