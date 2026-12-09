# GF180D cross-simulator validation

Reference ngspice 47 runs the original PDK in iic-osic-tools. LTspice 24.1.9 runs serially.
The relative-error thresholds run from 1 nA for MOS current to 0.1 pA for reverse diode leakage.
Full-scale errors use the peak magnitude of each reference trace.

This run uses the reduced smoke-test geometry, bias and temperature matrix.

| Family | Metric | Worst relative | Worst full-scale | Worst relative case |
|---|---|---:|---:|---|
| core | idvg_high | 0.58627% | 0.016595% | `nfet_05v0` L/W=0.64/4 µm nf=1, tt, 27 °C |
| core | gm/Id idvg_high | 0.13614% | 0.033851% | `nfet_05v0` L/W=0.64/4 µm nf=1, tt, 27 °C |
| core | cgg | 0.00024474% | 0.00024474% | `nfet_06v0_dss` L/W=0.8/8 µm nf=4 bias=0.15, tt, 27 °C |
| core | cdd | 4.7797e-05% | 4.7797e-05% | `nfet_06v0_dss` L/W=0.8/8 µm nf=1 bias=0.9, tt, 27 °C |
| diodes | forward current | 0.00092814% | 0.00041537% | `diode_pd2nw_03v3` area/pj=4/8 m=1, tt, 27 °C |
| diodes | reverse leakage | 256.44% | 256.44% | `diode_pd2nw_03v3` area/pj=4/8 m=1, tt, 27 °C |
| diodes | breakdown current | 246.47% | 20.073% | `diode_pd2nw_03v3` area/pj=4/8 m=1, tt, 27 °C |
| diodes | C(V) | 2.8019e-09% | 2.8019e-09% | `sc_diode` area/pj=4/8 m=1, bias=-4, tt, 27 °C |
| passives | I(V) | 3.1828e-06% | 3.1828e-06% | `ppolyf_u_3k` m=1, tt, 27 °C |
| passives | Body C | 2.2578e-14% | 2.2578e-14% | `npolyf_s` m=1, tt, 27 °C |
| passives | MIM C | 1.2105e-14% | 1.2105e-14% | `cap_mim_2f0_m2m3_noshield` m=1, tt, 27 °C |
| bjts | gummel Ic | 8.4773% | 8.4773% | `pnp_10p00x10p00` bias=0 V, tt, 27 °C |
| bjts | Gummel Ib | 3.0169% | 3.0169% | `npn_10p00x10p00` Vbc=0, tt, 27 °C |
| bjts | Vbe at Ic | 0.20793% | 0.20793% | `pnp_05p00x00p42` Ic=0.0001, tt, 27 °C |
| bjts | β at Ic | 6.9593% | 6.9593% | `pnp_05p00x00p42` Ic=0.0001, tt, 27 °C |
| bjts | cbe | 7.5477e-06% | 7.5477e-06% | `pnp_10p00x10p00` bias=0.6 V, tt, 27 °C |
| bjts | cbc | 5.9878e-09% | 5.9878e-09% | `npn_10p00x10p00` bias=0 V, tt, 27 °C |

`measurements.json` names each test fixture and records the reference and converted
value at its worst relative sample. See the README Pitfalls for model limits and outlier diagnoses.
