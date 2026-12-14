#!/usr/bin/env python3
"""Journal figures for the wreck-id paper (Journal of Archaeological Science sizes).

Usage: paper_figures.py <data_root> <out_dir>
  data_root holds results/, work/, raw/gsi/, upstream/data/ and repo/site/public/data/ (the roberta layout).
Writes fig1..fig9 as PDF (vector) and PNG (300 dpi). Every number drawn is read from the pipeline outputs.
"""
import csv
import json
import math
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LightSource, LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import Polygon as MplPolygon  # noqa: E402

ROOT, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
SITE = os.path.join(ROOT, "repo", "site", "public", "data")

MM = 1 / 25.4
SINGLE, ONEHALF, DOUBLE = 90 * MM, 140 * MM, 190 * MM
BLUE, RED, OCHRE = "#245e93", "#c9502e", "#d29a2a"
INK, GREY, LIGHT = "#222222", "#8a8a8a", "#d4d4d4"
LAND, COAST = "#e6e2d6", "#7d7768"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7, "axes.titlesize": 7.5, "axes.labelsize": 7,
    "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "legend.fontsize": 6.5, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": INK, "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK, "legend.frameon": False, "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.dpi": 300, "figure.dpi": 150,
})


def J(*p):
    return json.load(open(os.path.join(*p)))


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("wrote", name)


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def panel(ax, letter, x=-0.02, y=1.02):
    ax.text(x, y, letter, transform=ax.transAxes, fontsize=8.5, fontweight="bold", va="bottom", ha="right")


# ---------------------------------------------------------------- shared map data
topo = np.load(os.path.join(ROOT, "upstream", "data", "topo_region.npz"))
TLON, TLAT, TZ = topo["lon"], topo["lat"], topo["z"]

ukho = {}
for f in J(ROOT, "upstream", "data_raw", "ukho_wwshipwrecks_all.json")["features"]:
    g = f.get("geometry")
    if g:
        ukho[str(f["properties"]["wreck_id"])] = tuple(g["coordinates"][:2])
REGION = J(ROOT, "results", "audit_summary.json")["region"]  # [lat0, lat1, lon0, lon1]
LAT0, LAT1, LON0, LON1 = REGION
in_region = {k: v for k, v in ukho.items() if LAT0 <= v[1] <= LAT1 and LON0 <= v[0] <= LON1}

flags = list(csv.DictReader(open(os.path.join(ROOT, "results", "audit_flags.csv"))))


def basemap(ax, extent, isobath=True, grid=2):
    lon0, lon1, lat0, lat1 = extent
    i = (TLON >= lon0 - 0.2) & (TLON <= lon1 + 0.2)
    j = (TLAT >= lat0 - 0.2) & (TLAT <= lat1 + 0.2)
    lo, la, z = TLON[i], TLAT[j], TZ[np.ix_(j, i)]
    ax.set_facecolor("white")
    if isobath:
        ax.contour(lo, la, z, levels=[-200], colors=[LIGHT], linewidths=0.4, linestyles="-")
    ax.contourf(lo, la, z, levels=[0, 1e5], colors=[LAND])
    ax.contour(lo, la, z, levels=[0], colors=[COAST], linewidths=0.35)
    ax.set_xlim(lon0, lon1)
    ax.set_ylim(lat0, lat1)
    ax.set_aspect(1 / math.cos(math.radians((lat0 + lat1) / 2)))
    xt = np.arange(math.ceil(lon0 / grid) * grid, lon1 + 1e-9, grid)
    yt = np.arange(math.ceil(lat0 / grid) * grid, lat1 + 1e-9, grid)
    ax.set_xticks(xt)
    ax.set_yticks(yt)
    ax.set_xticklabels([f"{abs(v):g}°{'W' if v < 0 else ('E' if v > 0 else '')}" for v in xt])
    ax.set_yticklabels([f"{v:g}°N" for v in yt])
    for s in ax.spines.values():
        s.set_visible(True)
        s.set_linewidth(0.6)
    ax.tick_params(direction="out")


