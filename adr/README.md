# ADR（設計判断記録）

指示書 `docs/FRA_10MHz_EasyEDA_JLCPCB_design_spec.md`（Rev 0.1）の第一候補から変更した点と、その根拠・影響を記録する。
状態は全て **Accepted（設計暫定）**。実機ゲート G1（§5.4 FPGAなし受信成立性）は未合格であり、どのADRも実機で検証されていない。

| ADR | 題目 | 指示書の候補 | 採用 |
|---|---|---|---|
| [0001](0001-dds-ad9954.md) | HF DDS | AD9951 | AD9954（同系列、在庫あり） |
| [0002](0002-hf-adc-adc3662-slvds.md) | HF ADC とデータ受信 | ADC3660、「1.8 V SCMOS」 | ADC3662（25 MSPS）、SLVDS 1-wire → LVDS受信IC → PIO |
| [0003](0003-clock-25mhz.md) | クロック計画 | 16 MHz→64 MHz / 320 MHz、CDCE6214/CDCLVC1104 | 25 MHz XO 1系統 → LMK1C1104、DDS ×10、ADC 25 MSPS |
| [0004](0004-power-tree.md) | 電源ツリー | buck 6 V + ±5 V LDO、反転DC/DC | 12 V DC のみ、TPS62933F×2（FPWM）、LM27762 ±4 V、TPS72301 −1.5 V |
| [0005](0005-relays-hfd4.md) | レンジ・励振切替 | G6K 等 | HFD4/5-SR（JLC在庫、ピン配置実証済み） |
| [0006](0006-level-shift-axc4t774.md) | ADC SPI レベル変換 | SN74AXC 系、方向固定優先 | SN74AXC4T774（DIR2でSDIO方向切替） |
| [0007](0007-excitation-chain.md) | 励振出力段 | OPA810 等 | OPA695（CFA）差動→単端、リレー減衰 ÷10/÷100、ミュートリレー |
| [0008](0008-spice-macro-models.md) | SPICE 方式 | メーカーモデル | ngspice + データシート値のマクロモデル |
| [0009](0009-stability-and-matching.md) | 安定性・E/I整合のための定数変更 | — | THS4541 Rx 604 Ω、OPA695 差動 Rf 1 kΩ、AAF/LF の C を NP0 ±1 % |
| [0010](0010-layout-floorplan.md) | PCB フロアプラン・積層 | 4層 | 4層（L2 GND ベタ）、片面実装、BNC 上辺・USB/DC 下辺 |
