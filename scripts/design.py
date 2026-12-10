#!/usr/bin/env python3
"""FRA-10M rev0.1 netlist: the single source of truth for the EasyEDA Pro design.

10 MHz external frequency response analyzer (docs/FRA_10MHz_EasyEDA_JLCPCB_design_spec.md).
Everything the EasyEDA generator scripts place and wire comes from here:
components (LCSC part or passive spec), value, sheet and pin -> net mapping.

    python3 scripts/design.py            # summary + sanity checks
    python3 scripts/design.py --json out # dump netlist JSON
    python3 scripts/design.py --bom out  # grouped BOM JSON

Passives are given as specs (kind, value, package, tolerance ...).  The LCSC code
for each spec is resolved by resolve_passives.py and cached in parts/passives.json.

Pin numbers are the EasyEDA symbol pin numbers (== footprint pad numbers) as dumped by
scripts/js/02_probe_symbols.js into parts/symbols.json, cross-checked against the
manufacturer pin tables in docs/datasheet_check.md.

Signal conventions
  * one GND net (continuous L2 plane); analog / digital separation by placement.
  * full-scale: E/I MON inputs +-2.5 V (direct) or +-5 V (/2 attenuator), buffer output
    +-2.5 V -> HF ADC 3.2 Vpp diff (gain 0.634) and LF ADC +-1.1 V (gain 0.44).
  * excitation: HF (DDS) and LF (DAC) paths both +-0.5 V at the selector, two /10
    attenuator relays, output buffer x2 behind 49.9 ohm (1 V peak open circuit max).
"""
from __future__ import annotations

import collections
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Comp:
    ref: str
    value: str
    sheet: str
    pins: dict[str, str]                 # pin number -> net ("" = no connect)
    lcsc: str | None = None              # explicit LCSC code (ICs, connectors, ...)
    spec: dict | None = None             # passive spec, resolved to LCSC later
    note: str = ""
    dnp: bool = False


COMPS: list[Comp] = []
_counters: dict[str, int] = collections.defaultdict(int)


def _ref(prefix: str) -> str:
    _counters[prefix] += 1
    return f"{prefix}{_counters[prefix]}"


def part(prefix, lcsc, value, sheet, pins, note="", dnp=False):
    c = Comp(_ref(prefix), value, sheet, {str(k): v for k, v in pins.items()}, lcsc=lcsc, note=note, dnp=dnp)
    COMPS.append(c)
    return c


def R(value, a, b, sheet, pkg="0603", tol="1%", note="", dnp=False):
    if value == "0":       # jumper: no tolerance in the JLC listing, fixed basic part
        c = Comp(_ref("R"), "0R", sheet, {"1": a, "2": b}, lcsc="C21189", note=note, dnp=dnp)
        COMPS.append(c)
        return c
    spec = {"kind": "R", "value": value, "pkg": pkg, "tol": tol}
    if tol == "0.1%":
        spec["tc"] = "25ppm"
    c = Comp(_ref("R"), value, sheet, {"1": a, "2": b}, spec=spec, note=note, dnp=dnp)
    COMPS.append(c)
    return c


def C(value, a, b, sheet, pkg="0603", diel="X7R", volt="25V", note="", dnp=False, lcsc=None):
    if lcsc:               # explicit part (1 % C0G for the matched E/I filters)
        c = Comp(_ref("C"), value, sheet, {"1": a, "2": b}, lcsc=lcsc, note=note, dnp=dnp)
        COMPS.append(c)
        return c
    c = Comp(_ref("C"), value, sheet, {"1": a, "2": b},
             spec={"kind": "C", "value": value, "pkg": pkg, "diel": diel, "volt": volt}, note=note, dnp=dnp)
    COMPS.append(c)
    return c


def FB(a, b, sheet, note=""):
    c = Comp(_ref("FB"), "220R@100MHz", sheet, {"1": a, "2": b}, lcsc=P["BLM18PG221"], note=note)
    COMPS.append(c)
    return c


def L(lcsc, value, a, b, sheet, note=""):
    return part("L", lcsc, value, sheet, {"1": a, "2": b}, note=note)


def decouple(net, sheet, values=("100nF",), gnd="GND"):
    for v in values:
        if v in ("10uF", "22uF"):
            C(v, net, gnd, sheet, pkg="0805", volt="10V" if net not in ("VIN_12",) else "25V")
        elif v in ("4.7uF", "2.2uF", "1uF"):
            C(v, net, gnd, sheet, pkg="0603", volt="10V")
        else:
            C(v, net, gnd, sheet)


# ------------------------------------------------------------------ LCSC parts
# stock checked 2026-12-10 (scripts/jlc_parts.py), symbols present in the EasyEDA Pro
# system library (scripts/js/02_probe_symbols.js -> parts/symbols.json)
P = dict(
    RP2350A="C42411118", W25Q32="C82344", L_VREG="C42411119", USBC="C165948", USBLC6="C7519",
    XO25="C669088", LMK1C1104="C1855734", LVC1G74="C70285", LVC1G08="C7666",
    DS90LV011A="C477970", DS90LV048A="C87137", ADC3662="C7210732", AD9954="C496484",
    DAC80501M="C1852032", ADS131M02="C2922448", OPA810="C2833513", THS4541="C2868716",
    OPA695="C138301", OPA192="C139648", TCA9535="C130204", TPL7407L="C139663", RELAY="C64399",
    AXC4T774="C1849453", TPS62933F="C5219272", LM27762="C473398", LP5907_33="C80670",
    TPS72301="C34678", TPS7A2018="C963430", TMP102="C99269", TLV803S="C132016",
    SS34="C8678", SMBJ15A="C113988", PTC="C69691", DCJACK="C16214", BNC="C20415789",
    HDR1X5="C42431812", TACT="C318884", LED_R="C2286", BLM18PG221="C80165", BAV99="C2500",
    L_3U3="C15269", L_2U2="C279948", L_270N="C98092",
    C68P_1="C513699", C15P_1="C519483", C2N2_1="C576780",   # YAGEO NP0 +-1 % (E/I matching)
)
BNC_SHIELD = ("2", "3", "4", "5")


# ============================================================== POWER
S = "POWER_IN"
part("J", P["DCJACK"], "DC IN 12V", S, {"4": "VIN_RAW", "3": "GND", "2": "GND"},
     note="center pin (+) = pad 4 (rear slot); sleeve = pad 3, switch = pad 2 (footprint geometry, verify)")
