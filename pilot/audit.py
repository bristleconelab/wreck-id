"""Stage 1: dimension audit of named UKHO wrecks (UK and Irish waters), validated on McCartney (2022).

A named wreck is FLAGGED when the length the UKHO measured on the seabed (sonar_leng) disagrees with the registered
length of the ship it is named as (UKHO 'length' field) by more than a threshold on the log scale.

Validation set: the 273 Irish Sea wrecks McCartney surveyed with multibeam (Appendix 1 + 2). For each one whose
CURRENT UKHO record carries a name, the expert verdict says whether that name stands (label 0) or not (label 1).
Sensitivity (Se) and specificity (Sp) of each rule are measured there and used to correct the flagged share in the
whole region (Rogan-Gladen estimator), with a joint bootstrap over both sets for 95 % intervals.

Caveat written into the output: the expert used wreck dimensions himself, so Se/Sp measure agreement with an expert
dimension judgement, not an independent ground truth.

Second, independent specificity set (Irish waters, mostly outside McCartney's area): GSI/INFOMAR wrecks whose GSI name
and UKHO name agree, neither carrying a qualifier or a section word; their length is the GSI multibeam length.
Specificity is pooled over both negative sets; Rogan-Gladen is also reported with each set's Sp alone and with Se/Sp
measured only on comparable (>=21 m, not broken) validation wrecks. GSI negatives already in the McCartney set are
dropped, and their wreck length is the UKHO sonar length where UKHO has one (same instrument as the audit).

Usage: audit.py <ukho_wwshipwrecks_all.json> <mccartney_app1.csv> <mccartney_app2.csv> <out_dir> <upstream_src> [gsi.shp]
Writes: audit_summary.json, audit_flags.csv (wreck_id, name, lengths, ratio, flags; NO positions).
"""
import csv
import json
import math
import re
import sys

import numpy as np

UKHO, APP1, APP2, OUT, UPSRC = sys.argv[1:6]
GSI = sys.argv[6] if len(sys.argv) > 6 else None
sys.path.insert(0, UPSRC)
from link import nname, name_match  # noqa: E402  (rpinho/wwi-loss-bearings-2026, MIT)

REGION = (48.0, 62.0, -12.0, 3.0)
QUAL = re.compile(r"\s*\((POSSIBLY|PROBABLY)\)\s*$", re.I)
BROKEN = re.compile(r"BROKEN UP|WELL BROKEN|DISPERSED|SCATTERED|BURIED|COLLAPSED|FLATTENED|DEBRIS FIELD|BADLY BROKEN|IN (?:TWO|THREE|SEVERAL) (?:PARTS|PIECES|SECTIONS)")
SECTION = re.compile(r"PART\b|PART OF|SECTION|STERN|\bBOW\b|\bFWD\b|\bAFT\b|FORE ?PART|AFTER ?PART", re.I)
MIN_DEPTH = 21.0  # McCartney surveyed wrecks deeper than 21 m
RULES = {  # name -> (too_long_threshold, too_short_threshold) on ln(sonar/registered)
    "sym15": (0.15, 0.15),
    "sym30": (0.30, 0.30),
    "long15": (0.15, None),     # wreck longer than the ship by >16 %: physically hard to explain
    "long30": (0.30, None),     # wreck longer than the ship by >35 %
    "long30_short50": (0.30, 0.50),
}
RNG = np.random.default_rng(20261214)
B = 2000


def num(v):
    try:
        x = float(v)
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None


def flag(r, rule):
    lo, sh = RULES[rule]
    return (lo is not None and r > lo) or (sh is not None and r < -sh)


