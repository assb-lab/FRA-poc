# 製造メモ（JLCPCB 想定、**発注は行っていない**）

> 状態: 設計暫定。G1 未合格のため発注不可。発注には人間の明示承認（G4）が必要。

## 基板

| 項目 | 指定 |
|---|---|
| 層数 | 4 層 |
| 外形 | 100.0 × 100.0 mm、角 M3 穴 ×4（NPTH φ3.2 mm、3.5 mm 内側） |
| 板厚 | 1.6 mm |
| 積層 | L1 TOP 信号 / L2 (Inner1) GND ベタ / L3 (Inner2) 信号・電源 / L4 BOTTOM 信号。JLC 標準の 4 層積層（例: JLC04161H-7628）を想定。インピーダンス制御は指定していない |
| 銅厚 | 外層 1 oz、内層 0.5 oz（JLC 標準）を想定 |
| 最小線幅 / 間隔 | 8 mil / 6.5 mil（信号）、電源 16 mil（ネック 8 mil） |
| ビア | 0.61 mm / 穴 0.30 mm（24/12 mil）。パッド内ビア: AD9954・RP2350・ADC3662 の露出パッド内の GND サーマルビア（各 9 個）のみ（**ビア充填・キャップは未指定**。はんだ吸い込みのリスクは open_issues） |
| 表面処理 | ENIG 推奨（QFN/WQFN の露出パッド平坦性） |
| ソルダーマスク / シルク | 緑 / 白（任意） |

## 実装

| 項目 | 内容 |
|---|---|
| 実装面 | **TOP 面のみ**（片面実装） |
| SMT | JLC の標準/経済 PCBA。LCSC 品番は `bom_jlcpcb.csv` の全行に記載（extended 部品を含む） |
| THT（スルーホール） | J4/J5/J6/J7 BNC（C20415789）、J1 DC ジャック（C16214）、J3 SWD ヘッダ 1×5（C42431812）。JLC の THT 実装オプションか手はんだ。CPL に含まれるので、THT を JLC に頼まない場合は CPL/BOM から外す |
| DNP | R59・R77（E/I 入力の 49.9 Ω 終端、1206）。`bom_master.csv` の DNP 列。JLC 用 BOM / CPL には含めない |
| 向き | CPL の回転は EasyEDA の JLC 形式出力のまま。JLC の部品向きプレビューで**全 IC の 1 番ピン、ダイオード、極性コンデンサ、USB-C、リレー**を必ず確認する |
| 部品在庫 | `reports/sourcing_and_quote.md`。AD9954・ADC3662 は在庫が 14/15 個と少ない |

## ファイル

| ファイル | 内容 |
|---|---|
| `gerber.zip` | EasyEDA Pro 出力の Gerber + ドリル（RS-274X / Excellon） |
| `bom_jlcpcb.csv` | JLC 形式 BOM（Comment, Designator, Footprint, LCSC Part #） |
| `cpl_jlcpcb.csv` | JLC 形式 CPL（Designator, Mid X, Mid Y, Layer, Rotation、mm） |
| `assembly_drawing.pdf` | EasyEDA の PCB PDF 出力（組立図の代用。専用の組立図は未作成） |
| `../bom_master.csv` | 全部品（DNP 含む）、メーカー、MPN、代替候補、在庫確認日 |

再生成: `python3 scripts/eeda.py outputs && python3 scripts/eeda.py sync && uv run --with openpyxl python3 scripts/make_jlc_files.py`
