# ピン対応表（自動生成: scripts/pin_report.py）

EasyEDA Pro システムライブラリのシンボルピン名と、`scripts/design.py` のネット割当て。
受動部品・フェライト・ダイオードは省略。照合結果は [datasheet_check.md](datasheet_check.md)。

## J1 DC IN 12V (C16214, sheet POWER_IN)

| pin | symbol name | net |
|---|---|---|
| 2 | 2 | GND |
| 3 | 3 | GND |
| 4 | 4 | VIN_RAW |

## J2 USB-C (C165948, sheet MCU)

| pin | symbol name | net |
|---|---|---|
| 1 | EH | USB_SHLD |
| 2 | EH | USB_SHLD |
| 3 | EH | USB_SHLD |
| 4 | EH | USB_SHLD |
| A5 | CC1 | CC1 |
| A6 | DP1 | USB_DP_C |
| A7 | DN1 | USB_DM_C |
| A8 | SBU1 | NC |
| B5 | CC2 | CC2 |
| B6 | DP2 | USB_DP_C |
| B7 | DN2 | USB_DM_C |
| B8 | SBU2 | NC |
| A4B9 | VBUS | VBUS |
| B4A9 | VBUS | VBUS |
| A1B12 | GND | GND |
| B1A12 | GND | GND |

## J3 SWD (C42431812, sheet MCU)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | 3V3_D |
| 2 | 2 | SWDIO |
| 3 | 3 | SWCLK |
| 4 | 4 | RUN |
| 5 | 5 | GND |

## J4 EXC OUT (C20415789, sheet EXC_OUT)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | EXC_OUT |
| 2 | 2 | GND |
| 3 | 3 | GND |
| 4 | 4 | GND |
| 5 | 5 | GND |

## J5 E MON IN (C20415789, sheet E_AFE)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | E_IN |
| 2 | 2 | E_SHLD |
| 3 | 3 | E_SHLD |
| 4 | 4 | E_SHLD |
| 5 | 5 | E_SHLD |

## J6 I MON IN (C20415789, sheet I_AFE)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | I_IN |
| 2 | 2 | I_SHLD |
| 3 | 3 | I_SHLD |
| 4 | 4 | I_SHLD |
| 5 | 5 | I_SHLD |

## J7 TRIG (C20415789, sheet CONTROL)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | TRIG_IN |
| 2 | 2 | GND |
| 3 | 3 | GND |
| 4 | 4 | GND |
| 5 | 5 | GND |

## K1 SEL HF/LF (C64399, sheet EXC_OUT)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | 5V_SYS |
| 2 | 2 | HF_EXC |
| 3 | 3 | EXC_SEL |
| 4 | 4 | LF_EXC |
| 5 | 5 | NC |
| 6 | 6 | NC |
| 7 | 7 | NC |
| 8 | 8 | SEL_COIL |

## K2 ATT1 /10 (C64399, sheet EXC_OUT)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | 5V_SYS |
| 2 | 2 | EXC_SEL |
| 3 | 3 | ATT1_OUT |
| 4 | 4 | ATT1_SER |
| 5 | 5 | ATT1_OUT |
| 6 | 6 | ATT1_SH |
| 7 | 7 | NC |
| 8 | 8 | ATT1_COIL |

## K3 ATT2 /10 (C64399, sheet EXC_OUT)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | 5V_SYS |
| 2 | 2 | ATT1_OUT |
| 3 | 3 | ATT2_OUT |
| 4 | 4 | ATT2_SER |
| 5 | 5 | ATT2_OUT |
| 6 | 6 | ATT2_SH |
| 7 | 7 | NC |
| 8 | 8 | ATT2_COIL |

## K4 MUTE (C64399, sheet EXC_OUT)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | 5V_SYS |
| 2 | 2 | EXC_TERM |
| 3 | 3 | EXC_OUT |
| 4 | 4 | EXC_BUF |
| 5 | 5 | NC |
| 6 | 6 | NC |
| 7 | 7 | NC |
| 8 | 8 | MUTE_COIL |

