"""Parse the Appendix 2 datasheets of McCartney (2022) "Echoes from the Deep" (Sidestone, open access) into a table.

Input : pdftotext -layout output of the book (not redistributed; path given on the command line).
Output: CSV with one row per datasheet: ukho_no, final_name, final_status, original_ukho, surveyed_len_m, loss_date,
        circumstances, lr_len_m, lr_beam_m, lr_source, depth_m, position_text, dim_text.
Only facts are extracted (identifiers, dimensions, dates); the prose is not copied into the output except the short
'Dimensional Analysis' sentence, kept for manual checking and never published.
"""
import csv
import re
import sys

HEAD = re.compile(r"^(\d{4,5}) (.+?) \(([^)]+)\)\s*$")
TWO_COL = re.compile(r"\s{3,}")
LEN_BEAM = re.compile(r"(\d+(?:[.,]\d+)?)\s*m\s*x\s*(\d+(?:[.,]\d+)?)\s*m", re.I)
LR = re.compile(r"\((Lloyd[’']s Register[^)]*)\)")
NUM = re.compile(r"(\d+(?:[.,]\d+)?)")


def two_col(lines, i):
    """Label line i holds 'LeftLabel:   RightLabel:'; line i+1 holds the two values."""
    labels = [s.strip().rstrip(":") for s in TWO_COL.split(lines[i].strip()) if s.strip()]
    vals = [s.strip() for s in TWO_COL.split(lines[i + 1].strip()) if s.strip()] if i + 1 < len(lines) else []
    if len(vals) == 1 and len(labels) == 2:  # only one column filled: decide by indentation
        indent = len(lines[i + 1]) - len(lines[i + 1].lstrip())
        right_start = lines[i].find(labels[1])
        vals = ["", vals[0]] if indent >= right_start - 5 else [vals[0], ""]
    return dict(zip(labels, vals + [""] * (len(labels) - len(vals))))


def parse(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    starts = []
    for i, ln in enumerate(lines):
        m = HEAD.match(ln.strip())
        if m and any(l.strip().startswith("Original UKHO") for l in lines[i + 1:i + 4]):
            starts.append((i, m))
    rows = []
    for k, (i, m) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else min(len(lines), i + 120)
        blk = lines[i:end]
        f = {}
        for j, ln in enumerate(blk):
            s = ln.strip()
            if re.match(r"^(Original UKHO|Position WGS84|Type of Vessel|Date of Loss):", s):
                f.update(two_col(blk, j))
        dim = ""
        for j, ln in enumerate(blk):
            if ln.strip().startswith("Dimensional Analysis:"):
                dim = " ".join(x.strip() for x in blk[j + 1:j + 4] if x.strip() and not x.strip().endswith(":"))
                break
        lb = LEN_BEAM.search(dim)
        lr = LR.search(dim)
        sl = NUM.search(f.get("Surveyed Length", "") or "")
        dep = NUM.search(f.get("Water Depth", "") or "")
        fl = lambda x: float(x.replace(",", ".")) if x else ""
        rows.append(dict(
            ukho_no=m.group(1), final_name=m.group(2).strip(), final_status=m.group(3).strip(),
            original_ukho=f.get("Original UKHO", ""), surveyed_len_m=fl(sl.group(1)) if sl else "",
            surveyed_len_text=f.get("Surveyed Length", ""), loss_date=f.get("Date of Loss", ""),
            circumstances=f.get("Circumstances", ""), vessel_type=f.get("Type of Vessel", ""),
            lr_len_m=fl(lb.group(1)) if lb else "", lr_beam_m=fl(lb.group(2)) if lb else "",
            lr_source=lr.group(1) if lr else "", depth_m=fl(dep.group(1)) if dep else "",
            position_text=f.get("Position WGS84", ""), dim_text=dim[:300]))
    return rows


ROW = re.compile(r"^\s{0,10}(\d{4,6})\s")
YN = {"Yes", "No"}
REASON_WRAP = re.compile(r"^(Dimensions of|Features of|Archival|wreck|evidence|Research|Not verified|Geology)$", re.I)


def parse_app1(path):
    """Appendix 1: one row per surveyed UKHO wreck (273). Columns, left to right: UKHO no, UKHO name, UKHO status,
    status after phase 1, phase-1 change, primary reason, phase-2 identification, phase-2 change, final status.
    Names and reasons may wrap onto the lines above/below the row line."""
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    a = next(i for i, l in enumerate(lines) if l.strip() == "Appendix 1" and "273" in " ".join(lines[i:i + 6]))
    b = next(i for i in range(a + 10, len(lines)) if re.match(r"^\s*Appendix 2\s*$", lines[i]))
    rows = []
    for i in range(a, b):
        m = ROW.match(lines[i])
        if not m:
            continue
        tok = [t.capitalize() if t.lower() in ("yes", "no") else t for t in re.split(r"\s{2,}", lines[i].strip()) if t]
        if len(tok) < 6 or tok[-2] not in YN:
            continue
        no, final, p2chg = tok[0], tok[-1], tok[-2]
        k = next((j for j in range(2, len(tok) - 2) if tok[j] in YN), None)
        if k is None:
            continue
        left, mid = tok[1:k], tok[k + 1:-2]
        name = left[0] if len(left) == 3 else ""
        status, p1 = (left[-2], left[-1]) if len(left) >= 2 else ("", "")
        reason, p2id = (mid[0], mid[1]) if len(mid) >= 2 else ("", mid[0] if mid else "")
        # wrapped name / reason on neighbouring lines (text only, no row number)
        nb = [lines[j] for j in (i - 1, i + 1) if a < j < b and not ROW.match(lines[j]) and lines[j].strip()]
        name_parts, reason_parts = [], []
        for l in nb:
            for mm in re.finditer(r"\S+(?: \S+)*", l):
                chunk = mm.group(0)
                if REASON_WRAP.match(chunk):
                    reason_parts.append(chunk)
                elif mm.start() < 20:
                    name_parts.append(chunk)
        if not name:
            name = " ".join(name_parts)
        if not reason:
            reason = " ".join(reason_parts)
        rows.append(dict(ukho_no=no, ukho_name=name.strip(), ukho_status=status, phase1_status=p1, phase1_change=tok[k],
                         reason=reason, phase2_id=p2id, phase2_change=p2chg, final_status=final))
    return rows


if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[1] == "app1":
    rows = parse_app1(sys.argv[2])
    with open(sys.argv[3], "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    import collections
    for r in rows:   # a confirmed row without a parsed name would silently count as 'UKHO name wrong' in audit.py
        if r["final_status"] in ("Confirmed", "MBES/Archive") and r["phase2_change"] != "Yes" and not r["ukho_name"]:
            print("WARNING: confirmed row without a parsed UKHO name:", r["ukho_no"], file=sys.stderr)
    print("app1 rows", len(rows), collections.Counter(r["final_status"] for r in rows),
          collections.Counter(r["reason"] for r in rows if r["phase1_change"] == "Yes"))
    sys.exit(0)

if __name__ == "__main__":
    rows = parse(sys.argv[1])
    out = sys.argv[2]
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    n = len(rows)
    print("datasheets", n, "| surveyed_len", sum(1 for r in rows if r["surveyed_len_m"] != ""),
          "| lr_len", sum(1 for r in rows if r["lr_len_m"] != ""), "| loss_date", sum(1 for r in rows if r["loss_date"]),
          "| statuses", sorted({r["final_status"] for r in rows}))
