#!/usr/bin/env python3
"""Regenerate the images used by README.md (docs/img/) and hardware/block_diagram.svg.

    uv run --with pymupdf --with matplotlib python3 scripts/doc_images.py

- block_diagram.svg   drawn here (plain SVG attributes, no CSS, so every viewer renders it);
                      the same file is written to hardware/block_diagram.svg (spec section 14)
- sch_XX_*.png        schematic PDF pages, cropped to the drawn area
- sim_loops.png       loop gain / phase of every amplifier loop (sim/out/loop_*.csv)
- sim_paths.png       signal path responses (sim/out/path_*.csv)
- pcb_floorplan.svg   placement plan (build/pcb_place.svg from gen_pcb.py)
- pcb_*.png           top assembly drawing / top layer from the PCB PDF export
- pcb_3d_*.jpg        3D views exported by `eeda.py outputs` (js/12_pcb_3d_images.js)

Inputs are read from hardware/exports/ (the synced exports), falling back to the EasyEDA project
export folder.  sim/out/*.csv come from `sim/run_sim.py`.
"""
from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "img"
PROJECT = Path(os.environ.get("EASYEDA_PROJECT", Path.home() / "Documents/EasyEDA-Pro/projects/fra-10m"))
NAME = "fra-10m"
SHEETS = ["01_power_in", "02_power_ana", "03_mcu", "04_clock", "05_dds", "06_exc_out", "07_e_afe",
          "08_i_afe", "09_hs_adc", "10_ls_adc", "11_control"]
FONT = "Hiragino Sans, Hiragino Kaku Gothic ProN, Noto Sans JP, Yu Gothic, Meiryo, sans-serif"


def find(name: str) -> Path | None:
    for d in (ROOT / "hardware" / "exports", PROJECT / "export"):
        if (d / name).exists():
            return d / name
    return None