## K5 E RANGE (C64399, sheet E_AFE)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | 5V_SYS |
| 2 | 2 | E_IN |
| 3 | 3 | E_BIN |
| 4 | 4 | E_DIVM |
| 5 | 5 | E_DIVT |
| 6 | 6 | E_IN |
| 7 | 7 | E_RIN |
| 8 | 8 | ERNG_COIL |

## K6 I RANGE (C64399, sheet I_AFE)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | 5V_SYS |
| 2 | 2 | I_IN |
| 3 | 3 | I_BIN |
| 4 | 4 | I_DIVM |
| 5 | 5 | I_DIVT |
| 6 | 6 | I_IN |
| 7 | 7 | I_RIN |
| 8 | 8 | IRNG_COIL |

## SW1 BOOTSEL (C318884, sheet MCU)

| pin | symbol name | net |
|---|---|---|
| 1 | A | BOOTSEL |
| 2 | B | BOOTSEL |
| 3 | C | GND |
| 4 | D | GND |

## SW2 RESET (C318884, sheet MCU)

| pin | symbol name | net |
|---|---|---|
| 1 | A | RUN |
| 2 | B | RUN |
| 3 | C | GND |
| 4 | D | GND |

## U1 TPS62933F 5V (C5219272, sheet POWER_IN)

| pin | symbol name | net |
|---|---|---|
| 1 | RT | GND |
| 2 | EN | BUCK_EN |
| 3 | VIN | VIN_12 |
| 4 | GND | GND |
| 5 | SW | SW5 |
| 6 | BST | BST5 |
| 7 | SS | SS5 |
| 8 | FB | FB5 |

## U2 TPS62933F 3V3 (C5219272, sheet POWER_IN)

| pin | symbol name | net |
|---|---|---|
| 1 | RT | GND |
| 2 | EN | BUCK_EN |
| 3 | VIN | VIN_12 |
| 4 | GND | GND |
| 5 | SW | SW3 |
| 6 | BST | BST3 |
| 7 | SS | SS3 |
| 8 | FB | FB3 |

## U3 LM27762 +-4V (C473398, sheet POWER_ANA)

| pin | symbol name | net |
|---|---|---|
| 1 | PGOOD | PG_ANA |
| 2 | FB+ | FBP4 |
| 3 | VIN | 5V_SYS |
| 4 | GND | GND |
| 5 | CP | CP_N |
| 6 | OUT– | N4V_A |
| 7 | FB– | FBN4 |
| 8 | EN– | 5V_SYS |
| 9 | C1– | C1N |
| 10 | C1+ | C1P |
| 11 | OUT+ | P4V_A |
| 12 | EN+ | 5V_SYS |
| 13 | EP | GND |

## U4 TPS72301 -1V5 (C34678, sheet POWER_ANA)

| pin | symbol name | net |
|---|---|---|
| 1 | GND | GND |
| 2 | IN | N4V_A |
| 3 | EN | N4V_A |
| 4 | NR/FB | FBN15 |
| 5 | OUT | N1V5_A |

## U5 LP5907 3V3_A (C80670, sheet POWER_ANA)

| pin | symbol name | net |
|---|---|---|
| 1 | IN | 5V_SYS |
| 2 | GND | GND |
| 3 | EN | 5V_SYS |
| 4 | N/C | NC |
| 5 | OUT | 3V3_A |

## U6 LP5907 3V3_CLK (C80670, sheet POWER_ANA)

| pin | symbol name | net |
|---|---|---|
| 1 | IN | 5V_SYS |
| 2 | GND | GND |
| 3 | EN | 1V8_ADC |
| 4 | N/C | NC |
| 5 | OUT | 3V3_CLK |

## U7 TPS7A2018 1V8_ADC (C963430, sheet POWER_ANA)

| pin | symbol name | net |
|---|---|---|
| 1 | IN | 3V3_D |
| 2 | GND | GND |
| 3 | EN | 3V3_D |
| 4 | N/C | NC |
| 5 | OUT | 1V8_ADC |

## U8 TPS7A2018 1V8_DDS (C963430, sheet POWER_ANA)

