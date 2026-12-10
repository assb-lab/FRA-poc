#!/usr/bin/env python3
"""Independent checks of the finished board, from the files that go to the factory.

    python3 scripts/check_pcb.py silk         # after 06_build_pcb.js (no extra packages)
    uv run --with shapely --with gerbonara python3 scripts/check_pcb.py copper
    uv run --with shapely --with gerbonara python3 scripts/check_pcb.py         # both
    ... check_pcb.py copper --gerber path/to/fra-10m_gerber.zip                # that archive only

silk    Designators and labels as EasyEDA really drew them (text boxes returned by
        06_build_pcb.js or, after routing, 13_silk_pcb.js: build/pcb_build.json) against every pad,
        every part outline, every other text, the board edge and the vias.  A text on a part (or
        under it, once the part is mounted), on a pad or on another text is an error.  The vias
        are every via on the board once eeda.py pcb-silk has run (gen_pcb.py --silk writes them to
        build/pcb_pads.json), else the hand-placed ones; a text on a via is an error unless
        gen_pcb.py found no other place for it (marked overVias in the plan; the vias are tented).
copper  Rebuilds the netlist from the Gerber copper layers and the plated drills, without using
        EasyEDA's own net data: every connected piece of copper (across layers through plated holes)
        must hold the pads of one net only (else: short), and every net must be one piece (else:
        open).  Pads come from gen_pcb.py (build/pcb_pads.json) at their planned positions, so a pad
        that is missing from the copper is found too.  Every pad is found on TOP; layers are joined
        only where a plated hole really is (a through-hole pad without a drill is an error, and a
        drill inside an SMD pad - a via in the pad - is one too).  Also checked:
          - every via gen_pcb.py placed by hand is still there, on its net
          - the isolation band (only if the plan has one; the FRA board has none) has no copper on any layer
          - the hand-routed sensitive nets (gen_pcb.frontend) are on TOP only, without plated holes;
            a net on a through-hole pin (the J2 terminals) may have copper on the other layers only
            inside that pin's land, and no more plated holes than it has such pins
          - no copper of another net comes within 0.5 mm of the guarded cell lines on TOP (the
            guard net excepted, and the neighbouring pads of the same part)
          - no MCU signal (digital) copper on TOP comes within 1 mm of a sensitive net's copper
            (on the inner and bottom layers the Inner1 ground plane lies between them), and how much
            MCU signal copper runs inside the analog core is listed
          - the relay coil drive (K1_DRV, K1_HLD and the driver's gate nodes) keeps 1 mm from the
            sensitive nets on TOP (the coil feed itself runs on Inner2, under the ground plane)
          - no solder-mask opening exposes copper of two nets (a solder bridge), and every guard
            track (gen_pcb.guard_island / guard_channel) is copper of its guard net with the mask
            open over its whole length (the top solder mask layer must be in the archive)
          - silkscreen on exposed copper (silk & mask opening & TOP copper), e.g. a footprint outline
            on a neighbouring pad
The Gerber archive: the one given with --gerber (eeda.py passes the file it has just exported),
else the export folder of the EasyEDA project (EASYEDA_PROJECT, as in eeda.py), else the committed
copy in hardware/exports/.  The path checked is printed and written to the report.
Writes build/check_pcb.json; exit status 1 on any error.
"""
from __future__ import annotations

import io
import json
import math
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
MM = 39.37007874
# same project folder as eeda.py, then the committed copy
PROJECT = Path(os.environ.get("EASYEDA_PROJECT", Path.home() / "Documents/EasyEDA-Pro/projects/fra-10m"))
GERBER_ZIPS = [PROJECT / "export" / "fra-10m_gerber.zip", ROOT / "hardware" / "exports" / "fra-10m_gerber.zip"]
COPPER = [("TOP", "Gerber_TopLayer.GTL"), ("IN1", "Gerber_InnerLayer1.G1"), ("IN2", "Gerber_InnerLayer2.G2"),
          ("BOT", "Gerber_BottomLayer.GBL")]
