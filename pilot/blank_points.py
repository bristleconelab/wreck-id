"""Blank-seabed control points for the phantom check.

For every charted UKHO point in Irish waters, one control point is placed 1.0-2.0 km away in a random direction
(same seabed type and same survey coverage, as far as possible), kept only if it lies >= 1 km from every UKHO record
and every GSI wreck. Running the same detector at these points measures how often open multibeam shows a
'wreck-sized object' where no wreck is charted (the false-positive rate of the phantom check).

Usage: blank_points.py <ukho_ie_points.csv> <ukho_wwshipwrecks_all.json> <gsi.shp> <out.csv>
Writes id (B<source id>), lat, lon. Internal working file: not published.
"""
import csv
import json
import math
import sys

import numpy as np
import shapefile

PTS, UKHO, GSI, OUT = sys.argv[1:5]
rng = np.random.default_rng(20261215)
src = list(csv.DictReader(open(PTS)))
lat_all, lon_all = [], []
for f in json.load(open(UKHO))["features"]:
    g = f.get("geometry")
    if g:
        lon_all.append(g["coordinates"][0]); lat_all.append(g["coordinates"][1])
rd = shapefile.Reader(GSI)
for rec in rd.records():
    d = dict(zip([f[0] for f in rd.fields[1:]], rec))
    lat_all.append(d["latitude"]); lon_all.append(d["longitude"])
lat_all, lon_all = np.array(lat_all), np.array(lon_all)
out = []
for p in src:
    la, lo = float(p["lat"]), float(p["lon"])
    for _ in range(20):
        d_km = rng.uniform(1.0, 2.0); az = rng.uniform(0, 2 * math.pi)
        la2 = la + d_km * math.cos(az) / 111.2
        lo2 = lo + d_km * math.sin(az) / (111.2 * math.cos(math.radians(la)))
        near = np.hypot((lat_all - la2) * 111.2, (lon_all - lo2) * 111.2 * math.cos(math.radians(la2)))
        if near.min() >= 1.0:
            out.append(dict(id="B" + p["id"], lat=round(la2, 6), lon=round(lo2, 6)))
            break
with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["id", "lat", "lon"])
    w.writeheader()
    w.writerows(out)
print("source points", len(src), "blank control points", len(out))
