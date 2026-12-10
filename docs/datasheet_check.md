# データシート照合

更新: 2026-12-10。対象: `scripts/design.py`（ネットの正本）と EasyEDA Pro システムライブラリのシンボル／フットプリント。

## 方法

1. **ピン対応**: `python3 scripts/pin_report.py` が全 IC・コネクタ・リレーについて「パッド番号 / シンボルのピン名 / ネット」の表を
   [pin_map.md](pin_map.md) に出力する。これをメーカーデータシートのピン機能表（実際に使うパッケージの列）と 1 ピンずつ照合した。
2. **機能**: 電源電圧範囲、イネーブル極性、未使用ピンの処理、露出パッドの接続先、外付け定数（データシートの推奨表）を確認した。
3. 部品の在庫・ライブラリ種別は `scripts/jlc_parts.py check`（[../reports/sourcing_and_quote.md](../reports/sourcing_and_quote.md)）。

データシートは各メーカーの公開 PDF（LCSC のリンク、または TI / ADI / Raspberry Pi の公式サイト）を取得してテキスト化して読んだ。
版は下表に記載したもの。PDF そのものはリポジトリに含めない（著作権）。リンクは [../references/README.md](../references/README.md)。

## ピン対応の照合結果

| Ref | 部品 | パッケージ / 参照した表 | 結果 |
|---|---|---|---|
| U1, U2 | TPS62933F | SOT-583 DRL-8 / Fig 7-1, Table 7-1 | 一致。RT = GND で 1.2 MHz、SS 33 nF（≥ 6.8 nF、浮かせない）、EN は UVLO 分圧 |
| U3 | LM27762 | WSON-12 DSS / Fig 4-1, Table 4-1 | 一致、EP = GND。**PGOOD は負論理（Logic 0 = power good、Table 6-1）→ 初版の接続は誤り。修正済み（下記 F1）** |
| U4 | TPS72301 | SOT-23-5 DBV / Table 4-1 | 一致。EN（バイポーラ）を IN（−4 V）に接続 → 有効 |
| U5, U6 | LP5907-3.3 | SOT-23-5 DBV / Table 4-2 | 一致。4 番 N/C 開放。U6 の EN を 1V8_ADC に変更（F4、VIH 1.2 V） |
| U7, U8 | TPS7A2018 | SOT-23-5 DBV / Pin Functions | 一致。EN = IN |
| U9 | TLV803S | SOT-23-3 DBZ / Fig 6-1 | 一致。オープンドレイン、10 kΩ プルアップ（10 k–1 M の範囲） |
| U10 | RP2350A | QFN-60 / データシート Figure 2（QFN-60 ピン配置） | 全 61 ピン一致（GPIO0–29、IOVDD ×6、DVDD ×3、XIN/XOUT、SWD、RUN、VREG_*、USB、QSPI、EP = GND） |
| U11, U12 | W25Q32JV、USBLC6-2SC6 | — | **未照合**（データシートのテキスト未取得）。どちらも定番部品で前作と同じ接続 |
| U13 | LMK1C1104 | TSSOP-8 PW / Table 6-1 | 一致。1G = VDD（出力有効） |
| U14 | 74LVC1G74 | VSSOP-8 DCU / Pin Functions | 一致。PRE/CLR = High（非アクティブ）、D = Q̄ で ÷2 |
| U15 | DS90LV011A | SOT-23-5 / Table 1 | 一致 |
| U16 | AD9954 | TQFP-48 EP / Rev C Table 3 | 全 49 ピン一致。CLKMODESELECT = Low、×10 で外部クロック（Table 5、80 < fCLK < 400 MHz）、ループフィルタ 1 kΩ + 0.1 µF（Table 4 の ×10 行）、REFCLKB を 0.1 µF で AVDD へ（Pin 8 の記述どおり）、IOSYNC = GND（「浮かせない」）、OSK = DGND（OSK 未使用時の指定どおり）、DACBP 0.1 µF、RSET 3.92 kΩ、IOUT は抵抗で AVDD へ、DVDD_I/O 3.3 V（1.8/3.3 V 可）、EP = AGND |
| U17, U20 | OPA695 | SOT-23-6 DBV / Table 4-1 | 一致。DIS 開放（通常動作時の推奨）。±4 V（8 V）は 5–12 V の範囲内 |
| U18 | DAC80501M | VSSOP-10 DGS / Table 6-1 | 一致。NC 開放、SPI2C = GND（SPI）、VREFIO 150 nF（最小 150 nF） |
| U19 | OPA192 | SOT-23-5 DBV | 一致 |
| U21, U23 | OPA810 | SOT-23-5 DBV / Table 5-1 | 一致（ボルテージフォロワ）。pin_report の「supply-named pin」警告 4 件はシンボル名 VIN+/VIN−（入力端子名）による誤検出 |
| U22, U24 | THS4541 | WQFN-16 RGT / Table 5-1 | 一致。EP は「ダイから絶縁、電源かGNDプレーンへ接続」→ Vs−（N1V5_A）へ接続 |
| U25 | ADC3662 | WQFN-40 RSB / Fig 5-1, Table 5-1 | 一致。出力は **SLVDS**（指示書の「SCMOS」と不一致、ADR-0002）。27 番 NC 開放、REFBUF = AVDD（SPI で内部リファレンスを選ぶ場合の指定）、DA1/DB1 未使用（1-wire）、EP = GND |
| U26 | DS90LV048A | TSSOP-16 / Pin Functions | 一致。EN = 3V3、EN* = GND、全 4 対に 100 Ω 終端（「必須」）。ADC の SLVDS（約 0.7 Vpp、VCM 約 1.0 V）は受信同相範囲 0.1–2.3 V 内 |
| U27 | SN74AXC4T774 | TSSOP-16 PW / Table 4-1 | 一致（RSV パッケージのピン配置とは異なるので注意）。OE = GND、DIR High = A→B（Table 7-1）で設計と一致 |
| U28 | ADS131M02 | TSSOP-20 PW / Table 5-1 | 一致。NC 7–10 開放、未使用の負入力 = AGND、CAP 220 nF |
| U29 | TCA9535 | TSSOP-24 PW / Table 4-1 | 一致。アドレス 0x20。**未使用ポート P10–P17 が浮いていた → 修正済み（F3）** |
| U30 | TPL7407L | SOIC-16 D | 一致。**COM = 5 V は推奨範囲外（8.5–40 V）→ 修正済み（F2）** |
| U31 | 74LVC1G08 | SOT-23-5 DBV | 一致 |
| U32 | TMP102 | SOT-563 DRL / Table 4-1 | 一致。ADD0 = GND（0x48）、ALERT（オープンドレイン）未使用 |
| K1–K6 | HFD4/5-SR | — | 前作で実装確認済みのピン配置（ADR-0005）。データシートとの再照合は未実施 |
| J1 | DC-005 | — | 中心ピン = パッド 4 はフットプリント形状から判断（未確認、open_issues #10） |