DIGITAL_GAP = 1.0     # mm, MCU signal copper to sensitive copper on TOP
RELAY_GAP = 1.0       # mm, relay coil drive copper to sensitive copper on TOP
LEAK_GAP = 0.5        # mm, other copper to a guarded cell line on TOP
SAME_PART = 3.0       # mm, pads of the same part this close to a guarded pad are not "other copper"


def overlap(a, b, gap=0.0) -> bool:
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


# ------------------------------------------------------------------ silk
def check_silk(geo: dict) -> dict:
    build = json.loads((BUILD / "pcb_build.json").read_text())
    silk = build.get("silk") or {}
    W, H = geo["board"]
    texts = [("des", d["ref"], d["box"]) for d in silk.get("designators", [])]
    texts += [("label", t["text"], t["box"]) for t in silk.get("texts", [])]
    boxes = []
    errors, worst = [], 0.0
    plan = {}    # designator / label text -> planned rects (several labels share a text, e.g. "GND")
    for t in geo["silkPlan"]:
        plan.setdefault(t["key"] if t["kind"] == "des" else t.get("text", t["key"]), []).append(t["rect"])
    for kind, key, b in texts:
        if not b:
            errors.append(f"{key}: no text box returned")
            continue
        r = [b[0] / MM, b[1] / MM, b[2] / MM, b[3] / MM]
        boxes.append((kind, key, r))
        if r[0] < 0.2 or r[1] < 0.2 or r[2] > W - 0.2 or r[3] > H - 0.2:
            errors.append(f"{key}: text off the board edge {fmt(r)}")
        if plan.get(key):
            grow = min(max(pr[0] - r[0], pr[1] - r[1], r[2] - pr[2], r[3] - pr[3]) for pr in plan[key])
            worst = max(worst, grow)
    for p in geo["pads"]:
        for kind, key, r in boxes:
            if overlap(r, p["rect"], 0.05):
                errors.append(f"{key}: text on pad {p['ref']}.{p['n']}")
    for ref, body in geo["bodies"].items():
        for kind, key, r in boxes:
            if overlap(r, body, -0.02):
                where = "its own part" if key == ref else f"part {ref}"
                errors.append(f"{key}: text on {where} {fmt(body)}")
    for i, (_, k1, r1) in enumerate(boxes):
        for _, k2, r2 in boxes[i + 1:]:
            if overlap(r1, r2, 0.05):
                errors.append(f"{k1} / {k2}: texts overlap")
    for hx, hy in geo["holes"]:
        k = geo["holeD"] / 2 + 0.3
        for kind, key, r in boxes:
            if overlap(r, (hx - k, hy - k, hx + k, hy + k)):
                errors.append(f"{key}: text on mounting hole")
    vias = geo.get("boardVias") or [[v["x"], v["y"], v["d"]] for v in geo.get("plannedVias", [])]
    allowed: dict[str, int] = {}
    for t in geo["silkPlan"]:
        k = t["key"] if t["kind"] == "des" else t.get("text", t["key"])
        allowed[k] = allowed.get(k, 0) + t.get("overVias", 0)
    on_via: dict[str, int] = {}
    for x, y, d in vias:
        k = d / 2 + 0.05
        for kind, key, r in boxes:
            if overlap(r, (x - k, y - k, x + k, y + k)):
                on_via[key] = on_via.get(key, 0) + 1
    for key, n in sorted(on_via.items()):
        if n > allowed.get(key, 0):
            errors.append(f"{key}: text on {n} via(s)")
    return {"texts": len(boxes), "hidden": silk.get("hidden", []), "missing": silk.get("missing", []),
            "maxGrowthOverPlan_mm": round(worst, 3), "vias": len(vias),
            "viasFrom": "board" if geo.get("boardVias") else "hand-placed", "textsOnVias": on_via, "errors": errors}


def fmt(r):
    return "(" + ", ".join(f"{v:.2f}" for v in r) + ")"


# ------------------------------------------------------------------ copper
def load_gerbers(path: Path | None = None):
    """The archive given (no fallback: a missing file must not let an older one be checked instead),
    else the first of GERBER_ZIPS that exists."""
    if path is not None:
        if not path.exists():
            raise SystemExit(f"Gerber zip not found: {path}")
        return path, zipfile.ZipFile(path)
    for z in GERBER_ZIPS:
        if z.exists():
            return z, zipfile.ZipFile(z)
    raise SystemExit("no Gerber zip found: " + ", ".join(str(z) for z in GERBER_ZIPS))