part("F", P["PTC"], "1.1A/16V PTC", S, {"1": "VIN_RAW", "2": "VIN_F"})
part("D", P["SMBJ15A"], "SMBJ15A", S, {"1": "VIN_F", "2": "GND"}, note="surge clamp; forward-biased on reverse polarity (PTC trips)")
part("D", P["SS34"], "SS34", S, {"2": "VIN_F", "1": "VIN_12"}, note="reverse-polarity blocking")
C("10uF", "VIN_12", "GND", S, pkg="1206", volt="25V")
C("10uF", "VIN_12", "GND", S, pkg="1206", volt="25V")
R("511k", "VIN_12", "BUCK_EN", S, note="UVLO divider: start ~8 V (TPS62933 EN 1.21 V)")
R("80.6k", "BUCK_EN", "GND", S)

# 12 V -> 5 V (5V_SYS): relays, charge pump, analog / clock LDOs.  FPWM, 1.2 MHz (RT = GND)
part("U", P["TPS62933F"], "TPS62933F 5V", S, {"1": "GND", "2": "BUCK_EN", "3": "VIN_12", "4": "GND",
                                             "5": "SW5", "6": "BST5", "7": "SS5", "8": "FB5"},
     note="fsw 1.2 MHz forced PWM; L 3.3 uH, Cout 2x22 uF (TI Table 10-2)")
C("10uF", "VIN_12", "GND", S, pkg="1206", volt="25V")
C("100nF", "VIN_12", "GND", S, volt="50V")
C("100nF", "BST5", "SW5", S)
C("33nF", "SS5", "GND", S, note="tSS = 33 nF * 0.8 V / 5.5 uA = 4.8 ms")
L(P["L_3U3"], "3.3uH", "SW5", "5V_SYS", S)
R("52.3k", "5V_SYS", "FB5", S, note="Vout = 0.8 V * (1 + 52.3k/10k) = 4.98 V")
R("10k", "FB5", "GND", S)
C("22uF", "5V_SYS", "GND", S, pkg="0805", volt="16V")
C("22uF", "5V_SYS", "GND", S, pkg="0805", volt="16V")
C("100nF", "5V_SYS", "GND", S)

# 12 V -> 3.3 V (3V3_D): MCU, logic, LVDS, 1.8 V LDOs
part("U", P["TPS62933F"], "TPS62933F 3V3", S, {"1": "GND", "2": "BUCK_EN", "3": "VIN_12", "4": "GND",
                                              "5": "SW3", "6": "BST3", "7": "SS3", "8": "FB3"},
     note="fsw 1.2 MHz forced PWM; L 2.2 uH, Cout 2x22 uF (TI Table 10-2)")
C("10uF", "VIN_12", "GND", S, pkg="1206", volt="25V")
C("100nF", "VIN_12", "GND", S, volt="50V")
C("100nF", "BST3", "SW3", S)
C("33nF", "SS3", "GND", S)
L(P["L_2U2"], "2.2uH", "SW3", "3V3_D", S)
R("31.6k", "3V3_D", "FB3", S, note="Vout = 0.8 V * (1 + 31.6k/10k) = 3.33 V")
R("10k", "FB3", "GND", S)
C("22uF", "3V3_D", "GND", S, pkg="0805", volt="10V")
C("22uF", "3V3_D", "GND", S, pkg="0805", volt="10V")
C("100nF", "3V3_D", "GND", S)

# +-4 V analog (LM27762: inverting charge pump + positive / negative LDOs)
S = "POWER_ANA"
part("U", P["LM27762"], "LM27762 +-4V", S, {"1": "PG_ANA", "2": "FBP4", "3": "5V_SYS", "4": "GND", "5": "CP_N",
                                          "6": "N4V_A", "7": "FBN4", "8": "5V_SYS", "9": "C1N", "10": "C1P",
                                          "11": "P4V_A", "12": "5V_SYS", "13": "GND"},
     note="OUT+ = 1.2 V (R1+R2)/R2, OUT- = -1.22 V (R3+R4)/R4, R2,R4 >= 50k; PGOOD open drain")
C("2.2uF", "5V_SYS", "GND", S, volt="10V")
C("1uF", "C1P", "C1N", S, volt="10V")
C("4.7uF", "CP_N", "GND", S, volt="10V")
R("232k", "P4V_A", "FBP4", S, note="+3.98 V")
R("100k", "FBP4", "GND", S)
R("226k", "N4V_A", "FBN4", S, note="-3.98 V")
R("100k", "FBN4", "GND", S)
C("2.2uF", "P4V_A", "GND", S, volt="10V")
C("2.2uF", "N4V_A", "GND", S, volt="10V")

# -1.5 V for the THS4541 negative rail (Vs+ 3.3 V, Vs- -1.5 V: 4.8 V total <= 5.4 V)
part("U", P["TPS72301"], "TPS72301 -1V5", S, {"1": "GND", "2": "N4V_A", "3": "N4V_A", "4": "FBN15", "5": "N1V5_A"},
     note="Vout = -1.186 V (1 + R1/R2) = -1.496 V; EN bipolar, tied to IN")
C("1uF", "N4V_A", "GND", S, volt="10V")
R("19.6k", "N1V5_A", "FBN15", S)
R("75k", "FBN15", "GND", S)
C("2.2uF", "N1V5_A", "GND", S, volt="10V")

# 3.3 V analog (THS4541 Vs+, ADS131M02 AVDD, DAC80501) and 3.3 V clock rail
part("U", P["LP5907_33"], "LP5907 3V3_A", S, {"1": "5V_SYS", "2": "GND", "3": "5V_SYS", "4": "", "5": "3V3_A"})
C("1uF", "5V_SYS", "GND", S, volt="10V")
C("1uF", "3V3_A", "GND", S, volt="10V")
part("U", P["LP5907_33"], "LP5907 3V3_CLK", S, {"1": "5V_SYS", "2": "GND", "3": "1V8_ADC", "4": "", "5": "3V3_CLK"},
     note="EN from 1V8_ADC (VIH 1.2 V): clocks start after the ADC supply (CLKP / DCLKIN abs max min(2.1 V, AVDD/IOVDD + 0.3 V))")
C("1uF", "5V_SYS", "GND", S, volt="10V")
C("1uF", "3V3_CLK", "GND", S, volt="10V")

# 1.8 V: HF ADC and DDS each get their own LDO (from 3V3_D)
part("U", P["TPS7A2018"], "TPS7A2018 1V8_ADC", S, {"1": "3V3_D", "2": "GND", "3": "3V3_D", "4": "", "5": "1V8_ADC"})
C("1uF", "3V3_D", "GND", S, volt="10V")
C("1uF", "1V8_ADC", "GND", S, volt="10V")
part("U", P["TPS7A2018"], "TPS7A2018 1V8_DDS", S, {"1": "3V3_D", "2": "GND", "3": "3V3_D", "4": "", "5": "1V8_DDS"})
C("1uF", "3V3_D", "GND", S, volt="10V")
C("1uF", "1V8_DDS", "GND", S, volt="10V")

