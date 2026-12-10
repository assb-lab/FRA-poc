# ADR-0003 クロック計画: 25 MHz 単一基準

- 状態: Accepted（設計暫定）
- 日付: 2026-12-10

## 決定
- 基準: 25 MHz ±10 ppm XO（Y1）1 個 → **LMK1C1104**（1:4 LVCMOS バッファ、3V3_CLK 専用 LDO）。指示書の CDCLVC1104 と同機能のバッファで、JLC で入手可能なもの。逓倍はしない。
- Y0 → ADC3662 CLK（25 MSPS）。Y1 → AD9954 REFCLK（内蔵 PLL ×10 = 250 MHz）。Y2 → RP2350 XIN（33 Ω、XOUT 開放）。Y3 → ÷2 → DCLKIN（12.5 MHz LVDS）。
- 周波数一致: f = FTW_DDS × 250 MHz / 2^32 = FTW_NCO × 25 MHz / 2^32 → **FTW_NCO = 10 × FTW_DDS**（整数比 10）。10 MHz 以下で NCO FTW は 32 bit に収まる。
- LF 系: RP2350 は 25 MHz から PLL で 150 MHz を作り、GPOUT0（GPIO21）÷18 = 8.333 MHz を ADS131M02 CLKIN に供給（高分解能モードの上限 8.4 MHz 以内）。DAC80501 の更新も同じ系統のタイマで行う → 全経路が同一基準に同期。

## 影響・未解決
- RP2350 の BOOTSEL（USB ブート ROM）は 12 MHz 水晶を前提とする。25 MHz では USB ブートローダが使えない可能性が高い → 初回書込みは SWD、または OTP のブート用クロック設定で対応（open_issues）。
- ジッタ: XO の位相雑音データに基づく SNR_j 評価は未実施（XO データシートに積分ジッタ記載なし）。
