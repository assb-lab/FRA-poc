#!/usr/bin/env python3
"""E/I front-end transfer data for the accuracy map (accuracy/, spec section 12).

    python3 sim/mc_mismatch.py        # ~3 min; writes sim/out/mc/*.csv

Outputs (sim/out/mc/, kept out of sim/out/*.csv which run_sim.py --plots globs):
  mismatch_{hf,lf}_{direct,div2}.csv  Monte Carlo of the E/I channel ratio H_E/H_I versus
                                      frequency: std and 95th percentile of |gain-1| and |phase|.
                                      This is the channel mismatch BEFORE per-unit calibration.
  nominal.csv                         nominal transfer input -> HF ADC (diff) and -> LF ADC for
                                      both input ranges, and the change of the HF/LF transfer for
                                      +1 % GBW of both amplifiers of one channel (temperature drift).

Each Monte Carlo run draws two independent channels (E and I) and simulates both with the same
netlist as run_sim.py (run_sim.afe_body).  Tolerances (uniform, independent between the channels;
conservative, parts from one reel are correlated):
  resistors 0.1 % (thin film, scripts/design.py), NP0 filter capacitors 1 %,
  divider compensation 12 pF 5 % and 6.8 pF +-0.25 pF (C0G),
  ASSUMED: buffer input node (BAV99 + pad) 3 pF +-0.5 pF, buffer output node 5 pF +-1 pF,
  relay contact node 1 pF +-0.3 pF, OPA810 / THS4541 GBW +-10 % (datasheets give typical only).
"""
from __future__ import annotations

import csv
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_sim as R  # noqa: E402

N = 200
SEED = 20261211
OUTDIR = R.OUT / "mc"
HF_EXPR, LF_EXPR = "v(adp)-v(adm)", "v(lf)"
HF_SPAN = (100.0, 10e6)       # HF ADC path is used from the LF/HF crossover (~1 kHz) upward
LF_SPAN = (0.01, 10e3)
NOM_SPAN = (0.01, 100e6)      # nominal up to 100 MHz for harmonic-alias rejection
PTS = 5                       # points per decade (the map interpolates in log f)


def draw(rnd: random.Random) -> tuple[dict, str]:
    t = {}
    for k in ("rg1", "rg2", "rf1", "rf2", "ra1", "ra2", "rb1", "rb2", "rlf1", "rlf2", "rlf3", "rdt", "rdb"):
        t[k] = 1 + rnd.uniform(-0.001, 0.001)
    for k in ("ca", "cb", "clf"):
        t[k] = 1 + rnd.uniform(-0.01, 0.01)
    t["cdt"] = 1 + rnd.uniform(-0.05, 0.05)
    t["cdb"] = 1 + rnd.uniform(-0.25, 0.25) / 6.8
    t["cd"] = 1 + rnd.uniform(-0.5, 0.5) / 3.0
    t["ctr"] = 1 + rnd.uniform(-1.0, 1.0) / 5.0
    t["crel"] = 1 + rnd.uniform(-0.3, 0.3)
    params = (f".param P2_810=200e6 GBW_SCALE_4541={1 + rnd.uniform(-0.1, 0.1):.6f} "
              f"GBW_SCALE_810={1 + rnd.uniform(-0.1, 0.1):.6f}\n")
    return t, params


def sd(v: list[float]) -> float:
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def p95(v: list[float]) -> float:
    return sorted(abs(x) for x in v)[math.ceil(0.95 * len(v)) - 1]


def monte_carlo(path: str, direct: bool) -> Path:
    expr, (lo, hi) = (HF_EXPR, HF_SPAN) if path == "hf" else (LF_EXPR, LF_SPAN)
    rnd = random.Random(SEED + (0 if direct else 1) + (0 if path == "hf" else 10))
    ratios: list[list[complex]] = []
    freqs: list[float] = []
    for _ in range(N):
        tE, pE = draw(rnd)
        tI, pI = draw(rnd)
        e = R.run("mc_e", R.afe_body(direct, tE), expr, lo, hi, PTS, params=pE)
        i = R.run("mc_i", R.afe_body(direct, tI), expr, lo, hi, PTS, params=pI)
        freqs = [f for f, _ in e]
        ratios.append([a / b for (_, a), (_, b) in zip(e, i)])
    out = OUTDIR / f"mismatch_{path}_{'direct' if direct else 'div2'}.csv"
    with out.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["freq_hz", "gain_std_pct", "gain_p95_pct", "phase_std_deg", "phase_p95_deg", "runs", "seed"])
        for k, f in enumerate(freqs):
            g = [(abs(r[k]) - 1) * 100 for r in ratios]
            p = [math.degrees(math.atan2(r[k].imag, r[k].real)) for r in ratios]
            w.writerow([f"{f:.6g}", f"{sd(g):.5f}", f"{p95(g):.5f}", f"{sd(p):.6f}", f"{p95(p):.6f}", N,
                        SEED])
    return out


def nominal() -> Path:
    lo, hi = NOM_SPAN
    gbw = ".param P2_810=200e6 GBW_SCALE_4541=1.01 GBW_SCALE_810=1.01\n"
    cols: dict[str, list[tuple[float, complex]]] = {}
    for rng, direct in (("direct", True), ("div2", False)):
        for path, expr in (("hf", HF_EXPR), ("lf", LF_EXPR)):
            cols[f"{path}_{rng}"] = R.run("nom", R.afe_body(direct), expr, lo, hi, PTS)
            cols[f"{path}_{rng}_gbw"] = R.run("gbw", R.afe_body(direct), expr, lo, hi, PTS, params=gbw)
    out = OUTDIR / "nominal.csv"
    keys = [f"{p}_{r}" for r in ("direct", "div2") for p in ("hf", "lf")]
    with out.open("w", newline="") as fh:
        w = csv.writer(fh)
        head = ["freq_hz"]
        for k in keys:
            head += [f"{k}_gain", f"{k}_phase_deg", f"{k}_dgain_pct_per_pct_gbw", f"{k}_dphase_deg_per_pct_gbw"]
        w.writerow(head)
        for n, (f, _) in enumerate(cols[keys[0]]):
            row = [f"{f:.6g}"]
            for k in keys:
                h, hg = cols[k][n][1], cols[k + "_gbw"][n][1]
                d = hg / h
                row += [f"{abs(h):.6g}", f"{math.degrees(math.atan2(h.imag, h.real)):.4f}",
                        f"{(abs(d) - 1) * 100:.6g}", f"{math.degrees(math.atan2(d.imag, d.real)):.6g}"]
            w.writerow(row)
    return out


def main() -> int:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    print("wrote", nominal().relative_to(HERE.parent))
    for path in ("hf", "lf"):
        for direct in (True, False):
            print("wrote", monte_carlo(path, direct).relative_to(HERE.parent), f"({N} runs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