# ------------------------------------------------------------------ block diagram
class Svg:
    def __init__(self, w: int, h: int):
        self.w, self.h, self.out = w, h, []

    def rect(self, x0, y0, x1, y1, fill="#fff", stroke="#555", rx=6, sw=1.2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.out.append(f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="{rx}" '
                        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def text(self, x, y, s, size=12, weight=400, fill="#222", anchor="start"):
        self.out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
                        f'text-anchor="{anchor}">{s}</text>')

    def box(self, x0, y0, x1, y1, title, lines=(), fill="#fff", stroke="#555"):
        self.rect(x0, y0, x1, y1, fill, stroke)
        self.text(x0 + 9, y0 + 22, title, 13.5, 700)
        for i, s in enumerate(lines):
            self.text(x0 + 9, y0 + 41 + 17 * i, s, 11, fill="#333")

    def wire(self, pts, color="#444", width=1.6, dash=None, arrow=True):
        p = " ".join(f"{x},{y}" for x, y in pts)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.out.append(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{width}"{d}/>')
        if arrow:
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            dx, dy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
            a, b = 9, 4.5   # arrow length / half width
            q = [(x1, y1), (x1 - a * dx - b * dy, y1 - a * dy + b * dx), (x1 - a * dx + b * dy, y1 - a * dy - b * dx)]
            self.out.append('<polygon points="' + " ".join(f"{x},{y}" for x, y in q) + f'" fill="{color}"/>')

    def label(self, x, y, s, color="#444", anchor="middle", size=10.5, bg="#fff"):
        """Wire label on a plain background rectangle (readable over other wires; no paint-order,
        which some SVG renderers ignore)."""
        w = sum(size if ord(c) > 0x2E80 else 0.6 * size for c in s) + 6
        x0 = x - w / 2 if anchor == "middle" else (x - w if anchor == "end" else x)
        self.out.append(f'<rect x="{x0:.1f}" y="{y - size:.1f}" width="{w:.1f}" height="{size + 4:.1f}" '
                        f'fill="{bg}"/>')
        self.text(x, y, s, size, 400, color, anchor)

    def svg(self) -> str:
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
                f'height="{self.h}" font-family="{FONT}">\n<rect width="{self.w}" height="{self.h}" fill="#fff"/>\n')
        return head + "\n".join(self.out) + "\n</svg>\n"


def block_diagram() -> str:
    g = Svg(1500, 790)
    SIG, DIG, CLK, PWR, CTL = "#2e7d32", "#2a5db0", "#c77700", "#c0392b", "#777"
    EXC, MEAS, CLKF, MCUF, PWRF, CON = "#eef7ec", "#eaf1fb", "#fdf3e3", "#f1f1f6", "#fbecee", "#f4f4f4"

    g.text(20, 34, "FRA-10M rev0.1 ブロック図", 20, 700)
    g.text(20, 58, "PC から USB で周波数・振幅を指示 → 励振信号を EXC OUT から出力 → 外部装置の E MON / I MON を"
                   " 2ch 同時に測定し、複素比（インピーダンス）を求める", 12, fill="#555")

    # domains
    g.rect(315, 80, 1490, 275, EXC, "#a9d3a0", rx=0)
    g.text(325, 98, "励振（出力）", 12.5, 700, SIG)
    g.rect(315, 285, 1000, 400, CLKF, "#e8c58c", rx=0)
    g.text(990, 303, "クロック（全体が 25 MHz 水晶 1 個に同期）", 12.5, 700, CLK, "end")
    g.rect(315, 410, 1490, 680, MEAS, "#9fb9df", rx=0)
    g.text(325, 428, "測定（入力）: E と I は同じ回路を 2 系統", 12.5, 700, DIG)
    g.rect(20, 695, 1490, 780, PWRF, "#e3a5ae", rx=0)
    g.text(30, 713, "電源", 12.5, 700, PWR)

    # ---- wires first, boxes on top
    # USB / SWD / TRIG
    g.wire([(120, 160), (150, 160)], DIG); g.label(135, 152, "USB")
    g.wire([(120, 250), (150, 250)], DIG)
    g.wire([(120, 330), (150, 330)], DIG, arrow=False)
    # excitation HF chain
    g.wire([(290, 140), (330, 140)], DIG); g.label(310, 132, "SPI", DIG)
    g.wire([(490, 140), (530, 140)], SIG)
    g.wire([(670, 140), (710, 140)], SIG)
    g.wire([(850, 140), (890, 140)], SIG); g.label(870, 132, "HF", SIG, bg=EXC)
    g.wire([(1000, 160), (1040, 160)], SIG)
    g.wire([(1160, 160), (1200, 160)], SIG)
    g.wire([(1320, 160), (1360, 160)], SIG)
    # LF excitation
    g.wire([(290, 230), (530, 230)], DIG); g.label(420, 222, "SPI", DIG, bg=EXC)
    g.wire([(670, 230), (710, 230)], SIG)
    g.wire([(850, 230), (890, 230)], SIG); g.label(870, 222, "LF", SIG, bg=EXC)
    # clock
    g.wire([(470, 345), (520, 345)], CLK)
    g.wire([(520, 320), (505, 320), (505, 185), (410, 185), (410, 170)], CLK); g.label(455, 180, "REFCLK", CLK, bg=EXC)
    g.wire([(540, 370), (540, 390), (290, 390)], CLK); g.label(420, 384, "XIN 25 MHz", CLK, bg=CLKF)
    g.wire([(620, 370), (620, 450)], CLK); g.label(620, 412, "CLK", CLK, bg=MEAS)
    g.wire([(680, 345), (730, 345)], CLK)
    g.wire([(810, 370), (810, 395), (670, 395), (670, 450)], CLK); g.label(745, 389, "DCLKIN", CLK, bg=CLKF)
    # measurement HF
    g.wire([(1360, 480), (1300, 480)], SIG); g.wire([(1360, 610), (1330, 610), (1330, 500), (1300, 500)], SIG)
    g.wire([(1150, 490), (1110, 490)], SIG)
    g.wire([(960, 490), (920, 490)], SIG)
    g.wire([(750, 490), (700, 490)], SIG); g.label(725, 482, "差動", SIG, bg=MEAS)
    g.wire([(530, 490), (480, 490)], DIG); g.label(505, 482, "SLVDS", DIG, bg=MEAS)
    g.wire([(330, 490), (290, 490)], DIG); g.label(310, 482, "PIO", DIG)
    # measurement LF
    g.wire([(1030, 530), (1030, 600), (700, 600)], SIG); g.label(870, 592, "E_BUF / I_BUF", SIG, bg=MEAS)
    g.wire([(530, 600), (290, 600)], DIG); g.label(410, 592, "SPI", DIG, bg=MEAS)
    # relay control
    g.wire([(290, 650), (1150, 650)], DIG); g.label(720, 644, "I2C", DIG, bg=MEAS)
    g.wire([(1225, 620), (1225, 530)], CTL, 1.4, dash="5 4"); g.label(1225, 580, "K5/K6", CTL, bg=MEAS)
    g.wire([(1340, 670), (1494, 670), (1494, 266), (945, 266)], CTL, 1.4, dash="5 4", arrow=False)
    for x, y in ((945, 260), (1100, 200), (1420, 200)):
        g.wire([(x, 266), (x, y)], CTL, 1.4, dash="5 4")
    g.label(1260, 270, "K1〜K4", CTL, size=10, bg=EXC)
    # power
    g.wire([(130, 740), (170, 740)], PWR, 2.2)
    g.wire([(400, 740), (440, 740)], PWR, 2.2)
    g.wire([(1020, 740), (1060, 740)], PWR, 2.2)

    # ---- boxes
    g.box(20, 120, 120, 200, "PC", ["USB-C", "（データのみ）"], CON)
    g.box(20, 225, 120, 280, "SWD J3", ["書込み"], CON)
    g.box(20, 305, 120, 360, "TRIG J7", ["同期 3.3 V"], CON)
    g.box(150, 110, 290, 680, "マイコン", ["RP2350A (U10)", "", "・USB で PC と通信", "・DDS / DAC の設定",
                                          "・PIO + DMA で", "  ADC データを受信", "・単一周波数 DFT", "・リレー切替",
                                          "", "Flash W25Q32", "USB 保護 USBLC6"], MCUF)
    g.box(330, 110, 490, 170, "DDS U16", ["AD9954（250 MHz）"])
    g.box(530, 110, 670, 170, "LC 5次 LPF", ["fc 約 45 MHz"])
    g.box(710, 110, 850, 170, "差動→単端 U17", ["OPA695（G = 2）"])
    g.box(530, 200, 670, 260, "低周波 DAC U18", ["DAC80501 16 bit"])
    g.box(710, 200, 850, 260, "LF アンプ U19", ["OPA192, 18 kHz"])
    g.box(890, 110, 1000, 260, "HF/LF", ["切替 K1", "", "10 MHz 以下", "は HF、", "低周波は LF"])
    g.box(1040, 120, 1160, 200, "減衰 K2/K3", ["/10 × 2 段", "0/−20/−40 dB"])
    g.box(1200, 120, 1320, 200, "出力 U20", ["OPA695 G = +2", "出力抵抗 49.9 Ω"])
    g.box(1360, 120, 1480, 200, "EXC OUT", ["ミュート K4", "BNC J4"], CON)
    g.box(330, 315, 470, 375, "水晶 Y1", ["25 MHz"], "#fff")
    g.box(520, 315, 680, 370, "分配 U13", ["LMK1C1104 ×4"], "#fff")
    g.box(730, 315, 890, 370, "1/2 + LVDS", ["U14 + U15"], "#fff")
    g.box(330, 450, 480, 530, "LVDS 受信 U26", ["DS90LV048A", "→ 3.3 V"])
    g.box(530, 450, 700, 530, "高速 ADC U25", ["ADC3662 16 bit", "25 MSPS, DDC 内蔵"])
    g.box(750, 450, 920, 530, "差動アンプ+AAF", ["THS4541 × 2", "−3 dB 17 MHz"])
    g.box(960, 450, 1110, 530, "バッファ", ["OPA810 × 2", "入力 1 MΩ"])
    g.box(1150, 450, 1300, 530, "レンジ K5/K6", ["±2.5 V / ±5 V", "（1/2 分圧）"])
    g.box(1360, 445, 1480, 520, "E MON IN", ["BNC J5"], CON)
    g.box(1360, 575, 1480, 650, "I MON IN", ["BNC J6"], CON)
    g.box(530, 570, 700, 630, "低速 ADC U28", ["ADS131M02 24 bit"])
    g.box(1150, 620, 1340, 680, "リレー駆動", ["TCA9535 + TPL7407L"])
    g.box(20, 720, 130, 775, "DC IN J1", ["12 V"], CON)
    g.box(170, 720, 400, 775, "DC/DC U1/U2", ["TPS62933F → 5 V, 3.3 V"])
    g.box(440, 720, 1020, 775, "アナログ電源（LDO・チャージポンプ）",
          ["±4 V LM27762、−1.5 V TPS72301、3.3 V LP5907 ×2、1.8 V TPS7A2018 ×2"])
    g.text(1070, 745, "→ 全回路へ。電源異常（PWR_OK）で出力を自動ミュート", 11.5, 700, PWR)
    return g.svg()


# ------------------------------------------------------------------ raster images
def schematic_pages(fitz) -> int:
    pdf = find(f"{NAME}_schematic.pdf")
    if not pdf:
        print("schematic PDF not found (run eeda.py sch-check / sync)")
        return 0
    doc = fitz.open(pdf)
    for i, page in enumerate(doc):
        W, H = page.rect.width, page.rect.height
        boxes = [w[:4] for w in page.get_text("words")
                 if not (w[0] < 22 or w[1] < 22 or w[2] > W - 22 or w[3] > H - 22)      # frame labels
                 and not (w[0] > 0.55 * W and w[1] > 0.80 * H)]                          # title block
        x0 = min(b[0] for b in boxes) - 14
        y0 = min(b[1] for b in boxes) - 14
        x1 = max(b[2] for b in boxes) + 14
        y1 = max(b[3] for b in boxes) + 14
        clip = fitz.Rect(max(x0, 0), max(y0, 0), min(x1, W), min(y1, H))
        zoom = min(1800 / clip.width, 3.0)
        page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip).save(IMG / f"sch_{SHEETS[i]}.png")
    return len(doc)