| pin | symbol name | net |
|---|---|---|
| 1 | IN | 3V3_D |
| 2 | GND | GND |
| 3 | EN | 3V3_D |
| 4 | N/C | NC |
| 5 | OUT | 1V8_DDS |

## U9 TLV803S 2.93V (C132016, sheet POWER_ANA)

| pin | symbol name | net |
|---|---|---|
| 1 | GND | GND |
| 2 | RESET# | PWR_OK |
| 3 | VDD | 3V3_D |

## U10 RP2350A (C42411118, sheet MCU)

| pin | symbol name | net |
|---|---|---|
| 1 | IOVDD | 3V3_D |
| 2 | GPIO0 | ADC_DA0 |
| 3 | GPIO1 | ADC_DB0 |
| 4 | GPIO2 | ADC_DCLK |
| 5 | GPIO3 | ADC_FCLK |
| 6 | DVDD | 1V1_DVDD |
| 7 | GPIO4 | ADC_SCLK_3V |
| 8 | GPIO5 | ADC_SDIO_3V |
| 9 | GPIO6 | ADC_SEN_3V |
| 10 | GPIO7 | ADC_SYNC_3V |
| 11 | IOVDD | 3V3_D |
| 12 | GPIO8 | ADC_RESET_3V |
| 13 | GPIO9 | ADC_SDIO_DIR |
| 14 | GPIO10 | SPI1_SCK |
| 15 | GPIO11 | SPI1_MOSI |
| 16 | GPIO12 | SPI1_MISO |
| 17 | GPIO13 | DDS_CS_N |
| 18 | GPIO14 | DAC_SYNC_N |
| 19 | GPIO15 | DDS_IOUPD |
| 20 | IOVDD | 3V3_D |
| 21 | XIN | MCU_XIN |
| 22 | XOUT | NC |
| 23 | DVDD | 1V1_DVDD |
| 24 | SWCLK | SWCLK |
| 25 | SWDIO | SWDIO |
| 26 | RUN | RUN |
| 27 | GPIO16 | ADS_DOUT |
| 28 | GPIO17 | ADS_CS_N |
| 29 | GPIO18 | ADS_SCLK |
| 30 | IOVDD | 3V3_D |
| 31 | GPIO19 | ADS_DIN |
| 32 | GPIO20 | ADS_DRDY_N |
| 33 | GPIO21 | ADS_CLKIN_S |
| 34 | GPIO22 | ADS_SYNC_N |
| 35 | GPIO23 | EXC_EN |
| 36 | GPIO24 | TRIG |
| 37 | GPIO25 | LED_STAT_S |
| 38 | IOVDD | 3V3_D |
| 39 | DVDD | 1V1_DVDD |
| 40 | GPIO26_ADC0 | I2C_SDA |
| 41 | GPIO27_ADC1 | I2C_SCL |
| 42 | GPIO28_ADC2 | EXP_INT_N |
| 43 | GPIO29_ADC3 | PWR_OK |
| 44 | ADC_AVDD | 3V3_D |
| 45 | IOVDD | 3V3_D |
| 46 | VREG_AVDD | VREG_AVDD |
| 47 | VREG_PGND | GND |
| 48 | VREG_LX | VREG_LX |
| 49 | VREG_VIN | 3V3_D |
| 50 | VREG_FB | 1V1_DVDD |
| 51 | USB_DM | USB_DM |
| 52 | USB_DP | USB_DP |
| 53 | USB_OTP_VDD | 3V3_D |
| 54 | QSPI_IOVDD | 3V3_D |
| 55 | QSPI_SD3 | QSPI_SD3 |
| 56 | QSPI_SCLK | QSPI_SCLK |
| 57 | QSPI_SD0 | QSPI_SD0 |
| 58 | QSPI_SD2 | QSPI_SD2 |
| 59 | QSPI_SD1 | QSPI_SD1 |
| 60 | QSPI_SS | QSPI_SS |
| 61 | GND | GND |

## U11 W25Q32JV (C82344, sheet MCU)