# ---------- region table
recs = {}
for f in json.load(open(UKHO))["features"]:
    g = f.get("geometry")
    if not g:
        continue
    lon, lat = g["coordinates"][:2]
    p = f["properties"]
    nm = p.get("name") or "n/a"
    recs[str(p["wreck_id"])] = dict(
        wreck_id=str(p["wreck_id"]), name=nm, base=QUAL.sub("", nm), lat=lat, lon=lon,
        qual=(QUAL.search(nm).group(1).upper() if QUAL.search(nm) else ("NONE" if nm != "n/a" else "")),
        L=num(p.get("length")), S=num(p.get("sonar_leng")), W=num(p.get("width")), SW=num(p.get("sonar_widt")),
        year=(p.get("date_sunk") or "")[:4], inreg=REGION[0] <= lat <= REGION[1] and REGION[2] <= lon <= REGION[3],
        amended=(p.get("last_amend") or "")[:8],
        depth=num(p.get("water_dept")) or num(p.get("depth")),
        broken=bool(BROKEN.search(" ".join((p.get(k) or "") for k in ("surveying_", "circumstan", "general_co")).upper())))
    r = recs[str(p["wreck_id"])]
    r["comparable"] = bool(r["depth"] and r["depth"] >= MIN_DEPTH and not r["broken"])
named = [r for r in recs.values() if r["inreg"] and r["name"] != "n/a"]
usable = [r for r in named if r["L"] and r["S"] and r["L"] >= 20 and not SECTION.search(r["name"])]
for r in usable:
    r["rL"] = math.log(r["S"] / r["L"])

# ---------- expert labels
app2 = {r["ukho_no"]: r for r in csv.DictReader(open(APP2))}
expert = []
for a in csv.DictReader(open(APP1)):
    rec = recs.get(a["ukho_no"])
    if not rec or rec["name"] == "n/a":
        continue
    if a["phase2_change"] == "Yes":
        truth = app2[a["ukho_no"]]["final_name"] if a["ukho_no"] in app2 else a["phase2_id"]
    elif a["final_status"] in ("Confirmed", "MBES/Archive"):
        truth = a["ukho_name"]
    else:
        truth = ""
    wrong = not (truth and name_match(nname(rec["base"]), nname(QUAL.sub("", truth))))
    expert.append(dict(rec, truth=truth, wrong=int(wrong), expert_reason=a["reason"]))
exp_u = [e for e in expert if e["L"] and e["S"] and e["L"] >= 20 and not SECTION.search(e["name"])]

# ---------- second negative set: GSI name == UKHO name, both plain (Irish waters)
gsi_neg = []
expert_ids = {e["wreck_id"] for e in expert}
seen_gsi = set()
if GSI:
    import shapefile  # pyshp
    strip_pre = re.compile(r"^(SS|HMS|MV|SV|RMS|HMT|MFV|FV|PS|HMY|USS|ST|SY|HMD|RFA)\s+")
    rd = shapefile.Reader(GSI)
    gsi = [dict(zip([f[0] for f in rd.fields[1:]], rec)) for rec in rd.records()]
    ids = list(recs)
    lat_arr = np.array([recs[i]["lat"] for i in ids]); lon_arr = np.array([recs[i]["lon"] for i in ids])
    for x in gsi:
        vn = (x["vesselname"] or "").strip()
        if not vn or "UNKNOWN" in vn.upper() or not x["wrecklen_m"] or QUAL.search(vn) or SECTION.search(vn) \
                or "POSSIBL" in vn.upper() or "PROBABL" in vn.upper():
            continue
        d = np.hypot((lat_arr - x["latitude"]) * 111.2, (lon_arr - x["longitude"]) * 111.2 * math.cos(math.radians(x["latitude"])))
        j = int(np.argmin(d))
        if d[j] > 0.15:
            continue
        u = recs[ids[j]]
        if u["name"] == "n/a" or u["qual"] != "NONE" or SECTION.search(u["name"]) or not u["L"] or u["L"] < 20:
            continue
        if not name_match(nname(strip_pre.sub("", vn.upper())), nname(strip_pre.sub("", u["base"].upper()))):
            continue
        if u["wreck_id"] in expert_ids or u["wreck_id"] in seen_gsi:   # no double counting with the McCartney set
            continue
        seen_gsi.add(u["wreck_id"])
        # same instrument as the national audit: UKHO sonar length (in Irish waters UKHO took it from GSI MBES)
        wl = u["S"] or float(x["wrecklen_m"])
        gsi_neg.append(dict(wreck_id=u["wreck_id"], rL=math.log(wl / u["L"]), wrong=0, depth=u["depth"],
                            comparable=u["comparable"], src="ukho_sonar" if u["S"] else "gsi_mbes"))
