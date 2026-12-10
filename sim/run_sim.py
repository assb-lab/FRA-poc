#!/usr/bin/env python3
"""ngspice verification of the FRA-10M analog loops and signal paths.

    python3 sim/run_sim.py            # run everything, write sim/results.md + sim/out/*.csv
    uv run --with matplotlib python sim/run_sim.py --plots   # also sim/out/*.png

Loop gain is measured by voltage injection (Middlebrook) between the amplifier
output and its feedback network: T = -V(out side) / V(feedback side).  Phase margin
and gain margin are read from T.  Component values are taken from scripts/design.py
(the same numbers; kept literal here so each netlist is readable on its own).

Models: sim/models.lib (linear macro models from datasheet numbers, see the header
there).  Monte Carlo uses Python's random module with a fixed seed (reproducible).
"""
from __future__ import annotations

import cmath
import csv
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
MODELS = HERE / "models.lib"
NGSPICE = "ngspice"
PARAMS = ".param P2_810=200e6 GBW_SCALE_4541=1 GBW_SCALE_810=1\n"


def run(name: str, body: str, expr: str, start=10.0, stop=2e9, pts=100, params: str = PARAMS) -> list[tuple]:
    """Run one AC analysis; return [(f, complex)] of the ngspice expression `expr`."""
    with tempfile.TemporaryDirectory() as td:
        data = Path(td) / "d.txt"
        net = (f"* {name}\n.include {MODELS}\n{params}{body}\n.control\nset noaskquit\n"
               f"ac dec {pts} {start} {stop}\nlet h = {expr}\nwrdata {data} h\n.endc\n.end\n")
        (Path(td) / "c.cir").write_text(net)
        res = subprocess.run([NGSPICE, "-b", str(Path(td) / "c.cir")], capture_output=True, text=True)
        if not data.exists():
            raise SystemExit(f"{name}: ngspice failed\n{res.stdout[-2000:]}\n{res.stderr[-2000:]}")
        rows = []
        for line in data.read_text().split("\n"):
            v = line.split()
            if len(v) >= 3:
                rows.append((float(v[0]), complex(float(v[1]), float(v[2]))))
        return rows


def db(z: complex) -> float:
    return 20 * math.log10(max(abs(z), 1e-30))


def deg(z: complex) -> float:
    return math.degrees(cmath.phase(z))


def margins(rows) -> dict:
    """Crossover, phase margin, gain margin of a loop gain T(f) (unwrapped phase)."""
    ph, prev, off = [], None, 0.0
    for f, z in rows:
        p = deg(z)
        if prev is not None and p - prev > 180:
            off -= 360
        elif prev is not None and p - prev < -180:
            off += 360
        prev = p
        ph.append(p + off)
    fc = pm = None
    for i in range(1, len(rows)):
        if abs(rows[i - 1][1]) >= 1 > abs(rows[i][1]):
            fc, pm = rows[i][0], 180 + ph[i]
            break
    gm = f180 = None
    # phase reference: T at low frequency is positive real (|T|>>1, phase 0)
    for i in range(1, len(rows)):
        if ph[i - 1] > -180 >= ph[i]:
            f180, gm = rows[i][0], -db(rows[i][1])
            break
    return {"fc": fc, "pm": pm, "f180": f180, "gm": gm, "t_dc_db": db(rows[0][1])}


def fmt_f(f) -> str:
    if f is None:
        return "> 1 GHz"
    return f"{f / 1e6:.1f} MHz" if f >= 1e6 else f"{f / 1e3:.1f} kHz"


def at(rows, f0: float) -> complex:
    best = min(rows, key=lambda r: abs(math.log(r[0] / f0)))
    return best[1]