| pin | symbol name | net |
|---|---|---|
| 1 | CS# | QSPI_SS |
| 2 | DO（IO1） | QSPI_SD1 |
| 3 | IO2 | QSPI_SD2 |
| 4 | GND | GND |
| 5 | DI（IO0） | QSPI_SD0 |
| 6 | CLK | QSPI_SCLK |
| 7 | IO3 | QSPI_SD3 |
| 8 | VCC | 3V3_D |

## U12 USBLC6-2SC6 (C7519, sheet MCU)

| pin | symbol name | net |
|---|---|---|
| 1 | 1 | USB_DP_C |
| 2 | 2 | GND |
| 3 | 3 | USB_DM_C |
| 4 | 4 | USB_DM_C |
| 5 | 5 | VBUS |
| 6 | 6 | USB_DP_C |

## U13 LMK1C1104 (C1855734, sheet CLOCK)

| pin | symbol name | net |
|---|---|---|
| 1 | CLKIN | CLK25 |
| 2 | 1G | 3V3_CLK |
| 3 | Y0 | Y0 |
| 4 | GND | GND |
| 5 | Y2 | Y2 |
| 6 | VDD | 3V3_CLK |
| 7 | Y3 | Y3 |
| 8 | Y1 | Y1 |

## U14 74LVC1G74 /2 (C70285, sheet CLOCK)

| pin | symbol name | net |
|---|---|---|
| 1 | CLK | FF_CLK |
| 2 | D | FF_QN |
| 3 | Q# | FF_QN |
| 4 | GND | GND |
| 5 | Q | DCLKIN_TTL |
| 6 | CLR# | 3V3_CLK |
| 7 | PRE# | 3V3_CLK |
| 8 | VCC | 3V3_CLK |

## U15 DS90LV011A (C477970, sheet CLOCK)

| pin | symbol name | net |
|---|---|---|
| 1 | VDD | 3V3_CLK |
| 2 | GND | GND |
| 3 | OUT- | DCLKIN_N |
| 4 | OUT+ | DCLKIN_P |
| 5 | TTL IN | DCLKIN_TTL |

## U16 AD9954 (C496484, sheet DDS)

| pin | symbol name | net |
|---|---|---|
| 1 | I/O UPDATE | DDS_IOUPD |
| 2 | DVDD | 1V8_DDS_D |
| 3 | DGND | GND |
| 4 | AVDD | 1V8_DDS |
| 5 | AGND | GND |
| 6 | AVDD | 1V8_DDS |
| 7 | AGND | GND |
| 8 | OSC#/REFCLK# | DDS_REFCLKB |
| 9 | OSC/REFCLK | DDS_REFCLK |
| 10 | CRYSTAL OUT | NC |
| 11 | CLKMODESEL | GND |
| 12 | LOOP_FILTER | DDS_LF |
| 13 | AVDD | 1V8_DDS |
| 14 | AGND | GND |
| 15 | AGND | GND |
| 16 | AVDD | 1V8_DDS |
| 17 | AGND | GND |
| 18 | AVDD | 1V8_DDS |
| 19 | AVDD | 1V8_DDS |
| 20 | IOUT# | DDS_IOUTB |
| 21 | IOUT | DDS_IOUT |
| 22 | AGND | GND |
| 23 | DACBP | DDS_DACBP |
| 24 | DAC_RSET | DDS_RSET |
| 25 | AVDD | 1V8_DDS |
| 26 | AGND | GND |
| 27 | AVDD | 1V8_DDS |
| 28 | COMP_OUT | NC |
| 29 | AVDD | 1V8_DDS |
| 30 | COMP_IN | NC |
| 31 | COMP_IN# | NC |
| 32 | AGND | GND |
| 33 | DGND | GND |
| 34 | DVDD | 1V8_DDS_D |
| 35 | PWRDWNCTL | DDS_PWRDN |
| 36 | RESET | DDS_RESET |
| 37 | IOSYNC | GND |
| 38 | SDO | SPI1_MISO |
| 39 | CS# | DDS_CS_N |
| 40 | SCLK | SPI1_SCK |
| 41 | SDIO | SPI1_MOSI |
| 42 | DGND | GND |
| 43 | DVDD_IO | 3V3_D |
| 44 | SYNC_IN | GND |
| 45 | SYNC_CLK | NC |
| 46 | OSK | GND |
| 47 | PS0 | GND |
| 48 | PS1 | GND |
| 49 | EP | GND |

