#!/usr/bin/env python3
"""Query JLCPCB's public SMT parts search for stock / library type / package.

Usage:
  python3 jlc_parts.py search <keyword> [<keyword> ...]        # exploratory, prints top hits
  python3 jlc_parts.py check <parts.json> <out_stock.json>     # verify a selected BOM list

<parts.json> is a list of {"ref": "...", "lcsc": "C123", "mpn": "...", "qty": n}.
The check mode looks each LCSC code up, confirms the MPN matches and records
stock, basic/extended library type, package and datasheet URL with a UTC
timestamp, so the BOM decision can be re-validated later.

Only part numbers are sent to JLCPCB; no project or personal data.
"""
from __future__ import annotations

import datetime as _dt
import json
import sys
import time
import urllib.request

API = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"


def query(keyword: str, page_size: int = 10) -> list[dict]:
    body = json.dumps({"keyword": keyword, "currentPage": 1, "pageSize": page_size}).encode()
    req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            info = (data.get("data") or {}).get("componentPageInfo") or {}
            return info.get("list") or []
        except Exception as exc:  # network hiccup: back off and retry
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))
    return []


def summarize(item: dict) -> dict:
    return {
        "lcsc": item.get("componentCode"),
        "mpn": item.get("componentModelEn"),
        "brand": item.get("componentBrandEn"),
        "package": item.get("componentSpecificationEn"),
        "library": {"base": "basic", "expand": "extended"}.get(item.get("componentLibraryType"), item.get("componentLibraryType")),
        "preferred": bool(item.get("preferredComponentFlag")),
        "stock": item.get("stockCount"),
        "price_1": item.get("initialPrice"),
        "category": item.get("componentTypeEn"),
        "describe": item.get("describe"),
        "datasheet": item.get("dataManualOfficialLink") or item.get("dataManualUrl"),
    }


def cmd_search(keywords: list[str]) -> None:
    for kw in keywords:
        hits = [summarize(i) for i in query(kw, 8)]
        print(f"## {kw}: {len(hits)} hits")
        for h in hits:
            print(f"  {h['lcsc']:>10} {h['library']:<8} stock={h['stock']:<7} {h['mpn']:<28} {h['package']:<16} {h['brand']} | {(h['describe'] or '')[:70]}")


def cmd_check(parts_path: str, out_path: str) -> int:
    parts = json.load(open(parts_path, encoding="utf-8"))
    out, problems = [], []
    for p in parts:
        code = p["lcsc"]
        hits = [summarize(i) for i in query(code, 5)]
        hit = next((h for h in hits if h["lcsc"] == code), None)
        rec = {**p, "jlc": hit}
        if hit is None:
            problems.append(f"{p['ref']}: {code} not found")
        else:
            if p.get("mpn") and p["mpn"].upper() not in (hit["mpn"] or "").upper():
                problems.append(f"{p['ref']}: MPN mismatch {p['mpn']} vs {hit['mpn']}")
            need = p.get("qty", 1) * p.get("boards", 5)
            if (hit["stock"] or 0) < need:
                problems.append(f"{p['ref']}: stock {hit['stock']} < {need}")
        out.append(rec)
        time.sleep(0.3)
    report = {
        "checked_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "source": API,
        "problems": problems,
        "parts": out,
    }
    json.dump(report, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"checked {len(out)} parts, {len(problems)} problems")
    for pr in problems:
        print("  -", pr)
    return 1 if problems else 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "search":
        cmd_search(sys.argv[2:])
    elif len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(cmd_check(sys.argv[2], sys.argv[3]))
    else:
        print(__doc__)
        sys.exit(2)