def pcb_pages(fitz) -> int:
    """The top assembly drawing and the top layer (copper + silk) from the PCB PDF export.

    EasyEDA's "paged" PCB PDF (4.1.126) is: board-sized pages for the assembly drawings (top, then
    bottom), the BOM table on A4 pages, then board-sized pages for the layers, top first.  The pages
    are found by that order (board pages are the size of page 1) and not by number: the BOM takes
    more pages as it grows."""
    pdf = find(f"{NAME}_pcb.pdf")
    if not pdf:
        print("PCB PDF not found (run eeda.py outputs / sync)")
        return 0
    doc = fitz.open(pdf)
    w0, h0 = doc[0].rect.width, doc[0].rect.height
    board = [abs(p.rect.width - w0) < 1 and abs(p.rect.height - h0) < 1 for p in doc]
    table = [i for i, b in enumerate(board) if not b]
    if not table or not any(board[table[-1] + 1:]):
        raise SystemExit(f"{pdf}: unexpected page layout {['board' if b else 'table' for b in board]}")
    top = next(i for i in range(table[-1] + 1, len(doc)) if board[i])
    for i, name in ((0, "pcb_assembly_top.png"), (top, "pcb_top_layer.png")):
        page = doc[i]
        zoom = 1600 / page.rect.width
        page.get_pixmap(matrix=fitz.Matrix(zoom, zoom)).save(IMG / name)
    print(f"PCB PDF: assembly drawing = page 1, top layer = page {top + 1} of {len(doc)}")
    return 2


