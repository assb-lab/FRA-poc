#!/usr/bin/env python3
"""FRA-10M rev0.1 PCB plan: floorplan, hand placement of the ICs / relays / connectors, automatic
placement of the passives, test pads and silkscreen (EasyEDA Pro, 4 layers, all parts on TOP).

    python3 scripts/gen_pcb.py            # needs build/pcb_geom.json (05_probe_pcb.js)
    python3 scripts/gen_pcb.py --silk build/board_vias.json
                                          # after routing: silkscreen again, clear of every via
                                          # on the board (eeda.py pcb-silk, js/13_silk_pcb.js)

Reads  design.py (netlist) and build/pcb_geom.json (footprint geometry probed from the PCB)
Writes build/pcb_plan.json       placements, USB-C guard copper, outline, Inner1 ground plane,
                                 keep-outs, test pads, holes, silkscreen (designators, labels)
       build/pcb_place.svg       placement preview
       build/06_build_pcb.gen.js PLAN + scripts/js/06_build_pcb.js
       build/pcb_pads.json       geometry for check_pcb.py
With --silk only the silkscreen part of pcb_plan.json / pcb_pads.json and the preview change.

Floorplan (board 100 x 100 mm, origin bottom-left, Y up).  Stack-up: TOP signal / Inner1 solid GND
plane / Inner2 signal + power / BOTTOM signal; every part on TOP (single-sided assembly).
  * Top edge: the four BNCs.  EXC OUT and TRIG on the left, E MON and I MON on the right.
  * Bottom edge: USB-C (data only) under the MCU on the left, the 12 V DC jack under the power
    supply on the right.  The USB-C stays at 0 deg (see usb_guard).
  * Left half: the excitation chain - AD9954 and its LC reconstruction filter in the middle, the LF
    DAC, the HF/LF select relay, the two /10 attenuator relays, the output buffer and the mute relay
    going up to EXC OUT.
  * Right half: the E and I front ends side by side under their BNCs (range relay, clamp, OPA810,
    THS4541, anti-alias filter), feeding the ADC3662 below them; the ADS131M02 next to it.
  * Middle: the 25 MHz clock (XO, LMK1C1104 fan-out, /2 and LVDS driver) between the DDS and the
    ADC, the relay drivers / I2C expander between the two relay groups.
  * RESERVED areas keep the other sheets' passives out of the analog front ends and the DDS
    output filter.  Designators and labels go where they cover no pad, no part and no other text.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design as D  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
JS = Path(__file__).resolve().parent / "js"

MM = 39.37007874          # mil per mm
W = H = 100.0             # board size (mm)
EDGE = 0.6                # parts keep this far from the board edge (connectors excepted)
CLR = 0.5                 # minimum gap between body boxes
HALO = 1.0                # extra room kept around multi-pin parts (escape routing)
HOLE_D = 3.2              # M3 mounting holes (NPTH)
HOLE_KEEP = 3.6           # keep-out radius around a mounting hole
HOLES = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]
TP_D = 1.6                # test pad diameter
W_ZONE = 0.6              # cost per mm outside the sheet zone
GND_TP = (50.0, 4.0)      # where the GND test pad goes (next to the power entry)

MIN_CLR = 6.5 / MM        # copper clearance rule (6.5 mil = 0.165 mm)
VIA_D, VIA_H = 24 / MM, 12 / MM   # hand-placed vias: the router's size (0.61 / 0.30 mm)
L_TOP, L_IN2 = 1, 16      # copper layers used by the hand routing (Inner1 is the ground plane)
USB_REF = "J2"            # the USB-C receptacle (TYPE-C-31-M-12)

# (x, y, rotation) in mm / degrees (CCW).  Rotation conventions are checked by 06_build_pcb.js.
BNC_Y = 91.4              # BNC origin (centre pin): rotated 180 deg, the square housing (13.6 mm,
                          # pads on an 8.1 mm square) ends 8.4 mm above the pin, flush with the top
                          # edge; the barrel overhangs (library body box, check the 3D view)
FIXED: dict[str, tuple[float, float, int]] = {
    # top edge: BNCs (barrel up, out of the board)
    "J4": (14.0, BNC_Y, 180),          # EXC OUT
    "J7": (38.0, BNC_Y, 180),          # TRIG
    "J5": (62.0, BNC_Y, 180),          # E MON
    "J6": (86.0, BNC_Y, 180),          # I MON
    # E / I front ends: range relay (contacts facing the BNC), OPA810 buffer, THS4541 (outputs toward the ADC)
    "K5": (62.0, 79.0, 0),
    "U21": (61.5, 70.5, 0),
    "U22": (62.5, 58.0, 0),
    "K6": (86.0, 79.0, 0),
    "U23": (86.5, 70.5, 0),
    "U24": (85.5, 58.0, 180),
    # HF ADC between the two front ends: inputs E (west) / I (east), clock and VCM / VREF north,
    # LVDS lanes south to the receiver; the clock fan-out sits right above it
    "U25": (74.0, 47.5, 180),
    "U13": (74.0, 61.5, 90),
    "Y1": (74.0, 68.5, 0),
    "U6": (74.0, 74.0, 0),
    "U26": (74.0, 37.5, 180),           # LVDS receiver: inputs north, 3.3 V outputs south (to the MCU)
    "U14": (83.0, 49.0, 0),             # /2 for DCLKIN
    "U15": (83.0, 43.5, 0),             # DCLKIN LVDS driver
    "U27": (64.0, 40.0, 0),             # SPI level shifter: 3.3 V side west, 1.8 V side east
    "U7": (83.0, 37.0, 0),              # 1V8_ADC LDO
    "U28": (92.0, 40.0, 180),           # ADS131M02: analog inputs north
    # excitation: DDS + LC filter + diff amp, then select / attenuators / buffer / mute up to EXC OUT
    "U16": (15.0, 41.0, 0),
    "U17": (33.0, 45.5, 0),
    "U8": (24.0, 32.0, 0),              # 1V8_DDS LDO
    "K2": (9.5, 58.5, 0),
    "K1": (22.5, 58.5, 0),
    "K3": (9.5, 69.5, 0),
    "K4": (9.5, 80.5, 0),
    "U20": (20.5, 76.0, 0),
    "U19": (22.0, 67.5, 0),
    "U18": (28.0, 67.5, 0),
    # relay drivers, I2C expander, mute gate, TRIG
    "U30": (40.0, 63.0, 0),
    "U29": (40.0, 74.5, 0),
    "U31": (30.0, 79.0, 0),
    # MCU (rotated: USB / QSPI south, ADC lanes east, SPI north)
    "U10": (24.0, 19.0, 180),
    "U11": (35.0, 12.5, 90),
    "J2": (20.0, 5.23, 0),             # USB-C, opening flush with the bottom edge (see usb_guard)
    "J3": (4.2, 14.5, 90),             # SWD header
    "SW1": (4.5, 25.0, 90),
    "SW2": (4.5, 33.0, 90),
    # power: DC jack bottom right, bucks, analog rails
    "J1": (88.0, 10.4, 90),
    "U1": (72.0, 12.0, 0),
    "U2": (56.0, 12.0, 0),
    "U3": (62.0, 27.0, 0),
    "U4": (70.0, 29.0, 0),
    "U5": (78.0, 29.0, 0),
}
EDGE_PARTS = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "SW1", "SW2"}
# 3D models for parts whose library device has none (06_build_pcb.js links them)
MODEL3D: dict[str, str] = {}

ZONES = {  # soft placement zones per schematic sheet (x0, y0, x1, y1)
    "POWER_IN": (46, 0, 100, 22),
    "POWER_ANA": (54, 20, 100, 34),
    "MCU": (0, 0, 46, 30),
    "CLOCK": (66, 54, 82, 76),
    "DDS": (2, 30, 40, 54),
    "EXC_OUT": (2, 52, 34, 86),
    "E_AFE": (52, 54, 70, 86),
    "I_AFE": (78, 52, 99, 86),
    "HS_ADC": (56, 32, 88, 54),
    "LS_ADC": (84, 30, 100, 46),
    "CONTROL": (28, 54, 52, 86),
}
# Hard limits for the greedy placement: (area, sheets allowed in it)
RESERVED = [
    ((54.0, 62.0, 69.0, 86.0), {"E_AFE"}),       # E front end (relay, clamp, buffer)
    ((79.0, 62.0, 98.0, 86.0), {"I_AFE"}),       # I front end
    ((9.0, 34.0, 32.0, 49.0), {"DDS"}),          # DDS + reconstruction filter
]

# nets whose parts are placed before everything else (switch nodes, references, PLL loop filter):
# they get the spots right at their pins
FIRST_NETS = {"SW5", "SW3", "BST5", "BST3", "VREG_LX", "C1P", "C1N", "CP_N", "ADC_VREF", "DAC_VREF",
              "ADS_CAP", "DDS_DACBP", "DDS_RSET", "DDS_LF", "FB5", "FB3", "FBP4", "FBN4", "FBN15"}

SILK_SIZES = (1.0, 0.8)       # text height (mm): JLCPCB asks >= 0.8 mm, recommends 1.0 mm
SILK_LINE = {1.0: 0.18, 0.8: 0.15, 1.6: 0.25}   # stroke (mm), >= 0.15 mm
CHAR_W = 0.62                 # character advance / text height of EasyEDA's default font
TEXT_H = 1.1                  # text box height / text height (checked by check_pcb.py silk)
SILK_PAD_GAP = 0.15           # text keeps this far from pads (copper exposed)
SILK_EDGE = 0.4               # and from the board edge

USB_SIDE: set[str] = set()    # no isolated USB side on this board
ISOLATORS: set[str] = set()
GROUNDS = set(D.GROUND_NETS)
RAILS = set(D.POWER_NETS) - GROUNDS


def rot(x: float, y: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    c, s = round(math.cos(a), 9), round(math.sin(a), 9)
    return x * c - y * s, x * s + y * c


def rot_box(b, deg):
    pts = [rot(x, y, deg) for x in (b[0], b[2]) for y in (b[1], b[3])]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def overlap(a, b, gap=0.0) -> bool:
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def pt_seg(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def seg_cross(a, b, c, d) -> bool:
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    return (o1 * o2 < 0) and (o3 * o4 < 0)


def seg_seg(a, b, c, d) -> float:
    if seg_cross(a, b, c, d):
        return 0.0
    return min(pt_seg(*a, *c, *d), pt_seg(*b, *c, *d), pt_seg(*c, *a, *b), pt_seg(*d, *a, *b))


def seg_rect(a, b, r) -> float:
    """Distance between segment a-b and the axis-aligned rectangle r (0 when they touch)."""
    inside = lambda p: r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3]  # noqa: E731
    if inside(a) or inside(b):
        return 0.0
    corners = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    edges = list(zip(corners, corners[1:] + corners[:1]))
    if any(seg_cross(a, b, c, d) for c, d in edges):
        return 0.0
    return min(seg_seg(a, b, c, d) for c, d in edges)


class Fp:
    """Footprint geometry relative to the component origin at rotation 0 (mm)."""

    def __init__(self, probe: dict):
        ox, oy, r = probe["x"], probe["y"], probe["rot"] or 0
        self.fp = probe["fp"]
        self.pads = []
        self.padsz = {}
        # drilled = a MULTI-layer pad with a hole.  An SMD pad can carry a hole size in the library
        # footprint (J1's power pads do) without being drilled: EasyEDA exports no drill for it.
        self.tht = {str(p["n"]) for p in probe["pads"] if p.get("hole") and p.get("layer", 12) == 12}
        for p in probe["pads"]:
            x, y = rot(p["x"] - ox, p["y"] - oy, -r)
            self.pads.append((p["n"], x / MM, y / MM, p["net"] or ""))
            shape = p.get("pad") or ["RECT", 0, 0]
            if shape[0] == "POLYGON":       # polygon source in mil: take its bounding box
                xs = [v for v in shape[1] if not isinstance(v, str)][0::2]
                ys = [v for v in shape[1] if not isinstance(v, str)][1::2]
                w, h = (max(xs) - min(xs)) / MM, (max(ys) - min(ys)) / MM
            else:
                w, h = float(shape[1]) / MM, float(shape[2]) / MM
            # pad sizes are given in the pad's own frame; turn them into the footprint frame
            if p.get("rot") is not None and round((p["rot"] - r) % 180) == 90:
                w, h = h, w
            self.padsz[str(p["n"])] = (w, h)
        bb = probe["bb"]
        b = ((bb["minX"] - ox) / MM, (bb["minY"] - oy) / MM, (bb["maxX"] - ox) / MM, (bb["maxY"] - oy) / MM)
        self.box = rot_box(b, -r)


def load_geometry() -> dict[str, Fp]:
    probe = json.loads((BUILD / "pcb_geom.json").read_text())
    return {c["des"]: Fp(c) for c in probe["comps"]}


class Placer:
    def __init__(self, geo: dict[str, Fp]):
        self.geo = geo
        self.comps = {c.ref: c for c in D.COMPS}
        self.order = [c.ref for c in D.COMPS]
        # pad nets come from design.py, not from the probe (the PCB may still hold the old netlist)
        for ref, f in geo.items():
            if ref in self.comps:
                pins = self.comps[ref].pins
                f.pads = [(n, x, y, pins.get(str(n), "") or "") for n, x, y, _ in f.pads]
        self.pos: dict[str, tuple[float, float, float]] = {}
        self.rects: dict[str, tuple[float, float, float, float]] = {}   # inflated boxes
        self.net_pads: dict[str, list[tuple[float, float, str]]] = {}  # net -> placed pad positions
        self.bucket: dict[tuple[int, int], set[str]] = {}
        self.net_total: dict[str, set] = {}
        for c in D.COMPS:
            for n_, net in c.pins.items():
                if net:
                    self.net_total.setdefault(net, set()).add((c.ref, n_))
        self.owner = self._owners()
        self.claimed: set[tuple[str, str]] = set()
        self.log: list[str] = []
        self.hand: list[str] = []

    # -- netlist helpers
    def multipin(self, ref: str) -> bool:
        return len([n for n in self.comps[ref].pins.values() if n]) > 3 if ref in self.comps else False

    def domain(self, ref: str) -> str:
        nets = {n for n in self.comps[ref].pins.values() if n}
        return "usb" if nets and nets <= USB_SIDE else "iso"

    def _owners(self) -> dict[str, dict[str, str]]:
        """Decoupling owner of each rail pin of a passive: the nearest multi-pin part (or power
        inductor: a buck's output capacitors belong to its inductor) of the same sheet on that rail,
        looking back in design order first, then forward (input capacitors come before their IC)."""
        own: dict[str, dict[str, str]] = {}
        comps = list(D.COMPS)
        is_owner = lambda c: (len([n for n in c.pins.values() if n]) > 3  # noqa: E731
                              or (c.ref.startswith("L") and c.lcsc != D.P["L_270N"]))
        for i, c in enumerate(comps):
            if is_owner(c) and not c.ref.startswith("L"):
                continue
            for n in {n for n in c.pins.values() if n in RAILS}:
                back = [ic for ic in reversed(comps[:i]) if is_owner(ic) and ic is not c]
                fwd = [ic for ic in comps[i + 1:] if is_owner(ic)]
                for ic in back + fwd:
                    if ic.sheet == c.sheet and n in ic.pins.values():
                        own.setdefault(c.ref, {})[n] = ic.ref
                        break
        return own

    def local(self, net) -> bool:
        """A short local net (feedback, switch node, filter node): pull its parts tight."""
        return net not in RAILS and net not in GROUNDS and len(self.net_total.get(net, ())) <= 3

    # -- geometry of a placed / candidate part
    def pads_at(self, ref, x, y, r):
        for n, px, py, net in self.geo[ref].pads:
            dx, dy = rot(px, py, r)
            yield n, x + dx, y + dy, net

    def pad_rects(self, ref):
        """(pad number, net, rect) of a placed part; pads are rotated in 90 degree steps only."""
        x, y, r = self.pos[ref]
        for n, px, py, net in self.pads_at(ref, x, y, r):
            w, h = self.geo[ref].padsz.get(str(n), (0.0, 0.0))
            if round(r) % 180 == 90:
                w, h = h, w
            yield str(n), net, (px - w / 2, py - h / 2, px + w / 2, py + h / 2)

    def box_at(self, ref, x, y, r, margin=0.0):
        b = rot_box(self.geo[ref].box, r)
        return (x + b[0] - margin, y + b[1] - margin, x + b[2] + margin, y + b[3] + margin)

    def margin(self, ref):
        return CLR / 2 + (HALO / 2 if self.multipin(ref) else 0.0)

    # -- occupancy
    def _keys(self, r):
        for i in range(int(r[0] // 5), int(r[2] // 5) + 1):
            for j in range(int(r[1] // 5), int(r[3] // 5) + 1):
                yield (i, j)

    def add_obstacle(self, name, rect):
        self.rects[name] = rect
        for k in self._keys(rect):
            self.bucket.setdefault(k, set()).add(name)

    def collides(self, rect, ignore=(), skip=None):
        """First obstacle overlapping rect.  skip=<ref>: a designator box, which may lie on copper
        (hand routing, guard rings) and next to its own part, but not on any part."""
        hit = set()
        for k in self._keys(rect):
            hit |= self.bucket.get(k, set())
        for name in sorted(hit):
            if name in ignore:
                continue
            if skip is not None and (name == skip or name.startswith(("PRE", "GUARD_"))):
                continue
            if overlap(rect, self.rects[name]):
                return name
        return None

    def inside_domain(self, ref, body, dom):
        edge = -0.6 if ref in EDGE_PARTS else EDGE   # connectors may sit flush / overhang slightly
        return not (body[0] < edge or body[1] < edge or body[2] > W - edge or body[3] > H - edge)

    def forbidden(self, ref, body) -> bool:
        """A part may not enter a RESERVED area of other sheets."""
        sheet = self.comps[ref].sheet if ref in self.comps else ""
        return any(sheet not in ok and overlap(body, area) for area, ok in RESERVED)

    def barrier_errors(self, ref, x, y, r):
        return []          # no isolation barrier on this board

    def place(self, ref, x, y, r):
        if ref in self.pos:
            raise SystemExit(f"{ref} placed twice")
        self.pos[ref] = (x, y, r)
        self.add_obstacle(ref, self.box_at(ref, x, y, r, self.margin(ref)))
        for n, px, py, net in self.pads_at(ref, x, y, r):
            if net:
                self.net_pads.setdefault(net, []).append((px, py, ref))

    def pin(self, ref, n):
        for n_, x, y, _ in self.pads_at(ref, *self.pos[ref]):
            if str(n_) == str(n):
                return x, y
        raise SystemExit(f"{ref} has no pad {n}")

    def net_of(self, ref, n) -> str:
        return self.comps[ref].pins.get(str(n), "") or ""

    # -- cost
    def targets(self, ref, net):
        own = self.owner.get(ref, {}).get(net)
        if own and own in self.pos:
            pts = [(px, py) for px, py, rr in self.net_pads.get(net, []) if rr == own]
            free = [p for p in pts if (own, f"{p[0]:.3f},{p[1]:.3f}") not in self.claimed]
            return (free or pts), 3.0
        pts = [(px, py) for px, py, rr in self.net_pads.get(net, []) if rr != ref]
        if net in RAILS:
            return pts, 0.3
        if self.local(net):
            return pts, 3.0
        return pts, (1.0 if len(pts) <= 6 else 0.5)

    def cost_fn(self, ref):
        terms = []
        for n, px, py, net in self.geo[ref].pads:
            if not net or net in GROUNDS:
                continue
            pts, w = self.targets(ref, net)
            if pts:
                terms.append((px, py, pts, w))
        zone = ZONES.get(self.comps[ref].sheet) if ref in self.comps else None
        return terms, zone

    def evaluate(self, ref, terms, zone, x, y, r):
        c = 0.0
        for px, py, pts, w in terms:
            dx, dy = rot(px, py, r)
            ax, ay = x + dx, y + dy
            c += w * min(math.hypot(ax - tx, ay - ty) for tx, ty in pts)
        if zone:
            ox = max(zone[0] - x, 0, x - zone[2])
            oy = max(zone[1] - y, 0, y - zone[3])
            c += W_ZONE * (ox + oy)
        return c + (0.02 if r in (180, 270) else 0.0)

    def auto_place(self, ref, dom=None):
        dom = dom or self.domain(ref)
        terms, zone = self.cost_fn(ref)
        # search around the strong pulls (owner pins, local nets, signals); a rail spread over the
        # board would move the search centre away from them, and the first ring with any free spot wins
        strong = [t for t in terms if t[3] >= 1.0] or terms
        if strong:
            terms_c = strong
            sw = sum(t[3] * len(t[2]) for t in terms_c)
            cx = sum(t[3] * sum(p[0] for p in t[2]) for t in terms_c) / sw
            cy = sum(t[3] * sum(p[1] for p in t[2]) for t in terms_c) / sw
        elif zone:
            cx, cy = (zone[0] + zone[2]) / 2, (zone[1] + zone[3]) / 2
        else:
            cx, cy = W / 2, H / 2
        m = self.margin(ref)
        rots = (0, 90, 180, 270)
        for half, pitch in ((7.0, 0.25), (15.0, 0.5), (60.0, 1.0)):
            cands = []
            n = int(half / pitch)
            for i in range(-n, n + 1):
                x = round((cx + i * pitch) / 0.05) * 0.05
                for j in range(-n, n + 1):
                    y = round((cy + j * pitch) / 0.05) * 0.05
                    for r in rots:
                        cands.append((self.evaluate(ref, terms, zone, x, y, r), x, y, r))
            cands.sort()
            for c, x, y, r in cands:
                body = self.box_at(ref, x, y, r)
                if not self.inside_domain(ref, body, dom) or self.forbidden(ref, body):
                    continue
                if self.collides(self.box_at(ref, x, y, r, m)):
                    continue
                label = self.label_room(ref, self.box_at(ref, x, y, r))
                if label is None:
                    continue
                self.place(ref, x, y, r)
                self.add_obstacle(f"LBL_{ref}", label)
                for n_, px, py, net in self.geo[ref].pads:
                    own = self.owner.get(ref, {}).get(net)
                    if own:
                        pts, _ = self.targets(ref, net)
                        ax, ay = (x + rot(px, py, r)[0], y + rot(px, py, r)[1])
                        best = min(pts, key=lambda p: math.hypot(p[0] - ax, p[1] - ay))
                        self.claimed.add((own, f"{best[0]:.3f},{best[1]:.3f}"))
                return c
        raise SystemExit(f"no room for {ref}")

    def label_room(self, ref, body):
        """Room for the designator next to a part (1.0 mm text, any side); None if there is none.
        Reserved when the part is placed, so the parts placed later leave it free."""
        cx, cy = (body[0] + body[2]) / 2, (body[1] + body[3]) / 2
        n = len(ref)
        for rr in (0, 90):
            w, h = CHAR_W * n + 0.15 + 0.1, TEXT_H + 0.1
            if rr:
                w, h = h, w
            for side in ("top", "bottom", "right", "left"):
                for sl in (0.0, -0.8, 0.8):
                    if side == "top":
                        x, y = cx + sl, body[3] + 0.15 + h / 2
                    elif side == "bottom":
                        x, y = cx + sl, body[1] - 0.15 - h / 2
                    elif side == "right":
                        x, y = body[2] + 0.15 + w / 2, cy + sl
                    else:
                        x, y = body[0] - 0.15 - w / 2, cy + sl
                    r = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                    if r[0] < SILK_EDGE or r[1] < SILK_EDGE or r[2] > W - SILK_EDGE or r[3] > H - SILK_EDGE:
                        continue
                    if not self.collides(r, skip=ref):
                        return r
        return None

    def place_fixed(self):
        for i, (hx, hy) in enumerate(HOLES):
            self.add_obstacle(f"HOLE{i + 1}", (hx - HOLE_KEEP, hy - HOLE_KEEP, hx + HOLE_KEEP, hy + HOLE_KEEP))
        for ref, (x, y, r) in FIXED.items():
            if r is None:
                r = next((rr for rr in (0, 90, 180, 270) if not self.barrier_errors(ref, x, y, rr)), None)
                if r is None:
                    raise SystemExit(f"no rotation puts {ref} across the isolation barrier")
            if ref in ISOLATORS and self.barrier_errors(ref, x, y, r):
                raise SystemExit(f"{ref}: pads on the wrong side of the barrier: {self.barrier_errors(ref, x, y, r)}")
            self.place_hand(ref, x, y, r)
            dom = "fixed" if ref in ISOLATORS else self.domain(ref)
            if dom != "fixed" and not self.inside_domain(ref, self.box_at(ref, x, y, r), dom):
                self.log.append(f"WARN fixed {ref} outside its {dom} area")

    def place_hand(self, ref, x, y, r):
        """Hand-placed parts: their outlines (footprint silk + pads) may not overlap, and no pad may
        come closer than the clearance rule to a pad of another net.  Either is a hard error."""
        self.place(ref, x, y, r)
        body = self.box_at(ref, x, y, r)
        mine = list(self.pad_rects(ref))
        for other in self.hand:
            ob = self.box_at(other, *self.pos[other])
            if overlap(body, ob, -0.02):
                raise SystemExit(f"hand-placed {ref} {tuple(round(v, 2) for v in body)} overlaps "
                                 f"{other} {tuple(round(v, 2) for v in ob)}")
            if not overlap(body, ob, 1.0):
                continue
            for n1, net1, r1 in mine:
                for n2, net2, r2 in self.pad_rects(other):
                    if overlap(r1, r2, MIN_CLR) and not (net1 and net1 == net2):
                        raise SystemExit(f"hand-placed {ref}.{n1} ({net1}) too close to {other}.{n2} ({net2})")
        self.hand.append(ref)

    def place_rest(self):
        todo = [r for r in self.order if r not in self.pos]
        while todo:
            def score(ref):
                s = 0
                for net in {n for n in self.comps[ref].pins.values() if n and n not in GROUNDS}:
                    if net in self.net_pads:
                        own = self.owner.get(ref, {}).get(net)
                        s += 3 if (own and own in self.pos) else (
                            3 if self.local(net) else (1 if net not in RAILS else 0.2))
                        s += 10 if net in FIRST_NETS else 0
                return s
            ref = max(todo, key=lambda r: (score(r), -self.order.index(r)))
            self.auto_place(ref)
            todo.remove(ref)

    # -- test pads (virtual one-pad parts)
    def place_test_pads(self):
        tps = []
        for i, net in enumerate(D.TEST_PADS):
            name = f"TP{i + 1}"
            self.geo[name] = type("TpFp", (), {})()
            self.geo[name].pads = [("1", 0.0, 0.0, net)]
            self.geo[name].padsz = {"1": (TP_D, TP_D)}
            self.geo[name].tht = set()
            self.geo[name].box = (-TP_D / 2 - 0.2, -TP_D / 2 - 0.2, TP_D / 2 + 0.2, TP_D / 2 + 0.2)
            pts = [(px, py) for px, py, rr in self.net_pads.get(net, [])]
            terms = [(0.0, 0.0, pts, 1.0)] if net not in GROUNDS else []
            cx, cy = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else (W / 2, H / 2)
            if net == "GND":
                cx, cy = GND_TP
            best = None
            for half, pitch in ((10.0, 0.5), (40.0, 1.0)):
                n = int(half / pitch)
                cands = sorted(
                    (self.evaluate(name, terms, None, cx + i_ * pitch, cy + j_ * pitch, 0), cx + i_ * pitch, cy + j_ * pitch)
                    for i_ in range(-n, n + 1) for j_ in range(-n, n + 1))
                for c, x, y in cands:
                    body = self.box_at(name, x, y, 0)
                    if not self.inside_domain(name, body, "iso"):
                        continue
                    # keep test pads (probe contact) out of the front ends and the DDS filter
                    if any(overlap(body, area) for area, _ in RESERVED):
                        continue
                    # room for the net label above the pad
                    if self.collides(self.box_at(name, x, y, 0, CLR / 2)) or \
                            self.collides((x - 1.6, y + TP_D / 2, x + 1.6, y + TP_D / 2 + 1.4)):
                        continue
                    best = (x, y)
                    break
                if best:
                    break
            if not best:
                raise SystemExit(f"no room for test pad {net}")
            self.place(name, best[0], best[1], 0)
            tps.append({"name": name, "net": net, "x": best[0], "y": best[1]})
        return tps


class Pre:
    """Hand-routed copper (mm): locked tracks and vias the router keeps, and no-pour areas."""

    def __init__(self):
        self.lines: list[dict] = []
        self.vias: list[tuple[str, float, float]] = []
        self.nopour: list[list[tuple[float, float]]] = []
        self.complete: set[str] = set()     # cell lines: routed completely by hand, TOP only (checked)
        self.done: set[str] = set()         # other nets routed completely by hand (checked)
        self.guards: list[tuple[str, list[tuple[float, float]]]] = []   # (net, track): solder mask opened
        self.guarded: dict[str, str] = {}   # net -> its guard net (check_pcb: no other copper close by)
        self.nowires: list[list[tuple[float, float]]] = []   # TOP: no tracks (other nets) and no pour

    def via(self, net, x, y):
        self.vias.append((net, round(x, 4), round(y, 4)))

    def add(self, net, w, pts, layer=L_TOP):
        out = []
        for x, y in pts:      # EasyEDA refuses zero-length segments: drop repeated points
            q = (round(x, 4), round(y, 4))
            if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 1e-3:
                out.append(q)
        if len(out) < 2:
            raise SystemExit(f"{net}: hand-routed track of zero length at {pts[0]}")
        self.lines.append({"net": net, "w": w, "pts": out, "layer": layer})

    def segments(self):
        for ln in self.lines:
            for a, b in zip(ln["pts"], ln["pts"][1:]):
                yield ln["net"], ln["w"], a, b, ln["layer"]


def check_preroutes(p: Placer, pre: Pre) -> list[str]:
    """Hand-routed copper vs every pad and vs each other: clearance >= MIN_CLR to anything of
    another net (pads without a net count as their own net) on the same layer (SMD pads are on TOP,
    through-hole pads and vias on every layer), and each net in pre.complete / pre.done must
    connect all of its pads into one piece.  Returns the problems found."""
    bad = []
    pads = []
    for ref in p.pos:
        tht = p.geo[ref].tht if ref in p.geo else set()
        for n, net, r in p.pad_rects(ref):
            pads.append((net or f"NC:{ref}.{n}", f"{ref}.{n}", r, n in tht))
    segs = list(pre.segments())
    rv = VIA_D / 2
    for net, w, a, b, layer in segs:
        box = (min(a[0], b[0]) - 2, min(a[1], b[1]) - 2, max(a[0], b[0]) + 2, max(a[1], b[1]) + 2)
        for pnet, name, r, tht in pads:
            if pnet == net or not overlap(box, r) or (layer != L_TOP and not tht):
                continue
            d = seg_rect(a, b, r) - w / 2
            if d < MIN_CLR - 1e-6:
                bad.append(f"{net} track {a}-{b} (layer {layer}) is {d:.3f} mm from {name} ({pnet})")
    for vnet, x, y in pre.vias:
        for pnet, name, r, tht in pads:
            if pnet == vnet or not overlap((x - 2, y - 2, x + 2, y + 2), r):
                continue
            d = seg_rect((x, y), (x, y), r) - rv
            if d < MIN_CLR - 1e-6:
                bad.append(f"{vnet} via ({x}, {y}) is {d:.3f} mm from {name} ({pnet})")
        for net, w, a, b, layer in segs:
            if net != vnet:
                d = pt_seg(x, y, *a, *b) - rv - w / 2
                if d < MIN_CLR - 1e-6:
                    bad.append(f"{vnet} via ({x}, {y}) is {d:.3f} mm from {net} {a}-{b}")
    for i, (n1, x1, y1) in enumerate(pre.vias):
        for n2, x2, y2 in pre.vias[i + 1:]:
            if math.hypot(x1 - x2, y1 - y2) - 2 * rv < (MIN_CLR if n1 != n2 else 0.2) - 1e-6:
                bad.append(f"vias {n1} ({x1}, {y1}) and {n2} ({x2}, {y2}) too close")
    for i, (n1, w1, a1, b1, l1) in enumerate(segs):
        for n2, w2, a2, b2, l2 in segs[i + 1:]:
            if n1 == n2 or l1 != l2:
                continue
            d = seg_seg(a1, b1, a2, b2) - w1 / 2 - w2 / 2
            if d < MIN_CLR - 1e-6:
                bad.append(f"{n1} {a1}-{b1} is {d:.3f} mm from {n2} {a2}-{b2} (layer {l1})")
    # completeness: union-find over the pads, segments and vias of each hand-routed net
    for net in sorted(pre.complete | pre.done):
        items = [("pad", name, (r, tht)) for pnet, name, r, tht in pads if pnet == net]
        items += [("seg", (a, b, w), l) for n, w, a, b, l in segs if n == net]
        items += [("via", (x, y), None) for n, x, y in pre.vias if n == net]
        parent = list(range(len(items)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def touch(x, y):
            kinds = {x[0], y[0]}
            if kinds == {"pad"}:
                return False
            if kinds == {"seg"}:
                (a, b, w), (c, d, v) = x[1], y[1]
                return x[2] == y[2] and seg_seg(a, b, c, d) <= (w + v) / 2
            if kinds == {"via"}:
                return math.hypot(x[1][0] - y[1][0], x[1][1] - y[1][1]) <= 2 * rv
            if kinds == {"seg", "pad"}:
                s_, q = (x, y) if x[0] == "seg" else (y, x)
                (a, b, w), (r, tht) = s_[1], q[2]
                return (s_[2] == L_TOP or tht) and seg_rect(a, b, r) <= w / 2
            if kinds == {"seg", "via"}:
                s_, v = (x, y) if x[0] == "seg" else (y, x)
                a, b, w = s_[1]
                return pt_seg(*v[1], *a, *b) <= w / 2 + rv
            v, q = (x, y) if x[0] == "via" else (y, x)            # via and pad
            return seg_rect(v[1], v[1], q[2][0]) <= rv

        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                if touch(items[i], items[j]):
                    parent[find(i)] = find(j)
        groups = {}
        for i, it in enumerate(items):
            groups.setdefault(find(i), []).append(it[1] if it[0] == "pad" else it[0])
        if len(groups) != 1:
            bad.append(f"{net}: hand routing is in {len(groups)} pieces: "
                       + " | ".join(",".join(str(x) for x in g if x not in ("seg", "via")) or "track"
                                    for g in groups.values()))
    return bad


def text_wh(text: str, s: float, r: int) -> tuple[float, float]:
    w, h = CHAR_W * s * len(text) + 0.15 * s, TEXT_H * s
    return (h, w) if r % 180 == 90 else (w, h)


def rect_dist(a, b) -> float:
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)


class Grid:
    def __init__(self, cell=2.0):
        self.cell, self.items, self.idx = cell, [], {}

    def keys(self, r):
        c = self.cell
        for i in range(int(r[0] // c), int(r[2] // c) + 1):
            for j in range(int(r[1] // c), int(r[3] // c) + 1):
                yield i, j

    def add(self, r, tag):
        k = len(self.items)
        self.items.append((r, tag))
        for key in self.keys(r):
            self.idx.setdefault(key, []).append(k)

    def near(self, r):
        seen = set()
        for key in self.keys(r):
            for k in self.idx.get(key, ()):
                if k not in seen:
                    seen.add(k)
                    yield self.items[k]




def place_silk(p: Placer, tps: list[dict], vias=()):
    """Designators and labels on TOP silk where they cover no pad, no via, no part body and no other
    text.  vias: (net, x, y) or (net, x, y, diameter), mm; before routing the hand-placed ones, after
    routing every via on the board (--silk).

    Each text tries positions on the four sides of its part (gap 0.1-1.2 mm, sliding along the
    side, horizontal or vertical, 1.0 mm then 0.8 mm high) and takes the cheapest free one, most
    constrained parts first.  A position closer to another part's body than to its own is not
    used (the label would name the wrong part).  A text without a free position tries a wider
    search; if that fails too, it takes the place that covers the fewest vias (vias are tented: the
    ink over the hole is lost, the rest of the text stays readable) and is marked "overVias".  Texts
    with no place at all are hidden (they stay on the assembly drawing)."""
    pads, bodies, vgrid = Grid(), Grid(), Grid()
    for ref in p.pos:
        for n, net, r in p.pad_rects(ref):
            pads.add((r[0] - SILK_PAD_GAP, r[1] - SILK_PAD_GAP, r[2] + SILK_PAD_GAP, r[3] + SILK_PAD_GAP), ref)
        if not ref.startswith("TP"):
            bodies.add(p.box_at(ref, *p.pos[ref]), ref)
    for hx, hy in HOLES:
        k = HOLE_D / 2 + 0.4
        pads.add((hx - k, hy - k, hx + k, hy + k), "HOLE")
    for v in vias:
        vx, vy = v[1], v[2]
        k = (v[3] if len(v) > 3 else VIA_D) / 2 + SILK_PAD_GAP
        vgrid.add((vx - k, vy - k, vx + k, vy + k), "VIA")
    texts = Grid()

    def free(r, own, via_ok=False):
        if r[0] < SILK_EDGE or r[1] < SILK_EDGE or r[2] > W - SILK_EDGE or r[3] > H - SILK_EDGE:
            return False
        if any(overlap(r, q) for q, _ in pads.near(r)):
            return False
        if not via_ok and any(overlap(r, q) for q, _ in vgrid.near(r)):
            return False
        if any(overlap(r, q) for q, _ in bodies.near(r)):
            return False
        if any(overlap(r, q, 0.15) for q, _ in texts.near(r)):
            return False
        if own is not None:
            d_own = rect_dist(r, own[0])
            probe = (r[0] - 1.5, r[1] - 1.5, r[2] + 1.5, r[3] + 1.5)
            for q, tag in bodies.near(probe):
                if tag != own[1] and rect_dist(r, q) + 0.2 < d_own:
                    return False
        return True

    def candidates(box, text, sizes, far=False):
        """far: the wider search for a text that found no place in the normal one."""
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        gaps = (0.1, 0.35, 0.7, 1.2, 1.8) + ((0.5, 1.0, 1.5, 2.2, 2.6) if far else ())
        slides = (0.0, -0.4, 0.4, -0.8, 0.8, -1.5, 1.5, -2.5, 2.5, -3.5, 3.5) + (
            (-0.2, 0.2, -0.6, 0.6, -1.1, 1.1, -2.0, 2.0, -3.0, 3.0, -4.5, 4.5) if far else ())
        out = []
        for si, s in enumerate(sizes):
            for rr in (0, 90):
                w, h = text_wh(text, s, rr)
                for gap in gaps:
                    for side, pen in (("top", 0.0), ("right", 0.15), ("bottom", 0.25), ("left", 0.35)):
                        for sl in slides:
                            if side == "top":
                                x, y = cx + sl, box[3] + gap + h / 2
                            elif side == "bottom":
                                x, y = cx + sl, box[1] - gap - h / 2
                            elif side == "right":
                                x, y = box[2] + gap + w / 2, cy + sl
                            else:
                                x, y = box[0] - gap - w / 2, cy + sl
                            cost = gap + 0.5 * abs(sl) + pen + 1.0 * si + (0.3 if rr else 0.0)
                            out.append((cost, round(x, 3), round(y, 3), s, rr, (x - w / 2, y - h / 2, x + w / 2, y + h / 2)))
        out.sort(key=lambda c: c[0])
        return out

    items = []   # (kind, key, text, anchor box, sizes)
    for t in tps:
        b = p.box_at(t["name"], t["x"], t["y"], 0)
        items.append(("label", t["name"], t["net"], b, (0.8,)))
    for ref in p.pos:
        if not ref.startswith("TP"):
            items.append(("des", ref, ref, p.box_at(ref, *p.pos[ref]), SILK_SIZES))
    cands = {it[1]: candidates(it[3], it[2], it[4]) for it in items}
    nfree = {it[1]: sum(1 for c in cands[it[1]][:600] if free(c[5], (it[3], it[1]))) for it in items}
    # board labels first (fixed wish positions), then the most constrained texts
    placed, hidden = [], []
    for text, x, y, s, search in board_labels(p):
        w, h = text_wh(text, s, 0)
        best = None
        for dx, dy in search or [(dx, dy) for dx in (0, -2, 2, -4, 4, -8, 8) for dy in (0, -1.5, 1.5, -3, 3)]:
            r = (x + dx - w / 2, y + dy - h / 2, x + dx + w / 2, y + dy + h / 2)
            if free(r, None):
                best = (x + dx, y + dy, r)
                break
        if best:
            texts.add(best[2], text)
            placed.append({"kind": "label", "key": text, "text": text, "x": best[0], "y": best[1], "rot": 0,
                           "size": s, "rect": best[2]})
        else:
            hidden.append(text)
    for kind, key, text, box, sizes in sorted(items, key=lambda it: (nfree[it[1]], it[1])):
        got = next((c for c in cands[key] if free(c[5], (box, key))), None)
        far = None if got else candidates(box, text, sizes, far=True)
        got = got or next((c for c in far if free(c[5], (box, key))), None)
        n_via = 0
        if not got:
            ok = [(sum(1 for q, _ in vgrid.near(c[5]) if overlap(c[5], q)), c[0], i)
                  for i, c in enumerate(far) if free(c[5], (box, key), via_ok=True)]
            if ok:
                n_via, _, i = min(ok)
                got = far[i]
        if not got:
            hidden.append(key)
            continue
        _, x, y, s, rr, r = got
        texts.add(r, key)
        placed.append({"kind": kind, "key": key, "text": text, "x": x, "y": y, "rot": rr, "size": s, "rect": r,
                       **({"overVias": n_via} if n_via else {})})
    return placed, hidden


def svg_poly(pts):
    """mm -> mil polygon source for pcb_MathPolygon.createPolygon.

    The API reference calls this an SVG (Y down) source, but in EasyEDA Pro 4.1.126 the
    created outline / pours / regions only line up with component coordinates (Y up) when
    Y is NOT negated (checked with pcb_Primitive.getPrimitivesBBox).  The polygon is closed
    explicitly: pours and regions reject an open point list."""
    src = []
    for i, (x, y) in enumerate(list(pts) + [pts[0]]):
        src += [round(x * MM, 3), round(y * MM, 3)]
        if i == 0:
            src.append("L")
    return src




def usb_guard(p, pre: Pre) -> list:
    """Stubs and vias go into pre (locked, checked by check_preroutes); returns the keep-outs."""
    x0, y0, r = p.pos[USB_REF]
    if r != 0:
        raise SystemExit("usb_guard assumes the USB-C at rotation 0 (see FIXED)")
    pads = {n: (px, py, net) for n, px, py, net in p.pads_at(USB_REF, x0, y0, r)}
    keep = []
    for n in J1_PWR_PADS:
        px, py, net = pads[n]
        if net not in J1_VIA_DY:
            raise SystemExit(f"{USB_REF}.{n} is on {net}, expected one of {sorted(J1_VIA_DY)}")
        tip = py + J1_PAD_HH + J1_VIA_DY[net]
        pre.add(net, STUB_W, [(px, py), (px, tip)])
        pre.via(net, px, tip)
        box = [(px - J1_PAD_HW - J1_PAD_KEEP, py - J1_PAD_HH - J1_PAD_KEEP),
               (px + J1_PAD_HW + J1_PAD_KEEP, py - J1_PAD_HH - J1_PAD_KEEP),
               (px + J1_PAD_HW + J1_PAD_KEEP, py + J1_PAD_HH + J1_PAD_KEEP),
               (px - J1_PAD_HW - J1_PAD_KEEP, py + J1_PAD_HH + J1_PAD_KEEP)]
        for layer in (L_IN2, 2):          # Inner2, BOTTOM
            keep.append({"layer": layer, "rules": [5], "name": f"J1_PAD_{n}_{layer}", "poly": svg_poly(box)})
    for a, b in (("A1B12", "A4B9"), ("B4A9", "B1A12")):
        (lx, py, _), (rx, _, _) = sorted((pads[a], pads[b]))
        # outer tooth toward the shell-leg slot is wider; the one toward the signal pads is kept thin so a
        # 0.2 mm track leaving the neighbouring CC pad (B5) still clears it by the 0.165 mm rule
        t_l, t_r = (0.18, 0.06) if lx < x0 else (0.06, 0.18)
        hw, lo, hi = J1_PAD_HW + NOTCH, py - J1_PAD_HH - NOTCH, py + J1_PAD_HH + 0.40
        south = py - J1_PAD_HH - 0.25
        xa, xb, xc, xd, xe, xf = lx - hw - t_l, lx - hw, lx + hw, rx - hw, rx + hw, rx + hw + t_r
        comb = [(xa, south), (xf, south), (xf, hi), (xe, hi), (xe, lo), (xd, lo), (xd, hi),
                (xc, hi), (xc, lo), (xb, lo), (xb, hi), (xa, hi)]
        keep.append({"layer": 1, "rules": [5], "name": f"J1_GUARD_{a}", "poly": svg_poly(comb)})
    for i, (hx, hy) in enumerate(J1_NPTH):
        cx, cy = x0 + hx, y0 + hy
        disc = [(cx + J1_NPTH_KEEP * math.cos(k * math.pi / 8), cy + J1_NPTH_KEEP * math.sin(k * math.pi / 8))
                for k in range(16)]
        keep.append({"layer": 12, "rules": [5], "name": f"J1_NPTH_{i + 1}", "poly": svg_poly(disc)})
    return keep


def mil(v: float) -> float:
    return round(v * MM, 3)


def silk_fields(p: Placer, silk: list[dict], hidden: list[str]) -> dict:
    """The silkscreen part of pcb_plan.json (mil), as 06_build_pcb.js / 13_silk_pcb.js apply it."""
    lost = [t for t in hidden if t in BNC_LABELS.values()]
    if lost:
        raise SystemExit(f"no room for the labels {lost}")
    return {
        "designators": [{"ref": t["key"], "x": mil(t["x"]), "y": mil(t["y"]), "rot": t["rot"], "size": mil(t["size"]),
                         "line": mil(SILK_LINE.get(t["size"], 0.15))} for t in silk if t["kind"] == "des"],
        "hiddenDesignators": sorted(h for h in hidden if h in p.comps),
        "texts": [{"text": t["text"], "x": mil(t["x"]), "y": mil(t["y"]), "rot": t["rot"], "size": mil(t["size"]),
                   "line": mil(SILK_LINE.get(t["size"], 0.15))} for t in silk if t["kind"] == "label"],
    }


def silk_rects(silk: list[dict]) -> list[dict]:
    """The planned text boxes (mm) for check_pcb.py silk."""
    return [{"key": t["key"], "text": t["text"], "kind": t["kind"], "rect": [round(v, 4) for v in t["rect"]],
             **({"overVias": t["overVias"]} if t.get("overVias") else {})} for t in silk]


def silk_after_route(path: Path) -> int:
    """Silkscreen again once the board is routed: every designator / label clear of every via the
    router added (before routing only the hand-placed vias are known).  path: {"vias": [{x, y, d}]}
    in mil, from 13_silk_pcb.js.  The placement is computed again and must be the one the board was
    built from (build/pcb_plan.json); only the silkscreen fields of pcb_plan.json / pcb_pads.json and
    the preview are rewritten."""
    p, pre, tps, _ = layout()
    plan = json.loads((BUILD / "pcb_plan.json").read_text())
    built = {q["ref"]: (q["x"], q["y"], q["rot"]) for q in plan["placements"]}
    now = {ref: (mil(x), mil(y), r) for ref, (x, y, r) in p.pos.items() if not ref.startswith("TP")}
    if now != built:
        diff = sorted(k for k in set(now) | set(built) if now.get(k) != built.get(k))
        raise SystemExit(f"placement differs from build/pcb_plan.json (rebuild the board first): {diff[:10]}")
    board = json.loads(path.read_text())["vias"]
    vias = list(pre.vias) + [("", v["x"] / MM, v["y"] / MM, v["d"] / MM) for v in board]
    silk, hidden = place_silk(p, tps, vias)
    before = {d["ref"]: (d["x"], d["y"], d["rot"], d["size"]) for d in plan["designators"]}
    plan.update(silk_fields(p, silk, hidden))
    plan["silkVias"] = len(board)
    (BUILD / "pcb_plan.json").write_text(json.dumps(plan, indent=1))
    pads = json.loads((BUILD / "pcb_pads.json").read_text())
    pads["silkPlan"] = silk_rects(silk)
    pads["boardVias"] = [[round(v["x"] / MM, 4), round(v["y"] / MM, 4), round(v["d"] / MM, 4)] for v in board]
    (BUILD / "pcb_pads.json").write_text(json.dumps(pads, indent=0))
    write_svg(p, tps, pre, silk, BUILD / "pcb_place.svg")
    moved = sum(1 for d in plan["designators"] if before.get(d["ref"]) != (d["x"], d["y"], d["rot"], d["size"]))
    over = [f"{t['key']} ({t['overVias']})" for t in silk if t.get("overVias")]
    print(f"silkscreen after routing, {len(board)} vias on the board: {len(plan['designators'])} designators "
          f"({moved} moved), {len(plan['hiddenDesignators'])} hidden {plan['hiddenDesignators'][:12]}, "
          f"{len(over)} on vias for lack of room {over}, "
          f"{len(plan['texts'])} labels; wrote build/pcb_plan.json, build/pcb_pads.json, build/pcb_place.svg")
    return 0


# ------------------------------------------------------------------ FRA board specifics
# USB-C (TYPE-C-31-M-12) guard, as on the ECStat board (same part): the fast autorouter does not
# treat the four merged power pads (polygon pads) as obstacles and gives the two NPTH locating holes
# zero clearance; it also takes those SMD pads (they carry a hole size in the library) for
# through-hole pads and drops vias into them.  Locked stubs + vias lead each power pad inward, a TOP
# keep-out comb fills the gaps around them, a no-wires disc surrounds each NPTH hole.
J1_PWR_PADS = ("A1B12", "A4B9", "B4A9", "B1A12")
J1_PAD_HW, J1_PAD_HH = 0.30, 0.65            # half size of those pads (0.6 x 1.3 mm)
J1_NPTH = ((-2.9, 1.2056), (2.9, 1.2056))    # NPTH centres, footprint-local mm (rot 0)
J1_NPTH_KEEP = 0.45                          # 0.30 mm hole radius + 0.15 mm
STUB_W = 16 / MM                             # 16 mil, the power / ground class width
NOTCH = 0.01                                 # pad-to-keep-out gap
J1_VIA_DY = {"VBUS": 0.8, "GND": 1.25}       # via centre beyond the pad's inner end, per net
J1_PAD_KEEP = 0.35                           # Inner2 / BOTTOM keep-out margin around the power pads

BNC_LABELS = {"J4": "EXC OUT", "J7": "TRIG", "J5": "E MON", "J6": "I MON"}
COLORS = {"POWER_IN": "#e83", "POWER_ANA": "#c94", "MCU": "#a6a", "CLOCK": "#bb2", "DDS": "#4a4",
          "EXC_OUT": "#2a8", "E_AFE": "#2aa", "I_AFE": "#28c", "HS_ADC": "#64c", "LS_ADC": "#86c",
          "CONTROL": "#c44"}
LEGEND = {"POWER_IN": "01 電源入力・DC/DC", "POWER_ANA": "02 アナログ電源 (±4 V, LDO)",
          "MCU": "03 RP2350・USB", "CLOCK": "04 25 MHz クロック", "DDS": "05 DDS・再構成フィルタ",
          "EXC_OUT": "06 LF DAC・切替・減衰・出力", "E_AFE": "07 E MON 入力", "I_AFE": "08 I MON 入力",
          "HS_ADC": "09 ADC3662・LVDS", "LS_ADC": "10 ADS131M02", "CONTROL": "11 リレー駆動・I2C・TRIG"}


# Exposed pads the fast autorouter mishandles (seen in the first routing run):
#  * U3 (LM27762, WSON-12): the exposed pad is a POLYGON pad carrying a hole size; the router does not
#    see it as an obstacle (tracks crossed it, a 5V_SYS via landed in it).  A locked GND track covering
#    the pad makes it an obstacle ("shadow"); its GND reaches the plane through pin 4 / the pour.
#  * U16 (AD9954, HTQFP-48): the library footprint has thermal vias in the exposed pad; the router does
#    not see them on the other layers (a BOTTOM track ran 0.1 mm from one).  No wires on Inner2 /
#    BOTTOM under the pad (the vias reach the Inner1 GND plane).
EP_SHADOW = [("U3", "13")]
EP_NO_WIRES = [("U16", "49")]
EP_MARGIN = 0.25           # keep-out margin around the exposed pad (mm)


def is_ep(ref: str, n: str, r) -> bool:
    """An IC's exposed (thermal) pad: router vias of the pad's own net are kept there (09_finish_pcb.js
    deletes router vias only in the other SMD pads)."""
    return ref.startswith("U") and min(r[2] - r[0], r[3] - r[1]) >= 1.2


def exposed_pads(p, pre) -> list:
    """Shadow tracks (into pre) and keep-outs for the exposed pads listed above."""
    keep = []
    rects = {(ref, n): (net, r) for ref in p.pos for n, net, r in p.pad_rects(ref)}
    for ref, n in EP_SHADOW:
        net, (x0, y0, x1, y1) = rects[(ref, n)]
        w = min(x1 - x0, y1 - y0) - 0.02
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if x1 - x0 >= y1 - y0:
            pts = [(x0 + 0.01 + w / 2, cy), (x1 - 0.01 - w / 2, cy)]
        else:
            pts = [(cx, y0 + 0.01 + w / 2), (cx, y1 - 0.01 - w / 2)]
        pre.add(net, w, pts)
    for ref, n in EP_NO_WIRES:
        _, (x0, y0, x1, y1) = rects[(ref, n)]
        m = EP_MARGIN
        box = [(x0 - m, y0 - m), (x1 + m, y0 - m), (x1 + m, y1 + m), (x0 - m, y1 + m)]
        for layer in (L_IN2, 2):
            keep.append({"layer": layer, "rules": [5], "name": f"EP_{ref}_{layer}", "poly": svg_poly(box)})
    return keep


def board_labels(p) -> list[tuple]:
    """(text, x, y, size, search) for the fixed labels; search = list of (dx, dy) to try."""
    out = [("FRA-10M rev0.1", 50.0, 28.0, 1.6, None)]
    for ref, name in BNC_LABELS.items():
        if ref not in p.pos:
            continue
        # beside the housing (the room below it belongs to the relays): right side first, then left
        b = p.box_at(ref, *p.pos[ref])
        w, h = text_wh(name, 1.2, 0)
        x = b[2] + 0.4 + w / 2
        jump = -(b[2] - b[0]) - w - 0.8
        out.append((name, x, 92.0, 1.2, [(dx, dy) for dx in (0, 0.5, jump, jump - 0.5)
                                         for dy in (0, -1.5, -3, -4.5, 1.5, 3, 4.5)]))
    for ref, name in (("J1", "12V DC"), (USB_REF, "USB"), ("J3", "SWD")):
        if ref not in p.pos:
            continue
        b = p.box_at(ref, *p.pos[ref])
        w, h = text_wh(name, 1.0, 0)
        out.append((name, (b[0] + b[2]) / 2, b[3] + 0.2 + h / 2, 1.0,
                    [(dx, dy) for dy in (0, 0.5, 1.0, 2.0) for dx in (0, -2, 2, -4, 4)]))
    return out


def ground_plane():
    """One solid GND plane on Inner1 (and the GND pours of 09_finish_pcb.js), 0.3 mm from the edge."""
    e = 0.3
    return [(e, e), (W - e, e), (W - e, H - e), (e, H - e)]


def route_config() -> dict:
    """Fast-engine autorouter settings (mil).  Inner1 is the solid ground plane, reached by vias."""
    rails = sorted(RAILS)
    return {
        "rules": {"clearance": 6.5, "padClearance": 6.5, "edge": 12, "width": 8, "via": {"d": 24, "h": 12}},
        "layers": [
            {"id": 1, "use": "signal", "cost": 1.0},
            {"id": 15, "use": "plane", "nets": sorted(GROUNDS)},
            {"id": 16, "use": "signal", "cost": 1.2},
            {"id": 2, "use": "signal", "cost": 1.1},
        ],
        "classes": [
            {"name": "GND", "nets": sorted(GROUNDS), "width": 16, "neck": 8},
            {"name": "PWR", "nets": rails, "width": 16, "neck": 8, "priority": 5},
            {"name": "SIG", "nets": ["*"], "width": 8},
        ],
        "power": {"decouple": True},
    }


def write_svg(p, tps, pre, silk: list[dict], path: Path):
    s = 8  # px per mm
    lw = 260
    Y = lambda y: (H - y) * s  # noqa: E731
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * s + 30 + lw}" height="{H * s + 20}" '
           f'viewBox="-10 -10 {W * s + 30 + lw} {H * s + 20}" '
           f'font-family="Hiragino Sans, Noto Sans JP, Yu Gothic, Helvetica, sans-serif" font-size="9">',
           f'<rect x="-10" y="-10" width="{W * s + 30 + lw}" height="{H * s + 20}" fill="#fff"/>']
    lx = W * s + 20
    out.append(f'<text x="{lx}" y="14" font-size="15" font-weight="700" fill="#222">回路ブロック（色）</text>')
    for i, (k, v) in enumerate(LEGEND.items()):
        y = 40 + i * 24
        out.append(f'<rect x="{lx}" y="{y - 12}" width="18" height="14" fill="{COLORS[k]}" fill-opacity="0.7" '
                   f'stroke="{COLORS[k]}"/><text x="{lx + 26}" y="{y}" font-size="13" fill="#222">{v}</text>')
    y = 40 + len(LEGEND) * 24 + 16
    out += [f'<circle cx="{lx + 9}" cy="{y - 5}" r="7" fill="#fc3"/>'
            f'<text x="{lx + 26}" y="{y}" font-size="13" fill="#222">テストパッド</text>',
            f'<circle cx="{lx + 9}" cy="{y + 19}" r="7" fill="#000" stroke="#ccc"/>'
            f'<text x="{lx + 26}" y="{y + 24}" font-size="13" fill="#222">取付穴 (M3)</text>',
            f'<rect x="{lx}" y="{y + 38}" width="18" height="10" fill="none" stroke="#f44" stroke-dasharray="3 2"/>'
            f'<text x="{lx + 26}" y="{y + 48}" font-size="13" fill="#222">他ブロック配置禁止</text>',
            f'<text x="{lx}" y="{y + 80}" font-size="12" fill="#444">基板 100 × 100 mm, 4層 (L2 = GND)</text>',
            f'<text x="{lx}" y="{y + 98}" font-size="12" fill="#444">部品はすべて表面 (TOP)</text>',
            f'<text x="{lx}" y="{y + 116}" font-size="12" fill="#444">点線の枠 = 各ブロックの配置範囲</text>']
    out.append(f'<rect x="0" y="0" width="{W * s}" height="{H * s}" fill="#0b3d2e" stroke="#fd0"/>')
    for name, (zx0, zy0, zx1, zy1) in ZONES.items():
        out.append(f'<rect x="{zx0 * s}" y="{Y(zy1)}" width="{(zx1 - zx0) * s}" height="{(zy1 - zy0) * s}" '
                   f'fill="none" stroke="{COLORS[name]}" stroke-dasharray="4 3" opacity="0.6"/>')
    for (rx0, ry0, rx1, ry1), _ in RESERVED:
        out.append(f'<rect x="{rx0 * s}" y="{Y(ry1)}" width="{(rx1 - rx0) * s}" height="{(ry1 - ry0) * s}" '
                   f'fill="none" stroke="#f44" stroke-dasharray="3 2" opacity="0.8"/>')
    for hx, hy in HOLES:
        out.append(f'<circle cx="{hx * s}" cy="{Y(hy)}" r="{HOLE_D / 2 * s}" fill="#000" stroke="#ccc"/>')
    for ref, (x, y, r) in p.pos.items():
        if ref.startswith("TP"):
            continue
        b = p.box_at(ref, x, y, r)
        col = COLORS.get(p.comps[ref].sheet, "#fff")
        out.append(f'<rect x="{b[0] * s}" y="{Y(b[3])}" width="{(b[2] - b[0]) * s}" height="{(b[3] - b[1]) * s}" '
                   f'fill="{col}" fill-opacity="{0.55 if p.multipin(ref) else 0.35}" stroke="{col}"/>')
        for n, net, q in p.pad_rects(ref):
            out.append(f'<rect x="{q[0] * s}" y="{Y(q[3])}" width="{(q[2] - q[0]) * s}" height="{(q[3] - q[1]) * s}" '
                       f'fill="{"#999" if net in GROUNDS else "#fe6"}" fill-opacity="0.85"/>')
    for ln in pre.lines:
        out.append('<polyline points="' + " ".join(f"{x * s},{Y(y)}" for x, y in ln["pts"])
                   + f'" fill="none" stroke="#ffb000" stroke-width="{max(ln["w"] * s, 1.2)}" stroke-linecap="round"/>')
    for _, x, y in pre.vias:
        out.append(f'<circle cx="{x * s}" cy="{Y(y)}" r="{VIA_D / 2 * s}" fill="#d0f" stroke="#000" stroke-width="0.5"/>')
    for t in tps:
        out.append(f'<circle cx="{t["x"] * s}" cy="{Y(t["y"])}" r="{TP_D / 2 * s}" fill="#fc3"/>')
    for t in silk:
        r = t["rect"]
        out.append(f'<rect x="{r[0] * s}" y="{Y(r[3])}" width="{(r[2] - r[0]) * s}" height="{(r[3] - r[1]) * s}" '
                   f'fill="none" stroke="#fff" stroke-width="0.6" opacity="0.8"/>')
        fs = t["size"] * s * 0.9
        cx, cy = t["x"] * s, Y(t["y"])
        tr = f' transform="rotate(-90 {cx} {cy})"' if t["rot"] else ""
        out.append(f'<text x="{cx}" y="{cy + fs * 0.35}" fill="#fff" font-size="{fs:.1f}" text-anchor="middle"{tr}>'
                   f'{t["text"]}</text>')
    out.append("</svg>")
    path.write_text("\n".join(out))


def layout():
    """Placement, USB-C guard copper and test pads (deterministic: --silk computes it again)."""
    D.apply_passives()
    geo = load_geometry()
    missing = [c.ref for c in D.COMPS if c.ref not in geo]
    if missing:
        raise SystemExit(f"components missing on the PCB: {missing}")
    p = Placer(geo)
    pre = Pre()
    p.place_fixed()
    keep = usb_guard(p, pre) + exposed_pads(p, pre)
    for ref in p.hand:          # keep room for the designators of the hand-placed parts
        lab = p.label_room(ref, p.box_at(ref, *p.pos[ref]))
        if lab:
            p.add_obstacle(f"LBL_{ref}", lab)
    p.place_rest()
    tps = p.place_test_pads()
    bad = check_preroutes(p, pre)
    if bad:
        for b in bad:
            print("PREROUTE:", b)
        raise SystemExit(f"{len(bad)} problems in the hand-routed copper")
    return p, pre, tps, keep


def main() -> int:
    if sys.argv[1:2] == ["--silk"]:
        if len(sys.argv) != 3:
            raise SystemExit("--silk needs the via file (13_silk_pcb.js)")
        return silk_after_route(Path(sys.argv[2]))
    if sys.argv[1:]:
        raise SystemExit(f"unknown arguments {sys.argv[1:]}")
    p, pre, tps, keep = layout()
    silk, hidden = place_silk(p, tps, pre.vias)
    plane = ground_plane()
    plan = {
        "units": "mil",
        "board": {"w": mil(W), "h": mil(H)},
        "outline": svg_poly([(0, 0), (W, 0), (W, H), (0, H)]),
        "placements": [
            {"ref": ref, "x": mil(x), "y": mil(y), "rot": r,
             "pads": [{"n": n, "x": round(px * MM, 2), "y": round(py * MM, 2)} for n, px, py, _ in p.pads_at(ref, x, y, r)]}
            for ref, (x, y, r) in p.pos.items() if not ref.startswith("TP")],
        "band": None,
        "pours": [{"net": "GND", "poly": svg_poly(plane), "name": "GND"}],
        "testPads": [{"name": t["name"], "net": t["net"], "x": mil(t["x"]), "y": mil(t["y"]), "d": mil(TP_D)} for t in tps],
        "holes": [{"x": mil(x), "y": mil(y), "d": mil(HOLE_D)} for x, y in HOLES],
        **silk_fields(p, silk, hidden),
        "silkModel": {"charW": CHAR_W, "textH": TEXT_H, "padGap": SILK_PAD_GAP},
        "model3D": MODEL3D,
    }
    lines = [{"net": ln["net"], "w": mil(ln["w"]), "layer": ln["layer"], "pts": [[mil(x), mil(y)] for x, y in ln["pts"]]}
             for ln in pre.lines]
    vias = [{"net": n, "x": mil(x), "y": mil(y), "d": mil(VIA_D), "h": mil(VIA_H)} for n, x, y in pre.vias]
    plan["preroutes"] = {"lines": lines, "vias": vias}   # locked, kept by the router
    # every SMD pad: 09_finish_pcb.js deletes a router via centred in one
    plan["smdPads"] = [[mil(v) for v in r] for ref in p.pos if not ref.startswith("TP")
                       for n, _, r in p.pad_rects(ref) if n not in p.geo[ref].tht and not is_ep(ref, n, r)]
    plan["keepouts"] = keep
    plan["maskOpenings"] = []
    plan["sensitive"] = []
    plan["route"] = dict(route_config(), keepExisting=True)
    BUILD.mkdir(exist_ok=True)
    (BUILD / "pcb_plan.json").write_text(json.dumps(plan, indent=1))
    tmpl = (JS / "06_build_pcb.js").read_text()
    (BUILD / "06_build_pcb.gen.js").write_text(f"const PLAN = {json.dumps(plan)};\n" + tmpl)
    write_svg(p, tps, pre, silk, BUILD / "pcb_place.svg")
    # geometry for check_pcb.py (mm, board coordinates)
    r3 = lambda b: [round(v, 4) for v in b]  # noqa: E731
    mcu = next(c.ref for c in D.COMPS if c.value == "RP2350A")
    (BUILD / "pcb_pads.json").write_text(json.dumps({
        "board": [W, H], "core": [54.0, 56.0, 96.0, 86.0], "band": [], "holes": HOLES, "holeD": HOLE_D,
        "bandPads": [],
        "pads": [{"ref": ref, "n": n, "net": net, "rect": r3(r), "tht": n in p.geo[ref].tht}
                 for ref in p.pos for n, net, r in p.pad_rects(ref)],
        "bodies": {ref: r3(p.box_at(ref, *p.pos[ref])) for ref in p.pos if not ref.startswith("TP")},
        "silkPlan": silk_rects(silk),
        "sensitive": [],
        "guardRings": [],
        "guardedLines": {},
        "plannedVias": [{"net": n, "x": x, "y": y, "d": VIA_D, "h": VIA_H} for n, x, y in pre.vias],
        "relayDrive": [],
        "digital": sorted({n for n in p.comps[mcu].pins.values() if n and n not in RAILS and n not in GROUNDS}),
    }, indent=0))
    for line in p.log:
        print(line)
    nd = len(plan["designators"])
    print(f"placed {len(p.pos) - len(tps)} parts ({len(p.hand)} by hand) + {len(tps)} test pads; "
          f"{len(pre.lines)} hand-routed tracks and {len(pre.vias)} vias (USB-C guard), clearance check OK; "
          f"designators {nd} placed, {len(plan['hiddenDesignators'])} hidden {plan['hiddenDesignators'][:12]}; "
          f"wrote build/pcb_plan.json, build/pcb_place.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