def gerber_geometry(data: str, name: str):
    """Copper (or silk / mask) of one Gerber file as a shapely geometry, polarity applied in order."""
    from gerbonara import GerberFile
    from gerbonara.graphic_primitives import Arc, ArcPoly, Circle, Line, Rectangle
    from gerbonara.utils import MM as GMM
    from shapely import affinity
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.ops import unary_union

    gf = GerberFile.from_string(data, filename=name)

    def arc_pts(x1, y1, x2, y2, cx, cy, cw, n=12):
        a1, a2 = math.atan2(y1 - cy, x1 - cx), math.atan2(y2 - cy, x2 - cx)
        r = math.hypot(x1 - cx, y1 - cy)
        if cw:
            while a2 >= a1:
                a2 -= 2 * math.pi
        else:
            while a2 <= a1:
                a2 += 2 * math.pi
        if abs(a2 - a1) < 1e-9:
            a2 = a1 + (-2 * math.pi if cw else 2 * math.pi)
        return [(cx + r * math.cos(a1 + (a2 - a1) * i / n), cy + r * math.sin(a1 + (a2 - a1) * i / n)) for i in range(n + 1)]

    def shape(prim):
        if isinstance(prim, Circle):
            return Point(prim.x, prim.y).buffer(prim.r, 12)
        if isinstance(prim, Line):
            return LineString([(prim.x1, prim.y1), (prim.x2, prim.y2)]).buffer(max(prim.width, 1e-4) / 2, 8)
        if isinstance(prim, Arc):
            return LineString(arc_pts(prim.x1, prim.y1, prim.x2, prim.y2, prim.cx, prim.cy, prim.clockwise)).buffer(
                max(prim.width, 1e-4) / 2, 8)
        if isinstance(prim, Rectangle):
            g = box(prim.x - prim.w / 2, prim.y - prim.h / 2, prim.x + prim.w / 2, prim.y + prim.h / 2)
            return affinity.rotate(g, prim.rotation, origin=(prim.x, prim.y), use_radians=True) if prim.rotation else g
        if isinstance(prim, ArcPoly):
            pts = []
            outline = list(prim.outline)
            centers = list(prim.arc_centers or [])
            for i, (x, y) in enumerate(outline):
                nx, ny = outline[(i + 1) % len(outline)]
                c = centers[i] if i < len(centers) else None
                if c and c[1] is not None:
                    cw, (cx, cy) = c
                    pts += arc_pts(x, y, nx, ny, cx, cy, cw, 8)[:-1]
                else:
                    pts.append((x, y))
            if len(pts) < 3:
                return None
            g = Polygon(pts)
            return g if g.is_valid else g.buffer(0)
        raise TypeError(type(prim).__name__)

    acc, run, run_dark = None, [], True

    def flush():
        nonlocal acc, run
        if not run:
            return
        u = unary_union(run)
        acc = (u if acc is None else acc.union(u)) if run_dark else (acc.difference(u) if acc is not None else None)
        run = []

    for obj in gf.objects:
        for prim in obj.to_primitives(GMM):
            dark = getattr(prim, "polarity_dark", True)
            if dark != run_dark:
                flush()
                run_dark = dark
            g = shape(prim)
            if g is not None and not g.is_empty:
                run.append(g)
    flush()
    return acc


def drill_holes(data: str, name: str):
    from gerbonara import ExcellonFile
    from gerbonara.utils import MM as GMM
    ex = ExcellonFile.from_string(data, filename=name)
    out = []
    for obj in ex.objects:
        for prim in obj.to_primitives(GMM):
            if hasattr(prim, "x") and hasattr(prim, "r"):
                out.append((prim.x, prim.y, prim.r))
            elif hasattr(prim, "x1"):
                out.append(((prim.x1 + prim.x2) / 2, (prim.y1 + prim.y2) / 2, prim.width / 2))
    return out


