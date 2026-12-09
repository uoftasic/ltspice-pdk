# GF180D cross-simulator validation

Reference ngspice 47 runs the original PDK in iic-osic-tools. LTspice 24.1.9 runs serially.
The relative-error thresholds run from 1 nA for MOS current to 0.1 pA for reverse diode leakage.
Full-scale errors use the peak magnitude of each reference trace.

| Family | Metric | Worst relative | Worst full-scale | Worst relative case |
|---|---|---:|---:|---|
| core | idvg_low | 0.63681% | 0.062914% | `nfet_06v0` L/W=50.000951/100.0009 µm nf=1, ss, 27 °C |
| core | gm/Id idvg_low | 0.19825% | 0.033126% | `nfet_06v0_dss` L/W=0.8/8 µm nf=1, ss, 27 °C |
| core | idvg_high | 0.65501% | 0.025743% | `nfet_06v0` L/W=0.65/50.1505 µm nf=1, ss, 27 °C |
| core | gm/Id idvg_high | 0.16212% | 0.043363% | `nfet_06v0` L/W=0.6000001/0.3000997 µm nf=1, tt, 27 °C |
| core | idvd_035 | 0.19661% | 0.17905% | `nfet_05v0` L/W=0.64/4 µm nf=1, ss, 27 °C |
| core | idvd_060 | 0.075027% | 0.069742% | `nfet_05v0` L/W=0.64/4 µm nf=1, ss, 27 °C |
| core | idvd_100 | 0.025862% | 0.025743% | `pfet_03v3` L/W=10.00004/0.22000028 µm nf=1, ss, 27 °C |
| core | cgg | 0.00026684% | 0.00026684% | `nfet_06v0_dss` L/W=0.8/8 µm nf=4 bias=0.15, tt, 125 °C |
| core | cdd | 5.2373e-05% | 5.2373e-05% | `nfet_06v0_dss` L/W=0.8/8 µm nf=1 bias=0.9, sf, 27 °C |
| diodes | forward current | 0.00095832% | 0.00069799% | `diode_pd2nw_03v3` area/pj=4/8 m=1, ss, -40 °C |
| diodes | reverse leakage | 0.037035% | 0.00084309% | `diode_dw2ps` area/pj=100/40 m=2, ff, -40 °C |
| diodes | breakdown current | 0.00098123% | 0.00037261% | `diode_nd2ps_03v3` area/pj=100/40 m=2, ff, 125 °C |
| diodes | C(V) | 7.841e-06% | 7.841e-06% | `sc_diode` area/pj=4/8 m=1, bias=0, ff, 125 °C |
| passives | I(V) | 3.5894e-06% | 3.5894e-06% | `ppolyf_u_3k` m=1, tt, -40 °C |
| passives | Body C | 4.353e-14% | 4.353e-14% | `nplus_s` m=1, tt, 125 °C |
| passives | MIM C | 1.5613e-14% | 1.5613e-14% | `cap_mim_1f5_m2m3_noshield` m=1, tt, -40 °C |
| bjts | gummel Ic | 20.026% | 20.026% | `pnp_10p00x10p00` bias=0 V, ff, 125 °C |
| bjts | Gummel Ib | 14.797% | 14.797% | `npn_10p00x10p00` Vbc=0, ff, 125 °C |
| bjts | Vbe at Ic | 0.48121% | 0.48121% | `pnp_05p00x00p42` Ic=0.0001, ss, 125 °C |
| bjts | β at Ic | 10.475% | 10.475% | `pnp_05p00x00p42` Ic=0.0001, ss, 125 °C |
| bjts | output Ic | 131.13% | 4.9288% | `pnp_10p00x00p42` bias=0.7 V, ss, 125 °C |
| bjts | cbe | 1.142% | 1.142% | `pnp_05p00x05p00` bias=0.6 V, ff, 125 °C |
| bjts | cbc | 9.4962e-06% | 9.4962e-06% | `npn_10p00x10p00` bias=0 V, ss, 125 °C |
| moscaps | C(V) | 6.0981e-13% | 6.0981e-13% | `cap_pmos_03v3` bias=1.98 V m=1, tt, -40 °C |
| ldmos | idvg_low | 0.0085558% | 8.3324e-06% | `nfet_10v0_asym` L/W=10/40 µm nf=1, ss, 27 °C |
| ldmos | gm/Id idvg_low | 0.0085546% | 0.0085546% | `nfet_10v0_asym` L/W=10/40 µm nf=1, ss, 27 °C |
| ldmos | idvg_high | 1.6954% | 8.4021e-06% | `pfet_10v0_asym` L/W=0.6/25 µm nf=1, tt, -40 °C |
| ldmos | gm/Id idvg_high | 1.7246% | 1.7246% | `pfet_10v0_asym` L/W=0.6/25 µm nf=1, tt, -40 °C |
| ldmos | idvd_035 | 7.5738e-05% | 5.975e-05% | `nfet_10v0_asym` L/W=0.6/25 µm nf=1, ff, 27 °C |
| ldmos | idvd_060 | 6.709e-05% | 6.0675e-05% | `pfet_10v0_asym` L/W=2/12 µm nf=2, ff, 27 °C |
| ldmos | idvd_100 | 9.4115e-05% | 5.6081e-05% | `pfet_10v0_asym` L/W=2/12 µm nf=2, ff, 27 °C |
| ldmos | cgg | 1.2454e-07% | 1.2454e-07% | `pfet_10v0_asym` L/W=10/40 µm nf=1 bias=0.9, ff, 27 °C |
| ldmos | cdd | 4.6524e-10% | 4.6524e-10% | `nfet_10v0_asym` L/W=0.6/25 µm nf=1 bias=0.9, ff, 27 °C |

`measurements.json` names each test fixture and records the reference and converted
value at its worst relative sample. See the README Pitfalls for model limits and outlier diagnoses.