# power-good: analog rails (LM27762 PGOOD) AND 3V3_D supervisor -> PWR_OK (wired-AND, open drain)
part("U", P["TLV803S"], "TLV803S 2.93V", S, {"1": "GND", "2": "PWR_OK", "3": "3V3_D"},
     note="open-drain reset, 2.93 V threshold, 200 ms delay")
R("10k", "PG_ANA", "5V_SYS", S, note="LM27762 PGOOD pull-up to VIN (open drain, LOW = power good: datasheet Table 6-1); "
                                    "inverted onto PWR_OK by TPL7407L channel 7 (CONTROL sheet)")
R("10k", "PWR_OK", "3V3_D", S)
part("LED", P["LED_R"], "PWR", S, {"1": "LED_PWR", "2": "GND"})
R("2.2k", "3V3_D", "LED_PWR", S)


# ============================================================== MCU / USB / flash / SWD
S = "MCU"
gp = {i: "" for i in range(30)}
gp.update({0: "ADC_DA0", 1: "ADC_DB0", 2: "ADC_DCLK", 3: "ADC_FCLK", 4: "ADC_SCLK_3V", 5: "ADC_SDIO_3V",
           6: "ADC_SEN_3V", 7: "ADC_SYNC_3V", 8: "ADC_RESET_3V", 9: "ADC_SDIO_DIR", 10: "SPI1_SCK", 11: "SPI1_MOSI",
           12: "SPI1_MISO", 13: "DDS_CS_N", 14: "DAC_SYNC_N", 15: "DDS_IOUPD", 16: "ADS_DOUT", 17: "ADS_CS_N",
           18: "ADS_SCLK", 19: "ADS_DIN", 20: "ADS_DRDY_N", 21: "ADS_CLKIN_S", 22: "ADS_SYNC_N", 23: "EXC_EN",
           24: "TRIG", 25: "LED_STAT_S", 26: "I2C_SDA", 27: "I2C_SCL", 28: "EXP_INT_N", 29: "PWR_OK"})
GPIO_PIN = {0: 2, 1: 3, 2: 4, 3: 5, 4: 7, 5: 8, 6: 9, 7: 10, 8: 12, 9: 13, 10: 14, 11: 15, 12: 16, 13: 17, 14: 18,
            15: 19, 16: 27, 17: 28, 18: 29, 19: 31, 20: 32, 21: 33, 22: 34, 23: 35, 24: 36, 25: 37, 26: 40,
            27: 41, 28: 42, 29: 43}
rp = {str(GPIO_PIN[g]): n for g, n in gp.items()}
rp.update({"1": "3V3_D", "11": "3V3_D", "20": "3V3_D", "30": "3V3_D", "38": "3V3_D", "45": "3V3_D",
           "6": "1V1_DVDD", "23": "1V1_DVDD", "39": "1V1_DVDD",
           "21": "MCU_XIN", "22": "", "24": "SWCLK", "25": "SWDIO", "26": "RUN",
           "44": "3V3_D", "46": "VREG_AVDD", "47": "GND", "48": "VREG_LX", "49": "3V3_D", "50": "1V1_DVDD",
           "51": "USB_DM", "52": "USB_DP", "53": "3V3_D", "54": "3V3_D",
           "55": "QSPI_SD3", "56": "QSPI_SCLK", "57": "QSPI_SD0", "58": "QSPI_SD2", "59": "QSPI_SD1",
           "60": "QSPI_SS", "61": "GND"})
part("U", P["RP2350A"], "RP2350A", S, rp,
     note="XIN driven by the 25 MHz reference (external clock, XOUT open); IOVDD 3.3 V; internal SMPS -> DVDD 1.1 V")
for _ in range(6):
    C("100nF", "3V3_D", "GND", S)
C("10uF", "3V3_D", "GND", S, pkg="0805", volt="10V")
for _ in range(3):
    C("100nF", "1V1_DVDD", "GND", S)
C("4.7uF", "3V3_D", "GND", S, pkg="0402", volt="10V", note="VREG_VIN (RP2350 HW design guide C6)")
L(P["L_VREG"], "3.3uH", "VREG_LX", "1V1_DVDD", S, note="AOTA-B201610S3R3-101-T as in the RP2350 HW design guide")
C("4.7uF", "1V1_DVDD", "GND", S, pkg="0402", volt="10V", note="VREG output (C7)")
R("33", "3V3_D", "VREG_AVDD", S, note="VREG_AVDD RC filter")
C("4.7uF", "VREG_AVDD", "GND", S, pkg="0402", volt="10V", note="(C9)")
R("33", "MCU_XIN_S", "MCU_XIN", S, note="series termination of the 25 MHz clock into XIN")
# QSPI flash
part("U", P["W25Q32"], "W25Q32JV", S, {"1": "QSPI_SS", "2": "QSPI_SD1", "3": "QSPI_SD2", "4": "GND",
                                      "5": "QSPI_SD0", "6": "QSPI_SCLK", "7": "QSPI_SD3", "8": "3V3_D"})
C("100nF", "3V3_D", "GND", S)
R("1k", "QSPI_SS", "BOOTSEL", S)
part("SW", P["TACT"], "BOOTSEL", S, {"1": "BOOTSEL", "2": "BOOTSEL", "3": "GND", "4": "GND"})
part("SW", P["TACT"], "RESET", S, {"1": "RUN", "2": "RUN", "3": "GND", "4": "GND"})
R("10k", "RUN", "3V3_D", S)
C("100nF", "RUN", "GND", S)
# USB-C (data only; VBUS sensed, never powers the board)
part("J", P["USBC"], "USB-C", S, {
    "A4B9": "VBUS", "B4A9": "VBUS", "A1B12": "GND", "B1A12": "GND",
    "A5": "CC1", "B5": "CC2", "A6": "USB_DP_C", "B6": "USB_DP_C", "A7": "USB_DM_C", "B7": "USB_DM_C",
    "A8": "", "B8": "", "1": "USB_SHLD", "2": "USB_SHLD", "3": "USB_SHLD", "4": "USB_SHLD"},
    note="USB 2.0 FS device, 5.1k Rd; VBUS only to the detect divider (no reverse feeding)")
R("5.1k", "CC1", "GND", S)
R("5.1k", "CC2", "GND", S)
R("1M", "USB_SHLD", "GND", S)
C("4.7nF", "USB_SHLD", "GND", S, volt="50V")
part("U", P["USBLC6"], "USBLC6-2SC6", S, {"1": "USB_DP_C", "6": "USB_DP_C", "3": "USB_DM_C", "4": "USB_DM_C",
                                         "2": "GND", "5": "VBUS"})
