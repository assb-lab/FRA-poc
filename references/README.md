# 参照資料

照合に使った公式データシートの版（PDF はリポジトリに含めない）。版は 2026-12-10 に取得した PDF の表紙・フッタの記載。
部品ごとの LCSC データシートリンクは `build/stock_check.json`（`scripts/jlc_parts.py check` の出力）と `hardware/bom_master.csv` にもある。

| 部品 | 文書 | 版 | URL |
|---|---|---|---|
| AD9954 | Analog Devices データシート | Rev. C | https://www.analog.com/media/en/technical-documentation/data-sheets/AD9954.pdf |
| ADC3661/3662/3663 | TI SBAS991 | B（2022-09 改訂） | https://www.ti.com/lit/ds/symlink/adc3662.pdf |
| ADS131M02 | TI SBAS853 | A（2021-04） | https://www.ti.com/lit/ds/symlink/ads131m02.pdf |
| DAC80501 | TI SBAS794 | E（2023-08） | https://www.ti.com/lit/ds/symlink/dac80501.pdf |
| DS90LV011A | TI SNLS140 | C（2013-04） | https://www.ti.com/lit/ds/symlink/ds90lv011a.pdf |
| DS90LV048A | TI SNLS045 | C（2016-07） | https://www.ti.com/lit/ds/symlink/ds90lv048a.pdf |
| LM27762 | TI データシート | 2025-10 改訂 | https://www.ti.com/lit/ds/symlink/lm27762.pdf |
| LMK1C1104 | TI SNAS791 | D（2022-02） | https://www.ti.com/lit/ds/symlink/lmk1c1104.pdf |
| LP5907 | TI SNVS798 | Q（2025-07） | https://www.ti.com/lit/ds/symlink/lp5907.pdf |
| OPA192 | TI SBOS620 | E（2015-11） | https://www.ti.com/lit/ds/symlink/opa192.pdf |
| OPA695 | TI SBOS293 | J（2025-03） | https://www.ti.com/lit/ds/symlink/opa695.pdf |
| OPA810 | TI SBOS799 | E（2024-08） | https://www.ti.com/lit/ds/symlink/opa810.pdf |
| RP2350 | Raspberry Pi RP2350 Datasheet | build f6dffdf503a8（2026-11-19） | https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf |
| RP2350 | Hardware design with RP2350 | build 06a7f75e58a1（2026-08-20） | https://datasheets.raspberrypi.com/rp2350/hardware-design-with-rp2350.pdf |
| SN74AXC4T774 | TI SCES898 | C（2022-05） | https://www.ti.com/lit/ds/symlink/sn74axc4t774.pdf |
| SN74LVC1G08 | TI SCES217 | A 系（2026-08 改訂） | https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf |
| SN74LVC1G74 | TI SCES794 | G（2021-09） | https://www.ti.com/lit/ds/symlink/sn74lvc1g74.pdf |
| TCA9535 | TI SCPS201 | F（2026-09） | https://www.ti.com/lit/ds/symlink/tca9535.pdf |
| THS4541 | TI SLOS375 | B（2024-02） | https://www.ti.com/lit/ds/symlink/ths4541.pdf |
| TLV803 | TI SBVS157 | E | https://www.ti.com/lit/ds/symlink/tlv803.pdf |
| TMP102 | TI SBOS397 | I（2024-06） | https://www.ti.com/lit/ds/symlink/tmp102.pdf |
| TPL7407L | TI SLRS066 | D（2016-03） | https://www.ti.com/lit/ds/symlink/tpl7407l.pdf |
| TPS62933F | TI データシート（TPS6293x） | 2022-08 改訂 | https://www.ti.com/lit/ds/symlink/tps62933f.pdf |
| TPS723 | TI SLVS346 | E（2026-03） | https://www.ti.com/lit/ds/symlink/tps723.pdf |
| TPS7A20 | TI SBVS338 | H（2024-07） | https://www.ti.com/lit/ds/symlink/tps7a20.pdf |

ツール・API:

| 項目 | 版・URL |
|---|---|
| EasyEDA Pro | 4.1.126（`EasyEDA-Pro doc api` で API を参照） |
| easyeda-api-skill | https://github.com/easyeda/easyeda-api-skill |
| JLCPCB 部品検索 API | `https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList`（部品番号のみ送信） |
| ngspice | 47 |