## U17 OPA695 diff (C138301, sheet DDS)

| pin | symbol name | net |
|---|---|---|
| 1 | OUT | HF_EXC |
| 2 | VS- | N4V_A |
| 3 | IN+ | DDS_AIP |
| 4 | IN- | DDS_AIN |
| 5 | DIS | NC |
| 6 | VS+ | P4V_A |

## U18 DAC80501M (C1852032, sheet EXC_OUT)

| pin | symbol name | net |
|---|---|---|
| 1 | VDD | 3V3_A |
| 2 | VOUT | DAC_OUT |
| 3 | NC | NC |
| 4 | AGND | GND |
| 5 | SPI2C | GND |
| 6 | SCLK/SCL | SPI1_SCK |
| 7 | SYNC#/A0 | DAC_SYNC_N |
| 8 | SDIN/SDA | SPI1_MOSI |
| 9 | NC | NC |
| 10 | VREFIO | DAC_VREF |

## U19 OPA192 LF (C139648, sheet EXC_OUT)

| pin | symbol name | net |
|---|---|---|
| 1 | OUT | LF_EXC |
| 2 | V- | N4V_A |
| 3 | IN+ | LF_REF |
| 4 | IN- | LF_SUM |
| 5 | V+ | P4V_A |

## U20 OPA695 out (C138301, sheet EXC_OUT)

| pin | symbol name | net |
|---|---|---|
| 1 | OUT | EXC_DRV |
| 2 | VS- | N4V_A |
| 3 | IN+ | ATT2_OUT |
| 4 | IN- | EXC_FB |
| 5 | DIS | NC |
| 6 | VS+ | P4V_A |

## U21 OPA810 (C2833513, sheet E_AFE)

| pin | symbol name | net |
|---|---|---|
| 1 | VO | E_BUF |
| 2 | VS- | N4V_A |
| 3 | VIN+ | E_BUFIN |
| 4 | VIN- | E_BUF |
| 5 | VS+ | P4V_A |

## U22 THS4541 (C2868716, sheet E_AFE)

| pin | symbol name | net |
|---|---|---|
| 1 | FB– | E_FDA_FBM |
| 2 | IN+ | E_FDA_INP |
| 3 | IN– | E_FDA_INM |
| 4 | FB+ | E_FDA_FBP |
| 5 | Vs+ | 3V3_A |
| 6 | Vs+ | 3V3_A |
| 7 | Vs+ | 3V3_A |
| 8 | Vs+ | 3V3_A |
| 9 | Vocm | ADC_VCM |
| 10 | OUT+ | E_FDA_OP |
| 11 | OUT– | E_FDA_OM |
| 12 | PD# | 3V3_A |
| 13 | Vs– | N1V5_A |
| 14 | Vs– | N1V5_A |
| 15 | Vs– | N1V5_A |
| 16 | Vs– | N1V5_A |
| 17 | EP | N1V5_A |

## U23 OPA810 (C2833513, sheet I_AFE)

| pin | symbol name | net |
|---|---|---|
| 1 | VO | I_BUF |
| 2 | VS- | N4V_A |
| 3 | VIN+ | I_BUFIN |
| 4 | VIN- | I_BUF |
| 5 | VS+ | P4V_A |

## U24 THS4541 (C2868716, sheet I_AFE)

| pin | symbol name | net |
|---|---|---|
| 1 | FB– | I_FDA_FBM |
| 2 | IN+ | I_FDA_INP |
| 3 | IN– | I_FDA_INM |
| 4 | FB+ | I_FDA_FBP |
| 5 | Vs+ | 3V3_A |
| 6 | Vs+ | 3V3_A |
| 7 | Vs+ | 3V3_A |
| 8 | Vs+ | 3V3_A |
| 9 | Vocm | ADC_VCM |
| 10 | OUT+ | I_FDA_OP |
| 11 | OUT– | I_FDA_OM |
| 12 | PD# | 3V3_A |
| 13 | Vs– | N1V5_A |
| 14 | Vs– | N1V5_A |
| 15 | Vs– | N1V5_A |
| 16 | Vs– | N1V5_A |
| 17 | EP | N1V5_A |

