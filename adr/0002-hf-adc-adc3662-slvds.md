# ADR-0002 HF ADC: ADC3660 → ADC3662、SLVDS 1-wire 受信

- 状態: Accepted（設計暫定、**G1 未合格**）
- 日付: 2026-12-10

## 背景
- 指示書は ADC3660（2ch、16 bit、65 MSPS 級、DDC）と「1.8 V SCMOS 出力」を前提にしている。
- ADC366x のデータシート（TI SBASA35 系、`ADC3662IRSBT` の版）を確認したところ、出力は **serial LVDS（SLVDS: 2-wire / 1-wire / 1/2-wire）** であり、SCMOS ではない（DA0P/M、DB0P/M、DCLKP/M、FCLKP/M、DCLKINP/M はすべて LVDS 差動対）。指示書の記述と食い違うため、データシートを正とした。
- ADC3660 は JLC 在庫 0（2026-12-10）。同系列 ADC3662（25 MSPS）は在庫 15。

## 決定
- **ADC3662IRSBT（LCSC C7210732, WQFN-40）** を採用、25 MSPS。
- 出力は **1-wire SLVDS、複素デシメーション /32**: レーン速度 25 Mbps、DCLK 12.5 MHz（DDR）、FCLK 781.25 kHz。RP2350 の PIO（150 MHz）で 1 bit あたり 6 サイクル。
- LVDS→3.3 V CMOS: **DS90LV048A**（4ch 受信、100 Ω 終端）。DA0、DB0、DCLK、FCLK を GPIO0–3 へ。
- DCLKIN（ADC が SLVDS 出力のビットクロックを生成する入力）: 25 MHz を 74LVC1G74 で ÷2 → **DS90LV011A**（LVDS ドライバ）→ 200 Ω 並列で約 470 mVpp（DCLKIN の VID 200–650 mVpp、VCM 1.0–1.3 V の範囲内。ドライバ出力 VCM 1.2 V 典型）。
- ADC クロック: 25 MHz LVCMOS を 180/220 Ω で約 1.8 Vpp に分圧し AC 結合、CLKM は AC 接地（CLKP 絶対最大 min(2.1 V, AVDD+0.3 V) を超えない）。
- ADC SPI（1.8 V）は SN74AXC4T774 で 3.3 V から変換（ADR-0006）。RESET は 2.2k/2.7k 分圧（1.82 V）。

## 影響・未解決
- **G1（§5.4）は未合格**: PIO+DMA で 25 Mbps × 2 レーン + DCLK/FCLK を連続受信できることは机上計算のみ。実機またはテストパターンでの検証が必要（open_issues #1）。
- 25 MSPS で 10 MHz を測る場合、4 次高調波（40 MHz）・6 次（60 MHz）が 10 MHz に折り返す。AAF の 40 MHz 減衰は約 9 dB しかない（sim/results.md）。励振の高調波純度とファームの判定に依存（open_issues）。
- ADC3662 在庫 15 個。単一調達リスク。
