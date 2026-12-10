# 設計検証（G2 回路レビュー用）

更新: 2026-12-10。すべて机上・シミュレーションの結果。**実測値は含まない。**

## 1. 検証項目と結果

| 項目 | 方法 | 結果 | 記録 |
|---|---|---|---|
| ネットリストの正本 | `python3 scripts/design.py`（全シンボルピンの割当て、未接続ピンの明示、ネット名の検査） | 311 部品 / 214 ネット、検査合格 | design.py |
| データシート照合 | ピン対応表（自動生成）と各データシートのピン機能表を照合、機能・定数を確認 | 全 IC のピン番号・名称一致（W25Q32・USBLC6・リレーは前作実績のみ）。照合で設計の誤り 4 件を発見し修正（PGOOD 極性、TPL7407L COM、TCA9535 未使用ポート、クロック電源シーケンス） | [../docs/datasheet_check.md](../docs/datasheet_check.md)、[../docs/pin_map.md](../docs/pin_map.md) |
| 部品在庫・ライブラリ | JLC 部品検索 API（`jlc_parts.py check`） | 全行在庫あり、MPN 一致（2026-12-10） | [sourcing_and_quote.md](sourcing_and_quote.md) |
| 回路図 ERC | EasyEDA Pro の ERC（`04_check_schematic.js`） | **0 件** | [erc_drc_report.md](erc_drc_report.md) |
| 回路図ネットリスト一致 | EasyEDA のネットリスト（.enet）と design.py を比較（`compare_netlist.py`） | 311 部品 / 214 ネット / 1016 ピン、**差異 0**、自動命名ネット 0 | [../docs/netlist_check.md](../docs/netlist_check.md) |
| 制御ループ安定性 | ngspice、マクロモデル、電圧注入法 | 全ループ PM ≥ 50°、GM ≥ 13 dB（感度ケース含む） | [../sim/results.md](../sim/results.md) |
| 信号経路 | ngspice AC | E/I → ADC: −4.12 dB、−3 dB 17.4 MHz。DDS → HF_EXC: −3 dB 49 MHz、240 MHz イメージ −75 dB（フルスケール比で約 −70 dB） | 同上 |
| E/I チャネル整合 | Monte Carlo 200 回（0.1 % R、±1 % NP0 C） | 10 MHz で位相差 σ 0.164°、利得差 σ 0.182 %（校正前） | 同上 |
| 電源予算 | 部品データシートの電流 + 仮定 | 12 V: typ 192 mA / max 279 mA。全レギュレータ定格内、LDO 損失 ≤ 160 mW | [../hardware/power_budget.csv](../hardware/power_budget.csv) |
| ADC 受信タイミング | データシート値による机上予算 | 取り込み余裕 前 約12 ns / 後 約18 ns（一部 ASSUMED）。**G1 未合格** | [../hardware/timing_budget.md](../hardware/timing_budget.md) |

## 2. シミュレーションで行った設計変更

| 変更 | 前 → 後 | 理由 |
|---|---|---|
| THS4541 Rx | 1.43 kΩ → 604 Ω | PM 46.5° → 58.5°（GBW +30 % で 38.9° → 51.9°） |
| OPA695 差動段 | Rf/Rg 499/249 Ω → 1 k/499 Ω | PM 32.5° → 53.7° |
| AAF・LF のコンデンサ | C0G ±5 % → NP0 ±1 % | E/I 位相差 σ 0.81° → 0.16° |

詳細は [../adr/0009-stability-and-matching.md](../adr/0009-stability-and-matching.md)。

## 3. 誤差予算（概略、校正前）

| 要因 | 大きさ（10 MHz） | 出典 / 状態 |
|---|---|---|
| E/I 部品ばらつき（R 0.1 %、C 1 %） | 位相 σ 0.16°、利得 σ 0.18 % | SPICE MC |
| アンプ GBW ばらつき | 未評価（同一ロットで相関が高い前提） | ASSUMED |
| AAF の群遅延（E/I 共通） | 48°（共通、校正で除去） | SPICE |
| クロックジッタ | 1 ps rms で SNR_j ≈ 84 dB（指示書 §6 の式）。XO の位相雑音データなし | 未評価 |
| 折返し（4 次・6 次高調波） | AAF 40 MHz で約 9 dB 減衰のみ | open_issues #5 |
| PCB 寄生・クロストーク | 未評価（自動配線） | open_issues P1 |

0.1 % / 0.1° のストレッチ目標は 2ch 複素校正（指示書 §8.6）前提。校正前の部品ばらつきだけで 1σ が目標と同程度である。

## 4. 未検証（G2 の残り）

- DC/DC・LDO のループ安定性（ベンダーモデルなし）。
- DDS 位相雑音。AFE・ADC の雑音と §12 の確度マップは理論のみ作成（[../accuracy/README.md](../accuracy/README.md)）、実測なし。
- 熱解析（AD9954 162 mW、OPA695 ×2、LDO 損失 ≤ 160 mW の局所発熱）。
