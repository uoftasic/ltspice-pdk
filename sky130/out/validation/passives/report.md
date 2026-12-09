# Passives validation: LTspice vs ngspice

DC: terminal swept -2.0..2.0 V (body 0 V), temps [-40, 27, 125] °C; max relative error of the current over points above 0.1 % of the curve maximum. C: body ramp, total parasitic C.

## Worst error per case (all corners/temps)

| case | metric | worst rel | where | R or C (ngspice, typical 27 °C) |
|---|---|---|---|---|
| xhigh_w0.35_l5 | I(V) | 4.63e-08 | hh -40 °C | 36667.1 Ω |
| xhigh_w1.41_l20 | I(V) | 3.75e-08 | hh -40 °C | 29591.1 Ω |
| xhigh_base_w0.69_l10 | I(V) | 3.27e-08 | hh -40 °C | 29387.2 Ω |
| xhigh_base_w2.85_l3_m2 | I(V) | 2.26e-09 | ll -40 °C | 2236.31 Ω |
| xhigh_0p35 | I(V) | 3.26e-08 | hh -40 °C | 29157.4 Ω |
| xhigh_0p69 | I(V) | 1.60e-08 | hh -40 °C | 14895.2 Ω |
| xhigh_1p41 | I(V) | 7.67e-09 | hh -40 °C | 7324.1 Ω |
| xhigh_2p85 | I(V) | 3.80e-09 | ll -40 °C | 3639.75 Ω |
| xhigh_5p73 | I(V) | 1.90e-09 | ll -40 °C | 1822.12 Ω |
| xhigh_0p69_l20 | I(V) | 6.62e-08 | hh -40 °C | 58371.3 Ω |
| high_w0.35_l5 | I(V) | 2.08e-14 | hh 27 °C | 5816.77 Ω |
| high_w2.85_l20 | I(V) | 2.08e-14 | typical -40 °C | 2367.39 Ω |
| high_0p35 | I(V) | 5.79e-09 | hh 125 °C | 6216.61 Ω |
| high_0p69 | I(V) | 2.48e-09 | hh 125 °C | 2860.2 Ω |
| high_1p41 | I(V) | 1.12e-09 | hh 125 °C | 1414.01 Ω |
| high_2p85 | I(V) | 5.45e-10 | hh 125 °C | 702.255 Ω |
| high_5p73 | I(V) | 2.69e-10 | hh 125 °C | 350.35 Ω |
| high_1p41_l10 | I(V) | 2.44e-09 | hh 125 °C | 2559.76 Ω |
| iso_pw_l20 | I(V) | 5.41e-08 | hl 125 °C | 29218.3 Ω |
| gen_po_w1_l10 | I(V) | 2.06e-14 | ll 125 °C | 509.231 Ω |
| gen_nw_w2_l20 | I(V) | 2.09e-14 | hl 125 °C | 16925.6 Ω |
| gen_l1_w0.5_l10 | I(V) | 2.07e-14 | lh 27 °C | 235.548 Ω |
| gen_m1_w0.5_l100 | I(V) | 2.06e-14 | lh 27 °C | 26.8564 Ω |
| gen_m2_w1_l100 | I(V) | 2.08e-14 | hl 27 °C | 12.8839 Ω |
| gen_m3_w1_l100 | I(V) | 2.07e-14 | lh 125 °C | 4.77096 Ω |
| gen_m4_w2_l200 | I(V) | 2.10e-14 | lh 125 °C | 4.71057 Ω |
| gen_m5_w2_l200 | I(V) | 2.08e-14 | typical -40 °C | 2.95294 Ω |
| gen_r1_w10_l100 | I(V) | 2.07e-14 | ll -40 °C | 0.050393 Ω |
| gen_nd_w1_l10 | I(V) | 2.09e-14 | lh 27 °C | 1174.91 Ω |
| gen_nd_w1_l10 body | I(V) | 5.00e-05 | typical -40 °C | 8.18898e+11 Ω |
| gen_nd_hv_w2_l20 | I(V) | 2.08e-14 | ll -40 °C | 1125.63 Ω |
| gen_nd_hv_w2_l20 body | I(V) | 4.43e-05 | typical 125 °C | 9.05362e+11 Ω |
| gen_pd_w1_l10 | I(V) | 2.08e-14 | lh 125 °C | 1954.78 Ω |
| gen_pd_w1_l10 body | I(V) | 2.70e-05 | typical 27 °C | 9.954e+11 Ω |
| gen_pd_hv_w2_l20 | I(V) | 2.07e-14 | typical -40 °C | 1898.38 Ω |
| gen_pd_hv_w2_l20 body | I(V) | 3.72e-05 | typical -40 °C | 4.89251e+11 Ω |
| xhigh_w0.35_l5 | C | 1.32e-13 | hl 27 °C | 1.298 fF |
| xhigh_w1.41_l20 | C | 1.23e-13 | typical 27 °C | 6.188 fF |
| xhigh_base_w0.69_l10 | C | 1.11e-13 | lh 27 °C | 2.533 fF |
| xhigh_base_w2.85_l3_m2 | C | 1.24e-13 | hh 27 °C | 3.172 fF |
| xhigh_0p35 | C | 1.32e-13 | hl 27 °C | 1.298 fF |
| xhigh_0p69 | C | 1.16e-13 | ll 27 °C | 1.663 fF |
| xhigh_1p41 | C | 1.25e-13 | hh 27 °C | 2.435 fF |
| xhigh_2p85 | C | 1.27e-13 | lh 27 °C | 3.978 fF |
| xhigh_5p73 | C | 2.03e-13 | hl 27 °C | 7.065 fF |
| xhigh_0p69_l20 | C | 1.30e-13 | lh 27 °C | 4.272 fF |
| high_w0.35_l5 | C | 1.32e-13 | hl 27 °C | 1.298 fF |
| high_w2.85_l20 | C | 1.23e-13 | lh 27 °C | 10.02 fF |
| high_0p35 | C | 1.32e-13 | hl 27 °C | 1.298 fF |
| high_0p69 | C | 1.15e-13 | hl 27 °C | 1.732 fF |
| high_1p41 | C | 1.81e-13 | typical 27 °C | 2.602 fF |
| high_2p85 | C | 1.05e-13 | lh 27 °C | 4.295 fF |
| high_5p73 | C | 1.40e-13 | hl 27 °C | 7.639 fF |
| high_1p41_l10 | C | 1.19e-13 | hl 27 °C | 3.932 fF |
| cap_mim_m3_1_w10_l10 | C | 3.69e-10 | lh 27 °C | 206.6 fF |
| cap_mim_m3_1_w10_l10 (c0-c1) | C | 3.70e-10 | lh 27 °C | 206.6 fF |
| cap_mim_m3_1_w30_l5 | C | 2.97e-08 | lh 27 °C | 311.5 fF |
| cap_mim_m3_1_w30_l5 (c0-c1) | C | 2.97e-08 | lh 27 °C | 311.5 fF |
| cap_mim_m3_2_w10_l10 | C | 1.51e-09 | ll 27 °C | 206.6 fF |
| cap_mim_m3_2_w10_l10 (c0-c1) | C | 1.51e-09 | ll 27 °C | 206.6 fF |
| cap_mim_m3_2_w30_l5 | C | 4.26e-08 | lh 27 °C | 311.5 fF |
| cap_mim_m3_2_w30_l5 (c0-c1) | C | 4.26e-08 | lh 27 °C | 311.5 fF |
| cap_vpp_02p7x06p1_m1m2m3m4_shieldl1_fingercap | C | 1.28e-07 | lh 27 °C | 13.13 fF |
| cap_vpp_02p7x06p1_m1m2m3m4_shieldl1_fingercap (c0-c1) | C | 1.57e-07 | ll 27 °C | 12.13 fF |
| cap_vpp_02p7x11p1_m1m2m3m4_shieldl1_fingercap | C | 6.72e-08 | typical 27 °C | 24.86 fF |
| cap_vpp_02p7x11p1_m1m2m3m4_shieldl1_fingercap (c0-c1) | C | 7.08e-09 | ll 27 °C | 23.35 fF |
| cap_vpp_02p7x21p1_m1m2m3m4_shieldl1_fingercap | C | 3.16e-08 | lh 27 °C | 48.32 fF |
| cap_vpp_02p7x21p1_m1m2m3m4_shieldl1_fingercap (c0-c1) | C | 4.56e-10 | lh 27 °C | 45.83 fF |
| cap_vpp_02p7x41p1_m1m2m3m4_shieldl1_fingercap | C | 5.15e-09 | ll 27 °C | 95.7 fF |
| cap_vpp_02p7x41p1_m1m2m3m4_shieldl1_fingercap (c0-c1) | C | 2.01e-09 | ll 27 °C | 91.27 fF |
| cap_vpp_02p9x06p1_m1m2m3m4_shieldl1_fingercap2 | C | 2.99e-07 | lh 27 °C | 13.87 fF |
| cap_vpp_02p9x06p1_m1m2m3m4_shieldl1_fingercap2 (c0-c1) | C | 1.46e-07 | ll 27 °C | 12.65 fF |
| cap_vpp_04p4x04p6_m1m2_noshield_o1nhv | C | 5.91e-08 | lh 27 °C | 17.62 fF |
| cap_vpp_04p4x04p6_m1m2_noshield_o1nhv (c0-c1) | C | 1.63e-08 | ll 27 °C | 12.8 fF |
| cap_vpp_04p4x04p6_m1m2_noshield_o1phv | C | 5.91e-08 | lh 27 °C | 17.62 fF |
| cap_vpp_04p4x04p6_m1m2_noshield_o1phv (c0-c1) | C | 1.63e-08 | ll 27 °C | 12.8 fF |
| cap_vpp_04p4x04p6_m1m2m3_shieldl1 | C | 1.01e-05 | hh 27 °C | 12.53 fF |
| cap_vpp_04p4x04p6_m1m2m3_shieldl1 (c0-c1) | C | 1.16e-05 | hh 27 °C | 10.69 fF |
| cap_vpp_04p4x04p6_m1m2m3_shieldl1m5_floatm4 | C | 8.82e-06 | hl 27 °C | 13.36 fF |
| cap_vpp_04p4x04p6_m1m2m3_shieldl1m5_floatm4 (c0-c1) | C | 1.16e-05 | hh 27 °C | 10.78 fF |
| cap_vpp_05p9x05p9_m1m2m3m4_shieldl1_wafflecap | C | 1.58e-07 | ll 27 °C | 29.54 fF |
| cap_vpp_05p9x05p9_m1m2m3m4_shieldl1_wafflecap (c0-c1) | C | 7.95e-09 | lh 27 °C | 27.78 fF |
| cap_vpp_06p8x06p1_l1m1m2m3_shieldpom4 | C | 2.42e-06 | ll 27 °C | 42.03 fF |
| cap_vpp_06p8x06p1_l1m1m2m3_shieldpom4 (c0-c1) | C | 2.30e-06 | ll 27 °C | 33.82 fF |
| cap_vpp_06p8x06p1_m1m2m3_shieldl1m4 | C | 1.17e-05 | hl 27 °C | 31.97 fF |
| cap_vpp_06p8x06p1_m1m2m3_shieldl1m4 (c0-c1) | C | 1.41e-05 | hl 27 °C | 26.56 fF |
| cap_vpp_08p6x07p8_l1m1m2_noshield_o1 | C | 5.76e-08 | ll 27 °C | 49.15 fF |
| cap_vpp_08p6x07p8_l1m1m2_noshield_o1 (c0-c1) | C | 5.44e-08 | ll 27 °C | 47.81 fF |
| cap_vpp_08p6x07p8_m1m2m3_shieldl1 | C | 1.28e-05 | ll 27 °C | 46.99 fF |
| cap_vpp_08p6x07p8_m1m2m3_shieldl1 (c0-c1) | C | 1.23e-05 | ll 27 °C | 42.75 fF |
| cap_vpp_08p6x07p8_m1m2m3_shieldl1m5_floatm4 | C | 1.26e-05 | ll 27 °C | 47.42 fF |
| cap_vpp_08p6x07p8_m1m2m3_shieldl1m5_floatm4 (c0-c1) | C | 1.26e-05 | ll 27 °C | 42.11 fF |
| cap_vpp_11p3x11p3_m1m2m3m4_shieldl1_wafflecap | C | 2.28e-08 | lh 27 °C | 116.4 fF |
| cap_vpp_11p3x11p3_m1m2m3m4_shieldl1_wafflecap (c0-c1) | C | 4.26e-10 | lh 27 °C | 110.4 fF |
| cap_vpp_11p5x11p7_l1m1m2m3_shieldm4 | C | 2.44e-07 | ll 27 °C | 130.4 fF |
| cap_vpp_11p5x11p7_l1m1m2m3_shieldm4 (c0-c1) | C | 6.15e-07 | ll 27 °C | 118.5 fF |
| cap_vpp_11p5x11p7_l1m1m2m3_shieldpom4 | C | 2.75e-07 | ll 27 °C | 145.2 fF |
| cap_vpp_11p5x11p7_l1m1m2m3_shieldpom4 (c0-c1) | C | 5.46e-07 | ll 27 °C | 121.9 fF |
| cap_vpp_11p5x11p7_l1m1m2m3m4_shieldm5 | C | 2.43e-07 | lh 27 °C | 147.3 fF |
| cap_vpp_11p5x11p7_l1m1m2m3m4_shieldm5 (c0-c1) | C | 2.25e-07 | ll 27 °C | 137.5 fF |
| cap_vpp_11p5x11p7_l1m1m2m3m4_shieldpom5 | C | 2.02e-07 | hl 27 °C | 162.3 fF |
| cap_vpp_11p5x11p7_l1m1m2m3m4_shieldpom5 (c0-c1) | C | 2.08e-07 | ll 27 °C | 141.2 fF |
| cap_vpp_11p5x11p7_l1m1m2m3m4_shieldpom5_x | C | 1.59e-07 | typical 27 °C | 158.5 fF |
| cap_vpp_11p5x11p7_l1m1m2m3m4_shieldpom5_x (c0-c1) | C | 1.31e-07 | hl 27 °C | 141.2 fF |
| cap_vpp_11p5x11p7_m1m2m3_shieldl1 | C | 1.27e-06 | ll 27 °C | 104.4 fF |
| cap_vpp_11p5x11p7_m1m2m3_shieldl1 (c0-c1) | C | 1.66e-06 | ll 27 °C | 96.99 fF |
| cap_vpp_11p5x11p7_m1m2m3_shieldl1m5_floatm4 | C | 1.32e-06 | ll 27 °C | 108 fF |
| cap_vpp_11p5x11p7_m1m2m3_shieldl1m5_floatm4 (c0-c1) | C | 1.68e-06 | ll 27 °C | 97.33 fF |
| cap_vpp_11p5x11p7_m1m2m3m4_shieldl1m5 | C | 2.26e-07 | ll 27 °C | 129.2 fF |
| cap_vpp_11p5x11p7_m1m2m3m4_shieldl1m5 (c0-c1) | C | 8.98e-08 | typical 27 °C | 116.8 fF |
| cap_vpp_11p5x11p7_m1m2m3m4_shieldm5 | C | 2.23e-07 | ll 27 °C | 117.1 fF |
| cap_vpp_11p5x11p7_m1m2m3m4_shieldm5 (c0-c1) | C | 2.23e-07 | hl 27 °C | 108.4 fF |
| cap_vpp_11p5x11p7_m1m4_noshield | C | 2.65e-07 | ll 27 °C | 114.5 fF |
| cap_vpp_11p5x11p7_m1m4_noshield (c0-c1) | C | 2.05e-07 | hl 27 °C | 110.2 fF |
| cap_vpp_44p7x23p1_pol1m1m2m3m4m5_noshield | C | 1.20e-08 | ll 27 °C | 1522 fF |
| cap_vpp_44p7x23p1_pol1m1m2m3m4m5_noshield (c0-c1) | C | 5.03e-11 | ll 27 °C | 1470 fF |

