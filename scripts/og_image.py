"""Render the 1200x630 social preview from site/public/data/summary.json (numbers are read, never typed).
Usage: og_image.py <summary.json> <out.png>"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

s = json.load(open(sys.argv[1]))
s1, s2, s3 = s["stage1"], s["stage2"], s["stage3"]
comp = next(r for r in s1["strata"] if r["name"].startswith("comparable("))
t = s2["splitB_top1"]
ph = s3["phantom"]["unnamed_no_sonar"]
P = lambda x: int(x * 100 + 0.5)  # round half up, as the site does
tiles = [
    (f"{P(comp['est'])} %", "of deep, intact named wrecks\nprobably not the ship on the chart",
     f"95 % interval {P(comp['ci'][0])}–{P(comp['ci'][1])} %, n = {comp['n']:,}"),
    (f"+{round((t['clean_q31'] - t['upstream_q31']) / t['upstream_q31'] * 100)} %", "WWI losses ranked to the right\nwreck with calibrated size",
     "held-out losses, realistic setting"),
    (f"{P(ph['share'])} %", "of unnamed charted points\nwithout a sonar length\nshow any object",
     f"95 % interval {P(ph['ci95'][0])}–{P(ph['ci95'][1])} %, n = {ph['n']}, Irish waters"),
]
BG, CARD, INK, SUB, ACC = "#0f1418", "#161c21", "#eef1f3", "#9aa6ae", "#338ced"
fig = plt.figure(figsize=(12, 6.3), dpi=100, facecolor=BG)
fig.text(0.05, 0.86, "WRECK ID · OPEN DATA · BRITAIN AND IRELAND", color=SUB, fontsize=15, weight="bold")
fig.text(0.05, 0.64, "Are the wrecks on the chart\nthe ships we think they are?", color=INK, fontsize=38, weight="bold", va="bottom",
         linespacing=1.05)
for i, (big, cap, ci) in enumerate(tiles):
    x0 = 0.05 + i * 0.305
    ax = fig.add_axes([x0, 0.12, 0.285, 0.42])
    ax.set_facecolor(CARD)
    for sp in ax.spines.values():
        sp.set_color("#2b353d")
    ax.set_xticks([]); ax.set_yticks([])
    ax.text(0.07, 0.72, big, color=INK, fontsize=40, weight="bold", transform=ax.transAxes)
    ax.text(0.07, 0.36, cap, color=SUB, fontsize=13.5, transform=ax.transAxes, va="center", linespacing=1.3)
    ax.text(0.07, 0.1, ci, color=ACC, fontsize=11, transform=ax.transAxes)
fig.text(0.05, 0.04, "wrecks.bristleconelab.org · research results, not yet peer reviewed · no wreck positions published",
         color=SUB, fontsize=12)
fig.savefig(sys.argv[2], facecolor=BG)
print("og image", sys.argv[2])
