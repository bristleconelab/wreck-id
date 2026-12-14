# wreck-id

Naming unidentified WWI and WWII shipwrecks in UK and Irish waters from open data, with calibrated uncertainty.

Status: research pilot (private). Builds on rpinho/wwi-loss-bearings-2026 (MIT) and is validated against the 273
multibeam-surveyed Irish Sea wrecks of McCartney (2022), *Echoes from the Deep*.

- Stage 1: dimension audit of named UKHO wrecks (`pilot/audit.py`).
- Stage 2: loss-to-wreck matching with a size model calibrated on expert identifications.
- Stage 3: wreck dimensions measured from open multibeam where the UKHO record has none.

No wreck position is published by this project. Many of these sites are war graves.
