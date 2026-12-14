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
st = aud["rules"][RULE]
lo_t, sh_t = st["thresholds"]["long"], st["thresholds"]["short"]
flags = list(csv.DictReader(open(R("results", "audit_flags.csv"))))
pts = [(ukho[r["wreck_id"]][0], ukho[r["wreck_id"]][1], r) for r in flags if r["wreck_id"] in ukho and r.get("comparable") == "1"]
jdump("audit_hex.geojson", hexes(pts, lambda rs: dict(
    n=len(rs), flagged=sum(int(r[RULE]) for r in rs),
    share=rnd(sum(int(r[RULE]) for r in rs) / len(rs)),
    possibly=sum(r["qualifier"] == "POSSIBLY" for r in rs))))
lab = list(csv.DictReader(open(R("results", "audit_expert_labels.csv"))))
ratios = {"confirmed": [], "rejected": []}
for e in lab:   # exactly the validation set of audit.py (usable == 1)
    if e["usable"] != "1":
        continue
    ratios["rejected" if e["wrong"] == "1" else "confirmed"].append(rnd(math.log(float(e["sonar_len_m"]) / float(e["registered_len_m"]))))
assert len(ratios["confirmed"]) + len(ratios["rejected"]) == aud["n_expert_usable"]
jdump("audit_ratios.json", dict(expert=ratios, rule=dict(long=lo_t, short=sh_t)))
st = aud["rules"][RULE]
strata_keep = ["all", "comparable(depth>=21m,not broken)", "comparable_qual_NONE", "comparable_qual_POSSIBLY",
               "comparable_1914_1918", "comparable_1939_1945", "depth<21m", "broken_text"]
stage1 = dict(rule=RULE, thresholds=dict(long=lo_t, short=sh_t),
              se=rnd(st["se"]), se_ci=[rnd(x) for x in st["se_ci"]], sp=rnd(st["sp"]),
              sp_ci=[rnd(x) for x in st["sp_ci"]], sp_mccartney=rnd(st["sp_mccartney"]), sp_gsi=rnd(st["sp_gsi"]),
              se_comparable=rnd(st["se_comparable"]), sp_comparable=rnd(st["sp_comparable"]),
              n_named_region=aud["n_named_region"], n_checkable=aud["n_named_usable"],
              n_expert=aud["n_expert_named"], n_expert_wrong=aud["n_expert_wrong"],
              n_expert_usable=aud["n_expert_usable"], n_expert_usable_wrong=aud["n_expert_usable_wrong"],
              n_gsi_negatives=aud["n_gsi_negatives"],
              strata=[dict(name=k, n=st["strata"][k]["n"], flagged=st["strata"][k]["flagged"],
                           est=rnd(st["strata"][k]["misnamed_share_est"]),
                           ci=[rnd(x) for x in st["strata"][k]["misnamed_ci"]],
                           est_sp_mcc=rnd(st["strata"][k]["est_with_sp_mccartney"]),
                           est_sp_gsi=rnd(st["strata"][k]["est_with_sp_gsi"]),
                           est_comparable_se_sp=rnd(st["strata"][k]["est_with_comparable_se_sp"]),
                           flagged_share=rnd(st["strata"][k]["flagged_share"]))
                      for k in strata_keep if k in st["strata"]],
              other_rules={k: dict(se=rnd(v["se"]), sp=rnd(v["sp"]), sp_mcc=rnd(v["sp_mccartney"]), sp_gsi=rnd(v["sp_gsi"]))
                           for k, v in aud["rules"].items()})

# ---------------- stage 2
def q3(path):
    d = json.load(open(path))
    return dict(top1=d["splitB_top1"], n=d["n_split_B"], draws=d["draws"], present=d["n_splitB_present"],
                top1_share=rnd(d["splitB_top1_share_of_present"]), listed=d["n_listed"], eta=d["eta"],
                calibration=[dict(lo=c["bin"][0], hi=c["bin"][1], n=c["n_pairs"], correct=c["n_correct"],
                                  mean_p=rnd(c["mean_p"])) for c in d["calibration"]],
                q=d["q_presence"])


calib = {}
for v in ("upstream", "lr_upstream", "lr_clean_ton", "lr_clean"):
    for q in ("q1", "q31"):
        calib[f"{v}_{q}"] = q3(R("results", f"q3b_{v}_{q}.json"))
