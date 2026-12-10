# FRA-10M rev0.1 — 10 MHz 外付け周波数応答分析器（EasyEDA Pro + JLCPCB）

> **状態: 設計暫定。G1（FPGA なし ADC 受信の実機実証）未合格のため「発注可」ではない。発注・見積もり依頼は一切行っていない。**
> 実測値は一つも含まない（すべて机上計算・シミュレーション・EDA の検査結果）。

指示書 [docs/FRA_10MHz_EasyEDA_JLCPCB_design_spec.md](docs/FRA_10MHz_EasyEDA_JLCPCB_design_spec.md)（Rev 0.1）に基づく、
EasyEDA Pro のネイティブプロジェクト（`fra-10m`）と、それを再生成するスクリプト一式。

## 構成

```text
 PC ─ USB-C (FS, data only) ─ RP2350A ─ SPI ─ AD9954 DDS (25 MHz x10 = 250 MHz) ─ LC 5th ─ OPA695 diff→SE ─┐
                               │      ├ SPI ─ DAC80501 ─ OPA192 (LF, 18 kHz) ──────────────────────────────┤
                               │      │                                    HF/LF relay ─ /10 ─ /10 ─ OPA695 x2 ─ 49.9R ─ MUTE ─ EXC OUT (BNC)
                               │      │
                               │ PIO ◄─ DS90LV048A ◄─ SLVDS 1-wire ─ ADC3662 (25 MSPS, complex DDC /32) ◄─ THS4541 x2 ◄─ OPA810 x2 ◄─ range relay ◄─ E MON / I MON (BNC)
                               │ SPI ◄─ ADS131M02 (24 bit, LF) ◄──────────────────────────────────────────────── (same buffers)
                               └ I2C ─ TCA9535 ─ TPL7407L ─ relays (range, select, attenuators, mute)
 25 MHz XO ─ LMK1C1104 ─ ADC CLK / DDS REFCLK / RP2350 XIN / ÷2 → DS90LV011A → ADC DCLKIN
 12 V DC ─ PTC/TVS/reverse ─ TPS62933F → 5 V, 3.3 V ─ LM27762 ±4 V, TPS72301 −1.5 V, LP5907 3V3_A/3V3_CLK, TPS7A2018 1V8_ADC/1V8_DDS
```

- 4 層 100 × 100 mm（TOP 信号 / In1 GND / In2 信号 / BOTTOM 信号）、**全部品 TOP 面（片面実装）**。
- 311 部品（BOM 110 行）。JLCPCB SMT 実装可能な部品を優先（全行 LCSC 品番・在庫あり、2026-12-10）。BNC ×4・DC ジャック・SWD ヘッダはスルーホール。
- 指示書からの変更点は [adr/](adr/README.md)（AD9951→AD9954、ADC3660→ADC3662 + SLVDS 受信、25 MHz クロック、±4 V 電源ほか）。

## 検証結果（要約）

| 項目 | 結果 |
|---|---|
| データシート照合 | 全 IC のピン対応を照合し一致。照合で見つけた設計誤り 4 件を修正（[docs/datasheet_check.md](docs/datasheet_check.md)） |
| SPICE（ngspice、マクロモデル） | 全アンプループ PM ≥ 50°、GM ≥ 13 dB。E/I 位相差 σ 0.16° @10 MHz（[sim/results.md](sim/results.md)） |
| 回路図 ERC | 0 件。EasyEDA ネットリストと design.py の差異 0（311 部品 / 214 ネット） |
| PCB DRC | 0 件（4 層、導線 4867、ビア 742、自動配線）。シルク重なり 0（[reports/erc_drc_report.md](reports/erc_drc_report.md)） |
| Gerber 検査 | Gerber から導通を再構成: 1072 パッド / 214 ネット、短絡 0・断線 0（[reports/gerber_netlist_check.md](reports/gerber_netlist_check.md)） |
| BOM / CPL | 309 実装（全 TOP、DNP 2）、BOM・CPL・設計の整合 OK、全行 LCSC 在庫あり（2026-12-10） |
| 部品・在庫・概算 | 部品代 約 236.71 USD / 枚（数量 1 単価、手数料・基板・実装費を除く）。AD9954・ADC3662 は在庫 14 / 15 個（[reports/sourcing_and_quote.md](reports/sourcing_and_quote.md)、発注なし） |
| 成立性（G1） | **未合格**（[reports/feasibility.md](reports/feasibility.md)、[hardware/timing_budget.md](hardware/timing_budget.md)） |
| 未解決事項 | [reports/open_issues.md](reports/open_issues.md) |