# ---------------------------------------------------------------- Fig 1: study area and data
def fig1():
    legs = J(ROOT, "raw", "gsi", "legs_geom.geojson")
    dev = {ln.strip() for ln in open(os.path.join(ROOT, "work", "dev_legs.txt")) if ln.strip()}
    checkable = [ukho[r["wreck_id"]] for r in flags if r["wreck_id"] in ukho]
    app1 = list(csv.DictReader(open(os.path.join(ROOT, "work", "mccartney_app1.csv"))))
    expert = [ukho[r["ukho_no"]] for r in app1 if r["ukho_no"] in ukho]

    fig, axes = plt.subplots(1, 2, figsize=(DOUBLE, 118 * MM), gridspec_kw=dict(width_ratios=[1, 1.08], wspace=0.18))
    a, b = axes
    ext_a = (LON0, LON1, LAT0, LAT1)
    basemap(a, ext_a, grid=3)
    xy = np.array(list(in_region.values()))
    a.scatter(xy[:, 0], xy[:, 1], s=0.6, c=GREY, lw=0, alpha=0.5, rasterized=True,
              label=f"all charted wreck records (n = {len(xy):,})")
    c = np.array(checkable)
    a.scatter(c[:, 0], c[:, 1], s=1.4, c=BLUE, lw=0, rasterized=True,
              label=f"named, sonar and registered length (n = {len(c):,})")
    ext_b = (-7.2, -4.8, 51.8, 54.6)
    a.add_patch(plt.Rectangle((ext_b[0], ext_b[2]), ext_b[1] - ext_b[0], ext_b[3] - ext_b[2], fill=False,
                              ec=INK, lw=0.7))
    a.text(ext_b[1] + 0.15, ext_b[3] - 0.1, "b", fontsize=7, fontweight="bold", va="top")
    a.legend(loc="lower left", bbox_to_anchor=(0, -0.2), handletextpad=0.2, markerscale=4, borderaxespad=0)
    panel(a, "a")

    basemap(b, ext_b, grid=1)
    for f in legs:
        name = f.get("properties", {}).get("name") or f.get("properties", {}).get("leg") or ""
        is_dev = any(d in json.dumps(f.get("properties", {})) for d in dev)
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for p in polys:
            ring = np.array(p[0])
            if ring[:, 0].max() < ext_b[0] or ring[:, 0].min() > ext_b[1] or ring[:, 1].max() < ext_b[2] \
                    or ring[:, 1].min() > ext_b[3]:
                continue
            b.add_patch(MplPolygon(ring, closed=True, fc=(OCHRE if is_dev else "#bcd3e8"), ec="none",
                                   alpha=0.55 if is_dev else 0.75, zorder=1))
        del name
    in_b = [(x, y) for x, y in in_region.values() if ext_b[0] <= x <= ext_b[1] and ext_b[2] <= y <= ext_b[3]]
    xy = np.array(in_b)
    b.scatter(xy[:, 0], xy[:, 1], s=1.5, c=GREY, lw=0, alpha=0.7, zorder=2, rasterized=True)
    e = np.array(expert)
    b.scatter(e[:, 0], e[:, 1], s=9, marker="^", facecolor="none", edgecolor=RED, lw=0.6, zorder=3)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    b.legend(handles=[
        Patch(fc="#bcd3e8", label="INFOMAR multibeam legs (test)"),
        Patch(fc=OCHRE, alpha=0.55, label="multibeam legs used for tuning"),
        Line2D([], [], ls="", marker="^", mfc="none", mec=RED, ms=4, label=f"records reviewed by McCartney (2022) ({len(e)} of {len(app1)} mapped)"),
        Line2D([], [], ls="", marker="o", mfc=GREY, mec="none", ms=2, label="other charted wrecks"),
    ], loc="lower left", bbox_to_anchor=(0, -0.2), borderaxespad=0, ncol=1)
    panel(b, "b")
    save(fig, "fig1_study_area")