for k, c in calib.items():   # the four variants of one setting share the same random draws (paired comparison)
    assert c["present"] == calib["upstream_" + k.rsplit("_", 1)[1]]["present"], k
clean = json.load(open(R("results", "q3b_lr_clean_q1.json")))
jdump("calibration.json", dict(variants=calib, mixture={k: rnd(v) for k, v in clean["mixture"].items()},
                               tonnage_model={k: rnd(v) for k, v in clean["tonnage_model"].items()},
                               background={k: rnd(v) for k, v in clean["background"].items()}))
er = json.load(open(R("results", "expert_rank.json")))
jdump("expert_rank.json", dict(n=er["n"], ranks=er["ranks"], n_pool=er["n_pool"], date_zeroed=len(er["date_zeroed"]),
                               mixture_heldout={k: rnd(v) for k, v in er["mixture_heldout"].items()}))

# ---------------- stage 3: measurement validation (every resolvable GSI wreck, detected or not)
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
    det = m["status"] == "detected"
    val.append(dict(split="dev" if k in dev_ids else "test", status=m["status"], gsi_len=rnd(g["wrecklen_m"], 1),
                    gsi_wid=rnd(g["wreckwid_m"], 1) if g["wreckwid_m"] else None,
                    len=rnd(m["length"], 1) if det else None, wid=rnd(m["width"], 1) if det else None,
                    height=rnd(m["height"], 2) if det else None, res=rnd(m["res"], 1),
                    depth=rnd(g["h2odepth_m"], 0) if g["h2odepth_m"] and g["h2odepth_m"] > 0 else None))
jdump("measure_validation.json", dict(rows=val, params=dict(BG=measure.BG, BG_R=measure.BG_R, LOW=measure.LOW,
                                                            HIGH_FRAC=measure.HIGH_FRAC, MIN_H=measure.MIN_H,
                                                            GROW=measure.GROW, CLIP=measure.CLIP)))

# ---------------- stage 3: phantom check (records without a UKHO sonar length)
ph = json.load(open(R("results", "phantom_summary.json")))
phr = list(csv.DictReader(open(R("results", "phantom_summary_rows.csv"))))
pts = [(ukho[r["id"][1:]][0], ukho[r["id"][1:]][1], r) for r in phr if r["id"][1:] in ukho and r["has_sonar"] == "0"]
jdump("phantom_hex.geojson", hexes(pts, lambda rs: dict(n=len(rs), present=sum(int(r["present"]) for r in rs),
                                                        share=rnd(sum(int(r["present"]) for r in rs) / len(rs))), min_n=2))

# ---------------- seabed plates: named GSI wrecks with a good measurement. Relief above the local seabed (the same
# median background measure.py uses) and the measured axes, in local metres; no coordinates are written.
d3 = os.path.join(OUT, "wrecks3d")
for fn in os.listdir(d3):
    os.remove(os.path.join(d3, fn))
picks = []
for v_fn in sorted(os.listdir(R("work", "cache_gsi"))):
    k = v_fn[:-4]
    g = gsi.get(k)
    name = (g or {}).get("vesselname") or ""
    if not g or not name.strip() or re.search(r"unknown|possibl|probabl|part|section|bow|stern", name, re.I):
        continue
    d = np.load(R("work", "cache_gsi", v_fn))
    m = measure.measure_window(d["z"].astype("float64"), Affine(*d["t"]), float(d["x"]), float(d["y"]))
    if not m or m["status"] != "detected" or not g["wrecklen_m"] or g["wrecklen_m"] < 50:
        continue
    err = abs(math.log(m["length"] / g["wrecklen_m"]))
    picks.append((err > 0.2, -g["wrecklen_m"], k, name, g, d, m))