R("27", "USB_DP_C", "USB_DP", S)
R("27", "USB_DM_C", "USB_DM", S)
R("22k", "VBUS", "VBUS_DET", S)
R("33k", "VBUS_DET", "GND", S)
# SWD (GND, Vref, SWDIO, SWCLK, RUN)
part("J", P["HDR1X5"], "SWD", S, {"1": "3V3_D", "2": "SWDIO", "3": "SWCLK", "4": "RUN", "5": "GND"},
     note="1 VREF(3V3) 2 SWDIO 3 SWCLK 4 RUN 5 GND")
part("LED", P["LED_R"], "STATUS", S, {"1": "LED_STAT", "2": "GND"})
R("1k", "LED_STAT_S", "LED_STAT", S)


# ============================================================== CLOCK
S = "CLOCK"
part("Y", P["XO25"], "25MHz +-10ppm", S, {"1": "3V3_CLK", "2": "GND", "3": "XO_OUT", "4": "3V3_CLK"},
     note="single reference for DDS (x10 PLL = 250 MHz), HF ADC (25 MSPS), MCU and ADC DCLKIN")
C("100nF", "3V3_CLK", "GND", S)
R("33", "XO_OUT", "CLK25", S)
part("U", P["LMK1C1104"], "LMK1C1104", S, {"1": "CLK25", "2": "3V3_CLK", "3": "Y0", "4": "GND", "5": "Y2",
                                           "6": "3V3_CLK", "7": "Y3", "8": "Y1"},
     note="1:4 LVCMOS buffer, 1G tied high")
C("100nF", "3V3_CLK", "GND", S)
C("10uF", "3V3_CLK", "GND", S, pkg="0805", volt="10V")
# Y0 -> HF ADC CLKP: 1.8 Vpp after the divider, AC coupled (internal 0.9 V bias), CLKM AC grounded
R("180", "Y0", "ADC_CLK_D", S, note="3.3 V * 220/400 = 1.8 Vpp (CLKP abs max 2.1 V)")
R("220", "ADC_CLK_D", "GND", S)
C("100nF", "ADC_CLK_D", "ADC_CLKP", S)
C("100nF", "ADC_CLKM", "GND", S)
# Y1 -> DDS REFCLK: ~0.77 Vpp (input range 0.1..1 Vpp), AC coupled; REFCLKB decoupled to AVDD
R("330", "Y1", "DDS_CLK_D", S, note="3.3 V * 100/430 = 0.77 Vpp")
R("100", "DDS_CLK_D", "GND", S)
C("100nF", "DDS_CLK_D", "DDS_REFCLK", S)
# Y2 -> MCU XIN
R("0", "Y2", "MCU_XIN_S", S)
# Y3 -> /2 -> 12.5 MHz LVDS -> HF ADC DCLKIN (frequency locked to the sampling clock)
R("33", "Y3", "FF_CLK", S)
part("U", P["LVC1G74"], "74LVC1G74 /2", S, {"1": "FF_CLK", "2": "FF_QN", "3": "FF_QN", "4": "GND", "5": "DCLKIN_TTL",
                                           "6": "3V3_CLK", "7": "3V3_CLK", "8": "3V3_CLK"})
C("100nF", "3V3_CLK", "GND", S)
part("U", P["DS90LV011A"], "DS90LV011A", S, {"1": "3V3_CLK", "2": "GND", "3": "DCLKIN_N", "4": "DCLKIN_P",
                                             "5": "DCLKIN_TTL"},
     note="3.5 mA LVDS; 200R across DCLKIN (|| internal 100R) -> ~470 mVpp (VID 200..650 mVpp)")
C("100nF", "3V3_CLK", "GND", S)


# ============================================================== EXCITATION (DDS / DAC / output)
S = "DDS"
part("U", P["AD9954"], "AD9954", S, {
    "1": "DDS_IOUPD", "2": "1V8_DDS_D", "34": "1V8_DDS_D", "3": "GND", "33": "GND", "42": "GND",
    "4": "1V8_DDS", "6": "1V8_DDS", "13": "1V8_DDS", "16": "1V8_DDS", "18": "1V8_DDS", "19": "1V8_DDS",
    "25": "1V8_DDS", "27": "1V8_DDS", "29": "1V8_DDS",
    "5": "GND", "7": "GND", "14": "GND", "15": "GND", "17": "GND", "22": "GND", "26": "GND", "32": "GND",
    "8": "DDS_REFCLKB", "9": "DDS_REFCLK", "10": "", "11": "GND", "12": "DDS_LF",
    "20": "DDS_IOUTB", "21": "DDS_IOUT", "23": "DDS_DACBP", "24": "DDS_RSET",
    "28": "", "30": "", "31": "",
    "35": "DDS_PWRDN", "36": "DDS_RESET", "37": "GND", "38": "SPI1_MISO", "39": "DDS_CS_N", "40": "SPI1_SCK",
    "41": "SPI1_MOSI", "43": "3V3_D", "44": "GND", "45": "", "46": "GND", "47": "GND", "48": "GND", "49": "GND"},
    note="REFCLK 25 MHz x10 PLL -> SYSCLK 250 MHz; CLKMODESELECT low (external clock); comparator unused "
         "(powered down by CFR1); DVDD_I/O 3.3 V; IFS = 39.19/3.92k = 10 mA")
for _ in range(6):
    C("100nF", "1V8_DDS", "GND", S)
C("10uF", "1V8_DDS", "GND", S, pkg="0805", volt="10V")
FB("1V8_DDS", "1V8_DDS_D", S, note="DDS DVDD from the DDS LDO through a ferrite")
C("100nF", "1V8_DDS_D", "GND", S)
C("100nF", "1V8_DDS_D", "GND", S)
C("10uF", "1V8_DDS_D", "GND", S, pkg="0805", volt="10V")
C("100nF", "3V3_D", "GND", S, note="DVDD_I/O")
C("100nF", "DDS_REFCLKB", "1V8_DDS", S, note="REFCLKB decoupled to AVDD (single-ended clock)")
R("1k", "DDS_LF", "DDS_LFC", S, note="PLL x10 loop filter: 1k + 0.1uF (AD9954 Table 4)")
C("100nF", "DDS_LFC", "1V8_DDS", S)
C("100nF", "DDS_DACBP", "GND", S)
R("3.92k", "DDS_RSET", "GND", S, tol="0.1%")
R("10k", "DDS_RESET", "3V3_D", S, note="DDS held in reset until the expander drives P05 low")
R("10k", "DDS_PWRDN", "GND", S)
part("U", P["OPA695"], "OPA695 diff", S, {"1": "HF_EXC", "2": "N4V_A", "3": "DDS_AIP", "4": "DDS_AIN",
                                          "5": "", "6": "P4V_A"},
     note="CFA difference amp, G = 1k/499 = 2 (0.5 Vpp diff -> +-0.5 V); Rf 1k for phase margin; DIS open = enabled")