# ---------------------------------------------------------------- Fig 2: the dimensional test
def fig2():
    th = J(ROOT, "results", "audit_summary.json")["rules"]["long30_short50"]["thresholds"]
    hi, lo = th["long"], -th["short"]
    rows = [r for r in flags if r["ln_ratio"] not in ("", None)]
    comp = np.array([float(r["ln_ratio"]) for r in rows if r["comparable"] == "1"])
    other = np.array([float(r["ln_ratio"]) for r in rows if r["comparable"] != "1"])
    lab = [r for r in csv.DictReader(open(os.path.join(ROOT, "results", "audit_expert_labels.csv")))
           if r["usable"] == "1"]
    conf = np.array([math.log(float(r["sonar_len_m"]) / float(r["registered_len_m"])) for r in lab if r["wrong"] == "0"])
    rej = np.array([math.log(float(r["sonar_len_m"]) / float(r["registered_len_m"])) for r in lab if r["wrong"] == "1"])
    s = J(ROOT, "results", "audit_summary.json")["rules"]["long30_short50"]

    fig, (a, b) = plt.subplots(1, 2, figsize=(DOUBLE, 62 * MM), gridspec_kw=dict(width_ratios=[1.35, 1], wspace=0.28))
    bins = np.arange(-3.0, 2.01, 0.1)
    for ax in (a, b):
        ax.axvspan(-3.2, lo, color=LIGHT, alpha=0.45, lw=0, zorder=0)
        ax.axvspan(hi, 2.2, color=LIGHT, alpha=0.45, lw=0, zorder=0)
        ax.axvline(0, color=GREY, lw=0.5, ls=":", zorder=1)
        ax.set_xlim(-3.05, 2.05)
    a.hist([comp, other], bins=bins, stacked=True, color=[BLUE, "#a9bfd4"], ec="white", lw=0.3,
           label=[f"comparable (depth ≥ 21 m, not broken; n = {len(comp):,})", f"other (n = {len(other):,})"])
    a.set_xlabel("ln(sonar length / registered length)")
    a.set_ylabel("Named records")
    a.legend(loc="upper left", bbox_to_anchor=(0, 1.0), fontsize=6)
    ymax = a.get_ylim()[1]
    a.text(lo - 0.05, ymax * 0.62, f"flagged:\nsonar < {math.exp(lo):.2f} ×\nregistered", ha="right", fontsize=6,
           color=INK)
    a.text(hi + 0.05, ymax * 0.62, f"flagged:\nsonar > {math.exp(hi):.2f} ×\nregistered", ha="left", fontsize=6, color=INK)
    panel(a, "a")

    rng = np.random.default_rng(3)
    for y, v, col, name in ((1, conf, BLUE, "name confirmed"), (0, rej, RED, "name rejected")):
        jy = y + rng.uniform(-0.18, 0.18, len(v))
        mk = "o" if y else "s"
        b.scatter(np.clip(v, -3, 2), jy, s=7, marker=mk, facecolor=col, edgecolor="white", lw=0.3, zorder=3)
        k = int(((v > hi) | (v < lo)).sum())
        b.text(2.0, y + 0.3, f"{k} of {len(v)} flagged", ha="right", va="bottom", fontsize=6)
    b.set_yticks([0, 1])
    b.set_yticklabels(["rejected\nby expert", "confirmed\nby expert"])
    b.set_ylim(-0.6, 1.75)
    b.set_xlabel("ln(sonar length / registered length)")
    b.text(0.02, 0.98, f"Se = {s['se']:.2f} ({s['se_ci'][0]:.2f}–{s['se_ci'][1]:.2f})\n"
                       f"Sp = {s['sp']:.2f} ({s['sp_ci'][0]:.2f}–{s['sp_ci'][1]:.2f}), with GSI set",
           transform=b.transAxes, va="top", fontsize=6)
    b.spines["left"].set_visible(False)
    b.tick_params(axis="y", length=0)
    panel(b, "b")
    save(fig, "fig2_dimensional_test")