picks.sort(key=lambda p: (p[0], p[1]))
index = []
for bad, _, k, name, g, d, m in picks:
    if len(index) == 8:
        break
    z = d["z"].astype("float64")
    t = Affine(*d["t"])
    res = abs(t.a)
    rows, cols = np.indices(z.shape)
    xs = t.c + (cols + 0.5) * t.a
    ys = t.f + (rows + 0.5) * t.e
    x0, y0 = float(d["x"]), float(d["y"])
    ring = (np.hypot(xs - x0, ys - y0) >= measure.RING_IN) & np.isfinite(z)
    base = measure.background(z, xs, ys, x0, y0, ring, res)
    half = int(round(160 / res))
    r0, c0 = np.unravel_index(np.argmin(np.hypot(xs - x0, ys - y0)), z.shape)
    sl = (slice(max(0, r0 - half), r0 + half), slice(max(0, c0 - half), c0 + half))
    zz = (z - base)[sl]
    if np.isnan(zz).mean() > 0.2:
        continue
    zz = np.where(np.isfinite(zz), zz, 0.0)
    zmin, zmax = float(zz.min()), float(zz.max())
    q = np.round((zz - zmin) / max(zmax - zmin, 1e-6) * 65535).astype(int)
    # window origin (top-left cell centre) in the same local frame as the axes: metres east/north of the target
    ox = float(xs[sl][0, 0] - x0)
    oy = float(ys[sl][0, 0] - y0)
    a = m["axis"]
    axis = dict(cx=rnd(a["cx"] - x0, 1), cy=rnd(a["cy"] - y0, 1), ux=rnd(a["ux"], 4), uy=rnd(a["uy"], 4),
                vx=rnd(a["vx"], 4), vy=rnd(a["vy"], 4),
                major=[rnd(a["major_lo"], 1), rnd(a["major_hi"], 1)], minor=[rnd(a["minor_lo"], 1), rnd(a["minor_hi"], 1)])
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    jdump(os.path.join("wrecks3d", slug + ".json"), dict(nx=zz.shape[1], ny=zz.shape[0], res=rnd(res, 2), ox=rnd(ox, 1),
                                                          oy=rnd(oy, 1), zmin=rnd(zmin, 2), zmax=rnd(zmax, 2),
                                                          axis=axis, q=q.ravel().tolist()))
    index.append(dict(slug=slug, name=name.strip(), lost=str(g["date_loss"]) if g["date_loss"] else "",
                      depth_m=rnd(g["h2odepth_m"], 0), gsi_len=rnd(g["wrecklen_m"], 1), gsi_wid=rnd(g["wreckwid_m"], 1),
                      len=rnd(m["length"], 1), wid=rnd(m["width"], 1), height=rnd(m["height"], 1), res=rnd(res, 1)))
jdump(os.path.join("wrecks3d", "index.json"), index)


# ---------------- headline summary
def frac_within(rows, split):
    sel = [r for r in rows if r["split"] == split]
    det = [r for r in sel if r["status"] == "detected"]
    w20 = sum(abs(r["len"] / r["gsi_len"] - 1) < .2 for r in det)
    return dict(n=len(sel), detected=len(det), edge=sum(r["status"] == "edge" for r in sel), within20=w20)


ranks = er["ranks"]
jdump("summary.json", dict(
    stage1=stage1,
    stage2=dict(splitB={k: dict(top1=v["top1"], present=v["present"], share=v["top1_share"], draws=v["draws"])
                        for k, v in calib.items()},
                n_splitB=calib["upstream_q1"]["n"],
                expert_n=er["n"], expert_top1={k: sum(1 for x in v if x == 1) for k, v in ranks.items()},
                expert_top3={k: sum(1 for x in v if x <= 3) for k, v in ranks.items()},
                expert_top10={k: sum(1 for x in v if x <= 10) for k, v in ranks.items()},
                expert_median={k: int(np.median(v)) for k, v in ranks.items()},
                expert_date_zeroed=len(er["date_zeroed"])),
    stage3=dict(validation=dict(dev=frac_within(val, "dev"), test=frac_within(val, "test")),
                phantom=ph["groups"], blank_control=ph.get("blank_control"),
                known_wreck_detection=ph.get("known_wreck_detection"), n_wrecks3d=len(index)),
    sources=dict(ukho="UKHO wrecks via EMODnet Human Activities (OGL v3)", gsi="INFOMAR, Geological Survey Ireland and "
                 "Marine Institute (CC BY 4.0)", expert="McCartney 2022, Echoes from the Deep (Sidestone, open access)",
                 losses="HMSO 1919 British Vessels Lost at Sea, transcribed by naval-history.net (facts only)",
                 upstream="rpinho/wwi-loss-bearings-2026 (MIT), Zenodo 10.5281/zenodo.25127803")))
print("site data written:", sorted(os.listdir(OUT)), "3d:", [i["slug"] for i in index])
