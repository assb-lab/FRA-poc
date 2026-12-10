#!/usr/bin/env python3
"""Lay out the design.py netlist on schematic pages and emit the EasyEDA build script.

    python3 scripts/gen_schematic.py
        -> build/sch_plan.json            (placements, for review / diffs)
        -> build/03_build_schematic.gen.js (scripts/js/03_build_schematic.js + PLAN)

Then run it in a CLI session that has the fra-10m project open (scripts/eeda.py sch does this):

    EasyEDA-Pro invoke --session <id> --timeout 1800000 --code-file build/03_build_schematic.gen.js

Drawing style (deliberately simple and regenerable):
  * one page per design.py sheet, A4 frame (A3 when the sheet does not fit);
  * every connected pin gets a short lead wire carrying its net name (EasyEDA net
    names are global across the pages of a schematic), so connectivity is by name;
  * a ground net on a downward pin and a supply net on an upward pin get a
    GND / supply flag instead of a label;
  * two-pin parts that touch a supply or ground are drawn vertical (supply up,
    ground down); the others horizontal;
  * unconnected pins get the No-Connect mark;
  * library attribute fixes: every part gets the current system-library "Name"
    attribute (the project copy of some devices is stale, which the ERC reports
    as the "ATTRMATCHCODE" standardisation warning),
    the sub-parts of a multi-part symbol get one identical property table, and
    DNP parts get "Add into BOM" = no;
  * each multi-pin part is followed by the passives listed after it in
    design.py (its local support parts), stacked in columns to its right.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design  # noqa: E402

ROOT = design.ROOT
BUILD = ROOT / "build"
SYMBOLS = json.loads((ROOT / "parts" / "symbols.json").read_text())

PAGE_SIZES = {"A4": (1170, 825), "A3": (1655, 1170)}   # landscape, 10 mil units; A4 if it fits
TITLE_W, TITLE_H = 720, 200          # title block, bottom right
MARGIN, GAP = 40, 30
CHAR_W = 5.0                         # net label character width estimate
SHEET_ORDER = ["POWER_IN", "POWER_ANA", "MCU", "CLOCK", "DDS", "EXC_OUT", "E_AFE", "I_AFE", "HS_ADC", "LS_ADC",
               "CONTROL"]
SHEET_TITLE = {
    "POWER_IN": "12 V input: PTC, TVS, reverse blocking, 5 V and 3.3 V forced-PWM bucks (1.2 MHz)",
    "POWER_ANA": "+-4 V charge pump / LDOs, -1.5 V, 3.3 V analog and clock LDOs, 1.8 V LDOs, power-good",
    "MCU": "RP2350A, QSPI flash, USB-C (data), SWD, BOOTSEL / RESET",
    "CLOCK": "25 MHz reference, 1:4 buffer, ADC / DDS clock conditioning, /2 -> LVDS DCLKIN",
    "DDS": "AD9954 DDS (25 MHz x10 = 250 MHz), 5th-order LC reconstruction filter, OPA695 diff -> SE",
    "EXC_OUT": "DAC80501 LF path, HF/LF select, /10 /10 attenuators, OPA695 output buffer, mute relay, EXC OUT",
    "E_AFE": "E MON input: range relay, protection, OPA810 buffer, THS4541 FDA + AAF, LF divider",
    "I_AFE": "I MON input: range relay, protection, OPA810 buffer, THS4541 FDA + AAF, LF divider",
    "HS_ADC": "ADC3662 2ch 25 MSPS DDC (SLVDS 1-wire), LVDS receivers to PIO, SPI level shifter",
    "LS_ADC": "ADS131M02 2ch 24-bit simultaneous LF ADC",
    "CONTROL": "I2C expander, relay drivers, hardware mute gate, temperature sensor, TRIG",
}
SUPPLY = design.POWER_NETS - design.GROUND_NETS
GROUND = design.GROUND_NETS

ROT = {  # rotation (CCW) -> (x, y) map and side map
    0: (lambda x, y: (x, y), {"left": "left", "right": "right", "top": "top", "bottom": "bottom"}),
    90: (lambda x, y: (-y, x), {"left": "bottom", "right": "top", "top": "left", "bottom": "right"}),
    180: (lambda x, y: (-x, -y), {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}),
    270: (lambda x, y: (y, -x), {"left": "top", "right": "bottom", "top": "right", "bottom": "left"}),
}
DIR = {"left": (-1, 0), "right": (1, 0), "top": (0, 1), "bottom": (0, -1)}


def ceil10(v: float) -> int:
    return int(math.ceil(v / 10.0) * 10)


def lead_len(net: str, side: str) -> int:
    """Length of the lead wire from a pin: room for a label, or a flag stub."""
    if (net in GROUND and side == "bottom") or (net in SUPPLY and side == "top"):
        return 10
    return max(30, ceil10(len(net) * CHAR_W + 16))


def two_pin_rotation(c: design.Comp) -> int:
    a, b = c.pins.get("1", ""), c.pins.get("2", "")
    rail = lambda n: n in SUPPLY or n in GROUND  # noqa: E731
    if not (rail(a) or rail(b)):
        return 0
    # vertical: rotation 90 puts pin 2 on top, 270 puts pin 1 on top
    if a in GROUND or (b in SUPPLY and a not in SUPPLY):
        return 90
    if b in GROUND or a in SUPPLY:
        return 270
    return 90


def placements_for(c: design.Comp) -> list[dict]:
    """One placement per symbol sub-part, with rotated pin geometry and extents."""
    sym = SYMBOLS[c.lcsc]
    is_two_pin = len(c.pins) == 2 and len(sym["parts"]) == 1 and len(sym["parts"][0]["pins"]) == 2
    rot = two_pin_rotation(c) if is_two_pin else 0
    fxy, fside = ROT[rot]
    out = []
    for part in sym["parts"]:
        pins, leads = [], {}
        xs, ys = [], []
        bb = part["bodyBBox"]
        for (bx, by) in ((bb["minX"], bb["minY"]), (bb["maxX"], bb["maxY"]), (bb["minX"], -bb["maxY"]),
                         (bb["maxX"], -bb["minY"])):
            x, y = fxy(bx, by)
            xs.append(x)
            ys.append(y)
        for p in part["pins"]:
            x, y = fxy(p["x"], p["y"])
            side = fside[p["side"]]
            net = c.pins.get(p["n"])
            if net is None:
                raise SystemExit(f"{c.ref}: pin {p['n']} of {sym['name']} missing in design.py")
            L = lead_len(net, side) if net else 10
            dx, dy = DIR[side]
            # extent: pin, lead end, and the label (or flag) beside the lead
            ex, ey = x + dx * L, y + dy * L
            xs += [x, ex, ex + (12 if dx == 0 else 0), ex - (12 if dx == 0 else 0)]
            ys += [y, ey, ey + (12 if dy == 0 else 0), ey - (12 if dy == 0 else 0)]
            if net in GROUND and side == "bottom":
                ys.append(ey - 25)
            if net in SUPPLY and side == "top":
                ys.append(ey + 25)
            pins.append({"n": p["n"], "net": net, "side": side, "lead": L})
        # designator / value text placed by EasyEDA beside the body
        if is_two_pin and rot in (90, 270):
            xs.append(max(xs) + 45)
        else:
            ys += [max(ys) + 14, min(ys) - 14]
        out.append({
            "ref": c.ref, "lcsc": c.lcsc, "libraryUuid": sym["libraryUuid"], "name": sym["name"],
            "subPartName": part.get("subPartName"), "rotation": rot, "pins": pins,
            "bbox": [min(xs), min(ys), max(xs), max(ys)], "value": c.value,
            "passive": bool(c.spec), "dnp": c.dnp, "multiPart": len(sym["parts"]) > 1,
        })
    return out


def layout_sheet(sheet: str) -> tuple[str, list[dict]]:
    for size in ("A4", "A3"):
        placed, overflow = _layout(sheet, *PAGE_SIZES[size])
        if not overflow:
            return size, placed
    print(f"WARNING: {sheet} overflows an A3 frame")
    return "A3", placed


def _layout(sheet: str, PAGE_W: int, PAGE_H: int) -> tuple[list[dict], bool]:
    comps = [c for c in design.COMPS if c.sheet == sheet]
    # group: a multi-pin part followed by the two-pin parts listed after it
    groups: list[list[dict]] = []
    for c in comps:
        pls = placements_for(c)
        multi = len(SYMBOLS[c.lcsc]["parts"][0]["pins"]) > 2 or len(pls) > 1
        if multi or not groups:
            for i, pl in enumerate(pls):
                groups.append([pl])
        else:
            groups[-1].append(pls[0])
    blocks = []
    for g in groups:
        head, rest = g[0], g[1:]
        hw = head["bbox"][2] - head["bbox"][0]
        hh = head["bbox"][3] - head["bbox"][1]
        col_h_max = max(hh, 260)
        # head at (0, 0) of the block, top-left aligned
        items = [(head, 0, 0)]
        cx, cy, col_w = hw + GAP, 0, 0
        height = hh
        for pl in rest:
            w = pl["bbox"][2] - pl["bbox"][0]
            h = pl["bbox"][3] - pl["bbox"][1]
            if cy > 0 and cy + h > col_h_max:
                cx += col_w + GAP
                cy, col_w = 0, 0
            items.append((pl, cx, cy))
            cy += h + 10
            col_w = max(col_w, w)
            height = max(height, cy - 10)
        width = cx + col_w if rest else hw
        blocks.append({"items": items, "w": width, "h": height})
    # shelf-pack the blocks on the page, avoiding the title block
    placed, overflow = [], False
    x, y, row_h = MARGIN, PAGE_H - MARGIN, 0
    for b in blocks:
        right_limit = PAGE_W - MARGIN
        if x + b["w"] > right_limit and x > MARGIN:
            x, y, row_h = MARGIN, y - row_h - GAP, 0
        bottom = y - b["h"]
        if bottom < MARGIN or (x + b["w"] > PAGE_W - TITLE_W - MARGIN and bottom < TITLE_H + MARGIN) \
                or x + b["w"] > right_limit:
            overflow = True
        for pl, ox, oy in b["items"]:
            # bbox top-left of the item goes to (x + ox, y - oy)
            ax = x + ox - pl["bbox"][0]
            ay = y - oy - pl["bbox"][3]
            placed.append({**pl, "x": int(round(ax / 5.0) * 5), "y": int(round(ay / 5.0) * 5)})
        x += b["w"] + GAP
        row_h = max(row_h, b["h"])
    return placed, overflow


def main() -> int:
    missing = design.apply_passives()
    if missing:
        print("unresolved passives, run resolve_passives.py first:", missing)
        return 1
    errs = design.check()
    if errs:
        print("\n".join(errs))
        return 1
    pages = []
    for i, sheet in enumerate(SHEET_ORDER, 1):
        size, placed = layout_sheet(sheet)
        pages.append({"name": f"{i:02d}_{sheet}", "title": SHEET_TITLE[sheet], "size": size, "placements": placed})
    n = sum(len(p["placements"]) for p in pages)
    plan = {
        "design": "FRA-10M rev0.1",
        "supply": sorted(SUPPLY), "ground": sorted(GROUND),
        "pages": pages,
    }
    BUILD.mkdir(exist_ok=True)
    (BUILD / "sch_plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    tmpl = (ROOT / "scripts" / "js" / "03_build_schematic.js").read_text()
    (BUILD / "03_build_schematic.gen.js").write_text(
        "// GENERATED by scripts/gen_schematic.py from scripts/design.py - do not edit\n"
        f"const PLAN = {json.dumps(plan, ensure_ascii=False)};\n" + tmpl)
    (BUILD / "sch_pages.json").write_text(json.dumps(
        {"pageSizes": {p["name"]: p["size"] for p in pages}, "pageTitles": {p["name"]: p["title"] for p in pages}},
        indent=1))
    print(f"{len(pages)} pages, {n} placements -> {BUILD / '03_build_schematic.gen.js'}")
    print("page sizes:", {p["name"]: p["size"] for p in pages})
    return 0


if __name__ == "__main__":
    sys.exit(main())