# DAC outputs: 49.9R to AVDD each, 5th-order Butterworth LC (fc ~45 MHz, 100R diff), diff->SE amp x2
R("49.9", "DDS_IOUT", "1V8_DDS", S, tol="0.1%")
R("49.9", "DDS_IOUTB", "1V8_DDS", S, tol="0.1%")
C("22pF", "DDS_IOUT", "DDS_IOUTB", S, diel="C0G", volt="50V")
L(P["L_270N"], "270nH", "DDS_IOUT", "DDS_P2", S)
L(P["L_270N"], "270nH", "DDS_IOUTB", "DDS_N2", S)
C("68pF", "DDS_P2", "DDS_N2", S, diel="C0G", volt="50V")
L(P["L_270N"], "270nH", "DDS_P2", "DDS_P4", S)
L(P["L_270N"], "270nH", "DDS_N2", "DDS_N4", S)
C("22pF", "DDS_P4", "DDS_N4", S, diel="C0G", volt="50V")
R("120", "DDS_P4", "DDS_N4", S, note="termination (|| amplifier input resistances ~ 100R)")
R("499", "DDS_P4", "DDS_AIN", S, tol="0.1%")
R("1k", "DDS_AIN", "HF_EXC", S, tol="0.1%")
R("499", "DDS_N4", "DDS_AIP", S, tol="0.1%")
R("1k", "DDS_AIP", "GND", S, tol="0.1%")
C("100nF", "P4V_A", "GND", S)
C("100nF", "N4V_A", "GND", S)
# LF DAC: DAC80501M (internal 2.5 V ref, REF-DIV=1, gain 2 -> 0..2.5 V, midscale at power-up)
S = "EXC_OUT"
part("U", P["DAC80501M"], "DAC80501M", S, {"1": "3V3_A", "2": "DAC_OUT", "3": "", "4": "GND", "5": "GND",
                                          "6": "SPI1_SCK", "7": "DAC_SYNC_N", "8": "SPI1_MOSI", "9": "",
                                          "10": "DAC_VREF"},
     note="SPI2C = 0 (SPI); VREFIO = internal 2.5 V reference output")
C("100nF", "3V3_A", "GND", S)
C("1uF", "3V3_A", "GND", S, volt="10V")
C("150nF", "DAC_VREF", "GND", S)
# zero-centred LF output: Vout = 0.4 * (1.25 V - Vdac), +-0.5 V, fc 18 kHz
part("U", P["OPA192"], "OPA192 LF", S, {"1": "LF_EXC", "2": "N4V_A", "3": "LF_REF", "4": "LF_SUM", "5": "P4V_A"})
R("10k", "DAC_OUT", "LF_SUM", S, tol="0.1%")
R("4.02k", "LF_SUM", "LF_EXC", S, tol="0.1%")
C("2.2nF", "LF_SUM", "LF_EXC", S, diel="C0G", volt="50V")
R("60.4k", "DAC_VREF", "LF_REF", S, tol="0.1%", note="LF_REF = 2.5 V * 10/70.4 = 0.355 V = 1.25 V * 4.02/14.02")
R("10k", "LF_REF", "GND", S, tol="0.1%")
C("100nF", "LF_REF", "GND", S)
C("100nF", "P4V_A", "GND", S)
C("100nF", "N4V_A", "GND", S)
# K3: HF / LF select (de-energised = HF)
part("K", P["RELAY"], "SEL HF/LF", S, {"1": "5V_SYS", "8": "SEL_COIL", "3": "EXC_SEL", "2": "HF_EXC", "4": "LF_EXC",
                                       "6": "", "7": "", "5": ""},
     note="HFD4/5-SR: coil 1(+)/8(-); pole1 COM3 NC2 NO4; pole2 COM6 NC7 NO5")
# K4 / K5: /10 attenuators (de-energised = through)
part("K", P["RELAY"], "ATT1 /10", S, {"1": "5V_SYS", "8": "ATT1_COIL", "3": "ATT1_OUT", "2": "EXC_SEL",
                                      "4": "ATT1_SER", "6": "ATT1_SH", "5": "ATT1_OUT", "7": ""})
R("453", "EXC_SEL", "ATT1_SER", S, tol="0.1%")
R("49.9", "ATT1_SH", "GND", S, tol="0.1%")
part("K", P["RELAY"], "ATT2 /10", S, {"1": "5V_SYS", "8": "ATT2_COIL", "3": "ATT2_OUT", "2": "ATT1_OUT",
                                      "4": "ATT2_SER", "6": "ATT2_SH", "5": "ATT2_OUT", "7": ""})
R("453", "ATT1_OUT", "ATT2_SER", S, tol="0.1%")
R("49.9", "ATT2_SH", "GND", S, tol="0.1%")
# output buffer G = +2, 49.9R back termination
part("U", P["OPA695"], "OPA695 out", S, {"1": "EXC_DRV", "2": "N4V_A", "3": "ATT2_OUT", "4": "EXC_FB",
                                         "5": "", "6": "P4V_A"},
     note="G = +2 (Rf = Rg = 511R per OPA695 G=+2 recommendation)")
R("511", "EXC_DRV", "EXC_FB", S)
R("511", "EXC_FB", "GND", S)
R("49.9", "EXC_DRV", "EXC_BUF", S, pkg="0805", tol="0.1%", note="output resistance 49.9R")
C("100nF", "P4V_A", "GND", S)
C("100nF", "N4V_A", "GND", S)
# K6: mute (energised only when EXC_EN AND PWR_OK; de-energised: output terminated to GND)
part("K", P["RELAY"], "MUTE", S, {"1": "5V_SYS", "8": "MUTE_COIL", "3": "EXC_OUT", "4": "EXC_BUF", "2": "EXC_TERM",
                                  "6": "", "7": "", "5": ""},
     note="normally open path: power loss or fault = muted")
R("49.9", "EXC_TERM", "GND", S, pkg="0805")
part("J", P["BNC"], "EXC OUT", S, {"1": "EXC_OUT", **{p: "GND" for p in BNC_SHIELD}})