def save_csv(name: str, rows) -> None:
    OUT.mkdir(exist_ok=True)
    with open(OUT / f"{name}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["freq_hz", "mag_db", "phase_deg"])
        for f, z in rows:
            w.writerow([f"{f:.6g}", f"{db(z):.4f}", f"{deg(z):.4f}"])


# ------------------------------------------------------------------ circuits
def afe_body(direct=True, tol=None, gbw4541=1.0) -> str:
    """E/I MON front end, source 50 ohm -> relay -> OPA810 -> THS4541 -> AAF -> ADC input."""
    t = tol or {}
    g = lambda k, v: v * t.get(k, 1.0)  # noqa: E731
    inp = ("Rs src in 50\nRrin in 0 1Meg\nRprot in bin 1e-3\n" if direct else
           f"Rs src in 50\nRdt in divm {g('rdt', 499e3)}\nCdt in divm {g('cdt', 12e-12)}\n"
           f"Rdb divm 0 {g('rdb', 499e3)}\nCdb divm 0 {g('cdb', 6.8e-12)}\nRprot divm bin 1e-3\n")
    return f"""Vsrc src 0 ac 1
{inp}Crel bin 0 {g('crel', 1e-12)}
Rbin bin bufin 220
Cd bufin 0 {g('cd', 3e-12)}
XU1 bufin buf buf OPA810M
Ctr buf 0 {g('ctr', 5e-12)}
Rg1 buf inm {g('rg1', 634)}
Rg2 inp 0 {g('rg2', 634)}
Rf1 inm op {g('rf1', 402)}
Rf2 inp om {g('rf2', 402)}
Rx inp inm 604
Vcm vocm 0 0.95
XU2 inp inm op om vocm THS4541M
Ra1 op ap {g('ra1', 49.9)}
Ra2 om am {g('ra2', 49.9)}
Ca ap am {g('ca', 68e-12)}
Rb1 ap adp {g('rb1', 24.9)}
Rb2 am adm {g('rb2', 24.9)}
Cb adp adm {g('cb', 15e-12)}
Radc adp adm 8k
Cadc adp adm 7p
Rlf1 buf lfd {g('rlf1', 5.62e3)}
Rlf2 lfd 0 {g('rlf2', 4.42e3)}
Rlf3 lfd lf {g('rlf3', 1e3)}
Clf lf 0 {g('clf', 2.2e-9)}
Rads lf 0 330k
"""


def loop_opa810() -> str:
    return """Vsrc src 0 0
Rs src bin 50
Rbin bin bufin 220
Cd bufin 0 3p
XU1 bufin fb o OPA810M
Vinj o fb ac 1
Ctr o 0 5p
Rg1 o x 634
Rx2 x 0 1
Rlf o lfd 5.62k
Rlf2 lfd 0 4.42k
Rlf3 lfd lf 1k
Clf lf 0 2.2n
Cprobe o 0 2p
"""


def loop_ths4541(gbw=1.0) -> str:
    # differential injection in both feedback paths
    return """Rg1 0 inm 634
Rg2 inp 0 634
Rx inp inm 604
Rf1 inm fbp 402
Rf2 inp fbm 402
Vip op fbp ac 0.5
Vim om fbm ac -0.5
Vcm vocm 0 0.95
XU2 inp inm op om vocm THS4541M
Ra1 op ap 49.9
Ra2 om am 49.9
Ca ap am 68p
Rb1 ap adp 24.9
Rb2 am adm 24.9
Cb adp adm 15p
Radc adp adm 8k
Cadc adp adm 7p
"""


def loop_diffamp() -> str:
    return """Rsp p4 0 60
Rsn n4 0 60
Rt p4 n4 120
Rg1 p4 ain 499
Rf ain fb 1k
Vinj o fb ac 1
Rg2 n4 aip 499
Rgnd aip 0 1k
XU3 aip ain o OPA695M
Crel o 0 3p
Rload o 0 500
Cload o 0 20p
"""


def loop_outbuf(load: str) -> str:
    lo = {"50R": "Rl bnc 0 50", "1M": "Rl bnc 0 1Meg", "open": "Rl bnc 0 1G"}[load]
    return f"""Vin att 0 0
Rsrc att in 45
XU4 in fb2 o OPA695M
Vinj o fbn ac 1
Rf fbn fb2 511
Rg fb2 0 511
Rb o buf 49.9
Crel buf 0 2p
Lrel buf rel 10n
Ccab rel 0 100p
{lo}
"""


def loop_opa192() -> str:
    return """Vdac dac 0 0
R1 dac sum 10k
R2 sum fb 4.02k
C2 sum fb 2.2n
Vinj o fb ac 1
Cref ref 0 100n
Rref ref 0 8.6k
XU5 ref sum o OPA192M
Crel o 0 3p
Rload o 0 500
Cload o 0 20p
"""


def dds_path() -> str:
    # IOUT/IOUTB full-scale AC: +-5 mA on each output in antiphase (IFS 10 mA), 49.9 ohm to AVDD (AC ground)
    return """Iop 0 ioutp ac 5m
Ion 0 ioutn ac -5m
Rp ioutp 0 49.9
Rn ioutn 0 49.9
C1 ioutp ioutn 22p
L1 ioutp p2 270n
L2 ioutn n2 270n
C3 p2 n2 68p
L3 p2 p4 270n
L4 n2 n4 270n
C5 p4 n4 22p
Rt p4 n4 120
Rg1 p4 ain 499
Rf ain o 1k
Rg2 n4 aip 499
Rgnd aip 0 1k
XU3 aip ain o OPA695M
Rload o 0 500
Cload o 0 20p
"""


def exc_out(load: str) -> str:
    lo = {"50R": "Rl bnc 0 50", "1M": "Rl bnc 0 1Meg"}[load]
    return f"""Vin att 0 ac 1
XU4 att fb2 o OPA695M
Rf o fb2 511
Rg fb2 0 511
Rb o buf 49.9
Lrel buf rel 10n
Ccab rel 0 100p
Rcab rel bnc 0.1
{lo}
"""


def lf_dac_path() -> str:
    return """Vdac dac 0 ac 1
R1 dac sum 10k
R2 sum o 4.02k
C2 sum o 2.2n
Cref ref 0 100n
Rref ref 0 8.6k
XU5 ref sum o OPA192M
Rload o 0 500
Cload o 0 20p
"""


# ------------------------------------------------------------------ main
def main() -> int:
    OUT.mkdir(exist_ok=True)
    md = ["# SPICE verification (ngspice, generated by sim/run_sim.py)", "",
          "Models: `sim/models.lib` (linear macro models from datasheet numbers; second poles ASSUMED, "
          "see header). Loop gain by voltage injection; PM = phase margin at |T| = 1; GM = -|T| at -180 deg.",
          "", "## Loop stability", "",
          "| Loop | Load / condition | T(dc) dB | f_c (MHz) | PM (deg) | GM (dB) | Verdict |",
          "|---|---|---|---|---|---|---|"]
    loops = [
        ("OPA810 input buffer (unity)", "634R to FDA + 10k LF divider + 7 pF", loop_opa810(), "-v(o)/v(fb)", PARAMS),
        ("OPA810 input buffer, 2nd pole 100 MHz", "sensitivity: P2 halved", loop_opa810(), "-v(o)/v(fb)",
         ".param P2_810=100e6 GBW_SCALE_4541=1 GBW_SCALE_810=1\n"),
        ("THS4541 FDA (G 0.634, NG 3.0)", "49.9R/68pF/24.9R/15pF AAF + ADC 8k||7pF", loop_ths4541(),
         "-(v(op)-v(om))/(v(fbp)-v(fbm))", PARAMS),
        ("THS4541 FDA, GBW +30 %", "sensitivity", loop_ths4541(), "-(v(op)-v(om))/(v(fbp)-v(fbm))",
         ".param P2_810=200e6 GBW_SCALE_4541=1.3 GBW_SCALE_810=1\n"),
        ("OPA695 DDS diff amp (G 2)", "relay + 500R attenuator + 20 pF", loop_diffamp(), "-v(o)/v(fb)", PARAMS),
        ("OPA695 output buffer (G +2)", "49.9R + 1 m coax 100 pF + 50R", loop_outbuf("50R"), "-v(o)/v(fbn)", PARAMS),
        ("OPA695 output buffer (G +2)", "49.9R + 1 m coax 100 pF + 1 MOhm", loop_outbuf("1M"), "-v(o)/v(fbn)", PARAMS),
        ("OPA192 LF DAC stage", "Cf 2.2 nF, 500R + 20 pF", loop_opa192(), "-v(o)/v(fb)", PARAMS),
    ]
    summary_ok = True
    for name, cond, body, expr, params in loops:
        rows = run(name, body, expr, params=params)
        m = margins(rows)
        save_csv("loop_" + "".join(ch if ch.isalnum() else "_" for ch in name + "_" + cond)[:60], rows)
        ok = m["pm"] is not None and m["pm"] >= 45 and (m["gm"] is None or m["gm"] >= 6)
        summary_ok &= ok
        gm_s = "n/a" if m["gm"] is None else f"{m['gm']:.1f}"
        md.append(f"| {name} | {cond} | {m['t_dc_db']:.1f} | {(m['fc'] or 0) / 1e6:.1f} | {m['pm']:.1f} | "
                  f"{gm_s} | {'OK (PM>=45, GM>=6)' if ok else 'CHECK'} |")
        print(f"{name:<42} {cond:<44} fc={(m['fc'] or 0)/1e6:8.1f} MHz PM={m['pm']:6.1f} GM={m['gm']}")

    md += ["", "Not simulated (no vendor model usable in ngspice): TPS62933F buck loops (internal compensation; "
           "L/Cout per TI Table 10-2), LM27762 / LP5907 / TPS7A20 / TPS723 LDO loops (output capacitors per the "
           "datasheet stability requirements: 2.2 uF / 1 uF / 1 uF / 2.2 uF ceramic). These must be checked on the "
           "bench (load-step, and Bode with an injection transformer for the bucks).", ""]

    # ---------------------------------------------------------------- signal paths
    md += ["## Signal paths (small-signal AC)", "",
           "| Path | 1 kHz | 1 MHz | 10 MHz | -3 dB | 40 MHz | 240 MHz |", "|---|---|---|---|---|---|---|"]

    def path(name, body, expr, ref=None):
        rows = run(name, body, expr, start=1, stop=1e9)
        save_csv("path_" + "".join(ch if ch.isalnum() else "_" for ch in name)[:50], rows)
        g0 = at(rows, 1e3)
        bw = next((f for f, z in rows if f > 1e3 and abs(z) < abs(g0) / math.sqrt(2)), None)
        cell = lambda f: f"{db(at(rows, f)):.2f} dB / {deg(at(rows, f)):.1f} deg"  # noqa: E731
        md.append(f"| {name} | {cell(1e3)} | {cell(1e6)} | {cell(10e6)} | "
                  f"{fmt_f(bw)} | {cell(40e6)} | {cell(240e6)} |")
        return rows

    path("E/I MON direct -> ADC (diff)", afe_body(True), "v(adp)-v(adm)")
    path("E/I MON /2 divider -> ADC (diff)", afe_body(False), "v(adp)-v(adm)")
    path("E/I MON direct -> LF ADC", afe_body(True), "v(lf)")
    path("DDS IOUT full scale (+-5 mA/side) -> HF_EXC", dds_path(), "v(o)")
    path("LF DAC -> LF_EXC", lf_dac_path(), "v(o)")
    path("Output buffer -> BNC (50R load)", exc_out("50R"), "v(bnc)")
    path("Output buffer -> BNC (1M load)", exc_out("1M"), "v(bnc)")
    md += ["", "Expected: HF ADC path gain 0.634 x ADC-input divider (8k load) ~ -4.0 dB; /2 path -6 dB lower; "
           "LF path 0.44 (-7.1 dB) with a 21 kHz pole; DDS full scale -> +-0.52 V (-5.7 dBV) at HF_EXC with the "
           "image at 240 MHz (250 MHz SYSCLK - 10 MHz) about 70 dB down; LF DAC stage gain 0.4 (-8 dB), 18 kHz pole. "
           "Phases include the inverting stages (180 deg). The HF ADC path droops 1.3 dB / 48 deg at 10 MHz "
           "(AAF), identical in E and I and removed by calibration; its 40 MHz rejection is only ~9 dB, so "
           "harmonics that alias onto the measurement frequency (4th and 6th of 10 MHz at 25 MSPS) rely on the "
           "excitation purity (open issue).", ""]

    # ---------------------------------------------------------------- Monte Carlo E/I matching
    rnd = random.Random(20261210)
    n = 200
    dphi, dgain = [], []
    for _ in range(n):
        def tol_set():
            t = {}
            for k in ("rg1", "rg2", "rf1", "rf2", "ra1", "ra2", "rb1", "rb2", "rlf1", "rlf2", "rlf3"):
                t[k] = 1 + rnd.uniform(-0.001, 0.001)       # 0.1 % resistors (uniform)
            for k in ("ca", "cb", "clf"):
                t[k] = 1 + rnd.uniform(-0.01, 0.01)         # NP0 +-1 % (F tolerance, YAGEO CC0603FRNPO9BN)
            return t
        e = run("mc_e", afe_body(True, tol_set()), "v(adp)-v(adm)", start=10e6, stop=10e6, pts=1)
        i = run("mc_i", afe_body(True, tol_set()), "v(adp)-v(adm)", start=10e6, stop=10e6, pts=1)
        r = e[0][1] / i[0][1]
        dphi.append(deg(r))
        dgain.append((abs(r) - 1) * 100)
    dphi.sort()
    dgain.sort()
    q = lambda v, p: v[min(len(v) - 1, int(p * len(v)))]  # noqa: E731
    sd = lambda v: math.sqrt(sum((x - sum(v) / len(v)) ** 2 for x in v) / (len(v) - 1))  # noqa: E731
    md += ["## Monte Carlo: E/I channel mismatch at 10 MHz (before calibration)", "",
           f"{n} runs, seed 20261210, 0.1 % resistors and +-1 % NP0 capacitors uniform, amplifiers nominal, "
           "PCB parasitics not included.", "",
           "| Quantity | std | 2.5 % | 97.5 % |", "|---|---|---|---|",
           f"| phase(E/I) deg | {sd(dphi):.3f} | {q(dphi, 0.025):.3f} | {q(dphi, 0.975):.3f} |",
           f"| gain(E/I) - 1 % | {sd(dgain):.3f} | {q(dgain, 0.025):.3f} | {q(dgain, 0.975):.3f} |", "",
           "Amplifier GBW spread, relay/connector and PCB parasitics are not included and will add to this; "
           "the 0.1 deg / 0.1 % stretch target therefore relies on the 2-channel complex calibration of spec "
           "section 8.6 (same signal into both inputs).", ""]
    md.append(f"Overall loop verdict: {'all loops PM >= 45 deg and GM >= 6 dB' if summary_ok else 'SEE CHECK ROWS'}")
    (HERE / "results.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[-12:]))

    if "--plots" in sys.argv:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        for p in sorted(OUT.glob("*.csv")):
            fr, mg, ph = [], [], []
            with open(p) as fh:
                for row in csv.DictReader(fh):
                    fr.append(float(row["freq_hz"]))
                    mg.append(float(row["mag_db"]))
                    ph.append(float(row["phase_deg"]))
            fig, (a1, a2) = plt.subplots(2, 1, sharex=True, figsize=(7, 5))
            a1.semilogx(fr, mg)
            a1.set_ylabel("dB")
            a1.grid(True, which="both", alpha=0.3)
            a2.semilogx(fr, ph)
            a2.set_ylabel("deg")
            a2.set_xlabel("Hz")
            a2.grid(True, which="both", alpha=0.3)
            a1.set_title(p.stem)
            fig.tight_layout()
            fig.savefig(p.with_suffix(".png"), dpi=90)
            plt.close(fig)
    return 0 if summary_ok else 1


if __name__ == "__main__":
    sys.exit(main())