for e in exp_u:
    e["rL"] = math.log(e["S"] / e["L"])


def se_sp(rows, rule):
    pos = [e for e in rows if e["wrong"]]
    neg = [e for e in rows if not e["wrong"]]
    se = sum(flag(e["rL"], rule) for e in pos) / len(pos) if pos else float("nan")
    sp = sum(not flag(e["rL"], rule) for e in neg) / len(neg) if neg else float("nan")
    return se, sp


def sp_only(rows, rule):
    return sum(not flag(e["rL"], rule) for e in rows) / len(rows) if rows else float("nan")


def rogan_gladen(f, se, sp):
    d = se + sp - 1
    return float(np.clip((f + sp - 1) / d, 0, 1)) if d > 0.05 else float("nan")


summary = dict(
    region=REGION, n_named_region=len(named), n_named_usable=len(usable),
    n_expert_named=len(expert), n_expert_wrong=sum(e["wrong"] for e in expert),
    n_expert_usable=len(exp_u), n_expert_usable_wrong=sum(e["wrong"] for e in exp_u),
    expert_wrong_rate_all_named=sum(e["wrong"] for e in expert) / len(expert),
    caveat="Expert judged with wreck dimensions too: Se/Sp = agreement with an expert dimension judgement. "
           "Se/Sp come from deep (>21 m) Irish Sea wrecks; only the 'comparable' stratum matches that domain.",
    expert_depth_ge21=sum(1 for e in exp_u if e["depth"] and e["depth"] >= MIN_DEPTH),
    expert_broken=sum(1 for e in exp_u if e["broken"]),
    expert_comparable=sum(1 for e in exp_u if e["comparable"]),
    rules={})
strata = {
    "all": lambda r: True,
    "comparable(depth>=21m,not broken)": lambda r: r["comparable"],
    "depth<21m": lambda r: bool(r["depth"]) and r["depth"] < MIN_DEPTH,
    "broken_text": lambda r: r["broken"],
    "comparable_qual_NONE": lambda r: r["comparable"] and r["qual"] == "NONE",
    "comparable_qual_POSSIBLY": lambda r: r["comparable"] and r["qual"] == "POSSIBLY",
    "comparable_1914_1918": lambda r: r["comparable"] and r["year"].isdigit() and 1914 <= int(r["year"]) <= 1918,
    "comparable_1939_1945": lambda r: r["comparable"] and r["year"].isdigit() and 1939 <= int(r["year"]) <= 1945,
    "qual_NONE": lambda r: r["qual"] == "NONE",
    "qual_PROBABLY": lambda r: r["qual"] == "PROBABLY",
    "qual_POSSIBLY": lambda r: r["qual"] == "POSSIBLY",
    "sunk_1914_1918": lambda r: r["year"].isdigit() and 1914 <= int(r["year"]) <= 1918,
    "sunk_1939_1945": lambda r: r["year"].isdigit() and 1939 <= int(r["year"]) <= 1945,
    "sunk_other_or_unknown": lambda r: not (r["year"].isdigit() and (1914 <= int(r["year"]) <= 1918 or 1939 <= int(r["year"]) <= 1945)),
}
summary["n_gsi_negatives"] = len(gsi_neg)
summary["n_gsi_negatives_comparable"] = sum(e["comparable"] for e in gsi_neg)
summary["n_gsi_negatives_ukho_sonar"] = sum(e["src"] == "ukho_sonar" for e in gsi_neg)
summary["n_expert_usable_comparable_wrong"] = sum(e["wrong"] for e in exp_u if e["comparable"])
summary["n_checkable_ge20_named_share"] = len(usable) / len(named)
for rule in RULES:
    se, sp_mc = se_sp(exp_u, rule)
    neg_all = [e for e in exp_u if not e["wrong"]] + gsi_neg
    sp = sp_only(neg_all, rule)
    se_c, sp_mc_c = se_sp([e for e in exp_u if e["comparable"]], rule)
    sp_c = sp_only([e for e in neg_all if e["comparable"]], rule)
    out = dict(thresholds=dict(long=RULES[rule][0], short=RULES[rule][1]), se=se, sp=sp, sp_mccartney=sp_mc, sp_gsi=sp_only(gsi_neg, rule),
               se_comparable=se_c, sp_comparable=sp_c, sp_mccartney_comparable=sp_mc_c,
               sp_gsi_comparable=sp_only([e for e in gsi_neg if e["comparable"]], rule), strata={})
    pos = [e for e in exp_u if e["wrong"]]
    boots_ss = []
    for _ in range(B):
        pb = [pos[i] for i in RNG.integers(0, len(pos), len(pos))]
        nb = [neg_all[i] for i in RNG.integers(0, len(neg_all), len(neg_all))]
        boots_ss.append((sum(flag(e["rL"], rule) for e in pb) / len(pb), sp_only(nb, rule)))
    out["se_ci"] = [float(np.nanpercentile([b[0] for b in boots_ss], q)) for q in (2.5, 97.5)]
    out["sp_ci"] = [float(np.nanpercentile([b[1] for b in boots_ss], q)) for q in (2.5, 97.5)]
    for sname, sel in strata.items():
        rows = [r for r in usable if sel(r)]
        if len(rows) < 30:
            continue
        fl = np.array([flag(r["rL"], rule) for r in rows])
        f = float(fl.mean())
        est = rogan_gladen(f, se, sp)
        bs = []
        for b in range(B):
            fb = float(fl[RNG.integers(0, len(fl), len(fl))].mean())
            bs.append(rogan_gladen(fb, *boots_ss[b]))
        out["strata"][sname] = dict(n=len(rows), flagged=int(fl.sum()), flagged_share=f, misnamed_share_est=est,
                                    est_with_sp_mccartney=rogan_gladen(f, se, sp_mc),
                                    est_with_sp_gsi=rogan_gladen(f, se, out["sp_gsi"]),
                                    est_with_comparable_se_sp=rogan_gladen(f, se_c, sp_c),
                                    misnamed_ci=[float(np.nanpercentile(bs, 2.5)), float(np.nanpercentile(bs, 97.5))],
                                    misnamed_n_est=(est * len(rows)) if est == est else None)
    summary["rules"][rule] = out

