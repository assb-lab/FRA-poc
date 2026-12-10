#!/usr/bin/env python3
"""Master BOM and JLCPCB assembly files (BOM / CPL) from the design data.

    uv run --with openpyxl python3 scripts/make_jlc_files.py [--cpl <fra-10m_cpl.xlsx>]

Reads  scripts/design.py            parts, values, DNP
       parts/symbols.json            footprint name, MPN (EasyEDA system library device of each LCSC code)
       parts/passives.json           runner-up LCSC codes of the resolved passives (Alternative column)
       build/stock_check.json        jlc_parts.py check: manufacturer, stock, library class, check time
       <export>/fra-10m_cpl.xlsx      EasyEDA pick-and-place export (mm, JLCPCB rotation convention);
                                     default: the EasyEDA project export folder, then hardware/exports/
Writes hardware/bom_master.csv                       every part, DNP included, spec section 10 columns
       hardware/manufacturing/bom_jlcpcb.csv          JLCPCB template: Comment, Designator, Footprint, LCSC Part #
       hardware/manufacturing/cpl_jlcpcb.csv          JLCPCB template: Designator, Mid X, Mid Y, Layer, Rotation
       build/bom_cpl_check.json                       consistency check (BOM vs CPL vs design)
DNP parts are listed in the master BOM only (not assembled, not in the JLC BOM / CPL).
Exit status 1 if the BOM and the CPL disagree.  No ordering API is used anywhere.
"""
from __future__ import annotations

import collections
import csv
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design as D  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
HW = ROOT / "hardware"
MFG = HW / "manufacturing"
PROJECT = Path(os.environ.get("EASYEDA_PROJECT", Path.home() / "Documents/EasyEDA-Pro/projects/fra-10m"))
CPL_DEFAULT = [PROJECT / "export" / "fra-10m_cpl.xlsx", HW / "exports" / "fra-10m_cpl.xlsx"]
THT = {"J1": "DC jack DC-005 (through-hole)", "J3": "SWD header 1x5 (through-hole)",
       "J4": "BNC (through-hole)", "J5": "BNC (through-hole)", "J6": "BNC (through-hole)", "J7": "BNC (through-hole)"}


def natkey(r: str):
    return re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0)


def read_cpl(path: Path) -> list[dict]:
    from openpyxl import load_workbook  # noqa: PLC0415
    ws = load_workbook(path, read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h or "").strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not r or r[0] is None:
            continue
        out.append({h: v for h, v in zip(head, r)})
    return out