# ---------------------------------------------------------------- Fig 3: corrected share by stratum
def fig3():
    st = J(ROOT, "results", "audit_summary.json")["rules"]["long30_short50"]["strata"]
    order = [("all", "All tested names"), ("comparable(depth>=21m,not broken)", "Comparable records"),
             ("comparable_qual_NONE", "   plain name"), ("comparable_qual_POSSIBLY", "   name marked “possibly”"),
             ("comparable_1914_1918", "   lost 1914–18"), ("comparable_1939_1945", "   lost 1939–45"),
             ("depth<21m", "Depth < 21 m"), ("broken_text", "Described as broken up")]
    fig, ax = plt.subplots(figsize=(ONEHALF, 66 * MM))
    for i, (k, label) in enumerate(order):
        y = len(order) - 1 - i
        d = st[k]
        bold = k.startswith("comparable(")
        out_dom = k in ("depth<21m", "broken_text", "all")
        col = GREY if out_dom else BLUE
        ax.plot(d["misnamed_ci"], [y, y], color=col, lw=1.2 if bold else 0.9, solid_capstyle="butt")
        ax.plot(d["misnamed_share_est"], y, "s", color=col, ms=4.5 if bold else 3.8, zorder=3)
        ax.plot(d["flagged_share"], y, "o", mfc="white", mec=INK, ms=3.4, mew=0.6, zorder=3)
        ax.text(-0.02, y, f"{label}", ha="right", va="center", fontsize=6.5, transform=ax.get_yaxis_transform(),
                fontweight="bold" if bold else "normal")
        ax.text(1.02, y, f"{d['n']:,}", ha="left", va="center", fontsize=6.2, transform=ax.get_yaxis_transform())
    ax.text(1.02, len(order) - 0.35, "n", ha="left", va="bottom", fontsize=6.2, transform=ax.get_yaxis_transform(),
            style="italic")
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlim(0, 1)
    ax.set_xticks(np.arange(0, 1.01, 0.2))
    ax.set_xticklabels([f"{int(v * 100)} %" for v in np.arange(0, 1.01, 0.2)])
    ax.set_ylim(-0.7, len(order) - 0.3)
    ax.grid(axis="x", color=LIGHT, lw=0.4)
    ax.set_axisbelow(True)
    ax.set_xlabel("Share of names")
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], ls="", marker="o", mfc="white", mec=INK, ms=3.4, label="flagged by the rule (raw)"),
                       Line2D([], [], ls="-", marker="s", color=BLUE, ms=3.8,
                              label="estimated wrong, corrected for Se and Sp (95 % CI)"),
                       Line2D([], [], ls="-", marker="s", color=GREY, ms=3.8,
                              label="outside the validated domain (indicative only)")],
              loc="upper center", bbox_to_anchor=(0.45, -0.17), ncol=1)
    save(fig, "fig3_corrected_share")


# ---------------------------------------------------------------- Fig 4: where flagged names are
def fig4():
    comp = [r for r in flags if r["comparable"] == "1" and r["wreck_id"] in ukho]
    ok = np.array([ukho[r["wreck_id"]] for r in comp if r["long30_short50"] == "0"])
    bad = np.array([ukho[r["wreck_id"]] for r in comp if r["long30_short50"] == "1"])
    fig, ax = plt.subplots(figsize=(ONEHALF, 150 * MM))
    basemap(ax, (LON0, LON1, LAT0, LAT1), grid=3)
    ax.scatter(ok[:, 0], ok[:, 1], s=2.2, c=GREY, lw=0, alpha=0.8, label=f"not flagged (n = {len(ok):,})", zorder=2)
    ax.scatter(bad[:, 0], bad[:, 1], s=5, marker="D", c=RED, edgecolor="white", lw=0.25,
               label=f"flagged: size inconsistent with the name (n = {len(bad):,})", zorder=3)
    ax.legend(loc="lower left", markerscale=1.6, handletextpad=0.2, fontsize=6)
    save(fig, "fig4_flagged_map")


# ---------------------------------------------------------------- Fig 5: calibration of the matching probabilities
def fig5():
    cal = J(SITE, "calibration.json")["variants"]
    series = [("upstream_q31", "earlier size term", GREY, "o", "--"),
              ("lr_clean_ton_q31", "calibrated term, tonnage length", BLUE, "s", "-"),
              ("lr_clean_q31", "calibrated term, registered length (upper bound)", RED, "^", "-")]
    fig, ax = plt.subplots(figsize=(SINGLE, 96 * MM))
    ax.plot([0, 1], [0, 1], color=LIGHT, lw=0.8, zorder=0)
    ax.text(0.80, 0.77, "perfect calibration", rotation=45, rotation_mode="anchor", fontsize=5.8, color=GREY,
            ha="center", va="top", transform_rotates_text=True)
    off = {"upstream_q31": -0.008, "lr_clean_ton_q31": 0.0, "lr_clean_q31": 0.008}
    for key, label, col, mk, ls in series:
        v = cal[key]
        xs, ys, los, his = [], [], [], []
        for c in v["calibration"]:
            if c["n"] < 5:
                continue
            p, l, h = wilson(c["correct"], c["n"])
            xs.append(c["mean_p"] + off[key])
            ys.append(p)
            los.append(p - l)
            his.append(h - p)
        ns = [c["n"] for c in v["calibration"] if c["n"] >= 5]
        ax.errorbar(xs, ys, yerr=[los, his], fmt=mk + ls, color=col, ms=3.6, lw=0.6, elinewidth=0.7, capsize=0,
                    mfc=col if key != "upstream_q31" else "white", label=f"{label}; top-1 {v['top1_share'] * 100:.1f} %")
        for x, y, n in zip(xs, ys, ns):
            if x > 0.25:
                dy = -0.045 if key == "lr_clean_q31" else 0.0
                ax.text(x + 0.022, y + dy, f"n = {n}", fontsize=5.5, color=col if col != GREY else INK, va="center")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Mean predicted probability in bin")
    ax.set_ylabel("Share of pairs that were the true wreck")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.16), fontsize=5.9, handlelength=2.2)
    ax.set_aspect("equal")
    save(fig, "fig5_calibration")


