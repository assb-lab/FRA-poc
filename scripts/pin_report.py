#!/usr/bin/env python3
"""Pin map report: every IC / connector / relay pin with its EasyEDA symbol pin name and its net.

    python3 scripts/pin_report.py            # writes docs/pin_map.md, prints heuristic warnings

The symbol pin names come from the EasyEDA Pro system library (parts/symbols.json, dumped by
scripts/js/02_probe_symbols.js).  The heuristics flag pins whose name and net disagree
(a ground pin on a non-ground net, a supply pin on a signal net, an "NC" pin that is connected);
every flag is reviewed by hand and recorded in docs/datasheet_check.md.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design as D  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAILS = {"GND", "3V3_D", "3V3_A", "3V3_CLK", "5V_SYS", "1V8_ADC", "1V8_ADC_IO", "1V8_DDS", "1V8_DDS_D",
         "1V1_DVDD", "VREG_AVDD", "P4V_A", "N4V_A", "N1V5_A", "VIN_12", "VIN_F", "VIN_RAW"}


def natkey(r):
    return re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0)


def pin_names(syms, code):
    out = {}
    for part in (syms.get(code) or {}).get("parts") or []:
        for p in part["pins"]:
            out[p["n"]] = p["name"]
    return out


def main():
    syms = json.loads((ROOT / "parts" / "symbols.json").read_text())
    lines = ["# ピン対応表（自動生成: scripts/pin_report.py）", "",
             "EasyEDA Pro システムライブラリのシンボルピン名と、`scripts/design.py` のネット割当て。",
             "受動部品・フェライト・ダイオードは省略。照合結果は [datasheet_check.md](datasheet_check.md)。", ""]
    warn = []
    for c in sorted(D.COMPS, key=lambda c: natkey(c.ref)):
        if c.ref[0] not in "UJKY" and not c.ref.startswith("SW"):
            continue
        names = pin_names(syms, c.lcsc)
        lines += [f"## {c.ref} {c.value} ({c.lcsc}, sheet {c.sheet})", "", "| pin | symbol name | net |", "|---|---|---|"]
        for n in sorted(set(names) | set(c.pins), key=lambda s: (len(s), s)):
            nm, net = names.get(n, "?"), c.pins.get(n, "(not listed)")
            lines.append(f"| {n} | {nm} | {net or 'NC'} |")
            u = nm.upper()
            if re.search(r"\b(A|D|P|V)?GND\b|VSS|^EP$|EPAD|PGND", u) and net not in ("GND", "N1V5_A", "N4V_A", "") \
                    and not net.startswith("N"):
                warn.append(f"{c.ref}.{n} {nm} -> {net} (ground-named pin)")
            if re.search(r"VDD|VCC|VIN|AVDD|IOVDD", u) and net and net not in RAILS and "VREG" not in net \
                    and "VDD" not in net and not net.endswith("_EN"):
                warn.append(f"{c.ref}.{n} {nm} -> {net} (supply-named pin)")
            if u in ("NC", "N/C", "DNC") and net:
                warn.append(f"{c.ref}.{n} {nm} -> {net} (NC pin connected)")
        lines.append("")
    (ROOT / "docs" / "pin_map.md").write_text("\n".join(lines) + "\n")
    print(f"docs/pin_map.md written; {len(warn)} heuristic flags")
    for w in warn:
        print("  ", w)


if __name__ == "__main__":
    main()