## Corner spread (small-signal R at +50 mV, 27 °C, ngspice / LTspice)

| case | typical | ll | hh | hl | lh |
|---|---|---|---|---|---|
| xhigh_w0.35_l5 | 36667 / 36667 | 31167 / 31167 | 42167 / 42167 | 42167 / 42167 | 31167 / 31167 |
| xhigh_w1.41_l20 | 29591 / 29591 | 25152 / 25152 | 34030 / 34030 | 34030 / 34030 | 25152 / 25152 |
| xhigh_base_w0.69_l10 | 29387 / 29387 | 28208 / 28208 | 30567 / 30567 | 30567 / 30567 | 28208 / 28208 |
| xhigh_base_w2.85_l3_m2 | 2236.3 / 2236.3 | 2167.9 / 2167.9 | 2304.7 / 2304.7 | 2304.7 / 2304.7 | 2167.9 / 2167.9 |
| xhigh_0p35 | 29157 / 29157 | 27218 / 27218 | 31096 / 31096 | 31096 / 31096 | 27218 / 27218 |
| xhigh_0p69 | 14895 / 14895 | 14304 / 14304 | 15486 / 15486 | 15486 / 15486 | 14304 / 14304 |
| xhigh_1p41 | 7324.1 / 7324.1 | 7129.4 / 7129.4 | 7518.8 / 7518.8 | 7518.8 / 7518.8 | 7129.4 / 7129.4 |
| xhigh_2p85 | 3639.7 / 3639.7 | 3559.7 / 3559.7 | 3719.8 / 3719.8 | 3719.8 / 3719.8 | 3559.7 / 3559.7 |
| xhigh_5p73 | 1822.1 / 1822.1 | 1780 / 1780 | 1864.3 / 1864.3 | 1864.3 / 1864.3 | 1780 / 1780 |
| xhigh_0p69_l20 | 58371 / 58371 | 55972 / 55972 | 60770 / 60770 | 60770 / 60770 | 55972 / 55972 |
| high_w0.35_l5 | 5816.8 / 5816.8 | 5089.7 / 5089.7 | 6543.9 / 6543.9 | 6543.9 / 6543.9 | 5089.7 / 5089.7 |
| high_w2.85_l20 | 2367.4 / 2367.4 | 2071.5 / 2071.5 | 2663.3 / 2663.3 | 2663.3 / 2663.3 | 2071.5 / 2071.5 |
| high_0p35 | 6216.6 / 6216.6 | 5235.7 / 5235.7 | 7197.5 / 7197.5 | 7197.5 / 7197.5 | 5235.7 / 5235.7 |
| high_0p69 | 2860.2 / 2860.2 | 2413.1 / 2413.1 | 3307.3 / 3307.3 | 3307.3 / 3307.3 | 2413.1 / 2413.1 |
| high_1p41 | 1414 / 1414 | 1204.8 / 1204.8 | 1623.2 / 1623.2 | 1623.2 / 1623.2 | 1204.8 / 1204.8 |
| high_2p85 | 702.25 / 702.25 | 599.67 / 599.67 | 804.83 / 804.83 | 804.83 / 804.83 | 599.67 / 599.67 |
| high_5p73 | 350.35 / 350.35 | 300.15 / 300.15 | 400.55 / 400.55 | 400.55 / 400.55 | 300.15 / 300.15 |
| high_1p41_l10 | 2559.8 / 2559.8 | 2193.1 / 2193.1 | 2926.4 / 2926.4 | 2926.4 / 2926.4 | 2193.1 / 2193.1 |
| iso_pw_l20 | 29218 / 29218 | 26891 / 26891 | 31546 / 31546 | 36975 / 36975 | 21462 / 21462 |
| gen_po_w1_l10 | 509.23 / 509.23 | 451.14 / 451.14 | 583.17 / 583.17 | 616.29 / 616.29 | 427.28 / 427.28 |
| gen_nw_w2_l20 | 16926 / 16926 | 13396 / 13396 | 20630 / 20630 | 22274 / 22274 | 11934 / 11934 |
| gen_l1_w0.5_l10 | 235.55 / 235.55 | 193.81 / 193.81 | 278.22 / 278.22 | 297.25 / 297.25 | 176.59 / 176.59 |
| gen_m1_w0.5_l100 | 26.856 / 26.856 | 22.976 / 22.976 | 31.043 / 31.043 | 32.94 / 32.94 | 21.399 / 21.399 |
| gen_m2_w1_l100 | 12.884 / 12.884 | 11.236 / 11.236 | 14.593 / 14.593 | 15.344 / 15.344 | 10.548 / 10.548 |
| gen_m3_w1_l100 | 4.771 / 4.771 | 3.9472 / 3.9472 | 5.6753 / 5.6753 | 6.0906 / 6.0906 | 3.6163 / 3.6163 |
| gen_m4_w2_l200 | 4.7106 / 4.7106 | 3.9873 / 3.9873 | 5.468 / 5.468 | 5.8036 / 5.8036 | 3.6872 / 3.6872 |
| gen_m5_w2_l200 | 2.9529 / 2.9529 | 2.2813 / 2.2813 | 3.7138 / 3.7138 | 4.0717 / 4.0717 | 2.017 / 2.017 |
| gen_r1_w10_l100 | 0.050393 / 0.050393 | 0.040503 / 0.040503 | 0.066866 / 0.066866 | 0.07503 / 0.07503 | 0.036649 / 0.036649 |
| gen_nd_w1_l10 | 1174.9 / 1174.9 | 1043.1 / 1043.1 | 1319.8 / 1319.8 | 1386.5 / 1386.5 | 990.24 / 990.24 |
| gen_nd_hv_w2_l20 | 1125.6 / 1125.6 | 1018.3 / 1018.3 | 1238.2 / 1238.2 | 1288.2 / 1288.2 | 973.83 / 973.83 |
| gen_pd_w1_l10 | 1954.8 / 1954.8 | 1669.6 / 1669.6 | 2264.8 / 2264.8 | 2406.2 / 2406.2 | 1554.3 / 1554.3 |
| gen_pd_hv_w2_l20 | 1898.4 / 1898.4 | 1648.2 / 1648.2 | 2159.3 / 2159.3 | 2274.6 / 2274.6 | 1544 / 1544 |