## U25 ADC3662 (C7210732, sheet HS_ADC)

| pin | symbol name | net |
|---|---|---|
| 1 | PDN/SYNC | ADC_SYNC |
| 2 | VREF | ADC_VREF |
| 3 | REFGND | GND |
| 4 | REFBUF | 1V8_ADC |
| 5 | VDDA | 1V8_ADC |
| 6 | CLKP | ADC_CLKP |
| 7 | CLKM | ADC_CLKM |
| 8 | VCM | ADC_VCM |
| 9 | RESET | ADC_RESET |
| 10 | SDIO | ADC_SDIO |
| 11 | GND | GND |
| 12 | AINP | E_ADC_P |
| 13 | AINM | E_ADC_M |
| 14 | GND | GND |
| 15 | VDDA | 1V8_ADC |
| 16 | SEN | ADC_SEN |
| 17 | DA1M | NC |
| 18 | DA1P | NC |
| 19 | DA0M | DA0_N |
| 20 | DA0P | DA0_P |
| 21 | IOVDD | 1V8_ADC_IO |
| 22 | DCLKM | DCLK_N |
| 23 | DCLKP | DCLK_P |
| 24 | DCLKINM | DCLKIN_N |
| 25 | DCLKINP | DCLKIN_P |
| 26 | IOGND | GND |
| 27 | NC | NC |
| 28 | FCLKP | FCLK_P |
| 29 | FCLKM | FCLK_N |
| 30 | IOVDD | 1V8_ADC_IO |
| 31 | DB0P | DB0_P |
| 32 | DB0M | DB0_N |
| 33 | DB1P | NC |
| 34 | DB1M | NC |
| 35 | SCLK | ADC_SCLK |
| 36 | VDDA | 1V8_ADC |
| 37 | GND | GND |
| 38 | BINM | I_ADC_M |
| 39 | BINP | I_ADC_P |
| 40 | GND | GND |
| 41 | EP | GND |

## U26 DS90LV048A (C87137, sheet HS_ADC)

| pin | symbol name | net |
|---|---|---|
| 1 | RIN1- | DA0_N |
| 2 | RIN1+ | DA0_P |
| 3 | RIN2+ | DB0_P |
| 4 | RIN2- | DB0_N |
| 5 | RIN3- | DCLK_N |
| 6 | RIN3+ | DCLK_P |
| 7 | RIN4+ | FCLK_P |
| 8 | RIN4- | FCLK_N |
| 9 | EN* | GND |
| 10 | ROUT4 | ADC_FCLK |
| 11 | ROUT3 | ADC_DCLK |
| 12 | GND | GND |
| 13 | VCC | 3V3_D |
| 14 | ROUT2 | ADC_DB0 |
| 15 | ROUT1 | ADC_DA0 |
| 16 | EN | 3V3_D |

## U27 SN74AXC4T774 (C1849453, sheet HS_ADC)

| pin | symbol name | net |
|---|---|---|
| 1 | DIR1 | 3V3_D |
| 2 | DIR2 | ADC_SDIO_DIR |
| 3 | A1 | ADC_SCLK_3V |
| 4 | A2 | ADC_SDIO_3V |
| 5 | A3 | ADC_SEN_3V |
| 6 | A4 | ADC_SYNC_3V |
| 7 | DIR3 | 3V3_D |
| 8 | DIR4 | 3V3_D |
| 9 | OE# | GND |
| 10 | GND | GND |
| 11 | B4 | ADC_SYNC |
| 12 | B3 | ADC_SEN |
| 13 | B2 | ADC_SDIO |
| 14 | B1 | ADC_SCLK |
| 15 | VCCB | 1V8_ADC_IO |
| 16 | VCCA | 3V3_D |