# ============================================================== E / I monitor front ends (identical)
def afe(ch: str, sheet: str, coil: str):
    S = sheet
    part("J", P["BNC"], f"{ch} MON IN", S, {"1": f"{ch}_IN", **{p: f"{ch}_SHLD" for p in BNC_SHIELD}})
    R("0", f"{ch}_SHLD", "GND", S, note="shield bond (replace by 10R / remove to study ground loops)")
    R("49.9", f"{ch}_IN", "GND", S, pkg="1206", note="optional 50R termination, DNP by default", dnp=True)
    part("K", P["RELAY"], f"{ch} RANGE", S, {"1": "5V_SYS", "8": coil,
                                             "6": f"{ch}_IN", "7": f"{ch}_RIN", "5": f"{ch}_DIVT",
                                             "3": f"{ch}_BIN", "2": f"{ch}_IN", "4": f"{ch}_DIVM"},
         note="de-energised: +-2.5 V range, 1M termination; energised: +-5 V range, /2 compensated divider")
    R("1M", f"{ch}_RIN", "GND", S, tol="0.1%")
    R("499k", f"{ch}_DIVT", f"{ch}_DIVM", S, tol="0.1%")
    C("12pF", f"{ch}_DIVT", f"{ch}_DIVM", S, diel="C0G", volt="50V", note="compensation (trim on bring-up)")
    R("499k", f"{ch}_DIVM", "GND", S, tol="0.1%")
    C("6.8pF", f"{ch}_DIVM", "GND", S, diel="C0G", volt="50V", note="+ ~5 pF buffer/relay/diode parasitics")
    R("220", f"{ch}_BIN", f"{ch}_BUFIN", S, note="input protection")
    part("D", P["BAV99"], "BAV99", S, {"1": "N4V_A", "2": "P4V_A", "3": f"{ch}_BUFIN"},
         note="clamp to the +-4 V rails")
    part("U", P["OPA810"], "OPA810", S, {"1": f"{ch}_BUF", "2": "N4V_A", "3": f"{ch}_BUFIN", "4": f"{ch}_BUF",
                                         "5": "P4V_A"}, note="FET-input unity-gain buffer")
    C("100nF", "P4V_A", "GND", S)
    C("100nF", "N4V_A", "GND", S)
    # HF path: THS4541 single-ended -> differential, gain 402/634 = 0.634, NG raised to ~3.0 by Rx
    part("U", P["THS4541"], "THS4541", S, {
        "1": f"{ch}_FDA_FBM", "2": f"{ch}_FDA_INP", "3": f"{ch}_FDA_INM", "4": f"{ch}_FDA_FBP",
        "5": "3V3_A", "6": "3V3_A", "7": "3V3_A", "8": "3V3_A", "9": "ADC_VCM",
        "10": f"{ch}_FDA_OP", "11": f"{ch}_FDA_OM", "12": "3V3_A",
        "13": "N1V5_A", "14": "N1V5_A", "15": "N1V5_A", "16": "N1V5_A", "17": "N1V5_A"},
        note="Vs+ 3.3 V / Vs- -1.5 V; Vocm = ADC VCM 0.95 V; PD tied high; thermal pad isolated (to Vs-)")
    R("634", f"{ch}_BUF", f"{ch}_FDA_INM", S, tol="0.1%")
    R("634", f"{ch}_FDA_INP", "GND", S, tol="0.1%")
    R("402", f"{ch}_FDA_INM", f"{ch}_FDA_FBP", S, tol="0.1%", note="FB+ = OUT+ sense")
    R("402", f"{ch}_FDA_INP", f"{ch}_FDA_FBM", S, tol="0.1%")
    R("604", f"{ch}_FDA_INP", f"{ch}_FDA_INM", S, note="raises noise gain to ~3.0 (PM, sim/results.md), no effect on signal gain")
    C("100nF", "3V3_A", "GND", S)
    C("100nF", "N1V5_A", "GND", S)
    # AAF / kickback network to the ADC
    R("49.9", f"{ch}_FDA_OP", f"{ch}_AAF_P", S, tol="0.1%")
    R("49.9", f"{ch}_FDA_OM", f"{ch}_AAF_M", S, tol="0.1%")
    C("68pF", f"{ch}_AAF_P", f"{ch}_AAF_M", S, lcsc=P["C68P_1"], note="NP0 1 %")
    R("24.9", f"{ch}_AAF_P", f"{ch}_ADC_P", S, tol="0.1%")
    R("24.9", f"{ch}_AAF_M", f"{ch}_ADC_M", S, tol="0.1%")
    C("15pF", f"{ch}_ADC_P", f"{ch}_ADC_M", S, lcsc=P["C15P_1"], note="NP0 1 %")
    # LF path: /0.44 divider + RC anti-alias (fc ~21 kHz) to the ADS131M02
    R("5.62k", f"{ch}_BUF", f"{ch}_LFD", S, tol="0.1%")
    R("4.42k", f"{ch}_LFD", "GND", S, tol="0.1%")
    R("1k", f"{ch}_LFD", f"{ch}_LF", S, tol="0.1%")
    C("2.2nF", f"{ch}_LF", "GND", S, lcsc=P["C2N2_1"], note="NP0 1 %")


afe("E", "E_AFE", "ERNG_COIL")
afe("I", "I_AFE", "IRNG_COIL")


# ============================================================== HF ADC (ADC3662) + LVDS receivers
S = "HS_ADC"
part("U", P["ADC3662"], "ADC3662", S, {
    "1": "ADC_SYNC", "2": "ADC_VREF", "3": "GND", "4": "1V8_ADC", "5": "1V8_ADC", "15": "1V8_ADC", "36": "1V8_ADC",
    "6": "ADC_CLKP", "7": "ADC_CLKM", "8": "ADC_VCM", "9": "ADC_RESET", "10": "ADC_SDIO", "16": "ADC_SEN",
    "35": "ADC_SCLK", "11": "GND", "14": "GND", "37": "GND", "40": "GND", "26": "GND", "41": "GND", "27": "",
    "12": "E_ADC_P", "13": "E_ADC_M", "39": "I_ADC_P", "38": "I_ADC_M",
    "21": "1V8_ADC_IO", "30": "1V8_ADC_IO",
    "20": "DA0_P", "19": "DA0_N", "18": "", "17": "", "31": "DB0_P", "32": "DB0_N", "33": "", "34": "",
    "23": "DCLK_P", "22": "DCLK_N", "28": "FCLK_P", "29": "FCLK_N", "25": "DCLKIN_P", "24": "DCLKIN_N"},
    note="25 MSPS, SLVDS 1-wire, complex decimation /32 -> 25 Mbps/lane, DCLK 12.5 MHz; REFBUF tied to AVDD, "
         "internal reference selected over SPI; channel A = E MON, channel B = I MON")
for _ in range(3):
    C("100nF", "1V8_ADC", "GND", S)