## リポジトリ

| パス | 内容 |
|---|---|
| `scripts/design.py` | **ネットリストの正本**（部品・値・ピン→ネット）。`python3 scripts/design.py` で検査 |
| `scripts/resolve_passives.py` | 受動部品の仕様 → LCSC 品番（`parts/passives.json` にキャッシュ） |
| `scripts/jlc_parts.py` | JLCPCB 部品検索 API で在庫・ライブラリ種別を確認（部品番号のみ送信） |
| `scripts/gen_schematic.py`, `scripts/gen_pcb.py` | 回路図・PCB 配置を生成する JS（`build/*.gen.js`）と計画 JSON を作る |
| `scripts/js/*.js` | EasyEDA Pro CLI で実行するスクリプト（回路図構築、ERC、PCB 構築、自動配線、DRC、出力） |
| `scripts/eeda.py` | 上記を順に実行するドライバ |
| `scripts/check_pcb.py` | シルク検査、Gerber から銅箔ネットリストを再構成して設計と照合 |
| `scripts/make_jlc_files.py` | `hardware/bom_master.csv`、JLC 形式 BOM / CPL と整合チェック |
| `scripts/pin_report.py` | ピン対応表 `docs/pin_map.md` |
| `scripts/gen_block_diagram.py` | `hardware/block_diagram.svg` |
| `sim/` | ngspice の検証（`run_sim.py`、`models.lib`、`results.md`） |
| `hardware/easyeda/` | EasyEDA Pro プロジェクト（編集可能な正本の複製） |
| `hardware/exports/` | EasyEDA の出力（回路図 PDF/SVG、PCB PDF、Gerber、BOM/CPL xlsx、STEP、3D 画像、ネットリスト） |
| `hardware/schematic.pdf`, `hardware/netlist.enet`, `hardware/block_diagram.svg` | 回路図（11 ページ）、EasyEDA ネットリスト、ブロック図 |
| `hardware/bom_master.csv`, `hardware/power_budget.csv`, `hardware/timing_budget.md` | 全部品表、電源予算、ADC 受信タイミング予算 |
| `hardware/manufacturing/` | `gerber.zip`、`bom_jlcpcb.csv`、`cpl_jlcpcb.csv`、`assembly_drawing.pdf`、`manufacturing_notes.md` |
| `adr/`, `docs/`, `reports/`, `references/` | 設計判断、照合記録、報告、参照資料 |

## 再生成手順

必要: macOS 版 EasyEDA Pro 4.1.126 以上（CLI 同梱）、Python 3.10+、[uv](https://docs.astral.sh/uv/)（shapely / gerbonara / openpyxl / matplotlib を一時取得）、ngspice。

```bash
python3 scripts/design.py                 # ネットリスト検査
python3 scripts/resolve_passives.py       # 受動部品の LCSC 品番（キャッシュ利用）
python3 scripts/design.py --bom build/bom.json
python3 scripts/jlc_parts.py check build/bom.json build/stock_check.json   # 在庫確認（部品番号のみ送信）
uv run --with matplotlib python sim/run_sim.py --plots                    # SPICE
```

```bash
python3 scripts/eeda.py open              # 非表示エディタでプロジェクトを開き、セッション ID を表示
```

```bash
export EASYEDA_SESSION=<表示されたセッション ID>
python3 scripts/eeda.py sch               # 回路図生成・構築・ERC・出力・ネットリスト照合
python3 scripts/eeda.py pcb               # 配置・自動配線・ベタ・DRC・修復・シルク
python3 scripts/eeda.py outputs           # Gerber/BOM/CPL/PDF/STEP/3D 画像、Gerber のネット照合
python3 scripts/eeda.py sync              # hardware/ へ複製
uv run --with openpyxl python3 scripts/make_jlc_files.py                   # JLC 形式 BOM / CPL
```

プロジェクトは `~/Documents/EasyEDA-Pro/projects/fra-10m`（`EASYEDA_PROJECT` で変更可）。新規作成は `scripts/js/01_create_project.js`。
スクリプトは注文系 API（`place*Order`）を一切呼ばない。

## ライセンス

[MIT](LICENSE)
