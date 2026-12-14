"""Render the 1200x630 social preview from site/public/data/summary.json (numbers are read, never typed).
Archival plate style to match the site: paper, double rule frame, serif title, three findings separated by rules.
Every text box is checked against its column after drawing; the script fails rather than write an overflowing card.
Usage: og_image.py <summary.json> <out.png>"""
import json
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

s = json.load(open(sys.argv[1]))
s1, s2, s3 = s["stage1"], s["stage2"], s["stage3"]
comp = next(r for r in s1["strata"] if r["name"].startswith("comparable("))
sb = s2["splitB"]
old = s3["phantom"]["no_sonar_last_detec<1990"]
P = lambda x: int(x * 100 + 0.5)  # round half up, as the site does
P1 = lambda x: f"{int(x * 1000 + 0.5) / 10:.1f}"
cols = [
    (f"{P(comp['est'])} %", "of named wrecks in deep water, not broken up, are probably not the ship named on the chart",
     f"raw {P(comp['flagged_share'])} % flagged · 95 % CI {P(comp['ci'][0])}–{P(comp['ci'][1])} % · n = {comp['n']:,}"),
    (f"{P1(sb['upstream_q31']['share'])} → {P1(sb['lr_clean_ton_q31']['share'])} %", "of WWI losses rank their true wreck first when the wreck's size is used: almost no gain",
     "held-out losses, 31 % findable, 10 draws"),
    (f"{P(old['real_object_share_est'])} %", "of old charted points without a sonar length have a wreck within 90 m",
     f"last detected before 1990 · 95 % CI {P(old['real_object_ci95'][0])}–{P(old['real_object_ci95'][1])} % · n = {old['n']}"),
]
PAPER, INK, SUB, RULE, RED = "#f4f0e4", "#1a2026", "#4e565e", "#232a31", "#c9502e"
SERIF, MONO = "STIXGeneral", "DejaVu Sans Mono"
fig = plt.figure(figsize=(12, 6.3), dpi=100, facecolor=PAPER)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1200); ax.set_ylim(0, 630); ax.axis("off")
# faint contour motif, bottom right (decorative ellipses, no data)
t = np.linspace(0, 2 * np.pi, 200)
for k in range(1, 9):
    ax.plot(1080 + 18 * k * np.cos(t) * 1.6, 560 + 14 * k * np.sin(t), color="#c2b9a3", lw=0.6, alpha=0.6, zorder=0)
for pad, lw in ((14, 2.2), (21, 0.8)):
    ax.add_patch(plt.Rectangle((pad, pad), 1200 - 2 * pad, 630 - 2 * pad, fill=False, ec=RULE, lw=lw))
ax.text(52, 572, "A HYDROGRAPHIC AUDIT OF BRITISH AND IRISH WATERS · BRISTLECONE LAB", color=SUB, fontsize=13, family=SERIF)
ax.plot([52, 1148], [556, 556], color=RULE, lw=0.8)
title = ax.text(52, 540, "Are the wrecks on the chart\nthe ships we think they are?", color=INK, fontsize=44, family=SERIF, va="top", linespacing=1.02)
ax.plot([52, 1148], [330, 330], color=RULE, lw=1.6)
ax.plot([52, 1148], [92, 92], color=RULE, lw=1.6)
colw = (1148 - 52) / 3
texts = []
for i, (big, cap, ci) in enumerate(cols):
    x0 = 52 + i * colw
    if i:
        ax.plot([x0, x0], [104, 318], color="#c2b9a3", lw=0.8)
    xl = x0 + (14 if i else 0)
    texts.append((ax.text(xl, 312, big, color=RED if i == 2 else INK, fontsize=38, family=SERIF, va="top"), x0, colw))
    texts.append((ax.text(xl, 250, "\n".join(textwrap.wrap(cap, 34)), color=INK, fontsize=15, family=SERIF, va="top", linespacing=1.25), x0, colw))
    texts.append((ax.text(xl, 112, "\n".join(textwrap.wrap(ci, 36)), color=SUB, fontsize=10.5, family=MONO, va="bottom", linespacing=1.3), x0, colw))
ax.text(52, 52, "wrecks.bristleconelab.org · research results, not yet peer reviewed · no wreck positions published",
        color=SUB, fontsize=13, family=SERIF)
fig.canvas.draw()
r = fig.canvas.get_renderer()
inv = ax.transData.inverted()
for tx, x0, w in texts:
    bb = tx.get_window_extent(r)
    (bx0, by0), (bx1, by1) = inv.transform([[bb.x0, bb.y0], [bb.x1, bb.y1]])
    assert bx1 <= x0 + w - 8 and by0 >= 98 and by1 <= 324, (tx.get_text(), bx0, bx1, by0, by1, x0 + w)
bb = title.get_window_extent(r)
assert inv.transform([[bb.x1, bb.y0]])[0][0] < 1148 and inv.transform([[bb.x1, bb.y0]])[0][1] > 336, "title overflows"
fig.savefig(sys.argv[2], facecolor=PAPER)
print("og image", sys.argv[2])