U11/U12 と K1–K6、J1 以外はピン番号・ピン名とも全て一致した。

## 照合で見つけて修正した設計の誤り

| # | 内容 | 根拠 | 修正 |
|---|---|---|---|
| F1 | LM27762 PGOOD を 0 Ω で PWR_OK（正論理のワイヤード AND）に直結していた。PGOOD は **Low = 正常** なので、電源正常時に PWR_OK が常に Low → MUTE リレーが閉じず励振が出ない。電源異常時は逆に異常を報告しない | LM27762 Pin Functions「Logic 0 = power good」、Table 6-1「PGOOD (Active Low)」 | PGOOD を 10 kΩ で VIN（5V_SYS）へプルアップし、TPL7407L の空きチャンネル 7（IN7 = PG_ANA、OUT7 = PWR_OK、オープンドレイン）で反転して PWR_OK に入れる |
| F2 | TPL7407L の COM を 5V_SYS に接続していた。COM はゲート駆動用内部 LDO の入力でもあり、全駆動には 8.5 V 以上が推奨 | TPL7407L Recommended Operating Conditions「VCOM for full output drive 8.5–40 V」、§9 の注記 | COM を VIN_12 に変更（100 nF を近くに追加）。コイルの逆起電力は 12 V にクランプされる（OUT 耐圧 40 V 以内） |
| F3 | TCA9535 の未使用ポート P10–P17 が無接続 | TCA9535 Table 4-1 注「未使用ポートは約 10 kΩ で VCC か GND へ接続すること」 | 各ピンに 10 kΩ プルダウンを追加（8 個） |
| F4 | ADC3662 の CLKP と DCLKIN の絶対最大は min(2.1 V, AVDD/IOVDD + 0.3 V)。クロック電源（3V3_CLK、5V_SYS 由来）が 1V8_ADC より先に立つと、DCLKIN に LVDS のオフセット約 1.2 V がかかる | ADC366x Absolute Maximum Ratings、DS90LV011A VOS | 3V3_CLK の LDO（U6）の EN を 1V8_ADC から取り、クロックを ADC 電源の後に起動させる |

