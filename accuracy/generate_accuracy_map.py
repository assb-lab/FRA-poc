#!/usr/bin/env python3
"""Theoretical accuracy map of the FRA-10M (design spec section 12) - FRA alone, no external device.

    python3 sim/mc_mismatch.py                                             # SPICE inputs (~3 min)
    uv run --with numpy --with matplotlib --with pyyaml python3 accuracy/generate_accuracy_map.py

Reads accuracy/model_assumptions.yaml and sim/out/mc/*.csv and writes, in accuracy/:
  theoretical_grid.csv            every grid point: errors (95 % bound, RSS and linear), 1-sigma random
                                  part, dominant term, status / invalid reason, model version
  error_budget.csv                each error term at representative points
  summary.md                      key numbers (generated; README.md quotes them)
  theoretical_magnitude.{png,svg} |ratio| error contours 0.1/0.3/1/3/10 %
  theoretical_phase.{png,svg}     phase error contours 0.1/0.3/1/3/10 deg
  theoretical_invalid_regions.{png,svg}  dominant error term and masked regions
  measurement_template.csv        columns for measured data (section 12.3); no measured maps exist

What is mapped: the complex ratio of the two inputs (E MON / I MON) measured by the FRA, one channel
at a fixed amplitude and the other swept (the channels are identical, so the map holds for either
one swept).  Converting to |Z| needs the external instrument's monitor transfer functions and current
ranges, which are not given; no |Z| map is produced.
Every value is a model prediction (data_type = theory, unverified).
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MC = ROOT / "sim" / "out" / "mc"
KB = 1.380649e-23

# design constants of the THS4541 stage (scripts/design.py)
RF, RG, RX = 402.0, 634.0, 604.0

TERMS = {  # name: (kind, basis, removed by per-unit calibration, group, label)
    "random_noise":      ("random", "datasheet+design (1/f below 1 kHz assumed)", "no", "random", "ランダム雑音"),
    "channel_mismatch":  ("systematic", "simulation (tolerances partly assumed)", "yes", "cal", "E/I チャネル不整合"),
    "static_skew":       ("systematic", "assumed", "yes", "cal", "E/I 経路の時間差"),
    "cal_reference":     ("systematic", "assumed", "residual", "cal", "校正用分配の非対称"),
    "cal_noise":         ("random", "derived", "residual", "cal", "校正測定の雑音"),
    "temperature_drift": ("systematic", "datasheet+assumed", "residual", "cal", "温度ドリフト"),
    "crosstalk":         ("systematic", "assumed", "no", "coupling", "E↔I クロストーク"),
    "excitation_leak":   ("systematic", "assumed", "no", "coupling", "励振の漏れ込み"),
    "harmonic_alias":    ("systematic", "assumed", "no", "coupling", "高調波の折返し"),
}
GROUPS = {"random": "ランダム雑音", "coupling": "クロストーク・励振漏れ・高調波（主に仮定値）",
          "cal": "チャネル不整合・校正残差・温度ドリフト"}


def val(x):
    return x["value"] if isinstance(x, dict) else x


# ---------------------------------------------------------------- inputs
class Afe:
    """SPICE-derived transfer data, interpolated in log f (clamped at the ends)."""

    def __init__(self):
        self.nom = self._read(MC / "nominal.csv")
        self.mm = {(p, r): self._read(MC / f"mismatch_{p}_{r}.csv") for p in ("hf", "lf") for r in ("direct", "div2")}

    @staticmethod
    def _read(path: Path) -> dict[str, np.ndarray]:
        if not path.exists():
            raise SystemExit(f"{path.relative_to(ROOT)} missing: run python3 sim/mc_mismatch.py first")
        with path.open() as fh:
            rows = list(csv.DictReader(fh))
        return {k: np.array([float(r[k]) for r in rows]) for k in rows[0]}

    @staticmethod
    def _interp(tab: dict, key: str, f) -> np.ndarray:
        return np.interp(np.log10(f), np.log10(tab["freq_hz"]), tab[key])

    def gain(self, path, rng, f):
        return self._interp(self.nom, f"{path}_{rng}_gain", f)

    def gbw_sens(self, path, rng, f):
        return (np.abs(self._interp(self.nom, f"{path}_{rng}_dgain_pct_per_pct_gbw", f)),
                np.abs(self._interp(self.nom, f"{path}_{rng}_dphase_deg_per_pct_gbw", f)))

    def mismatch(self, path, rng, f):
        t = self.mm[(path, rng)]
        return self._interp(t, "gain_p95_pct", f), self._interp(t, "phase_p95_deg", f)


class Model:
    def __init__(self, cfg: dict, afe: Afe):
        self.c, self.afe = cfg, afe
        n, s = cfg["noise"], cfg["systematic"]
        self.n = {k: val(v) for k, v in n.items()}
        self.s = {k: val(v) for k, v in s.items()}
        self.kT4 = 4 * KB * self.n["temperature_k"]
        self.fs_hf = self.n["adc3662_fs_hz"]

    # ---- noise, one-sided density referred to the FRA input (V/sqrt(Hz))
    def e_opa(self, f):
        w, k = self.n["opa810_en_white_nv"] * 1e-9, self.n["opa810_en_1khz_nv"] * 1e-9
        fc = 1000.0 * ((k / w) ** 2 - 1)
        return w * np.sqrt(1 + fc / f)

    def e_post_hf(self):
        n = self.n
        vfs_rms = n["adc3662_fs_vpp_diff"] / 2 / math.sqrt(2)
        e_adc = vfs_rms * 10 ** (-n["adc3662_snr_dbfs"] / 20) / math.sqrt(self.fs_hf / 2)
        q = n["adc3662_fs_vpp_diff"] / 2 ** n["ddc_output_bits"]
        e_q = q / math.sqrt(12 * n["ddc_output_rate_hz"])
        kT4 = self.kT4
        fda2 = ((n["ths4541_en_nv"] * 1e-9 * n["ths4541_noise_gain"]) ** 2
                + 2 * kT4 * RF + 2 * kT4 * RF ** 2 / RG + 4 * kT4 * RF ** 2 / RX)
        return math.sqrt(e_adc ** 2 + e_q ** 2 + fda2), {"adc": e_adc, "ddc_q": e_q, "fda": math.sqrt(fda2)}

    def e_post_lf(self):
        n = self.n
        return n["ads131m02_fs_v"] / math.sqrt(2) * 10 ** (-n["ads131m02_dr_db"] / 20) / math.sqrt(
            n["ads131m02_noise_bw_hz"])

    def e_in(self, path, rng, f):
        n = self.n
        post = self.e_post_hf()[0] if path == "hf" else self.e_post_lf()
        e_res2 = self.kT4 * (n["source_resistance_ohm"] + n["series_resistance_ohm"])
        buf = np.sqrt(self.e_opa(f) ** 2 + e_res2 + (post / self.afe.gain(path, "direct", f)) ** 2)
        if rng == "direct":
            return buf
        rth, ct = n["divider_thevenin_ohm"], n["divider_total_c_f"]
        e_div = np.sqrt(self.kT4 * rth) / np.sqrt(1 + (2 * np.pi * f * rth * ct) ** 2)
        hdiv = self.afe.gain(path, "div2", f) / self.afe.gain(path, "direct", f)
        return np.sqrt(buf ** 2 + e_div ** 2) / hdiv

    # ---- helpers
    def range_of(self, a):
        r = self.c["ranges"]
        lim_d = r["headroom"] * r["direct"]["full_scale_v"]
        return np.where(a <= lim_d * (1 + 1e-9), "direct", "div2")

    def saturated(self, a):
        r = self.c["ranges"]
        return a > r["headroom"] * r["div2"]["full_scale_v"] * (1 + 1e-9)

    def t_eff(self, f, t):
        cyc = np.maximum(self.c["grid"]["min_cycles"], np.ceil(t * f - 1e-9))
        return cyc / f

    # ---- all terms for one (path, range) block; f, a_var are broadcast arrays
    def terms(self, f, a_var, a_fix, path, rng_var, rng_fix, t, calibrated):
        s, k95 = self.s, self.c["combine"]["random_k95"]
        out = {}
        te = self.t_eff(f, t)
        enbw = self.n["window_enbw_bins"]
        sig = np.sqrt((self.e_in(path, rng_var, f) / a_var) ** 2 + (self.e_in(path, rng_fix, f) / a_fix) ** 2) \
            * np.sqrt(enbw / te)
        out["random_noise"] = (100 * k95 * sig, np.degrees(k95 * sig))
        zero = np.zeros_like(sig)
        if not calibrated:
            if rng_var == rng_fix:
                g, p = self.afe.mismatch(path, rng_var, f)
            else:  # each channel against its nominal: pair p95 / sqrt(2) per channel, RSS of the two
                g1, p1 = self.afe.mismatch(path, rng_var, f)
                g2, p2 = self.afe.mismatch(path, rng_fix, f)
                g, p = np.sqrt((g1 ** 2 + g2 ** 2) / 2), np.sqrt((p1 ** 2 + p2 ** 2) / 2)
            out["channel_mismatch"] = (g + zero, p + zero)
            out["static_skew"] = (zero, 360 * f * s["static_skew_ps"] * 1e-12 + zero)
        else:
            out["cal_reference"] = (s["cal_reference_gain_pct"] + zero,
                                    360 * f * s["cal_reference_skew_ps"] * 1e-12 + zero)
            fsr = self.c["ranges"]
            acal_v = s["cal_amplitude_fraction_of_fs"] * fsr[rng_var]["full_scale_v"]
            acal_f = s["cal_amplitude_fraction_of_fs"] * fsr[rng_fix]["full_scale_v"]
            tc = self.t_eff(f, s["cal_integration_s"])
            sc = np.sqrt((self.e_in(path, rng_var, f) / acal_v) ** 2 + (self.e_in(path, rng_fix, f) / acal_f) ** 2) \
                * np.sqrt(enbw / tc)
            out["cal_noise"] = (100 * k95 * sc + zero, np.degrees(k95 * sc) + zero)
            dt = self.c["grid"]["delta_t_c"]
            g_r = math.sqrt(2) * s["gain_ratio_pairs_per_channel"] * s["resistor_tcr_ppm"] * 1e-6 * dt * 100
            u = math.sqrt(2) * s["gbw_untracked_fraction"] * s["gbw_tc_pct_per_c"] * dt  # % GBW, untracked
            sg1, sp1 = self.afe.gbw_sens(path, rng_var, f)
            sg2, sp2 = self.afe.gbw_sens(path, rng_fix, f)
            out["temperature_drift"] = (np.sqrt(g_r ** 2 + (u * np.maximum(sg1, sg2)) ** 2) + zero,
                                        u * np.maximum(sp1, sp2) + zero)
        x = np.maximum(10 ** (s["crosstalk_db_at_10mhz"] / 20) * f / 10e6, 10 ** (s["crosstalk_floor_db"] / 20))
        ex = x * np.sqrt((a_fix / a_var) ** 2 + (a_var / a_fix) ** 2)
        out["crosstalk"] = (100 * ex, np.degrees(ex))
        aexc = s["excitation_amp_v"]
        lk = aexc * np.maximum(10 ** (s["excitation_leak_db_at_10mhz"] / 20) * f / 10e6,
                               10 ** (s["excitation_leak_floor_db"] / 20))
        el = lk * np.sqrt(1 / a_var ** 2 + 1 / a_fix ** 2)
        out["excitation_leak"] = (100 * el, np.degrees(el))
        if path == "hf":
            h = 10 ** (s["harmonic_dbc"] / 20)
            tot = zero.copy()
            for k in s["harmonic_orders"]:
                fa = np.mod(k * f, self.fs_hf)
                fa = np.where(fa > self.fs_hf / 2, self.fs_hf - fa, fa)
                d = np.abs(fa - f)
                supp = np.minimum(1.0, 1.0 / np.maximum(np.pi * d * te, 1e-300))
                rej = self.afe.gain("hf", rng_var, k * f) / self.afe.gain("hf", rng_var, f)
                tot = tot + h * rej * supp
            eh = math.sqrt(2) * tot
            out["harmonic_alias"] = (100 * eh, np.degrees(eh))
        else:
            out["harmonic_alias"] = (zero, zero)
        return out

    def evaluate(self, f, a_var, t, calibrated, equal=False):
        """f: (nf,) a_var: (na,) -> dict of 2-D arrays (nf, na).

        equal=False: the other channel is fixed at grid.fixed_channel_amp_v.
        equal=True:  both channels at the swept amplitude (E/I amplitude ratio 1)."""
        cfg = self.c
        F, A = np.meshgrid(f, a_var, indexing="ij")
        a_fix = cfg["grid"]["fixed_channel_amp_v"]
        rng_fix = str(self.range_of(np.array(a_fix)))
        path = np.where(F < cfg["paths"]["lf_hf_crossover_hz"], "lf", "hf")
        rngv = self.range_of(A)
        names = list(TERMS)
        mag = {k: np.zeros_like(F) for k in names}
        ph = {k: np.zeros_like(F) for k in names}
        for p in ("lf", "hf"):
            for r in ("direct", "div2"):
                m = (path == p) & (rngv == r)
                if not m.any():
                    continue
                res = self.terms(F[m], A[m], A[m] if equal else a_fix, p, r, r if equal else rng_fix, t,
                                 calibrated)
                for k, (g, q) in res.items():
                    mag[k][m], ph[k][m] = g, q
        k95 = cfg["combine"]["random_k95"]
        sys_m = [mag[k] for k in names if TERMS[k][0] == "systematic" or k == "cal_noise"]
        sys_p = [ph[k] for k in names if TERMS[k][0] == "systematic" or k == "cal_noise"]
        rss_m = np.sqrt(sum(x ** 2 for x in sys_m) + mag["random_noise"] ** 2)
        rss_p = np.sqrt(sum(x ** 2 for x in sys_p) + ph["random_noise"] ** 2)
        lin_m = sum(sys_m) + mag["random_noise"]
        lin_p = sum(sys_p) + ph["random_noise"]
        score = np.stack([np.maximum(mag[k] / 100, np.radians(ph[k])) for k in names])
        dom = np.array(names, dtype=object)[np.argmax(score, axis=0)]
        sat = self.saturated(A)
        lim = cfg["combine"]["invalid_above_mag_pct"]
        bad = (~sat) & ((rss_m > lim) | (rss_p > lim))
        return {"F": F, "A": A, "path": path, "range": rngv, "range_fix": rngv if equal else rng_fix,
                "a_fix": A if equal else np.full_like(A, a_fix), "mag": mag, "ph": ph,
                "rss_m": rss_m, "rss_p": rss_p, "lin_m": lin_m, "lin_p": lin_p,
                "sigma_m": mag["random_noise"] / k95, "sigma_p": ph["random_noise"] / k95,
                "dom": dom, "sat": sat, "bad": bad, "t_eff": self.t_eff(F, t)}


# ---------------------------------------------------------------- grid
def grid(cfg):
    g, s = cfg["grid"], cfg["systematic"]
    nf = round(math.log10(g["f_max_hz"] / g["f_min_hz"]) * g["f_points_per_decade"])
    f = np.array([float(f"{x:.6g}") for x in np.logspace(math.log10(g["f_min_hz"]), math.log10(g["f_max_hz"]),
                                                          nf + 1)])
    na = round(math.log10(g["amp_max_v"] / g["amp_min_v"]) * g["amp_points_per_decade"])
    a = np.logspace(math.log10(g["amp_min_v"]), math.log10(g["amp_max_v"]), na + 1)
    r = cfg["ranges"]
    edges = [r["headroom"] * r["direct"]["full_scale_v"], r["headroom"] * r["div2"]["full_scale_v"]]
    a = np.unique(np.concatenate([a, edges, np.array(edges) * 1.0001]))
    # frequencies where a harmonic folds exactly onto the measurement frequency (HF path)
    fs = val(cfg["noise"]["adc3662_fs_hz"])
    alias = sorted({m * fs / (k + d) for k in s["harmonic_orders"] for d in (-1, 1) for m in (1, 2, 3)
                    if cfg["paths"]["lf_hf_crossover_hz"] <= m * fs / (k + d) <= g["f_max_hz"]})
    return f, a, np.array(alias)


# ---------------------------------------------------------------- outputs
def write_grid_csv(path, cfg, blocks):
    head = ["freq_hz", "amp_var_peak_v", "amp_fixed_peak_v", "range_var", "range_fixed", "adc_path",
            "integration_set_s", "integration_eff_s", "power", "cal_state", "cal_id", "delta_t_c",
            "err_mag_pct_rss95", "err_phase_deg_rss95", "err_mag_pct_linear", "err_phase_deg_linear",
            "random_sigma_mag_pct", "random_sigma_phase_deg", "dominant_term", "status", "invalid_reason",
            "data_type", "model_version", "grid"]
    g = cfg["grid"]
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        for (t, cal, kind), r in blocks.items():
            nf, na = r["F"].shape
            for i in range(nf):
                for j in range(na):
                    if r["sat"][i, j]:
                        st, why = "invalid", "saturation"
                    elif r["bad"][i, j]:
                        st, why = "invalid", f"error_gt_{cfg['combine']['invalid_above_mag_pct']:g}pct:" + r["dom"][i, j]
                    else:
                        st, why = "unverified_theory", ""
                    rf = r["range_fix"] if isinstance(r["range_fix"], str) else r["range_fix"][i, j]
                    w.writerow([f"{r['F'][i, j]:.6g}", f"{r['A'][i, j]:.6g}", f"{r['a_fix'][i, j]:.6g}",
                                r["range"][i, j], rf, r["path"][i, j], t, f"{r['t_eff'][i, j]:.6g}",
                                "12V_DC", "after" if cal else "before", "theory_ideal_split" if cal else "none",
                                g["delta_t_c"] if cal else "",
                                f"{r['rss_m'][i, j]:.4g}", f"{r['rss_p'][i, j]:.4g}",
                                f"{r['lin_m'][i, j]:.4g}", f"{r['lin_p'][i, j]:.4g}",
                                f"{r['sigma_m'][i, j]:.4g}", f"{r['sigma_p'][i, j]:.4g}", r["dom"][i, j], st, why,
                                "theory", cfg["model_version"], kind])


def write_budget(path, cfg, model):
    fpts = [0.01, 1.0, 100.0, 999.0, 1000.0, 1e5, 1e6, 1e7]
    apts = [1.0, 0.01, 0.001]
    t = 1.0
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["freq_hz", "amp_var_peak_v", "amp_fixed_peak_v", "adc_path", "range_var", "integration_set_s",
                    "cal_state", "term", "label_ja", "kind", "removed_by_calibration", "basis",
                    "mag_pct_95", "phase_deg_95"])
        for cal in (False, True):
            r = model.evaluate(np.array(fpts), np.array(apts), t, cal)
            for i, f in enumerate(fpts):
                for j, a in enumerate(apts):
                    base = [f"{f:g}", f"{a:g}", cfg["grid"]["fixed_channel_amp_v"], r["path"][i, j],
                            r["range"][i, j], t, "after" if cal else "before"]
                    for k, (kind, basis, rem, _, lab) in TERMS.items():
                        if (k in ("channel_mismatch", "static_skew") and cal) or \
                                (k in ("cal_reference", "cal_noise", "temperature_drift") and not cal):
                            continue
                        w.writerow(base + [k, lab, kind, rem, basis, f"{r['mag'][k][i, j]:.3g}",
                                           f"{r['ph'][k][i, j]:.3g}"])
                    w.writerow(base + ["total_rss95", "合計（RSS、95 %）", "", "", "",
                                       f"{r['rss_m'][i, j]:.3g}", f"{r['rss_p'][i, j]:.3g}"])
                    w.writerow(base + ["total_linear", "合計（線形和）", "", "", "",
                                       f"{r['lin_m'][i, j]:.3g}", f"{r['lin_p'][i, j]:.3g}"])


def write_template(path):
    head = ["freq_hz", "amp_e_peak_v", "amp_i_peak_v", "range_e", "range_i", "adc_path", "integration_s",
            "repeats", "ratio_mag_mean", "ratio_mag_std", "ratio_phase_deg_mean", "ratio_phase_deg_std",
            "reference_ratio_mag", "reference_ratio_phase_deg", "reference_uncert_mag_pct",
            "reference_uncert_phase_deg", "err_mag_pct", "err_phase_deg", "temperature_c", "power",
            "calibration_id", "standard_id", "fixture", "measurement_time_s", "invalid_reason", "data_type",
            "model_version", "date"]
    with path.open("w", newline="") as fh:
        csv.writer(fh).writerow(head)


def hz(x: float) -> str:
    for d, u in ((1e6, "MHz"), (1e3, "kHz"), (1.0, "Hz"), (1e-3, "mHz")):
        if x >= d:
            return f"{x / d:g} {u}"
    return f"{x:g} Hz"


def min_amp(r, i, lim_m, lim_p):
    """Smallest swept amplitude (not saturated) whose RSS bound is within both limits at row i."""
    ok = (~r["sat"][i]) & (r["rss_m"][i] <= lim_m) & (r["rss_p"][i] <= lim_p)
    return float(r["A"][i][ok].min()) if ok.any() else float("nan")


def write_summary(path, cfg, model, f):
    lines = [f"# 確度マップ 要約（自動生成、{cfg['model_version']}）", "",
             "`generate_accuracy_map.py` が書き出す。値はすべて理論（モデル予測）で未検証。"
             f"一方のチャネルは {cfg['grid']['fixed_channel_amp_v']:g} V peak 固定、"
             "誤差は 95 % 上側境界（各項の RSS）。", ""]
    fq = np.array([1.0, 1e3, 1e5, 1e6, 1e7])
    lines += ["## 可変チャネルの最小振幅（積算 1 s）", "",
              "| 周波数 | 校正前 1 % / 1° | 校正後 1 % / 1° | 校正後 0.1 % / 0.1° |", "|---|---|---|---|"]
    rb = model.evaluate(fq, np.logspace(-5, 1, 241), 1.0, False)
    ra = model.evaluate(fq, np.logspace(-5, 1, 241), 1.0, True)
    fmt = lambda v: "—（到達せず）" if math.isnan(v) else (f"{v * 1e6:.3g} µV" if v < 1e-3 else  # noqa: E731
                                                     f"{v * 1e3:.3g} mV" if v < 1 else f"{v:.3g} V")
    for i, x in enumerate(fq):
        lines.append(f"| {hz(x)} | {fmt(min_amp(rb, i, 1, 1))} | {fmt(min_amp(ra, i, 1, 1))} | "
                     f"{fmt(min_amp(ra, i, 0.1, 0.1))} |")
    re_ = model.evaluate(fq, np.logspace(-5, 1, 241), 1.0, True, equal=True)
    lines += ["", "## 両チャネル同振幅のときの最小振幅（校正後、積算 1 s）", "",
              "| 周波数 | 1 % / 1° | 0.1 % / 0.1° |", "|---|---|---|"]
    for i, x in enumerate(fq):
        lines.append(f"| {hz(x)} | {fmt(min_amp(re_, i, 1, 1))} | {fmt(min_amp(re_, i, 0.1, 0.1))} |")
    lines += ["", "## 両チャネル 1 V peak（積算 1 s）での誤差", "",
              "| 周波数 | 校正前 振幅 % | 校正前 位相 ° | 校正後 振幅 % | 校正後 位相 ° | 校正後の支配項 |",
              "|---|---|---|---|---|---|"]
    rb1 = model.evaluate(fq, np.array([1.0]), 1.0, False)
    ra1 = model.evaluate(fq, np.array([1.0]), 1.0, True)
    for i, x in enumerate(fq):
        lines.append(f"| {hz(x)} | {rb1['rss_m'][i, 0]:.3g} | {rb1['rss_p'][i, 0]:.3g} | {ra1['rss_m'][i, 0]:.3g} | "
                     f"{ra1['rss_p'][i, 0]:.3g} | {TERMS[ra1['dom'][i, 0]][4]} |")
    e_hf, parts = model.e_post_hf()
    lines += ["", "## 雑音密度（ADC 入力端、差動）", "",
              f"- HF: ADC3662 {parts['adc'] * 1e9:.1f} nV/√Hz（SNR 81.9 dBFS から）、DDC 16 bit 量子化 "
              f"{parts['ddc_q'] * 1e9:.1f} nV/√Hz、THS4541 段 {parts['fda'] * 1e9:.1f} nV/√Hz、合計 {e_hf * 1e9:.1f} nV/√Hz",
              f"- LF: ADS131M02 {model.e_post_lf() * 1e9:.0f} nV/√Hz（DR 102 dB、帯域 2 kHz と仮定）",
              f"- FRA 入力端換算（direct）: 10 Hz {model.e_in('lf', 'direct', np.array(10.0)) * 1e9:.0f}、"
              f"1 kHz {model.e_in('hf', 'direct', np.array(1e3)) * 1e9:.0f}、"
              f"10 MHz {model.e_in('hf', 'direct', np.array(1e7)) * 1e9:.0f} nV/√Hz", ""]
    path.write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------- plots
BANDS = ["#0f4a96", "#2370cd", "#338ced", "#84b9f3", "#cce3fd"]  # <=0.1 .. 3-10 (dark = accurate)
INVALID, SAT = "#d9d9d9", "#a6a6a6"
CAT = {"random": "#257de0", "coupling": "#f47230", "cal": "#00b894"}
TEXT, TEXT2 = "#191919", "#666666"


def _setup_mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": ["Hiragino Sans", "sans-serif"], "font.size": 9,
                         "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT, "xtick.color": TEXT2,
                         "ytick.color": TEXT2, "svg.fonttype": "path", "hatch.linewidth": 0.6})
    return plt


def _decorate(ax, cfg):
    r = cfg["ranges"]
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.axvline(cfg["paths"]["lf_hf_crossover_hz"], color=TEXT, lw=0.8, ls="--")
    ax.axhline(r["headroom"] * r["direct"]["full_scale_v"], color=TEXT, lw=0.8, ls=":")
    ax.grid(True, which="major", color="#bdbdbd", lw=0.4, alpha=0.6)
    ax.set_xlabel("周波数 [Hz]")


def plot_error(plt, cfg, blocks, key, levels, unit, title, stem):
    ts = cfg["grid"]["integration_s"]
    fig, axes = plt.subplots(2, len(ts), figsize=(4.2 * len(ts), 7.4), sharex=True, sharey=True,
                             constrained_layout=True)
    for row, cal in enumerate((False, True)):
        for col, t in enumerate(ts):
            ax = axes[row, col]
            _error_panel(ax, cfg, blocks[(t, cal, "main")], key, levels, unit)
            ax.set_title(f"{'校正前' if not cal else '校正後'}・積算 {t:g} s", fontsize=10, color=TEXT)
            if col == 0:
                ax.set_ylabel("可変チャネル振幅 [V peak]")
    _finish(plt, fig, cfg, _band_handles(levels, unit), title,
            f"他方チャネル {cfg['grid']['fixed_channel_amp_v']:g} V peak 固定。", stem)


def _error_panel(ax, cfg, r, key, levels, unit):
    from matplotlib.colors import BoundaryNorm, ListedColormap
    big = levels[-1] * 1e6
    lv = [0] + list(levels) + [big * 10]
    z = np.ma.masked_where(r["sat"], np.where(r["bad"], big, r[key]))
    ax.contourf(r["F"], r["A"], z, levels=lv, cmap=ListedColormap(BANDS + [INVALID]),
                norm=BoundaryNorm(lv, len(BANDS) + 1))
    ax.contourf(r["F"], r["A"], np.where(r["sat"], 1.0, np.nan), levels=[0.5, 1.5], colors=[SAT], hatches=["xx"])
    cs = ax.contour(r["F"], r["A"], np.ma.masked_where(r["sat"], r[key]), levels=levels, colors=[TEXT],
                    linewidths=0.6)
    ax.clabel(cs, fmt=lambda v: f"{v:g}{unit}", fontsize=7, colors=TEXT)
    _decorate(ax, cfg)


def _band_handles(levels, unit, unit2=None):
    from matplotlib.patches import Patch
    u = (lambda v: f"{v:g} {unit}・{v:g}{unit2}") if unit2 else (lambda v: f"{v:g}{unit}")  # noqa: E731
    labels = [f"≤ {u(levels[0])}"] + [f"{a:g}–{u(b)}" for a, b in zip(levels, levels[1:])]
    h = [Patch(color=c, label=lab) for c, lab in zip(BANDS, labels)]
    return h + [Patch(facecolor=INVALID, label=f"> {u(levels[-1])}（測定不能扱い）"),
                Patch(facecolor=SAT, hatch="xx", label="飽和（/2 レンジ FS の 90 % 超）")]


def _finish(plt, fig, cfg, handles, title, cond, stem, ncol=4):
    """Legend and a two-line caption below the axes, in space reserved in inches."""
    h = fig.get_figheight()
    rows = math.ceil(len(handles) / ncol)
    leg_in, cap_in = 0.2 * rows + 0.12, 0.34
    fig.get_layout_engine().set(rect=(0, (leg_in + cap_in) / h, 1, 1 - (leg_in + cap_in) / h))
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, cap_in / h), ncol=ncol, frameon=False,
               fontsize=8)
    fig.suptitle(title, fontsize=12, color=TEXT)
    fig.text(0.01, 0.04 / h, f"理論（モデル予測・未検証）。95 % 上側境界（各項の RSS）。{cond}\n"
             f"破線: LF/HF 切替 {cfg['paths']['lf_hf_crossover_hz']:g} Hz、点線: direct → /2 レンジ境界。"
             f"仮定値は model_assumptions.yaml（basis: assumed）。{cfg['model_version']}",
             fontsize=7, color=TEXT2, va="bottom", linespacing=1.5)
    for ext in ("png", "svg"):
        fig.savefig(HERE / f"{stem}.{ext}", dpi=150)
    plt.close(fig)


def plot_equal(plt, cfg, blocks):
    t = 1.0 if 1.0 in cfg["grid"]["integration_s"] else cfg["grid"]["integration_s"][0]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.8), sharey=True, constrained_layout=True)
    c = cfg["combine"]
    r = blocks[(t, True, "equal_amp")]
    _error_panel(axes[0], cfg, r, "rss_m", c["contour_mag_pct"], "%")
    _error_panel(axes[1], cfg, r, "rss_p", c["contour_phase_deg"], "°")
    axes[0].set_title(f"振幅誤差（校正後・積算 {t:g} s）", fontsize=10, color=TEXT)
    axes[1].set_title(f"位相誤差（校正後・積算 {t:g} s）", fontsize=10, color=TEXT)
    axes[0].set_ylabel("両チャネルの振幅 [V peak]")
    assert list(c["contour_mag_pct"]) == list(c["contour_phase_deg"]), "shared legend needs equal levels"
    hm = _band_handles(c["contour_mag_pct"], "%", "°")
    _finish(plt, fig, cfg, hm, "FRA 単体：E/I 両チャネル同振幅のときの誤差（理論）",
            "E/I 両チャネル同振幅（振幅比 1）。", "theoretical_equal_amplitude", ncol=4)


def plot_invalid(plt, cfg, blocks, alias):
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch
    t = 1.0 if 1.0 in cfg["grid"]["integration_s"] else cfg["grid"]["integration_s"][0]
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.8), sharey=True, constrained_layout=True)
    order = list(CAT)
    panels = [(False, "main", "校正前・他方 1 V"), (True, "main", "校正後・他方 1 V"), (True, "equal_amp", "校正後・同振幅")]
    for ax, (cal, kind, name) in zip(axes, panels):
        r = blocks[(t, cal, kind)]
        grp = np.vectorize(lambda d: order.index(TERMS[d][3]))(r["dom"]).astype(float)
        grp = np.where(r["sat"] | r["bad"], np.nan, grp)
        ax.pcolormesh(r["F"], r["A"], grp, cmap=ListedColormap([CAT[k] for k in order]), vmin=-0.5, vmax=2.5,
                      shading="nearest", rasterized=True)
        ax.pcolormesh(r["F"], r["A"], np.where(r["bad"], 1.0, np.nan), cmap=ListedColormap([INVALID]),
                      shading="nearest", rasterized=True)
        ax.contourf(r["F"], r["A"], np.where(r["sat"], 1.0, np.nan), levels=[0.5, 1.5], colors=[SAT], hatches=["xx"])
        for fa in alias:
            ax.plot([fa, fa], [cfg["grid"]["amp_max_v"] * 0.55, cfg["grid"]["amp_max_v"]], color=TEXT, lw=0.8)
        _decorate(ax, cfg)
        ax.set_title(f"{name}・積算 {t:g} s", fontsize=10, color=TEXT)
    axes[0].set_ylabel("可変チャネル振幅 [V peak]")
    lim = cfg["combine"]["invalid_above_mag_pct"]
    handles = [Patch(color=CAT[k], label=GROUPS[k]) for k in order]
    handles += [Patch(facecolor=INVALID, label=f"測定不能（誤差 > {lim:g} % または > {lim:g}°）"),
                Patch(facecolor=SAT, hatch="xx", label="測定不能（飽和）")]
    _finish(plt, fig, cfg, handles, "FRA 単体：測定不能領域と、誤差に最も効く項（理論）",
            "色は 95 % 境界への寄与が最大の項。他方 1 V = 他方チャネル "
            f"{cfg['grid']['fixed_channel_amp_v']:g} V peak 固定、同振幅 = 両チャネルとも縦軸の振幅。"
            "上端の縦線: 高調波（2〜7 次）が測定周波数へ正確に折り返す周波数。",
            "theoretical_invalid_regions", ncol=3)


def main() -> int:
    cfg = yaml.safe_load((HERE / "model_assumptions.yaml").read_text())
    model = Model(cfg, Afe())
    f, a, alias = grid(cfg)
    blocks = {}
    for t in cfg["grid"]["integration_s"]:
        for cal in (False, True):
            blocks[(t, cal, "main")] = model.evaluate(f, a, t, cal)
            if len(alias):
                blocks[(t, cal, "alias_check")] = model.evaluate(alias, a, t, cal)
            if t == 1.0:
                blocks[(t, cal, "equal_amp")] = model.evaluate(f, a, t, cal, equal=True)
    write_grid_csv(HERE / "theoretical_grid.csv", cfg, blocks)
    write_budget(HERE / "error_budget.csv", cfg, model)
    write_template(HERE / "measurement_template.csv")
    write_summary(HERE / "summary.md", cfg, model, f)
    plt = _setup_mpl()
    c = cfg["combine"]
    plot_error(plt, cfg, blocks, "rss_m", c["contour_mag_pct"], "%",
               "FRA 単体：E/I 比の振幅誤差（95 % 上側境界、理論）", "theoretical_magnitude")
    plot_error(plt, cfg, blocks, "rss_p", c["contour_phase_deg"], "°",
               "FRA 単体：E/I 比の位相誤差（95 % 上側境界、理論）", "theoretical_phase")
    plot_invalid(plt, cfg, blocks, alias)
    plot_equal(plt, cfg, blocks)
    n = sum(b["F"].size for b in blocks.values())
    print(f"{n} grid points ({len(f)} f x {len(a)} amplitudes x {len(cfg['grid']['integration_s'])} T x 2 cal"
          f" + {len(alias)} alias frequencies); outputs in {HERE.relative_to(ROOT)}/")
    print((HERE / "summary.md").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
