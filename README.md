# FRA-10M rev0.1 — 10 MHz 外付け周波数応答分析器（EasyEDA Pro + JLCPCB）

> **状態：設計データのみ（未製造・未評価）**
> 回路図・基板（PCB）・製造用ファイル（Gerber / BOM / CPL）まで作成し、コンピュータ上の
> チェック（ERC・DRC・Gerber の導通検査・シミュレーション）はすべて通っています。ただし**実物は
> 一度も作っていません**し、**ファームウェアもまだありません**。
> 最重要ゲート **G1（FPGA なしで高速 ADC のデータを受け取れるかの実機確認）が未合格**のため、
> この基板は「発注可」ではありません。**発注・見積もり依頼は行っていません。**
> 数値はすべて机上計算・シミュレーション・EDA の検査結果で、**実測値は一つもありません**。

![基板の3D表示（斜めから）](docs/img/pcb_3d_corner.jpg)

---

## 目次

1. [ひとことで言うと](#1-ひとことで言うと)
2. [できること（仕様）](#2-できること仕様)
3. [しくみ（ブロック図）](#3-しくみブロック図)
4. [基板（PCB）](#4-基板pcb)
5. [回路図](#5-回路図)
6. [検証結果](#6-検証結果)
7. [未解決事項・注意点](#7-未解決事項注意点必ず読んでください)
8. [製造（発注）について](#8-製造発注について)
9. [フォルダ構成](#9-フォルダ構成)
10. [設計を作り直す手順（再生成）](#10-設計を作り直す手順再生成)

## 1. ひとことで言うと

ポテンショスタットなどの**外部装置に小さな正弦波を入れ、その応答を 2 チャンネル同時に測って、
周波数ごとの振幅比と位相差（インピーダンス）を求める**装置です。周波数を少しずつ変えながら
測ること（周波数スイープ）で、電気化学インピーダンス（PEIS / GEIS）を測れます。

- 設計目標は **10 mHz〜10 MHz**。高い周波数は DDS（AD9954）と高速 ADC（ADC3662）、
  低い周波数は精密 DAC（DAC80501）と 24 bit ADC（ADS131M02）が受け持ちます。
- 外部装置とは BNC 4 本でつなぎます：**EXC OUT**（励振出力）、**E MON** / **I MON**（電位・電流
  モニターの入力）、**TRIG**（同期）。
- PC とは **USB-C**（データのみ）、電源は **12 V の DC アダプター**です。
- マイコンは RP2350A。FPGA を使わず、マイコンの PIO と DMA で高速 ADC のデータを受け取ります
  （この方式が成り立つかが G1 です）。
- 設計の指示書は [docs/FRA_10MHz_EasyEDA_JLCPCB_design_spec.md](docs/FRA_10MHz_EasyEDA_JLCPCB_design_spec.md)
  （Rev 0.1）、指示書から変えた点と理由は [adr/](adr/README.md) にあります。

## 2. できること（仕様）

要求と設計の対応表は [requirements.md](requirements.md) にあります。

| 項目 | 設計値 | 補足 |
|---|---|---|
| 周波数 | 10 mHz〜10 MHz（設計目標） | 保証できる範囲は実測後に決める |
| 励振（HF） | AD9954 DDS（250 MHz、×10 PLL）→ LC 5 次フィルタ → OPA695 | 240 MHz のイメージは約 −70 dB |
| 励振（LF） | DAC80501（16 bit）→ OPA192（fc 18 kHz） | HF/LF はリレー K1 で切替 |
| 出力 | OPA695（G = +2）、出力抵抗 49.9 Ω | 最大 約 ±1 V（開放）、減衰 0 / −20 / −40 dB（リレー）＋ DDS の振幅設定 |
| 出力のミュート | リレー K4。無通電で開放し 49.9 Ω で終端 | ファームの許可（EXC_EN）と電源正常（PWR_OK）の両方がそろったときだけ出力 |
| 入力 | E MON / I MON の 2 ch 同時、同じ回路 | ±2.5 V / ±5 V レンジ（リレー K5 / K6）、入力 1 MΩ、50 Ω 終端はオプション（未実装） |
| 高速 ADC | ADC3662（16 bit、25 MSPS、2 ch、複素 DDC 内蔵） | アンチエイリアスフィルタ −3 dB 17 MHz |
| 低速 ADC | ADS131M02（24 bit、2 ch 同時サンプリング） | |
| クロック | 25 MHz 水晶 1 個から DDS・ADC・マイコンへ分配 | 励振と測定が同じクロックに同期 |
| 通信 | USB-C（USB 2.0 Full Speed） | VBUS からは給電しない |
| 電源 | 12 V DC（逆接続・過電流・サージ保護） | 消費 typ 192 mA / max 279 mA（見積り、[hardware/power_budget.csv](hardware/power_budget.csv)） |
| 基板 | 100 × 100 mm、4 層、**部品はすべて表面** | JLCPCB で実装できる部品を優先（全行 LCSC 品番・在庫あり） |

## 3. しくみ（ブロック図）

![ブロック図](docs/img/block_diagram.svg)

- **励振（緑）**：マイコンが周波数と振幅を DDS（または低周波 DAC）に設定し、フィルタ・減衰器・
  出力バッファを通して EXC OUT から出します。
- **測定（青）**：E MON と I MON は同じ回路です。レンジ切替 → バッファ（OPA810）→ 差動アンプと
  アンチエイリアスフィルタ（THS4541）→ 高速 ADC。ADC の中のデジタルダウンコンバータ（DDC）で
  データ量を減らし、LVDS 受信 IC を通してマイコンの PIO で受け取ります。低い周波数は
  バッファの出力を低速 ADC（ADS131M02）で測ります。
- **クロック（橙）**：25 MHz 水晶 1 個から DDS の基準、ADC のサンプリング、マイコンのクロック、
  ADC のデータ出力クロック（1/2）を作ります。全体が同じ水晶に同期しているので、励振と測定の
  周波数のずれがありません。
- **電源（赤）**：12 V から DC/DC で 5 V と 3.3 V、さらにチャージポンプと LDO でアナログ用の
  ±4 V、−1.5 V、3.3 V、1.8 V を作ります。電源に異常があると出力は自動でミュートされます。

## 4. 基板（PCB）

![基板を真上から見た 3D 表示](docs/img/pcb_3d_top.jpg)

- 100 × 100 mm、4 層（表面 信号 / 内層 1 GND ベタ / 内層 2 信号・電源 / 裏面 信号）、板厚 1.6 mm。
- **部品はすべて表面**（片面実装）。BNC ×4、DC ジャック、SWD ヘッダはスルーホール部品です。
- 上辺に BNC（左から EXC OUT、TRIG、E MON、I MON）、下辺に USB-C と DC ジャック。
  左半分が励振、右半分が E / I の入力回路で、その間に高速 ADC とクロックを置いています。
- 配線は EasyEDA の自動配線です（導線 4867、ビア 742）。差動対の等長などは管理していません
  （[7 章](#7-未解決事項注意点必ず読んでください)）。

部品配置の計画図（`scripts/gen_pcb.py` が作るもの。色は回路図のページ）：

![部品配置図](docs/img/pcb_floorplan.svg)

### テストパッド

基板上の 22 か所に、テスターやオシロスコープを当てる丸いパッドがあります：
GND、VIN_12、5V_SYS、3V3_D、3V3_A、3V3_CLK、P4V_A、N4V_A、N1V5_A、1V8_ADC、1V8_DDS、1V1_DVDD（電源）、
HF_EXC、LF_EXC、EXC_BUF（励振）、E_BUF、I_BUF（入力バッファ出力）、CLK25、ADC_DCLK、ADC_FCLK（クロック）、
PWR_OK、ADC_VCM。立上げ手順は [reports/bringup_and_test.md](reports/bringup_and_test.md)（未実施）。

<details>
<summary>組立図（部品番号の位置）と表面の配線パターン</summary>

組立図（表面）：

![組立図](docs/img/pcb_assembly_top.png)

表面の配線とシルク印刷（×印の R59・R77 は実装しない部品）：

![表面の配線](docs/img/pcb_top_layer.png)

![基板の3D表示（正面から）](docs/img/pcb_3d_front.jpg)

</details>

## 5. 回路図

回路図は機能ごとに 11 ページに分かれています。PDF は [hardware/schematic.pdf](hardware/schematic.pdf) です。

この回路図は、部品どうしを線でつなぐ代わりに**ネットラベル（線の名前）**でつなぐ書き方を
しています。同じ名前の端子は、ページが違ってもつながっています。プログラムで自動生成するための
書き方なので人には少し読みにくいのですが、つながりは独立したプログラムで照合済みです
（[6 章](#6-検証結果)）。各 IC のピンとネットの対応は [docs/pin_map.md](docs/pin_map.md) にあります。

| ページ | 内容 |
|---|---|
| 01 POWER_IN | DC ジャック、ヒューズ（PTC）、TVS、逆接続保護、DC/DC（5 V、3.3 V） |
| 02 POWER_ANA | ±4 V（LM27762）、−1.5 V（TPS72301）、3.3 V アナログ・クロック用（LP5907）、1.8 V（TPS7A2018）、電圧監視（TLV803S）、電源 LED |
| 03 MCU | RP2350A と 1.1 V コア電源のインダクタ、Flash、USB-C と保護、SWD、BOOTSEL / RESET ボタン、状態 LED |
| 04 CLOCK | 25 MHz 水晶、クロック分配（LMK1C1104）、ADC 用 1/2 分周と LVDS ドライバ |
| 05 DDS | AD9954、電源フィルタ、DAC 出力の LC フィルタ、差動→単端アンプ（OPA695） |
| 06 EXC_OUT | 低周波 DAC と OPA192、HF/LF 切替、減衰器（/10 ×2）、出力バッファ、ミュート、EXC OUT |
| 07 E_AFE | E MON 入力：レンジ切替と分圧、クランプ、OPA810、THS4541、アンチエイリアスフィルタ |
| 08 I_AFE | I MON 入力（07 と同じ回路） |
| 09 HS_ADC | ADC3662、電源フィルタ、LVDS 受信（DS90LV048A）、SPI のレベル変換（SN74AXC4T774） |
| 10 LS_ADC | ADS131M02（低周波用 24 bit ADC） |
| 11 CONTROL | I2C エキスパンダ（TCA9535）、リレードライバ（TPL7407L）、ミュート条件（74LVC1G08）、TRIG、温度センサ（TMP102） |

<details><summary>01 POWER_IN</summary>

![01](docs/img/sch_01_power_in.png)
</details>
<details><summary>02 POWER_ANA</summary>

![02](docs/img/sch_02_power_ana.png)
</details>
<details><summary>03 MCU</summary>

![03](docs/img/sch_03_mcu.png)
</details>
<details><summary>04 CLOCK</summary>

![04](docs/img/sch_04_clock.png)
</details>
<details><summary>05 DDS</summary>

![05](docs/img/sch_05_dds.png)
</details>
<details><summary>06 EXC_OUT</summary>

![06](docs/img/sch_06_exc_out.png)
</details>
<details><summary>07 E_AFE</summary>

![07](docs/img/sch_07_e_afe.png)
</details>
<details><summary>08 I_AFE</summary>

![08](docs/img/sch_08_i_afe.png)
</details>
<details><summary>09 HS_ADC</summary>

![09](docs/img/sch_09_hs_adc.png)
</details>
<details><summary>10 LS_ADC</summary>

![10](docs/img/sch_10_ls_adc.png)
</details>
<details><summary>11 CONTROL</summary>

![11](docs/img/sch_11_control.png)
</details>

## 6. 検証結果

| 項目 | 方法 | 結果 |
|---|---|---|
| データシート照合 | 全 IC のピン番号・名前・機能をデータシートと照合 | 一致。照合で**設計の誤り 4 件を発見し修正**（電源正常信号の極性、リレードライバの電源電圧、I/O エキスパンダの未使用端子、クロック電源の投入順）（[docs/datasheet_check.md](docs/datasheet_check.md)） |
| 部品・在庫 | JLCPCB の部品検索 | 全 109 行が在庫あり（2026-12-10）。AD9954・ADC3662 は在庫 14 / 15 個と少ない |
| 回路図 ERC | EasyEDA Pro | **0 件** |
| 回路図のつながり | EasyEDA のネットリストと `scripts/design.py` を比較 | 311 部品 / 214 ネット、**差異 0**（[docs/netlist_check.md](docs/netlist_check.md)） |
| 制御ループの安定性 | ngspice（マクロモデル） | 全アンプで位相余裕 50° 以上、ゲイン余裕 13 dB 以上 |
| E / I の差（校正前） | モンテカルロ 200 回 | 10 MHz で位相差 σ 0.16°、利得差 σ 0.18 % |
| PCB DRC | EasyEDA Pro | **0 件**（[reports/erc_drc_report.md](reports/erc_drc_report.md)） |
| 製造データの導通 | Gerber から銅箔のつながりを組み直して設計と比較 | 1072 パッド / 214 ネット、**短絡 0・断線 0**（[reports/gerber_netlist_check.md](reports/gerber_netlist_check.md)） |
| BOM / CPL | 設計・BOM・座標ファイルの突き合わせ | 309 部品（裏面 0、未実装 2）、**整合 OK** |
| 確度マップ（理論） | 誤差モデル（データシート・SPICE・仮定値）、指示書 §12 | FRA 単体の E/I 比のみ。校正後・積算 1 s・他方 1 V で、1 kHz〜100 kHz は 106 µV 以上で 1 % / 1° 以内、10 MHz は 10.6 mV 以上。**未検証**（[accuracy/](accuracy/README.md)） |
| G1（ADC 受信） | 机上のタイミング予算 | 取込み余裕 約 12 ns / 18 ns。**実機未確認のため未合格**（[reports/feasibility.md](reports/feasibility.md)） |

まとめは [reports/design-verification.md](reports/design-verification.md)、シミュレーションの詳細は
[sim/results.md](sim/results.md) にあります。

![アンプのループ安定性](docs/img/sim_loops.png)

![信号経路の周波数特性](docs/img/sim_paths.png)

高速 ADC の経路は 10 MHz で約 1.3 dB・48° 遅れますが、E と I で同じなので 2 ch の比をとる校正で
消えます。一方、40 MHz での減衰は約 9 dB しかなく、10 MHz の 4 次・6 次高調波の折り返しは励振の
純度に頼っています（未解決事項 #5）。

### 確度マップ（理論のみ）

指示書 §12 の確度マップのうち、**FRA 単体**の理論マップを作りました（[accuracy/README.md](accuracy/README.md)）。
縦軸は |Z| ではなく入力振幅です。|Z| に直すには接続するポテンショスタットのモニター伝達関数と
電流レンジが必要で、まだ換算していません。実測による検証もしていません。

![確度マップ（振幅誤差）](accuracy/theoretical_magnitude.png)

- 10 MHz の E/I 位相差は校正前で 95 % 1.57°（アンプ GBW のばらつきを含むモンテカルロ）。0.1° を狙うには
  個体校正が必須です。
- 小振幅側の限界は、E↔I クロストークと励振の漏れ込みの**仮定値**でほぼ決まります。§12.3 の実測で置き換えます。

## 7. 未解決事項・注意点（必ず読んでください）

すべての項目は [reports/open_issues.md](reports/open_issues.md) にあります。主なもの：

- **G1 未合格**：ADC3662 → RP2350 PIO の受信を実機（評価ボードでも可）で確かめるまで、発注しない。
- **G4**：発注には人間の承認が必要。
- **部品の在庫**：AD9954（14 個）と ADC3662（15 個）は JLC の在庫が少ない。
- **配線品質**：全配線が自動配線。LVDS・クロック・ADC 入力の等長・ガードは管理しておらず、
  SI / PI 解析もしていない。発注前に人手でのレビューを推奨。
- **回路**：AD9954 の DAC 出力電圧が許容範囲の上限ちょうど、250 MHz が AD9954 の VCO レンジの
  境界、25 MSPS での高調波の折り返し、DC/DC・LDO の安定性は未シミュレーション。
- **露出パッド内のビア**：U10・U16・U25 の露出パッドにサーマルビア（各 9 個）があり、充填していない。
- **確度マップ**：FRA 単体の理論のみ（[accuracy/](accuracy/README.md)）。小振幅側は仮定値で決まり、実測・|Z| への換算は未実施。
- **未作成**：ファームウェア、PC ソフト、専用の組立図。

## 8. 製造（発注）について

**発注・見積もり依頼・JLCPCB へのアップロードは行っていません。** 製造用ファイルは揃っています：

| ファイル | 内容 |
|---|---|
| [hardware/manufacturing/gerber.zip](hardware/manufacturing/gerber.zip) | Gerber とドリル |
| [hardware/manufacturing/bom_jlcpcb.csv](hardware/manufacturing/bom_jlcpcb.csv) | JLC 形式の BOM |
| [hardware/manufacturing/cpl_jlcpcb.csv](hardware/manufacturing/cpl_jlcpcb.csv) | JLC 形式の部品座標（CPL） |
| [hardware/manufacturing/manufacturing_notes.md](hardware/manufacturing/manufacturing_notes.md) | 層構成、ビア、実装面、スルーホール部品、確認事項 |
| [hardware/bom_master.csv](hardware/bom_master.csv) | 全部品（メーカー、MPN、代替候補、在庫、単価） |

部品代は 1 枚あたり約 236.71 USD（数量 1 の単価で積算。基板・実装費・手数料は含まず）です
（[reports/sourcing_and_quote.md](reports/sourcing_and_quote.md)）。

## 9. フォルダ構成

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
| `scripts/doc_images.py` | この README の画像（`docs/img/`）と `hardware/block_diagram.svg` |
| `sim/` | ngspice の検証（`run_sim.py`、`models.lib`、`results.md`、`out/`）、確度マップ用のモンテカルロ（`mc_mismatch.py` → `out/mc/`） |
| `accuracy/` | 確度マップ（理論）：前提 `model_assumptions.yaml`、生成 `generate_accuracy_map.py`、図・CSV |
| `hardware/easyeda/` | EasyEDA Pro プロジェクト（編集可能な正本の複製） |
| `hardware/exports/` | EasyEDA の出力（回路図 PDF/SVG、PCB PDF、Gerber、BOM/CPL xlsx、STEP、3D 画像、ネットリスト） |
| `hardware/schematic.pdf`, `hardware/netlist.enet`, `hardware/block_diagram.svg` | 回路図（11 ページ）、EasyEDA ネットリスト、ブロック図 |
| `hardware/power_budget.csv`, `hardware/timing_budget.md` | 電源予算、ADC 受信タイミング予算 |
| `hardware/manufacturing/` | 製造用ファイル（8 章） |
| `adr/` | 設計判断の記録（指示書からの変更とその理由） |
| `docs/` | 指示書、データシート照合、ピン対応表、ネットリスト照合 |
| `reports/` | 成立性、設計検証、ERC/DRC、Gerber 検査、調達、立上げ手順、未解決事項 |
| `references/` | データシートの版数と入手先（PDF は著作権のため含めない） |

## 10. 設計を作り直す手順（再生成）

必要なもの：macOS 版 EasyEDA Pro 4.1.126 以上（CLI 同梱）、Python 3.10+、
[uv](https://docs.astral.sh/uv/)（shapely / gerbonara / openpyxl / matplotlib / pymupdf を一時取得）、ngspice。

```bash
python3 scripts/design.py                 # ネットリスト検査
python3 scripts/resolve_passives.py       # 受動部品の LCSC 品番（キャッシュ利用）
python3 scripts/design.py --bom build/bom.json
python3 scripts/jlc_parts.py check build/bom.json build/stock_check.json   # 在庫確認（部品番号のみ送信）
uv run --with matplotlib python sim/run_sim.py --plots                    # SPICE
python3 sim/mc_mismatch.py                                                # 確度マップ用モンテカルロ（約 3 分）
uv run --with numpy --with matplotlib --with pyyaml python3 accuracy/generate_accuracy_map.py   # 確度マップ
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
uv run --with pymupdf --with matplotlib python3 scripts/doc_images.py      # README の画像
```

プロジェクトは `~/Documents/EasyEDA-Pro/projects/fra-10m`（`EASYEDA_PROJECT` で変更可）。新規作成は
`scripts/js/01_create_project.js`。スクリプトは注文系 API（`place*Order`）を一切呼びません。

## ライセンス

[MIT](LICENSE)
