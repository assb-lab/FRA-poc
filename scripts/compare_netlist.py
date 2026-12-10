#!/usr/bin/env python3
"""Compare an EasyEDA Pro netlist export (.enet, JSON) with the design.py netlist.

    python3 scripts/compare_netlist.py <netlist.enet> [<report.md>]

This is the independent connectivity check of the generated schematic: the
EasyEDA netlist is what the editor itself derives from the drawn wires, labels,
flags and symbols, so any drawing mistake (a lead that does not touch its pin, a
mis-named label, a merged net) shows up as a difference.  Net names are compared
exactly; EasyEDA auto-names ($...) must not appear.  Also checks that every
component carries the LCSC code design.py asked for.
Exit status 1 on any difference.
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    design.apply_passives()
    enet = json.loads(Path(sys.argv[1]).read_text())
    got: dict[str, dict[str, str]] = {}
    lcsc: dict[str, str] = {}
    for comp in enet["components"].values():
        ref = comp["props"].get("Designator")
        lcsc[ref] = comp["props"].get("Supplier Part", "")
        pins = got.setdefault(ref, {})
        for num, info in comp["pinInfoMap"].items():
            pins[str(num)] = info.get("net", "") or ""
    want = {c.ref: {k: v for k, v in c.pins.items()} for c in design.COMPS}
    diffs: list[str] = []
    for ref in sorted(set(want) | set(got)):
        if ref not in got:
            diffs.append(f"{ref}: missing in EasyEDA netlist")
            continue
        if ref not in want:
            diffs.append(f"{ref}: extra component in EasyEDA netlist")
            continue
        for pin in sorted(set(want[ref]) | set(got[ref])):
            w, g = want[ref].get(pin), got[ref].get(pin)
            if w != g:
                diffs.append(f"{ref}.{pin}: design {w!r} vs schematic {g!r}")
    comp_by_ref = {c.ref: c for c in design.COMPS}
    for ref, code in lcsc.items():
        if ref in comp_by_ref and comp_by_ref[ref].lcsc != code:
            diffs.append(f"{ref}: LCSC {code} vs design {comp_by_ref[ref].lcsc}")
    nets = collections.defaultdict(int)
    for pins in got.values():
        for n in pins.values():
            if n:
                nets[n] += 1
    auto = sorted(n for n in nets if n.startswith("$"))
    lines = [
        "# Schematic netlist vs design.py",
        "",
        f"- EasyEDA netlist: {len(got)} components, {len(nets)} nets, "
        f"{sum(nets.values())} connected pins",
        f"- design.py: {len(want)} components, {len(design.nets())} nets",
        f"- auto-named nets: {len(auto)}",
        f"- differences: {len(diffs)}",
        "",
    ]
    lines += [f"- {d}" for d in diffs[:200]]
    report = "\n".join(lines) + "\n"
    print(report)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(report)
    return 1 if (diffs or auto) else 0


if __name__ == "__main__":
    sys.exit(main())
