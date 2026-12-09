# GF180D cross-simulator validation

Reference ngspice 47 runs the original PDK in iic-osic-tools. LTspice 24.1.9 runs serially.
The relative-error thresholds run from 1 nA for MOS current to 0.1 pA for reverse diode leakage.
Full-scale errors use the peak magnitude of each reference trace.

This run uses the reduced smoke-test geometry, bias and temperature matrix.

| Family | Metric | Worst relative | Worst full-scale | Worst relative case |
|---|---|---:|---:|---|
| diodes | forward current | 0.00092814% | 0.00041537% | `diode_pd2nw_03v3` area/pj=4/8 m=1, tt, 27 °C |
| diodes | reverse leakage | 0.028573% | 0.00077365% | `diode_nd2ps_06v0` area/pj=100/40 m=2, tt, 27 °C |
| diodes | breakdown current | 0.00094562% | 0.00019196% | `diode_nd2ps_03v3` area/pj=100/40 m=2, tt, 27 °C |
| diodes | C(V) | 2.8019e-09% | 2.8019e-09% | `sc_diode` area/pj=4/8 m=1, bias=-4, tt, 27 °C |
| moscaps | C(V) | 6.0981e-13% | 6.0981e-13% | `cap_pmos_03v3` bias=1.98 V m=1, tt, 27 °C |
| ldmos | idvg_high | 1.8797e-05% | 2.8698e-07% | `nfet_10v0_asym` L/W=0.6/25 µm nf=1, tt, 27 °C |
| ldmos | gm/Id idvg_high | 1.2076e-05% | 4.6805e-06% | `nfet_10v0_asym` L/W=0.6/25 µm nf=1, tt, 27 °C |
| ldmos | cgg | 1.109e-07% | 1.109e-07% | `pfet_10v0_asym` L/W=10/40 µm nf=1 bias=0.9, tt, 27 °C |
| ldmos | cdd | 3.4243e-10% | 3.4243e-10% | `nfet_10v0_asym` L/W=2/12 µm nf=2 bias=0.15, tt, 27 °C |

`measurements.json` names each test fixture and records the reference and converted
value at its worst relative sample. See the README Pitfalls for model limits and outlier diagnoses.
