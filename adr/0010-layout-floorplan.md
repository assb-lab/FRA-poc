# ADR-0010 PCB フロアプランと積層

- 状態: Accepted（設計暫定）
- 日付: 2026-12-10

## 決定
- 100 × 100 mm、4 層（TOP 信号 / Inner1 GND ベタ / Inner2 信号・電源 / BOTTOM 信号）、1.6 mm、1 oz を前提。全部品 TOP（片面実装）。
- 上辺: BNC ×4（左から EXC OUT、TRIG、E MON、I MON）。下辺: USB-C（MCU 下）、12 V DC ジャック（電源部下）。M3 穴 4 隅。
- 左半分: 励振（DDS + LC フィルタ、LF DAC、SEL/ATT/MUTE リレー、出力バッファ）。右半分: E/I フロントエンドを各 BNC の下に縦に並べ、その間（下）に ADC3662、ADC の北側にクロック分配。下段: MCU（左）、電源（右）。
- E/I 経路は ADC3662 を中心に左右対称（E = ch A 西側、I = ch B 東側、ADC を 180° 回転）。
- 予約領域（RESERVED）で他シートの部品が AFE・DDS フィルタ領域に入らないようにした（`scripts/gen_pcb.py`）。
- 配線は EasyEDA の自動配線（fast engine）、DRC を最終判定とし、違反トラックの剥離・再配線ループで修正。
- 露出パッド: 自動配線器は露出パッドに GND サーマルビアを置く（U10・U16・U25 各 9 個）。これを残す（仕上げスクリプトの「SMD パッド内ビア削除」の対象外）。
  LM27762（U3）の露出パッドはポリゴン形状で配線器が障害物と認識しないため、同形の GND 覆いトラックを置く。
  AD9954（U16）はフットプリントに内蔵サーマルビアがあり、他層の配線が避けないため、露出パッド下の In2・BOTTOM を配線禁止にする
  （`gen_pcb.py` の `EP_SHADOW` / `EP_NO_WIRES`）。
- 結果: DRC 0 件、導線 4867、ビア 742、Gerber からの再構成で短絡 0・断線 0（[../reports/erc_drc_report.md](../reports/erc_drc_report.md)）。

## 未解決
- 自動配線のため、差動対（LVDS、AAF 差動）の等長・結合、クロック配線のガード、AFE 入力周りのガードは手配線していない。SI/PI 解析は未実施（open_issues）。
- BNC はスルーホール部品（JLC の THT 組立または手はんだ）。DC ジャック・SWD ヘッダも THT。