C("10uF", "1V8_ADC", "GND", S, pkg="0805", volt="10V")
C("10uF", "ADC_VREF", "GND", S, pkg="0805", volt="10V", note="VREF 1.6 V: 10 uF + 0.1 uF to REFGND")
C("100nF", "ADC_VREF", "GND", S)
C("100nF", "ADC_VCM", "GND", S)
FB("1V8_ADC", "1V8_ADC_IO", S, note="IOVDD from the ADC LDO through a ferrite")
C("100nF", "1V8_ADC_IO", "GND", S)
C("100nF", "1V8_ADC_IO", "GND", S)
C("10uF", "1V8_ADC_IO", "GND", S, pkg="0805", volt="10V")
R("200", "DCLKIN_P", "DCLKIN_N", S, note="with the internal 100R: VOD ~ 3.5 mA * 67R")
# LVDS receivers: DA0, DB0, DCLK, FCLK -> GPIO0..3 (PIO)
part("U", P["DS90LV048A"], "DS90LV048A", S, {
    "2": "DA0_P", "1": "DA0_N", "3": "DB0_P", "4": "DB0_N", "6": "DCLK_P", "5": "DCLK_N", "7": "FCLK_P", "8": "FCLK_N",
    "15": "ADC_DA0", "14": "ADC_DB0", "11": "ADC_DCLK", "10": "ADC_FCLK", "16": "3V3_D", "9": "GND",
    "12": "GND", "13": "3V3_D"}, note="EN high / EN* low = enabled; 100R termination at the receiver")
C("100nF", "3V3_D", "GND", S)
for pair in ("DA0", "DB0", "DCLK", "FCLK"):
    R("100", f"{pair}_P", f"{pair}_N", S)
# 3.3 V MCU <-> 1.8 V ADC control (ADC digital inputs abs max min(2.1 V, AVDD + 0.3 V))
part("U", P["AXC4T774"], "SN74AXC4T774", S, {
    "16": "3V3_D", "15": "1V8_ADC_IO", "10": "GND", "9": "GND",
    "1": "3V3_D", "3": "ADC_SCLK_3V", "14": "ADC_SCLK",
    "2": "ADC_SDIO_DIR", "4": "ADC_SDIO_3V", "13": "ADC_SDIO",
    "7": "3V3_D", "5": "ADC_SEN_3V", "12": "ADC_SEN",
    "8": "3V3_D", "6": "ADC_SYNC_3V", "11": "ADC_SYNC"},
    note="fixed-direction level shifter (A = 3.3 V MCU, B = 1.8 V ADC); DIRx high = A->B; "
         "DIR2 from GPIO9 turns SDIO around for register reads; OE low")
C("100nF", "3V3_D", "GND", S)
C("100nF", "1V8_ADC_IO", "GND", S)
R("10k", "ADC_SDIO_DIR", "3V3_D", S, note="default: write direction")
R("2.2k", "ADC_RESET_3V", "ADC_RESET", S, note="3.3 V * 2.7/4.9 = 1.82 V, pulled low by default")
R("2.7k", "ADC_RESET", "GND", S)


# ============================================================== LF ADC (ADS131M02)
S = "LS_ADC"
part("U", P["ADS131M02"], "ADS131M02", S, {
    "1": "3V3_A", "2": "GND", "3": "E_LF", "4": "GND", "5": "GND", "6": "I_LF", "7": "", "8": "", "9": "", "10": "",
    "11": "ADS_SYNC_N", "12": "ADS_CS_N", "13": "ADS_DRDY_N", "14": "ADS_SCLK", "15": "ADS_DOUT", "16": "ADS_DIN",
    "17": "ADS_CLKIN", "18": "ADS_CAP", "19": "GND", "20": "3V3_D"},
    note="CLKIN 25 MHz/3 = 8.333 MHz from GPOUT0 (max 8.4 MHz, high-resolution mode); +-1.2 V FSR at gain 1")
C("100nF", "3V3_A", "GND", S)
C("1uF", "3V3_A", "GND", S, volt="10V")
C("100nF", "3V3_D", "GND", S)
C("1uF", "3V3_D", "GND", S, volt="10V")
C("220nF", "ADS_CAP", "GND", S)
R("33", "ADS_CLKIN_S", "ADS_CLKIN", S)
R("10k", "ADS_SYNC_N", "3V3_D", S)


# ============================================================== CONTROL (expander, relay driver, mute logic, misc I/O)
S = "CONTROL"
part("U", P["TCA9535"], "TCA9535 0x20", S, {
    "1": "EXP_INT_N", "2": "GND", "3": "GND", "21": "GND", "22": "I2C_SCL", "23": "I2C_SDA", "24": "3V3_D", "12": "GND",
    "4": "ERNG_DRV", "5": "IRNG_DRV", "6": "SEL_DRV", "7": "ATT1_DRV", "8": "ATT2_DRV", "9": "DDS_RESET", "10": "DDS_PWRDN",
    "11": "VBUS_DET", **{str(13 + i): f"EXP_P1{i}" for i in range(8)}},
    note="P00 E range, P01 I range, P02 HF/LF, P03 ATT1, P04 ATT2, P05 DDS RESET, P06 DDS PWRDWNCTL, P07 VBUS detect (input); "
         "P10..P17 unused: 10k to GND each (datasheet Table 4-1 note: unused ports must be tied through ~10k)")
C("100nF", "3V3_D", "GND", S)
R("4.7k", "I2C_SDA", "3V3_D", S)
R("4.7k", "I2C_SCL", "3V3_D", S)
R("10k", "EXP_INT_N", "3V3_D", S)
for i in range(8):
    R("10k", f"EXP_P1{i}", "GND", S)
part("U", P["TPL7407L"], "TPL7407L", S, {
    "1": "ERNG_DRV", "2": "IRNG_DRV", "3": "SEL_DRV", "4": "ATT1_DRV", "5": "ATT2_DRV", "6": "MUTE_DRV", "7": "PG_ANA",
    "8": "GND", "9": "VIN_12", "16": "ERNG_COIL", "15": "IRNG_COIL", "14": "SEL_COIL", "13": "ATT1_COIL", "12": "ATT2_COIL",
    "11": "MUTE_COIL", "10": "PWR_OK"},
    note="low-side relay drivers; COM = VIN_12 (full gate drive needs COM >= 8.5 V; clamp diodes return the 5 V coil "
         "flyback to 12 V); channel 7 inverts LM27762 PGOOD (high = not good) onto the open-drain PWR_OK")
C("100nF", "VIN_12", "GND", S, volt="50V", note="COM decoupling")
for drv in ("ERNG_DRV", "IRNG_DRV", "SEL_DRV", "ATT1_DRV", "ATT2_DRV"):
    R("100k", drv, "GND", S, note="relay off while the expander pins are inputs")