def pcb_3d(fitz) -> int:
    n = 0
    for view in ("top", "front", "corner"):
        src = find(f"{NAME}_3d_{view}.png")
        if src:
            pix = fitz.Pixmap(str(src))
            if pix.alpha:
                pix = fitz.Pixmap(pix, 0)   # drop alpha: JPEG has none
            pix.save(IMG / f"pcb_3d_{view}.jpg", jpg_quality=82)
            n += 1
    return n


# ------------------------------------------------------------------ simulation plots
LOOPS = [   # (csv stem in sim/out, legend, start of the row in the sim/results.md stability table)
    ("loop_OPA810_input_buffer__unity__634R_to_FDA___10k_LF_divider___7", "OPA810 入力バッファ",
     "| OPA810 input buffer (unity) |"),
    ("loop_THS4541_FDA__G_0_634__NG_3_0__49_9R_68pF_24_9R_15pF_AAF___AD", "THS4541 差動アンプ",
     "| THS4541 FDA (G 0.634, NG 3.0) |"),
    ("loop_OPA695_DDS_diff_amp__G_2__relay___500R_attenuator___20_pF", "OPA695 DDS 差動→単端",
     "| OPA695 DDS diff amp (G 2) |"),
    ("loop_OPA695_output_buffer__G__2__49_9R___1_m_coax_100_pF___50R", "OPA695 出力（50 Ω 負荷）",
     "| OPA695 output buffer (G +2) | 49.9R + 1 m coax 100 pF + 50R |"),
    ("loop_OPA192_LF_DAC_stage_Cf_2_2_nF__500R___20_pF", "OPA192 LF 出力", "| OPA192 LF DAC stage |"),
]


def phase_margin(row_start: str) -> str:
    """The phase margin as sim/run_sim.py reported it (sim/results.md), so the plot and the table agree."""
    for line in (ROOT / "sim" / "results.md").read_text().splitlines():
        if line.startswith(row_start):
            return line.split("|")[5].strip()
    raise SystemExit(f"sim/results.md: no row {row_start!r}")
