#!/usr/bin/env python3
"""Resolve the passive specs of design.py to JLCPCB/LCSC part codes.

    python3 scripts/resolve_passives.py            # resolve new/unresolved specs, update parts/passives.json
    python3 scripts/resolve_passives.py --refresh  # re-query every spec (stock changes over time)
    python3 scripts/resolve_passives.py --cached   # only report what the cache holds

design.py describes passives by spec (kind, value, package, tolerance,
dielectric, voltage).  This script searches JLCPCB's public parts list for
each unique spec, keeps only candidates whose `describe` text matches the spec
exactly, and ranks them:

  1. JLC "basic" library (no loading fee), then "preferred", then extended
  2. exact dielectric before an accepted alternative (see DIEL_OK)
  3. stock (higher first)

Spec semantics:
  R  : value exact, package exact, tolerance <= spec, TCR <= spec "tc" (0.1 % parts)
  C  : value exact, package exact, rated voltage >= spec, dielectric in DIEL_OK[spec]
       "C0G" accepts only C0G/NP0 (class I).  "X7R" means class II, X5R or better:
       the board runs at lab temperature, and every X7R position is decoupling,
       bulk or filtering where X5R's 85 degC limit is irrelevant.
  FB : impedance@100MHz exact, package exact, rated current >= spec "imax"

Only search keywords (values and package sizes) are sent to JLCPCB.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design  # noqa: E402
from jlc_parts import summarize  # noqa: E402

import urllib.request  # noqa: E402

API = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"
OUT = design.ROOT / "parts" / "passives.json"
MIN_STOCK = 500           # 5 boards * worst-case qty per spec is < 200; keep a margin
PAGES, PAGE_SIZE = 6, 100

SI = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1.0, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}
DIEL_OK = {"C0G": ["C0G", "NP0"], "X7R": ["X7R", "X7S", "X5R"]}
LIB_RANK = {"basic": 0, "extended": 2}
# LCSC codes JLC stocks but EasyEDA Pro's system library has no device for
# (lib_Device.getByLcscIds -> null, scripts/js/02_probe_symbols.js, 2026-12-09 / 2026-12-10)
EXCLUDE = {"C2849249", "C2692704", "C860258"}


def parse_val(text: str) -> float | None:
    m = re.fullmatch(r"([\d.]+)\s*([pnuµmkKMG]?)(?:F|Ω|R)?", text.strip())
    if not m:
        return None
    return float(m.group(1)) * SI[m.group(2)]


def spec_key(spec: dict) -> str:
    return "|".join(f"{k}={spec[k]}" for k in sorted(spec))


def query(keyword: str, page: int) -> tuple[int, list[dict]]:
    body = json.dumps({"keyword": keyword, "currentPage": page, "pageSize": PAGE_SIZE,
                       "presaleType": "stock"}).encode()
    req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                info = ((json.load(resp).get("data") or {}).get("componentPageInfo")) or {}
            return info.get("total") or 0, info.get("list") or []
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))
    return 0, []


def tokens(describe: str) -> list[str]:
    return re.split(r"[\s、,]+", describe or "")


def match(spec: dict, h: dict) -> tuple[bool, int]:
    """Return (matches, dielectric penalty)."""
    tok = tokens(h["describe"])
    if h["package"] != spec["pkg"] or spec["pkg"] not in tok:
        return False, 0
    want = parse_val(spec["value"])
    kind = spec["kind"]
    if kind == "R":
        vals = [parse_val(t[:-1]) for t in tok if t.endswith("Ω") and "@" not in t and parse_val(t[:-1])]
        # the resistance token is the only one that is not a power / voltage
        if not any(v is not None and abs(v - want) <= want * 1e-6 for v in vals):
            return False, 0
        tol = [float(t[1:-1]) for t in tok if re.fullmatch(r"±[\d.]+%", t)]
        if not tol or tol[0] > float(spec["tol"].rstrip("%")) + 1e-9:
            return False, 0
        if "tc" in spec:
            tc = [float(t[1:].split("ppm")[0]) for t in tok if re.fullmatch(r"±[\d.]+ppm/℃", t)]
            if not tc or tc[0] > float(spec["tc"].rstrip("ppm")):
                return False, 0
        if "Resistor" not in (h["category"] or "") and "Resistor" not in (h["describe"] or ""):
            return False, 0
        return True, 0
    if kind == "C":
        if "Capacitor" not in (h["category"] or ""):
            return False, 0
        vals = [parse_val(t) for t in tok if re.fullmatch(r"[\d.]+[pnuµ]F", t)]
        if not any(v is not None and abs(v - want) <= want * 1e-6 for v in vals):
            return False, 0
        volts = [float(t[:-1]) for t in tok if re.fullmatch(r"[\d.]+V", t)]
        if not volts or max(volts) < float(spec["volt"].rstrip("V")):
            return False, 0
        ok = DIEL_OK[spec["diel"]]
        found = [d for d in ok if d in tok or any(d in t for t in tok if "、" in t)]
        if not found:
            return False, 0
        return True, 0 if (ok[0] in found or (spec["diel"] == "C0G")) else 1
    if kind == "FB":
        if "Ferrite" not in (h["category"] or ""):
            return False, 0
        if f"{spec['value'].rstrip('R')}Ω@100MHz" not in tok:
            return False, 0
        amps = [parse_val(t[:-1]) for t in tok if re.fullmatch(r"[\d.]+m?A", t)]
        amps = [a for a in amps if a is not None]
        if not amps or max(amps) < parse_val(spec.get("imax", "200mA")[:-1]):
            return False, 0
        return True, 0
    raise ValueError(spec)


def keyword(spec: dict) -> str:
    v = spec["value"]
    if spec["kind"] == "R":
        return f"{v}Ω {spec['pkg']}" + (" ±0.1%" if spec["tol"] == "0.1%" else "")
    if spec["kind"] == "FB":
        return f"{v.rstrip('R')}Ω {spec['pkg']} ferrite"
    return f"{v} {spec['pkg']}"


def rank(h: dict, penalty: int) -> tuple:
    lib = 0 if h["library"] == "basic" else (1 if h["preferred"] else 2)
    return (lib, penalty, -(h["stock"] or 0))


def resolve(spec: dict) -> dict:
    kw = keyword(spec)
    cands, seen = [], set()
    for page in range(1, PAGES + 1):
        total, items = query(kw, page)
        for it in items:
            h = summarize(it)
            if h["lcsc"] in seen:
                continue
            seen.add(h["lcsc"])
            ok, pen = match(spec, h)
            if ok and (h["stock"] or 0) >= MIN_STOCK and h["lcsc"] not in EXCLUDE:
                cands.append((rank(h, pen), h))
        if page * PAGE_SIZE >= total:
            break
        time.sleep(0.3)
    cands.sort(key=lambda c: c[0])
    best = cands[0][1] if cands else None
    return {"spec": spec, "keyword": kw, "candidates": len(cands), "choice": best,
            "runner_up": [c[1]["lcsc"] for c in cands[1:4]]}


def unique_specs() -> list[dict]:
    seen, out = set(), []
    for c in design.COMPS:
        if c.spec and spec_key(c.spec) not in seen:
            seen.add(spec_key(c.spec))
            out.append(c.spec)
    return out


def main() -> int:
    cached = json.loads(OUT.read_text()) if OUT.exists() else {"parts": {}}
    specs = unique_specs()
    if "--cached" not in sys.argv:
        refresh = "--refresh" in sys.argv
        old = cached.get("parts", {})
        parts = {}
        for s in specs:
            prev = old.get(spec_key(s))
            usable = prev and prev.get("choice") and prev["choice"]["lcsc"] not in EXCLUDE
            r = prev if (usable and not refresh) else resolve(s)
            parts[spec_key(s)] = r
            ch = r["choice"]
            print(f"{spec_key(s):<62} -> " + (f"{ch['lcsc']:>9} {ch['library']:<8} pref={int(ch['preferred'])} "
                                              f"stock={ch['stock']:<8} {ch['mpn']}" if ch else "UNRESOLVED"))
        if refresh or "checked_utc" not in cached:
            cached["checked_utc"] = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
        cached.update({"source": API, "min_stock": MIN_STOCK, "parts": parts})
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(cached, indent=1, ensure_ascii=False))
    missing = [spec_key(s) for s in specs if not (cached["parts"].get(spec_key(s)) or {}).get("choice")]
    n_ext = sum(1 for r in cached["parts"].values() if r.get("choice") and r["choice"]["library"] != "basic")
    print(f"{len(specs)} specs, {len(missing)} unresolved, {n_ext} extended (loading fee each)")
    for m in missing:
        print("  UNRESOLVED", m)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