def main() -> int:
    args = sys.argv[1:]
    cpl_path = None
    if "--cpl" in args:
        cpl_path = Path(args[args.index("--cpl") + 1]).expanduser()
    else:
        cpl_path = next((p for p in CPL_DEFAULT if p.exists()), None)
    if not cpl_path or not cpl_path.exists():
        raise SystemExit(f"pick-and-place export not found (looked in {[str(p) for p in CPL_DEFAULT]})")

    D.apply_passives()
    syms = json.loads((ROOT / "parts" / "symbols.json").read_text())
    passives = json.loads((ROOT / "parts" / "passives.json").read_text())["parts"]
    runner = {r["choice"]["lcsc"]: r.get("runner_up") or [] for r in passives.values() if r.get("choice")}
    stock = json.loads((BUILD / "stock_check.json").read_text())
    checked = stock["checked_utc"][:10]
    jlc = {r["lcsc"]: r.get("jlc") or {} for r in stock["parts"]}

    # ---------------------------------------------------------------- master BOM
    groups: dict[tuple, list] = collections.defaultdict(list)
    for c in D.COMPS:
        groups[(c.lcsc, c.dnp)].append(c)
    master = []
    for (code, dnp), cs in groups.items():
        refs = sorted((c.ref for c in cs), key=natkey)
        s = syms.get(code, {})
        j = jlc.get(code, {})
        alt = runner.get(code, [])
        notes = sorted({THT[r] for r in refs if r in THT})
        master.append({
            "Designator": ",".join(refs),
            # a passive keeps its value; anything else (or a line whose parts carry different
            # labels, e.g. "EXC OUT" / "TRIG" on the four BNCs) is named by its part number
            "Comment": cs[0].value if refs[0][0] in "RCLF" and len({c.value for c in cs}) == 1
                       else (j.get("mpn") or s.get("mpn") or cs[0].value),
            "Footprint": s.get("footprintName", ""),
            "Manufacturer": j.get("brand", ""),
            "MPN": j.get("mpn") or s.get("mpn", ""),
            "LCSC Part #": code,
            "Quantity": len(cs),
            "DNP": "DNP" if dnp else "",
            "Alternative": " / ".join(alt[:3]) if alt else "",
            "Stock Checked Date": checked if j else "",
            "JLC Library": j.get("library", ""),
            "JLC Stock": j.get("stock", ""),
            "Unit Price USD (qty 1)": j.get("price_1", ""),
            "Note": "; ".join(notes),
        })
    master.sort(key=lambda b: natkey(b["Designator"].split(",")[0]))
    HW.mkdir(exist_ok=True)
    MFG.mkdir(parents=True, exist_ok=True)
    with open(HW / "bom_master.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(master[0]))
        w.writeheader()
        w.writerows(master)

    # ---------------------------------------------------------------- JLC BOM (assembled parts only)
    jlc_bom = [{"Comment": b["Comment"], "Designator": b["Designator"], "Footprint": b["Footprint"],
                "LCSC Part #": b["LCSC Part #"]} for b in master if not b["DNP"]]
    with open(MFG / "bom_jlcpcb.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["Comment", "Designator", "Footprint", "LCSC Part #"])
        w.writeheader()
        w.writerows(jlc_bom)

    # ---------------------------------------------------------------- CPL
    rows = read_cpl(cpl_path)
    head = list(rows[0]) if rows else []
    pick = lambda r, *names: next((r[n] for n in names if n in r and r[n] not in (None, "")), None)  # noqa: E731
    dnp = {c.ref for c in D.COMPS if c.dnp}
    cpl = []
    for r in rows:
        ref = str(pick(r, "Designator") or "")
        if not ref or ref in dnp:
            continue
        x = pick(r, "Mid X", "Center-X(mm)", "Mid X(mm)")
        y = pick(r, "Mid Y", "Center-Y(mm)", "Mid Y(mm)")
        layer = str(pick(r, "Layer") or "")
        rot = pick(r, "Rotation")
        fx = lambda v: f"{float(str(v).replace('mm', '')):.4f}mm"  # noqa: E731
        cpl.append({"Designator": ref, "Mid X": fx(x), "Mid Y": fx(y),
                    "Layer": "Top" if layer.lower().startswith("t") else "Bottom",
                    "Rotation": f"{float(rot):g}"})
    cpl.sort(key=lambda r: natkey(r["Designator"]))
    with open(MFG / "cpl_jlcpcb.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writeheader()
        w.writerows(cpl)

    # ---------------------------------------------------------------- consistency
    bom_refs = [r for b in jlc_bom for r in b["Designator"].split(",")]
    cpl_refs = [r["Designator"] for r in cpl]
    design_refs = [c.ref for c in D.COMPS if not c.dnp]
    dup = sorted(r for r, n in collections.Counter(bom_refs + [c.ref for c in D.COMPS if c.dnp]).items() if n > 1)
    res = {
        "cplFile": str(cpl_path), "cplColumns": head,
        "bomLines": len(jlc_bom), "bomPlacements": len(bom_refs), "cplPlacements": len(cpl_refs),
        "dnp": sorted(dnp, key=natkey),
        "inBomNotCpl": sorted(set(bom_refs) - set(cpl_refs), key=natkey),
        "inCplNotBom": sorted(set(cpl_refs) - set(bom_refs), key=natkey),
        "designNotBom": sorted(set(design_refs) - set(bom_refs), key=natkey),
        "duplicates": dup,
        "bottomSide": [r["Designator"] for r in cpl if r["Layer"] != "Top"],
        "noLcsc": [b["Designator"] for b in jlc_bom if not b["LCSC Part #"]],
        "tht": sorted(THT, key=natkey),
        "stockCheckedUtc": stock["checked_utc"],
    }
    # parts cost from the JLC search API single-unit price (an upper bound: no price breaks, no fees)
    fit = [b for b in master if not b["DNP"]]
    per_board = sum(float(b["Unit Price USD (qty 1)"] or 0) * b["Quantity"] for b in fit)
    res["partsCostUsdPerBoardQty1"] = round(per_board, 2)
    res["partsCostUsd5Boards"] = round(per_board * 5, 2)
    res["extendedLines"] = sum(1 for b in fit if b["JLC Library"] == "extended")
    res["unpriced"] = [b["LCSC Part #"] for b in fit if b["Unit Price USD (qty 1)"] in ("", None)]
    res["top10Cost"] = sorted(([b["Designator"], b["Comment"], b["LCSC Part #"],
                               round(float(b["Unit Price USD (qty 1)"] or 0) * b["Quantity"], 2)] for b in fit),
                              key=lambda r: -r[3])[:10]
    (BUILD / "bom_cpl_check.json").write_text(json.dumps(res, indent=1))
    bad = res["inBomNotCpl"] or res["inCplNotBom"] or res["designNotBom"] or res["duplicates"] or res["noLcsc"]
    print(f"master BOM {len(master)} lines; JLC BOM {len(jlc_bom)} lines / {len(bom_refs)} placements; "
          f"CPL {len(cpl_refs)} placements ({len(res['bottomSide'])} on the bottom); DNP {res['dnp']}; "
          f"THT {res['tht']}")
    for k in ("inBomNotCpl", "inCplNotBom", "designNotBom", "duplicates", "noLcsc"):
        if res[k]:
            print(f"  {k}: {res[k]}")
    print("BOM / CPL / design consistent" if not bad else "BOM / CPL MISMATCH")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
