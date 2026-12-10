# ADR-0006 ADC SPI のレベル変換: SN74AXC4T774

- 状態: Accepted
- 日付: 2026-12-10

## 決定
ADC3662 の SPI（SCLK、SEN、SDIO、SYNC、1.8 V）を **SN74AXC4T774**（方向固定・方向ピン付き 4 bit）で 3.3 V の RP2350 と接続する。SDIO は双方向のため DIR2 を GPIO9（ADC_SDIO_DIR）で切り替える。RESET は抵抗分圧（2.2k/2.7k → 1.82 V）。

## 根拠
- 指示書は「SN74AXC 系、方向固定型を優先」。
- 自動方向検出型（TXB0104）は出力駆動が弱く（約 4 kΩ 相当）、ADC の SCLK 内部プルダウン 21 kΩ との組み合わせで VIH 余裕が小さい。

## 未解決
- DIRx = High で A→B（TI の命名規約に従う想定）。真理値表の最終確認と、ファームでの SDIO 読み出しタイミング（方向切替）を実機で確認する（open_issues）。