## 機能・定数の照合（主なもの）

| 項目 | 設計 | データシート | 判定 |
|---|---|---|---|
| OPA810 電源 | ±3.98 V（7.96 V） | 4.75–27 V | OK |
| OPA695 電源 | ±3.98 V | 5–12 V（絶対最大 ±6.5 V） | OK |
| OPA192 電源 | ±3.98 V | 4.5–36 V | OK |
| THS4541 電源 | +3.3 V / −1.5 V（4.8 V） | 2.7–5.4 V | OK |
| THS4541 VOCM | ADC VCM 0.95 V（Vs− = −1.5 V、Vs+ = 3.3 V） | VOCM ループの余裕: 負電源から 0.91–0.94 V 以上、正電源から約 1.2 V 以上 → −0.59～2.1 V | OK |
| ADC3662 CLK | 25 MHz LVCMOS を 180/220 Ω で 1.8 Vpp、AC 結合 | CLKP 絶対最大 min(2.1 V, AVDD + 0.3 V) | OK |
| ADC3662 DCLKIN | 12.5 MHz、約 470 mVpp | VID 200–650 mVpp | OK（典型値ベース） |
| AD9954 REFCLK | 0.77 Vpp、AC 結合 | 単端駆動時 REFCLKB を AVDD へデカップル | OK |
| AD9954 IOUT コンプライアンス | 49.9 Ω × 10 mA = 0.499 V | AVDD ± 0.5 V | **余裕なし → open_issues #3** |
| AD9954 VCO レンジ | 250 MHz | CFR2<2>: 0 = 100–250 MHz、1 = 250–400 MHz | **境界 → open_issues #4** |
| ADS131M02 CLKIN | 8.333 MHz | 高分解能モード 0.3–8.192（典型）–8.4 MHz | OK（典型から +1.7 %、データレートも比例して変わる） |
| DAC80501M 基準 | 内部 2.5 V、REF-DIV = 1、利得 2 | VREFIO 150 nF 以上 | OK |
| TPS62933F | FPWM 1.2 MHz、L 3.3 µH / 2.2 µH、Cout 2 × 22 µF | TI 推奨表（Table 10-2） | OK（実機でループ確認要） |
| LM27762 | ±3.98 V、R2/R4 ≥ 50 kΩ | FB 抵抗の推奨 | OK |
| TPS72301 | −1.496 V | Vout = −1.186 V × (1 + R1/R2) | OK |
| LP5907 / TPS7A2018 / TPS72301 出力容量 | 1 µF / 1 µF / 2.2 µF セラミック | 各データシートの安定条件 | OK |
| RP2350 VREG | 3.3 µH（AOTA-B201610S3R3）、4.7 µF ×2、VREG_AVDD 33 Ω + 4.7 µF | RP2350 ハードウェア設計ガイド | OK |
| RP2350 XIN | 25 MHz 外部クロック、33 Ω、XOUT 開放 | XOSC は外部クロック入力可。BOOTSEL は既定 12 MHz | open_issues #6 |
| SN74AXC4T774 | A = 3.3 V、B = 1.8 V | VCCA/VCCB 0.65–3.6 V、DIR は VCCA 参照 | OK |
| TPL7407L 入力 | 3.3 V ロジック | VIH ≥ 1.5 V、内部 1 MΩ プルダウン | OK |

## 指示書との相違（データシートを正とした）

- ADC366x の出力は SLVDS（指示書は SCMOS と記載）。→ ADR-0002。
- AD9951 は JLC で入手不可 → AD9954（ADR-0001）。ADC3660 は在庫 0 → ADC3662（ADR-0002）。
- クロックは 16 MHz → 64/320 MHz 案ではなく 25 MHz → 25/250 MHz（ADR-0003）。
