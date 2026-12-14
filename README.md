# Wreck ID

**Are the charted shipwrecks around Britain and Ireland the ships we think they are?** An open, reproducible test of
wreck names with three kinds of evidence — size on the seabed, the position reported in 1914–18 with the compass
corrected, and fresh multibeam sonar — each checked against wrecks that experts have already identified.

Live: **https://wrecks.bristleconelab.org**

## What it does

- **Name audit.** Flags named UKHO wrecks whose surveyed length cannot belong to the named ship, validated on the
  273 Irish Sea wrecks surveyed and identified by McCartney (2022) and on Irish wrecks named alike by GSI and UKHO;
  the flagged share is corrected for the rule's sensitivity and specificity (Rogan–Gladen, bootstrap).
- **Loss matching.** The open WWI loss-to-wreck model of Pinho (2026,
  [10.5281/zenodo.25127803](https://doi.org/10.5281/zenodo.25127803)) with an expert-calibrated size term, reported
  both as it can be applied (length from tonnage) and as an upper bound (registered length).
- **Seabed measurement.** Length, width and height of wrecks from INFOMAR multibeam grids, tuned on 9 survey legs and
  tested on legs it never saw; and a check of whether anything lies at charted wreck points, calibrated on known
  wrecks and on blank seabed.

## Data

UKHO wrecks and obstructions via EMODnet Human Activities (OGL v3) · INFOMAR, Geological Survey Ireland and Marine
Institute (CC BY 4.0) · HMSO (1919) *British Vessels Lost at Sea*, transcribed by naval-history.net (facts only) ·
McCartney, I. (2022) *Echoes from the Deep*, Sidestone Press (facts from the appendices; the book is not redistributed)
· IGRF-14 · EMODnet Bathymetry. The portal publishes no wreck position finer than a 0.05° grid (about 4 km) and no candidate
identification. Many of these wrecks are war graves.

Code: MIT. Derived tables in `site/public/data`: CC BY 4.0.

A [Bristlecone Lab](https://github.com/bristleconelab) project.
