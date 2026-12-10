# 要求仕様と設計値（FRA-10M rev0.1）

要求の正本は [docs/FRA_10MHz_EasyEDA_JLCPCB_design_spec.md](docs/FRA_10MHz_EasyEDA_JLCPCB_design_spec.md) §1・§2。
ここでは要求ごとに本設計の対応と状態を示す。「設計値」は回路定数・データシート・シミュレーションによる値で、**実測値ではない**。

| 項目 | 要求（指示書 §1） | 本設計の対応 | 状態 |
|---|---|---|---|
| 測定方式 | 単一正弦波の逐次スイープ（PEIS / GEIS） | DDS / DAC による単一正弦波、2ch 同時取得 | ファーム未着手 |
| 周波数 | 10 mHz〜10 MHz（設計目標） | HF: AD9954（SYSCLK 250 MHz）+ ADC3662 DDC。LF: DAC80501 + ADS131M02 | 保証範囲は実測後に決定 |
| 信号生成 | HF DDS、LF 精密 DAC、DC 結合・ゼロ平均 | AD9954 → LC 5 次 LPF → OPA695 差動→単端。DAC80501 → OPA192（零中心 ±0.5 V、fc 18 kHz） | 設計済み |
| 入力 | 2ch 同時（E MON / I MON） | E/I 同一回路: リレーで ±2.5 V / ±5 V（分圧 1/2）、OPA810 バッファ、THS4541 FDA、AAF | 設計済み |
| HF ADC | 16 bit、≤ 65 MSPS、DDC | ADC3662（16 bit、25 MSPS、複素 DDC /32、SLVDS 1-wire） | **G1 未合格** |
| LF ADC | 24 bit、同時サンプリング | ADS131M02（24 bit、2ch 同時） | 設計済み |
| 励起振幅 | 1 mV〜1 V peak、段階的減衰 | DDS 振幅スケール + /10 ×2 リレー減衰（0 / −20 / −40 dB） | 設計済み |
| 入力インピーダンス | DC ≥ 1 MΩ、50 Ω 終端は任意・既定無効 | ±2.5 V レンジ 1 MΩ、±5 V レンジ 998 kΩ（499k + 499k、容量補償付き 1/2 分圧）。50 Ω 終端は DNP（R59, R77） | 入力容量は未評価 |
| 出力 | 低インピーダンス、ミュート | OPA695（G = +2）+ 出力抵抗 49.9 Ω、ミュートリレー（無通電で開放・49.9 Ω 終端。EXC_EN AND PWR_OK のときのみ出力） | 設計済み |
| 通信 | USB-C USB 2.0 FS | RP2350A ネイティブ USB、USBLC6 保護、データ専用 | 設計済み |
| 外部同期 | 任意 | TRIG BNC（3.3 V ロジック、RP2350 GPIO24 直結、1 kΩ + BAV99 クランプ） | 設計済み |
| 電源 | 外部 DC + DC/DC + LDO | 12 V DC のみ（USB 給電なし、ADR-0004）。typ 192 mA / max 279 mA | 実測未 |
| 目標確度 | 校正後 0.1 % / 0.1°（ストレッチ）、1 % / 1°（実用） | 校正前の E/I 部品ばらつき σ 0.18 % / 0.16°（SPICE MC） | 確度マップ未作成 |
| 使用環境 | 室内、15〜35 °C | 部品は工業温度範囲 | ドリフト未評価 |
| 製造 | 4 層初期案、JLCPCB SMT 優先 | 4 層 100 × 100 mm、全部品 TOP 面、全行 LCSC 品番・在庫あり | 発注なし（G4） |
| ソフトウェア | Rust（no_std、Embassy）、PC 側校正 | — | 未着手 |

範囲外（指示書のとおり）: セル用高電流出力、TIA、充放電制御、商用電源の基板上処理、医療・高電圧用途、精度保証。

設計判断の記録は [adr/](adr/README.md)、未解決事項は [reports/open_issues.md](reports/open_issues.md)。