## U28 ADS131M02 (C2922448, sheet LS_ADC)

| pin | symbol name | net |
|---|---|---|
| 1 | AVDD | 3V3_A |
| 2 | AGND | GND |
| 3 | AIN0P | E_LF |
| 4 | AIN0N | GND |
| 5 | AIN1N | GND |
| 6 | AIN1P | I_LF |
| 7 | NC | NC |
| 8 | NC | NC |
| 9 | NC | NC |
| 10 | NC | NC |
| 11 | SYNC#/RESET# | ADS_SYNC_N |
| 12 | CS# | ADS_CS_N |
| 13 | DRDY# | ADS_DRDY_N |
| 14 | SCLK | ADS_SCLK |
| 15 | DOUT | ADS_DOUT |
| 16 | DIN | ADS_DIN |
| 17 | CLKIN | ADS_CLKIN |
| 18 | CAP | ADS_CAP |
| 19 | DGND | GND |
| 20 | DVDD | 3V3_D |

## U29 TCA9535 0x20 (C130204, sheet CONTROL)

| pin | symbol name | net |
|---|---|---|
| 1 | INT# | EXP_INT_N |
| 2 | A1 | GND |
| 3 | A2 | GND |
| 4 | P00 | ERNG_DRV |
| 5 | P01 | IRNG_DRV |
| 6 | P02 | SEL_DRV |
| 7 | P03 | ATT1_DRV |
| 8 | P04 | ATT2_DRV |
| 9 | P05 | DDS_RESET |
| 10 | P06 | DDS_PWRDN |
| 11 | P07 | VBUS_DET |
| 12 | GND | GND |
| 13 | P10 | EXP_P10 |
| 14 | P11 | EXP_P11 |
| 15 | P12 | EXP_P12 |
| 16 | P13 | EXP_P13 |
| 17 | P14 | EXP_P14 |
| 18 | P15 | EXP_P15 |
| 19 | P16 | EXP_P16 |
| 20 | P17 | EXP_P17 |
| 21 | A0 | GND |
| 22 | SCL | I2C_SCL |
| 23 | SDA | I2C_SDA |
| 24 | VCC | 3V3_D |

## U30 TPL7407L (C139663, sheet CONTROL)

| pin | symbol name | net |
|---|---|---|
| 1 | IN1 | ERNG_DRV |
| 2 | IN2 | IRNG_DRV |
| 3 | IN3 | SEL_DRV |
| 4 | IN4 | ATT1_DRV |
| 5 | IN5 | ATT2_DRV |
| 6 | IN6 | MUTE_DRV |
| 7 | IN7 | PG_ANA |
| 8 | GND | GND |
| 9 | COM | VIN_12 |
| 10 | OUT7 | PWR_OK |
| 11 | OUT6 | MUTE_COIL |
| 12 | OUT5 | ATT2_COIL |
| 13 | OUT4 | ATT1_COIL |
| 14 | OUT3 | SEL_COIL |
| 15 | OUT2 | IRNG_COIL |
| 16 | OUT1 | ERNG_COIL |

## U31 74LVC1G08 (C7666, sheet CONTROL)

| pin | symbol name | net |
|---|---|---|
| 1 | A | EXC_EN |
| 2 | B | PWR_OK |
| 3 | GND | GND |
| 4 | Y | MUTE_DRV |
| 5 | VCC | 3V3_D |

## U32 TMP102 0x48 (C99269, sheet CONTROL)

| pin | symbol name | net |
|---|---|---|
| 1 | SCL | I2C_SCL |
| 2 | GND | GND |
| 3 | ALERT | NC |
| 4 | ADD0 | GND |
| 5 | V+ | 3V3_D |
| 6 | SDA | I2C_SDA |

## Y1 25MHz +-10ppm (C669088, sheet CLOCK)

| pin | symbol name | net |
|---|---|---|
| 1 | Enable/Disable | 3V3_CLK |
| 2 | GND | GND |
| 3 | OUT | XO_OUT |
| 4 | VDD | 3V3_CLK |