# ---------------------------------------------------------------- Fig 6: expert-identified wrecks, rank of the true wreck
def fig6():
    er = J(SITE, "expert_rank.json")
    series = [("pos", "position only", GREY, ":"), ("pos+up", "+ earlier size term", INK, "--"),
              ("pos+clean_ton", "+ calibrated term, tonnage length", BLUE, "-"),
              ("pos+clean_reg", "+ calibrated term, registered length", RED, "-")]
    fig, ax = plt.subplots(figsize=(SINGLE, 66 * MM))
    n = er["n"]
    for key, label, col, ls in series:
        r = np.sort(np.array(er["ranks"][key]))
        x = np.concatenate([[1], np.repeat(r, 2), [er["n_pool"]]])
        y = np.concatenate([[0], np.repeat(np.arange(len(r) + 1), 2)[1:-1] / n, [len(r) / n]])
        ax.plot(x, y, color=col, ls=ls, lw=1.0, label=f"{label} (median {int(np.median(r))})")
    ax.set_xscale("log")
    ax.set_xlim(0.9, er["n_pool"])
    ax.set_ylim(0, 1)
    for k in (1, 3, 10):
        ax.axvline(k + 0.5, color=LIGHT, lw=0.5, zorder=0)
    ax.set_xticks([1, 3, 10, 100, 1000, 10000])
    ax.set_xticklabels(["1", "3", "10", "100", "1,000", "10,000"])
    ax.set_xlabel(f"Rank of the expert's wreck among {er['n_pool']:,} candidates")
    ax.set_ylabel(f"Share of the {n} losses")
    ax.legend(loc="upper left", fontsize=5.8)
    save(fig, "fig6_expert_ranks")


# ---------------------------------------------------------------- Fig 7: two measured wrecks
RELIEF = LinearSegmentedColormap.from_list("relief", ["#f3efe4", "#c9d8e6", "#6f9cc4", "#245e93", "#1a2f4a"])