PATHS = [
    ("path_E_I_MON_direct____ADC__diff_", "E/I MON → 高速 ADC（±2.5 V レンジ）"),
    ("path_E_I_MON__2_divider____ADC__diff_", "E/I MON → 高速 ADC（±5 V レンジ）"),
    ("path_E_I_MON_direct____LF_ADC", "E/I MON → 低速 ADC"),
    ("path_DDS_IOUT_full_scale____5_mA_side_____HF_EXC", "DDS → HF 励振（フルスケール）"),
    ("path_Output_buffer____BNC__50R_load_", "出力バッファ → BNC（50 Ω 負荷）"),
]


def read_csv(stem: str):
    with open(ROOT / "sim" / "out" / f"{stem}.csv", newline="") as fh:
        rows = [(float(r["freq_hz"]), float(r["mag_db"]), float(r["phase_deg"])) for r in csv.DictReader(fh)]
    return [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows]


def sim_plots() -> int:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        print("matplotlib missing: run with `--with matplotlib`; simulation plots skipped")
        return 0
    plt.rcParams["font.family"] = ["Hiragino Sans", "sans-serif"]
    plt.rcParams["axes.unicode_minus"] = False

    # loop gains: |T| and phase, the crossover and the phase margin marked
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6.4), sharex=True)
    for stem, name, row in LOOPS:
        f, m, p = read_csv(stem)
        f, m = np.array(f), np.array(m)
        p = np.degrees(np.unwrap(np.radians(p)))
        k = int(np.argmax(m < 0))                     # first point below 0 dB
        fc = float(np.interp(0, [m[k], m[k - 1]], [f[k], f[k - 1]]))
        pc = float(np.interp(fc, f, p))
        line, = a1.semilogx(f, m, label=f"{name}  PM {phase_margin(row)}°")
        a2.semilogx(f, p, color=line.get_color())
        a2.plot([fc], [pc], "o", color=line.get_color(), ms=4)
    a1.axhline(0, color="#888", lw=0.8)
    a2.axhline(-180, color="#c0392b", lw=0.8, ls="--")
    a1.set_ylabel("ループ利得 |T| [dB]")
    a2.set_ylabel("位相 [deg]")
    a2.set_xlabel("周波数 [Hz]")
    a1.set_ylim(-40, 130)
    a2.set_ylim(-270, 10)
    a1.legend(fontsize=8.5, loc="lower left")
    a1.set_title("アンプのループ安定性（ngspice、マクロモデル）: ●が利得 0 dB の点。位相余裕 PM = 180° + 位相")
    for a in (a1, a2):
        a.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    fig.savefig(IMG / "sim_loops.png", dpi=110)
    plt.close(fig)

    # signal paths: magnitude, 10 MHz marked
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for stem, name in PATHS:
        f, m, _ = read_csv(stem)
        ax.semilogx(f, m, label=name)
    ax.axvline(10e6, color="#888", lw=0.8, ls="--")
    ax.text(10.5e6, -95, "10 MHz", fontsize=9, color="#555")
    ax.set_xlim(10, 1e9)
    ax.set_ylim(-100, 10)
    ax.set_xlabel("周波数 [Hz]")
    ax.set_ylabel("利得 [dB]")
    ax.set_title("信号経路の周波数特性（ngspice）")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8.5, loc="lower left")
    fig.tight_layout()
    fig.savefig(IMG / "sim_paths.png", dpi=110)
    plt.close(fig)
    return 2


def main() -> int:
    IMG.mkdir(parents=True, exist_ok=True)
    svg = block_diagram()
    (IMG / "block_diagram.svg").write_text(svg, encoding="utf-8")
    (ROOT / "hardware" / "block_diagram.svg").write_text(svg, encoding="utf-8")
    s = sim_plots()
    try:
        import pymupdf as fitz
    except ImportError:
        print("PyMuPDF missing: run with `uv run --with pymupdf ...`; only the SVG and plots were written")
        return 1
    n = schematic_pages(fitz)
    if (ROOT / "build" / "pcb_place.svg").exists():
        (IMG / "pcb_floorplan.svg").write_text((ROOT / "build" / "pcb_place.svg").read_text(encoding="utf-8"),
                                               encoding="utf-8")
    m = pcb_pages(fitz)
    k = pcb_3d(fitz)
    print(f"wrote {IMG.relative_to(ROOT)}: block diagram, {n} schematic pages, {s} simulation plots, "
          f"floorplan, {m} PCB pages, {k} 3D views")
    return 0


if __name__ == "__main__":
    sys.exit(main())