def check_copper(geo: dict, gerber: Path | None = None) -> dict:
    from shapely import affinity
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.strtree import STRtree
    from shapely.ops import unary_union

    zpath, z = load_gerbers(gerber)
    names = set(z.namelist())
    read = lambda n: z.read(n).decode("utf-8", "replace")  # noqa: E731
    # the outline is a stroked line (0.254 mm): its centre line, half way between the outer and the
    # inner edge of the stroke, is the board edge.  (Taking the outer edge shifted everything by 0.127 mm.)
    outline = gerber_geometry(read("Gerber_BoardOutlineLayer.GKO"), "GKO")
    ring = max(getattr(outline, "geoms", [outline]), key=lambda g: g.area)
    ob = ring.exterior.bounds
    ib = max((Polygon(r) for r in ring.interiors), key=lambda g: g.area).bounds if ring.interiors else ob
    edge = [(o + i) / 2 for o, i in zip(ob, ib)]
    ox, oy = edge[0], edge[1]
    W, H = geo["board"]
    span = (edge[2] - ox, edge[3] - oy)
    if abs(span[0] - W) > 0.3 or abs(span[1] - H) > 0.3:
        raise SystemExit(f"board outline in the Gerber is {span}, expected {W} x {H}")
    shift = lambda g: affinity.translate(g, -ox, -oy)  # noqa: E731

    layers = {}
    for tag, fn in COPPER:
        if fn not in names:
            raise SystemExit(f"{fn} missing in {zpath}")
        g = shift(gerber_geometry(read(fn), fn))
        layers[tag] = [p for p in getattr(g, "geoms", [g]) if not p.is_empty]
    # Drill_PTH_Through.DRL holds every plated hole, vias included; the _Via file lists the vias
    # again.  Read both and keep each hole once.
    seen_h: dict[tuple, tuple] = {}
    n_via = 0
    for fn in ("Drill_PTH_Through.DRL", "Drill_PTH_Through_Via.DRL"):
        if fn in names:
            for x, y, r in drill_holes(read(fn), fn):
                key = (round(x - ox, 3), round(y - oy, 3))
                seen_h[key] = (x - ox, y - oy, max(r, seen_h.get(key, (0, 0, 0))[2]))
                n_via += fn.endswith("_Via.DRL")
    holes = list(seen_h.values())
    if not holes:
        raise SystemExit(f"no plated drill file in {zpath}")

    # union-find over (layer, piece)
    nodes = [(tag, i) for tag in layers for i in range(len(layers[tag]))]
    index = {n: k for k, n in enumerate(nodes)}
    parent = list(range(len(nodes)))

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    trees = {tag: STRtree(layers[tag]) for tag in layers}

    def pieces_at(tag, pt):
        return [int(i) for i in trees[tag].query(pt) if layers[tag][int(i)].intersects(pt)]

    hole_nodes = []
    for x, y, r in holes:
        ring = Point(x, y).buffer(r + 0.05, 8)
        hit = [index[(tag, i)] for tag in layers for i in pieces_at(tag, ring)]
        for a in hit[1:]:
            union(hit[0], a)
        hole_nodes.append(((x, y), hit))

    # pads -> copper pieces.  Every pad is anchored on TOP only: the other layers join the net through
    # the plated holes above, so a through-hole pad without a drill is not counted as connected.
    pad_node, errors = {}, []
    hole_tree = STRtree([Point(x, y) for x, y, r in holes])
    via_in_pad, thermal_vias = [], []
    for p in geo["pads"]:
        x0, y0, x1, y1 = p["rect"]
        c = Point((x0 + x1) / 2, (y0 + y1) / 2)
        hit = [index[("TOP", i)] for i in pieces_at("TOP", c)]
        name = f"{p['ref']}.{p['n']}"
        if not hit:
            errors.append(f"pad {name} ({p['net'] or 'no net'}): no copper at its position")
            continue
        for a in hit[1:]:
            union(hit[0], a)
        pad_node[name] = (hit[0], p["net"] or f"NC:{name}")
        inside = [holes[int(i)] for i in hole_tree.query(box(x0, y0, x1, y1))
                  if x0 <= holes[int(i)][0] <= x1 and y0 <= holes[int(i)][1] <= y1]
        if p["tht"] and not inside:
            errors.append(f"through-hole pad {name} ({p['net'] or 'no net'}) has no plated drill")
        if not p["tht"] and inside:
            where = f"{name} ({p['net'] or 'no net'}) at " + ", ".join(f"({x:.2f}, {y:.2f})" for x, y, r in inside)
            # an IC's exposed (thermal) pad - the same test as gen_pcb.is_ep - is meant to have its
            # thermal vias (the router places them on purpose); any other SMD pad must not
            if p["ref"].startswith("U") and min(x1 - x0, y1 - y0) >= 1.2:
                thermal_vias.append(where)
            else:
                via_in_pad.append(where)
    for v in via_in_pad:
        errors.append(f"plated hole inside the SMD pad {v}")

    groups: dict[int, dict[str, list[str]]] = {}
    for name, (k, net) in pad_node.items():
        groups.setdefault(find(k), {}).setdefault(net, []).append(name)
    shorts = []
    for root, nets in groups.items():
        real = {n: v for n, v in nets.items()}
        if len(real) > 1:
            shorts.append({n: v[:4] for n, v in real.items()})
    by_net: dict[str, set[int]] = {}
    for name, (k, net) in pad_node.items():
        if not net.startswith("NC:"):
            by_net.setdefault(net, set()).add(find(k))
    opens = {net: len(r) for net, r in by_net.items() if len(r) > 1}
    for s in shorts:
        errors.append("SHORT: " + " + ".join(f"{n} {v}" for n, v in s.items()))
    for net, n in sorted(opens.items()):
        pads = sorted(nm for nm, (k, nn) in pad_node.items() if nn == net)
        errors.append(f"OPEN: {net} is in {n} pieces ({', '.join(pads[:8])})")

    # isolation band
    # (only the pads listed in bandPads may reach into it: parts whose pin pitch is narrower
    # than the band, each with the reason; everything else - tracks, pours, other pads - is an error)
    band = Polygon(geo["band"]) if geo.get("band") else Polygon()   # FRA: no isolation band
    allowed = {(b["ref"], str(b["n"])) for b in geo.get("bandPads", [])}
    ok_pads = [box(*p["rect"]).buffer(0.05) for p in geo["pads"] if (p["ref"], str(p["n"])) in allowed]
    band_free = band.difference(unary_union(ok_pads)) if ok_pads else band
    for tag in layers:
        a = sum(p.intersection(band_free).area for p in layers[tag] if p.intersects(band_free))
        if a > 1e-4:
            where = [fmt(p.intersection(band_free).bounds) for p in layers[tag] if p.intersects(band_free)]
            errors.append(f"copper inside the isolation band on {tag}: {a:.3f} mm2 at {', '.join(where[:4])}")
    band_pads = [f"{b['ref']}.{b['n']} ({b['why']})" for b in geo.get("bandPads", [])]

    # nets -> geometry (via the pads' pieces)
    root_net = {}
    for root, nets in groups.items():
        if len(nets) == 1:
            root_net[root] = next(iter(nets))
    net_geom: dict[str, dict[str, list]] = {}
    for tag in layers:
        for i, g in enumerate(layers[tag]):
            net = root_net.get(find(index[(tag, i)]))
            if net:
                net_geom.setdefault(net, {}).setdefault(tag, []).append(g)
    holes_per_net: dict[str, int] = {}
    for (x, y), hit in hole_nodes:
        if hit:
            net = root_net.get(find(hit[0]))
            if net:
                holes_per_net[net] = holes_per_net.get(net, 0) + 1

    sens = {}
    for net in geo["sensitive"]:
        g = net_geom.get(net, {})
        lay = sorted(g)
        nh = holes_per_net.get(net, 0)
        lands = [box(*p["rect"]).buffer(0.3) for p in geo["pads"] if p["tht"] and p["net"] == net]
        sens[net] = {"layers": lay, "platedHoles": nh, "area_mm2": round(sum(x.area for v in g.values() for x in v), 2)}
        # a terminal net (J2 pin) has copper on every layer inside its land and one plated hole per pin;
        # anything more is a track or a via on the wrong layer
        land = unary_union(lands) if lands else None
        for tag in lay:
            if tag == "TOP":
                continue
            out = sum((x.difference(land) if land is not None else x).area for x in g[tag])
            if out > 1e-3:
                errors.append(f"sensitive net {net} has {out:.3f} mm2 of copper on {tag} outside its "
                              f"through-hole lands (TOP only expected)")
        if nh > len(lands):
            errors.append(f"sensitive net {net} goes through {nh} plated holes ({len(lands)} through-hole pins)")
    core = box(*geo["core"])
    sens_top = [x for net in geo["sensitive"] for x in net_geom.get(net, {}).get("TOP", [])]
    near, in_core = [], {}
    for net in geo["digital"]:
        g = net_geom.get(net, {})
        for tag, parts in g.items():
            a = sum(x.intersection(core).area for x in parts if x.intersects(core))
            if a > 1e-3:
                in_core[f"{net}@{tag}"] = round(a, 2)
        for x in g.get("TOP", []):
            d = min((x.distance(s) for s in sens_top), default=99)
            if d < DIGITAL_GAP:
                near.append(f"{net} {d:.2f} mm")
    for n in near:
        errors.append(f"MCU signal on TOP close to a sensitive net: {n}")
    relay = {}
    for net in geo.get("relayDrive", []):
        for x in net_geom.get(net, {}).get("TOP", []):
            d = min((x.distance(s) for s in sens_top), default=99.0)
            relay[net] = round(min(relay.get(net, 99.0), d), 2)
        if relay.get(net, 99.0) < RELAY_GAP:
            errors.append(f"relay drive {net} on TOP {relay[net]} mm from a sensitive net (>= {RELAY_GAP} wanted)")

    # other copper next to the guarded cell lines (TOP): the guard net and the neighbouring pads of the
    # same part (the resistor's other end, the relay's other contacts, the op-amp's next pins) excepted
    leak = {}
    pad_by_name = {f"{p['ref']}.{p['n']}": p for p in geo["pads"]}
    for net, guard in geo.get("guardedLines", {}).items():
        mine = net_geom.get(net, {}).get("TOP", [])
        if not mine:
            errors.append(f"guarded line {net}: no copper found on TOP")
            continue
        own = unary_union(mine)
        exempt = []
        for p in geo["pads"]:
            if p["net"] != net:
                continue
            c = Point((p["rect"][0] + p["rect"][2]) / 2, (p["rect"][1] + p["rect"][3]) / 2)
            for q in geo["pads"]:
                if q["ref"] == p["ref"] and q["net"] != net and Point(
                        (q["rect"][0] + q["rect"][2]) / 2, (q["rect"][1] + q["rect"][3]) / 2).distance(c) < SAME_PART:
                    exempt.append(box(*q["rect"]).buffer(0.05))
        ex = unary_union(exempt) if exempt else None
        by_other: dict[str, tuple[float, tuple]] = {}
        for i in trees["TOP"].query(own.buffer(LEAK_GAP + 0.5)):
            piece = layers["TOP"][int(i)]
            other = root_net.get(find(index[("TOP", int(i))]), f"unnamed piece {int(i)}")
            if other in (net, guard):
                continue
            rest = piece.difference(ex) if ex is not None else piece
            if rest.is_empty:
                continue
            d = own.distance(rest)
            if d < by_other.get(other, (99.0,))[0]:
                from shapely.ops import nearest_points
                q = nearest_points(own, rest)[1]
                by_other[other] = (d, (q.x, q.y))
        worst = min(by_other.items(), key=lambda kv: kv[1][0], default=("", (99.0, (0, 0))))
        leak[net] = {"guard": guard, "closest_mm": round(worst[1][0], 3), "closestNet": worst[0]}
        for other, (d, (x, y)) in sorted(by_other.items(), key=lambda kv: kv[1][0]):
            if d < LEAK_GAP:
                errors.append(f"{other} copper {d:.3f} mm from the guarded line {net} on TOP at ({x:.2f}, {y:.2f}) "
                              f"(>= {LEAK_GAP} mm wanted, the {guard} guard between them)")

    # the vias gen_pcb.py placed by hand: still there (the DRC repair must not have removed them), on
    # their net
    planned_ok = 0
    for v in geo.get("plannedVias", []):
        near = [holes[int(i)] for i in hole_tree.query(Point(v["x"], v["y"]).buffer(0.05))
                if math.hypot(holes[int(i)][0] - v["x"], holes[int(i)][1] - v["y"]) < 0.02]
        if not near:
            errors.append(f"hand-placed via {v['net']} at ({v['x']:.2f}, {v['y']:.2f}) is not in the drill file")
            continue
        x, y, r = near[0]
        hit = [index[(tag, i)] for tag in layers for i in pieces_at(tag, Point(x, y).buffer(r + 0.05, 8))]
        got = {root_net.get(find(k), "?") for k in hit}
        if got != {v["net"]}:
            errors.append(f"hand-placed via {v['net']} at ({v['x']:.2f}, {v['y']:.2f}) is on {sorted(got)}")
            continue
        if abs(2 * r - v["h"]) > 0.03:
            errors.append(f"hand-placed via {v['net']} at ({v['x']:.2f}, {v['y']:.2f}): drill {2 * r:.3f} mm, "
                          f"planned {v['h']:.3f}")
            continue
        planned_ok += 1

    # solder mask: an opening may expose one net only, and every guard track is copper of its guard net
    # with the mask open along it.  Without the mask layer this cannot be checked: that is an error.
    mask_shared, guard_open = [], []
    if "Gerber_TopSolderMaskLayer.GTS" not in names:
        raise SystemExit(f"Gerber_TopSolderMaskLayer.GTS missing in {zpath}")
    mask_g = shift(gerber_geometry(read("Gerber_TopSolderMaskLayer.GTS"), "GTS"))
    for op in getattr(mask_g, "geoms", [mask_g]):
        if op.is_empty:
            continue
        seen = set()
        for i in trees["TOP"].query(op):
            g = layers["TOP"][int(i)]
            if g.intersects(op) and g.intersection(op).area > 1e-3:
                seen.add(root_net.get(find(index[("TOP", int(i))]), f"unnamed piece {int(i)}"))
        if len(seen) > 1:
            mask_shared.append(f"{fmt(op.bounds)}: {', '.join(sorted(seen))}")
    for g in geo.get("guardRings", []):
        line = LineString(g["pts"])
        cu = unary_union(net_geom.get(g["net"], {}).get("TOP", [])) if g.get("net") else None
        if cu is None or cu.is_empty:
            errors.append(f"guard track at {fmt(line.bounds)}: no copper of its net {g.get('net')} on TOP")
            guard_open.append(0.0)
            continue
        on_cu = line.intersection(cu).length / line.length
        frac = line.intersection(cu.intersection(mask_g).buffer(0.01)).length / line.length
        guard_open.append(round(frac, 3))
        if on_cu < 0.98:
            errors.append(f"guard track {g['net']} at {fmt(line.bounds)}: copper of {g['net']} under "
                          f"{on_cu:.0%} of it only")
        elif frac < 0.98:
            errors.append(f"guard track {g['net']} at {fmt(line.bounds)}: mask open over {frac:.0%} of it only")
    for m in mask_shared:
        errors.append(f"solder-mask opening exposes copper of two nets: {m}")

    # silkscreen on exposed copper (silk & mask opening & TOP copper), per pad.  The maker clips silk
    # from openings, so this is about what the drawing shows, not about the board.
    silk_on_pads = []
    if "Gerber_TopSilkscreenLayer.GTO" in names:
        silk = shift(gerber_geometry(read("Gerber_TopSilkscreenLayer.GTO"), "GTO"))
        top_cu = unary_union(layers["TOP"])
        hit = silk.intersection(mask_g).intersection(top_cu)
        for part in getattr(hit, "geoms", [hit]):
            if part.is_empty or part.area < 0.005:
                continue
            c = part.centroid
            pad = min(geo["pads"], key=lambda p: Point((p["rect"][0] + p["rect"][2]) / 2,
                                                         (p["rect"][1] + p["rect"][3]) / 2).distance(c))
            silk_on_pads.append(f"{pad['ref']}.{pad['n']} ({c.x:.2f}, {c.y:.2f}) {part.area:.3f} mm2")
    return {"gerber": str(zpath), "pieces": {t: len(v) for t, v in layers.items()}, "platedHoles": len(holes),
            "vias": n_via, "viaInSmdPad": via_in_pad, "thermalViasInExposedPads": thermal_vias,
            "plannedVias": {"found": planned_ok, "planned": len(geo.get("plannedVias", []))},
            "pads": len(pad_node), "nets": len(by_net), "shorts": len(shorts), "opens": len(opens),
            "sensitive": sens, "guardedLineGap": leak,
            "relayDriveGap_mm": relay, "guardMaskOpen": guard_open, "maskShared": mask_shared,
            "bandPads": band_pads, "mcuSignalInAnalogCore_mm2": in_core, "silkOnExposedCopper": silk_on_pads,
            "errors": errors}