def plate(ax, slug, title, idx):
    d = J(SITE, "wrecks3d", slug + ".json")
    z = np.array(d["q"], float).reshape(d["ny"], d["nx"]) / 65535 * (d["zmax"] - d["zmin"]) + d["zmin"]
    res = d["res"]
    x0, x1 = d["ox"] - res / 2, d["ox"] + (d["nx"] - 0.5) * res
    y1, y0 = d["oy"] + res / 2, d["oy"] - (d["ny"] - 0.5) * res
    ls = LightSource(azdeg=315, altdeg=40)
    zc = np.clip(z, -1, max(2.0, np.percentile(z, 99.5)))
    vmax = float(math.ceil(zc.max()))
    rgb = ls.shade(zc, cmap=RELIEF, vert_exag=2, dx=res, dy=res, blend_mode="soft", vmin=-1, vmax=vmax)
    ax.imshow(rgb, extent=(x0, x1, y0, y1), origin="upper", interpolation="bilinear")
    ax.contour(np.linspace(x0, x1, d["nx"]), np.linspace(y1, y0, d["ny"]), z, levels=[1.0], colors=[INK],
               linewidths=0.35, alpha=0.6)
    a = d["axis"]
    cx, cy, u, v = a["cx"], a["cy"], np.array([a["ux"], a["uy"]]), np.array([a["vx"], a["vy"]])
    (m0, m1), (n0, n1) = a["major"], a["minor"]
    corner = lambda i, j: np.array([cx, cy]) + u * i + v * j  # noqa: E731
    box = np.array([corner(m0, n0), corner(m1, n0), corner(m1, n1), corner(m0, n1), corner(m0, n0)])
    ax.plot(box[:, 0], box[:, 1], color=RED, lw=0.8, ls=(0, (3, 1.5)))
    side = v if np.dot(v, [0, 1]) >= 0 else -v
    nl = n1 if side is v else -n0
    p = np.array([cx, cy]) + u * (m0 + m1) / 2 + side * (nl + 16)
    ang = math.degrees(math.atan2(u[1], u[0]))
    ang = ang - 180 if ang > 90 else (ang + 180 if ang < -90 else ang)
    ax.text(*p, f"L {idx['len']:.0f} m", color=RED, fontsize=6, ha="center", va="center", rotation=ang,
            rotation_mode="anchor", bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.5))
    end = u if np.dot(u, [0, 1]) >= 0 else -u
    ml = m1 if end is u else -m0
    q = np.array([cx, cy]) + v * (n0 + n1) / 2 + end * (ml + 16)
    ax.text(*q, f"W {idx['wid']:.0f} m", color=RED, fontsize=6, ha="center", va="center",
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.5))
    ax.set_xlim(-150, 150)
    ax.set_ylim(-150, 150)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(True)
        s.set_linewidth(0.6)
    ax.plot([-140, -90], [-140, -140], color=INK, lw=1.4, solid_capstyle="butt")
    ax.text(-115, -136, "50 m", ha="center", va="bottom", fontsize=5.8)
    ax.annotate("N", (135, 140), (135, 112), ha="center", va="center", fontsize=6,
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.7, mutation_scale=6))
    ax.set_title(f"{title}\nexpert record L {idx['gsi_len']:.0f} m · grid {idx['res']:.0f} m · depth {idx['depth_m']:.0f} m",
                 fontsize=6.5, loc="left")
    return vmax


def fig7():
    idx = {r["slug"]: r for r in J(SITE, "wrecks3d", "index.json")}
    fig, axes = plt.subplots(1, 2, figsize=(ONEHALF, 84 * MM), gridspec_kw=dict(wspace=0.16))
    for ax, slug, letter in zip(axes, ("rms-lusitania", "antony"), "ab"):
        vmax = plate(ax, slug, idx[slug]["name"] + f" (lost {idx[slug]['lost'][:4]})", idx[slug])
        panel(ax, letter, x=-0.01, y=1.14)
        sm = plt.cm.ScalarMappable(cmap=RELIEF, norm=plt.Normalize(-1, vmax))
        cb = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.05, pad=0.03, aspect=25)
        cb.set_label("Height above local seabed (m)", fontsize=6)
        cb.ax.tick_params(labelsize=5.8)
        cb.outline.set_linewidth(0.4)
    fig.text(0.5, -0.02, "Dashed box: measured length L and width W. Thin black line: 1 m contour.", ha="center",
             fontsize=6)
    save(fig, "fig7_measured_wrecks")


