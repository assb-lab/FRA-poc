# 部品調達と概算（**発注・見積もり依頼は行っていない**）

確認日時: 2026-12-10 07:47 UTC（JLCPCB 部品検索 API、`scripts/jlc_parts.py check`。送信したのは LCSC 品番と検索語のみ）。
在庫・価格は変動する。発注前に必ず再確認すること（`python3 scripts/jlc_parts.py check build/bom.json build/stock_check.json`）。

## 部品表の概要

| 項目 | 値 |
|---|---|
| 部品数 | 311（実装 309 + DNP 2: R59, R77） |
| BOM 行 | 110（JLC 用 109 行、DNP 1 行を除く） |
| JLC ライブラリ種別 | basic 36 行 / extended 73 行（extended は 1 品目ごとにセットアップ費が加算される） |
| 在庫 | 全 109 行で在庫あり、BOM の LCSC 品番と JLC 登録 MPN が一致、問題 0 |
| 実装面 | 全部品 TOP（片面）。THT 6 個（J1 DC ジャック、J3 SWD ヘッダ、J4–J7 BNC） |

ファイル: [../hardware/bom_master.csv](../hardware/bom_master.csv)（全列、代替候補・在庫・単価）、
[../hardware/manufacturing/bom_jlcpcb.csv](../hardware/manufacturing/bom_jlcpcb.csv)、
[../hardware/manufacturing/cpl_jlcpcb.csv](../hardware/manufacturing/cpl_jlcpcb.csv)。
BOM・CPL・design.py の整合は `make_jlc_files.py` が検査（欠落・重複・裏面・LCSC 品番なし: すべて 0）。

## 在庫が少ない部品（調達リスク）

| 部品 | LCSC | 必要数 / 枚 | JLC 在庫 | 対応 |
|---|---|---|---|---|
| AD9954YSVZ（U16） | C496484 | 1 | **14** | 5 枚分はあるが余裕がない。JLC の部品事前購入（Parts Pre-order）で確保するか、持ち込み（consign）。代替なし（ADR-0001） |
| ADC3662IRSBT（U25） | C7210732 | 1 | **15** | 同上。代替: ADC3660 は SLVDS 2-wire で G1 の前提が変わる（ADR-0002） |
| DS90LV048A（U26） | C87137 | 1 | 310 | 十分 |
| THS4541-Q1（U22, U24） | C2868716 | 2 | 513 | 十分 |

それ以外の行は在庫 590 個以上。

## 部品代の概算（JLC 検索 API の 1 個単価、上限側の目安）

| 項目 | USD |
|---|---|
| 1 枚あたり部品代（DNP 除く、数量 1 の単価で積算） | **236.71** |
| 5 枚分 | 1,183.56 |

上位 10 行（1 枚あたり）:

| 部品 | USD |
|---|---|
| ADC3662（U25） | 110.02 |
| AD9954（U16） | 47.21 |
| THS4541 ×2 | 13.02 |
| BNC ×4 | 12.95 |
| HFD4/5-SR リレー ×6 | 8.65 |
| OPA810 ×2 | 6.09 |
| DAC80501M | 5.65 |
| OPA695 ×2 | 4.39 |
| ADS131M02 | 3.29 |
| SN74AXC4T774 | 2.26 |

**含まないもの**: 数量割引、JLC の extended 部品セットアップ費（73 品目）、SMT 実装費、THT 実装費、ステンシル、基板製造費（4 層 100×100 mm）、送料、関税、消費税。基板・実装の見積もりは JLC のサイトに Gerber / BOM / CPL をアップロードすれば得られるが、**本作業では行っていない**（アップロード自体が外部送信のため、人間の判断で行う）。

## 発注前に必要なこと

1. G1（ADC 受信の実機実証）合格。現在 **未合格**（[feasibility.md](feasibility.md)）。
2. [open_issues.md](open_issues.md) の要対応項目の解消または受容判断。
3. 在庫の再確認（特に AD9954・ADC3662）。
4. JLC の部品向きプレビューの確認（[../hardware/manufacturing/manufacturing_notes.md](../hardware/manufacturing/manufacturing_notes.md)）。
5. 人間による発注承認（G4）。