json.dump(summary, open(OUT + "/audit_summary.json", "w"), indent=1)
with open(OUT + "/audit_flags.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["wreck_id", "name", "qualifier", "year_sunk", "registered_len_m", "sonar_len_m", "ln_ratio", "comparable"] + list(RULES))
    for r in sorted(usable, key=lambda r: -abs(r["rL"])):
        w.writerow([r["wreck_id"], r["name"], r["qual"], r["year"], r["L"], r["S"], round(r["rL"], 3), int(r["comparable"])]
                   + [int(flag(r["rL"], k)) for k in RULES])
with open(OUT + "/audit_expert_labels.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["wreck_id", "ukho_name_now", "expert_truth", "wrong", "expert_reason", "registered_len_m", "sonar_len_m",
                "usable", "comparable"])
    usable_ids = {e["wreck_id"] for e in exp_u}
    for e in expert:
        w.writerow([e["wreck_id"], e["name"], e["truth"], e["wrong"], e["expert_reason"], e["L"], e["S"],
                    int(e["wreck_id"] in usable_ids), int(e["comparable"])])

print(json.dumps({k: v for k, v in summary.items() if k != "rules"}, indent=1))
for rule, o in summary["rules"].items():
    a = o["strata"].get("all", {})
    print(f"{rule:15s} Se {o['se']:.2f} [{o['se_ci'][0]:.2f},{o['se_ci'][1]:.2f}]  Sp {o['sp']:.2f} (McC {o['sp_mccartney']:.2f}, GSI {o['sp_gsi']:.2f}) "
          f"[{o['sp_ci'][0]:.2f},{o['sp_ci'][1]:.2f}]  flagged {a.get('flagged')}/{a.get('n')}  "
          f"misnamed est {a.get('misnamed_share_est', float('nan')):.3f} {a.get('misnamed_ci')}")