def main() -> int:
    args = sys.argv[1:]
    gerber = None
    if "--gerber" in args:
        i = args.index("--gerber")
        if i + 1 >= len(args):
            raise SystemExit("--gerber needs a path")
        gerber = Path(args[i + 1]).expanduser()
        del args[i:i + 2]
    bad_args = [a for a in args if a not in ("silk", "copper")]
    if bad_args:
        raise SystemExit(f"unknown argument {bad_args}; use silk, copper, --gerber PATH")
    what = args or ["silk", "copper"]
    geo = json.loads((BUILD / "pcb_pads.json").read_text())
    rep, bad = {}, 0
    if "silk" in what:
        rep["silk"] = check_silk(geo)
        r = rep["silk"]
        print(f"silk: {r['texts']} texts, hidden {r['hidden']}, text boxes up to {r['maxGrowthOverPlan_mm']} mm "
              f"larger than planned, {len(r['errors'])} problems; checked against {r['vias']} vias "
              f"({r['viasFrom']}), texts on a via (no other place): {r['textsOnVias'] or 'none'}")
        for e in r["errors"][:40]:
            print("  SILK:", e)
        bad += len(r["errors"])
    if "copper" in what:
        rep["copper"] = check_copper(geo, gerber)
        r = rep["copper"]
        print(f"copper ({r['gerber']}): {r['pads']} pads on {r['nets']} nets, {r['platedHoles']} plated holes "
              f"({r['vias']} vias), copper pieces {r['pieces']}: {r['shorts']} shorts, {r['opens']} opens")
        print(f"  hand-placed vias found on their nets: {r['plannedVias']['found']} of {r['plannedVias']['planned']}; "
              f"plated holes in SMD pads: {len(r['viaInSmdPad'])}")
        for t in r["thermalViasInExposedPads"]:
            print(f"  thermal vias in exposed pad {t.split(' at ')[0]}: {t.count('(') - 1}")
        for net, v in r["guardedLineGap"].items():
            print(f"  {net:<8} guarded by {v['guard']}: closest other copper on TOP {v['closest_mm']} mm ({v['closestNet']})")
        for net, s in r["sensitive"].items():
            print(f"  {net:<8} layers {','.join(s['layers'])}  plated holes {s['platedHoles']}  copper {s['area_mm2']} mm2")
        if r["relayDriveGap_mm"]:
            print("  relay drive on TOP, closest gap to a sensitive net (mm):", r["relayDriveGap_mm"])
        if r["guardMaskOpen"]:
            print("  guard tracks, copper with open solder mask (fraction of length):", r["guardMaskOpen"])
        if r["mcuSignalInAnalogCore_mm2"]:
            print("  MCU signal copper inside the analog core (mm2):", r["mcuSignalInAnalogCore_mm2"])
        if r["bandPads"]:
            print("  pads allowed in the isolation band:", ", ".join(r["bandPads"]))
        by_part: dict[str, int] = {}
        for x in r["silkOnExposedCopper"]:
            by_part[x.split(".")[0]] = by_part.get(x.split(".")[0], 0) + 1
        print(f"  silk on exposed copper (the maker removes silk from pad openings): {len(r['silkOnExposedCopper'])}",
              by_part)
        for e in r["errors"][:60]:
            print("  COPPER:", e)
        bad += len(r["errors"])
    (BUILD / "check_pcb.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print("check_pcb:", "OK" if not bad else f"{bad} problems", "(build/check_pcb.json)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