# hardware mute: relay K6 closes only if the MCU enables AND all rails are good
part("U", P["LVC1G08"], "74LVC1G08", S, {"1": "EXC_EN", "2": "PWR_OK", "3": "GND", "4": "MUTE_DRV", "5": "3V3_D"},
     note="MUTE_DRV = EXC_EN AND PWR_OK")
C("100nF", "3V3_D", "GND", S)
R("100k", "EXC_EN", "GND", S)
R("100k", "MUTE_DRV", "GND", S)
# board temperature
part("U", P["TMP102"], "TMP102 0x48", S, {"1": "I2C_SCL", "2": "GND", "3": "", "4": "GND", "5": "3V3_D", "6": "I2C_SDA"})
C("100nF", "3V3_D", "GND", S)
# TRIG / SYNC BNC (3.3 V logic, protected)
part("J", P["BNC"], "TRIG", S, {"1": "TRIG_IN", **{p: "GND" for p in BNC_SHIELD}})
R("1k", "TRIG_IN", "TRIG", S, note="input/output +-; clamp to 3V3_D / GND")
part("D", P["BAV99"], "BAV99", S, {"1": "GND", "2": "3V3_D", "3": "TRIG"})
R("100k", "TRIG", "GND", S)


# nets that get bare test pads on the PCB (no schematic symbol, not in the BOM)
TEST_PADS = ["GND", "VIN_12", "5V_SYS", "3V3_D", "3V3_A", "3V3_CLK", "P4V_A", "N4V_A", "N1V5_A", "1V8_ADC",
             "1V8_DDS", "1V1_DVDD", "HF_EXC", "LF_EXC", "EXC_BUF", "E_BUF", "I_BUF", "CLK25", "ADC_DCLK",
             "ADC_FCLK", "PWR_OK", "ADC_VCM"]


# ------------------------------------------------------------------ checks
POWER_NETS = {"GND", "VIN_RAW", "VIN_F", "VIN_12", "5V_SYS", "3V3_D", "3V3_A", "3V3_CLK", "P4V_A", "N4V_A",
              "N1V5_A", "1V8_ADC", "1V8_ADC_IO", "1V8_DDS", "1V8_DDS_D", "1V1_DVDD", "VREG_AVDD", "CP_N", "VBUS"}
GROUND_NETS = {"GND"}
USB_SIDE_NETS: set[str] = set()


def nets() -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for c in COMPS:
        for pin, net in c.pins.items():
            if net:
                out[net].append((c.ref, pin))
    return out


def check() -> list[str]:
    errs = []
    refs = [c.ref for c in COMPS]
    if len(refs) != len(set(refs)):
        errs.append("duplicate reference designators")
    for net, members in nets().items():
        if len(members) < 2 and net not in TEST_PADS:
            errs.append(f"net {net} has a single connection {members}")
    for c in COMPS:
        used = [n for n in c.pins.values() if n]
        if len(c.pins) == 2 and len(used) == 2 and used[0] == used[1]:
            errs.append(f"{c.ref} has both pins on {used[0]}")
    # every symbol pin of an LCSC part must be listed (no silently floating pins)
    sym_path = ROOT / "parts" / "symbols.json"
    if sym_path.exists():
        syms = json.loads(sym_path.read_text())
        for c in COMPS:
            if c.lcsc and c.lcsc in syms and "parts" in syms[c.lcsc]:
                pins = {p["n"] for part_ in syms[c.lcsc]["parts"] for p in part_["pins"]}
                if set(c.pins) != pins:
                    errs.append(f"{c.ref} ({c.value}): pins differ from symbol: missing {sorted(pins - set(c.pins))} "
                                f"extra {sorted(set(c.pins) - pins)}")
    return errs


PASSIVES = ROOT / "parts" / "passives.json"


def spec_key(spec: dict) -> str:
    return "|".join(f"{k}={spec[k]}" for k in sorted(spec))


def apply_passives() -> list[str]:
    """Fill Comp.lcsc of spec parts from parts/passives.json; return unresolved refs."""
    cache = json.loads(PASSIVES.read_text())["parts"] if PASSIVES.exists() else {}
    missing = []
    for c in COMPS:
        if c.spec and not c.lcsc:
            choice = (cache.get(spec_key(c.spec)) or {}).get("choice")
            if choice:
                c.lcsc = choice["lcsc"]
            else:
                missing.append(c.ref)
    return missing


def bom() -> list[dict]:
    """One line per LCSC code (JLC BOM grouping), refs sorted naturally."""
    cache = json.loads(PASSIVES.read_text())["parts"] if PASSIVES.exists() else {}
    mpn = {r["choice"]["lcsc"]: r["choice"]["mpn"] for r in cache.values() if r.get("choice")}
    groups: dict[str, list[Comp]] = collections.defaultdict(list)
    for c in COMPS:
        if not c.dnp:
            groups[c.lcsc or "?"].append(c)
    key = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))  # noqa: E731
    out = []
    for code, cs in groups.items():
        refs = sorted((c.ref for c in cs), key=key)
        out.append({"ref": ",".join(refs), "lcsc": code, "mpn": mpn.get(code, ""), "value": cs[0].value,
                    "qty": len(cs), "boards": 5})
    return sorted(out, key=lambda b: key(b["ref"].split(",")[0]))


def to_json() -> dict:
    return {
        "design": "FRA-10M rev0.1",
        "components": [asdict(c) for c in COMPS],
        "power_nets": sorted(POWER_NETS),
        "ground_nets": sorted(GROUND_NETS),
        "test_pads": TEST_PADS,
    }


if __name__ == "__main__":
    unresolved = apply_passives()
    errs = check()
    if unresolved:
        print(f"note: {len(unresolved)} passives without LCSC code (run resolve_passives.py): {unresolved[:8]}")
    n = nets()
    by_sheet = collections.Counter(c.sheet for c in COMPS)
    print(f"{len(COMPS)} components, {len(n)} nets; per sheet: {dict(by_sheet)}")
    for e in errs:
        print("CHECK:", e)
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        Path(sys.argv[2]).write_text(json.dumps(to_json(), indent=1, ensure_ascii=False))
        print("wrote", sys.argv[2])
    if len(sys.argv) > 2 and sys.argv[1] == "--bom":
        b = bom()
        Path(sys.argv[2]).write_text(json.dumps(b, indent=1, ensure_ascii=False))
        print(f"wrote {sys.argv[2]}: {len(b)} lines, {sum(x['qty'] for x in b)} placements")
    sys.exit(1 if errs else 0)