# ---------------------------------------------------------------- Fig 8: measured vs expert length
def fig8():
    rows = J(SITE, "measure_validation.json")["rows"]
    fig, ax = plt.subplots(figsize=(SINGLE, 88 * MM))
    xs = np.array([4, 700])
    ax.fill_between(xs, xs * 0.8, xs * 1.2, color=LIGHT, alpha=0.6, lw=0, zorder=0, label="within 20 %")
    ax.plot(xs, xs, color=GREY, lw=0.6, zorder=1)
    dev = [r for r in rows if r["split"] == "dev" and r["status"] == "detected" and r["gsi_len"] > 0]
    test = [r for r in rows if r["split"] == "test" and r["status"] == "detected" and r["gsi_len"] > 0]
    miss = [r for r in rows if r["split"] == "test" and r["status"] != "detected" and r["gsi_len"] > 0]
    ax.scatter([r["gsi_len"] for r in dev], [r["len"] for r in dev], s=6, marker="o", facecolor="white",
               edgecolor=GREY, lw=0.5, label=f"tuning legs (n = {len(dev)})", zorder=2)
    ax.scatter([r["gsi_len"] for r in test], [r["len"] for r in test], s=7, marker="s", facecolor=BLUE,
               edgecolor="white", lw=0.25, label=f"held-out legs (n = {len(test)})", zorder=3)
    ax.scatter([r["gsi_len"] for r in miss], np.full(len(miss), 520), s=10, marker="|", color=RED, lw=0.6,
               label=f"held-out, not resolved (n = {len(miss)})", zorder=3)
    ax.axhline(420, color=LIGHT, lw=0.5)
    ax.annotate("not\nresolved", (1.01, 520), xycoords=("axes fraction", "data"), fontsize=5.5, va="center", color=RED)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(8, 400)
    ax.set_ylim(4, 620)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(matplotlib.ticker.FixedLocator([10, 20, 50, 100, 200]))
        axis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        axis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_aspect("equal")
    ax.set_xlim(8, 400)
    ax.set_xlabel("Expert (GSI) wreck length (m)")
    ax.set_ylabel("Length measured from the open grid (m)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), fontsize=5.9, ncol=2)
    save(fig, "fig8_measurement")


# ---------------------------------------------------------------- Fig 9: is there anything at the charted point?
def fig9():
    s3 = J(SITE, "summary.json")["stage3"]
    ph = s3["phantom"]
    bl = s3["blank_control"]
    groups = [("no_sonar_length", "All without a sonar length"), ("named_no_sonar", "   named"),
              ("unnamed_no_sonar", "   unnamed"), ("no_sonar_last_detec<1990", "   last detected before 1990"),
              ("no_sonar_last_detec>=1990", "   last detected 1990 or later"),
              ("no_sonar_no_detec_year", "   no detection year")]
    fig, ax = plt.subplots(figsize=(ONEHALF, 62 * MM))
    se = s3["known_wreck_detection"]["share"]
    ax.axvline(bl["share"], color=OCHRE, lw=0.9, ls="--", zorder=0)
    ax.axvline(se, color=GREY, lw=0.9, ls="--", zorder=0)
    ax.text(bl["share"], len(groups) - 0.35, f"blank seabed\n{bl['object_present']}/{bl['n']}", ha="center",
            va="bottom", fontsize=5.8, color=INK)
    ax.text(se, len(groups) - 0.35, f"wrecks with a sonar\nlength {ph['has_sonar_length']['object_present']}/"
                                    f"{ph['has_sonar_length']['n']}", ha="center", va="bottom", fontsize=5.8, color=INK)
    for i, (k, label) in enumerate(groups):
        y = len(groups) - 1 - i
        d = ph[k]
        dy = 0.13
        ax.plot(d["ci95"], [y + dy] * 2, color=INK, lw=0.7)
        ax.plot(d["share"], y + dy, "o", mfc="white", mec=INK, ms=3.4, mew=0.6, zorder=3)
        ax.plot(d["real_object_ci95"], [y - dy] * 2, color=BLUE, lw=1.1)
        ax.plot(d["real_object_share_est"], y - dy, "s", color=BLUE, ms=3.8, zorder=3)
        ax.text(-0.02, y, label, ha="right", va="center", fontsize=6.5, transform=ax.get_yaxis_transform(),
                fontweight="bold" if i == 0 else "normal")
        ax.text(1.02, y, f"{d['object_present']}/{d['n']}", ha="left", va="center", fontsize=6.2,
                transform=ax.get_yaxis_transform())
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.6, len(groups) + 0.5)
    ax.set_xticks(np.arange(0, 1.01, 0.2))
    ax.set_xticklabels([f"{int(v * 100)} %" for v in np.arange(0, 1.01, 0.2)])
    ax.grid(axis="x", color=LIGHT, lw=0.4)
    ax.set_axisbelow(True)
    ax.set_xlabel("Share of charted points with a wreck-sized object within 90 m")
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], ls="-", marker="o", color=INK, mfc="white", ms=3.4, lw=0.7,
                              label="object detected (raw, Wilson 95 % CI)"),
                       Line2D([], [], ls="-", marker="s", color=BLUE, ms=3.8,
                              label="real object, corrected for hit rate and false alarms (bootstrap 95 % CI)")],
              loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=1)
    save(fig, "fig9_charted_points")


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, fig4, fig5, fig6, fig7, fig8, fig9):
        f()
