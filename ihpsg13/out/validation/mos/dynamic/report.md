# SG13G2 quasi-static MOSFETs compared with ngspice PSP

LTspice 24.1.9 and ngspice OSDI, TT at 27 C. One finger, L = W = 1 um,
source and bulk grounded. LV uses 1.5 V and HV uses 3.3 V, with negative
biases for pMOS. AC and noise use full drain bias and 75% gate bias.
These checks cover one operating point per device. They do not qualify RF use.

## Terminal capacitance at 1 MHz

Each terminal was driven in turn. Cij = Im(Yij)/(2 pi f), with current
positive into the device. The signed entries include internal resistance effects.
The table shows absolute error in fF and relative error for entries of at least
0.01 fF in magnitude. All signed entries are in the matrices below.

| Device | Max fF error | Max % | Cgg % | Cgs % | Cgd % | Cdd % | Csb % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sg13_lv_nmos | 0.030973 | 12.95 | 1.73e-06 | 1.822e-06 | 9.074e-07 | 0.2217 | 0.1106 |
| sg13_lv_pmos | 0.00050485 | 0.01467 | 1.806e-08 | 1.931e-08 | 1.054e-08 | 0.003531 | 0.003353 |
| sg13_hv_nmos | 0.1991 | 79.04 | 0.00517 | 0.008801 | 0.1318 | 2.901 | 34.84 |
| sg13_hv_pmos | 0.13507 | 15.42 | 1.179e-05 | 9.484e-06 | 0.0004139 | 1.416 | 13.44 |

## Frequency response

Unity short-circuit current gain uses the first downward crossing of |Ydg/Ygg| = 1
with interpolation on log axes. The last columns show the worst relative complex
error across the four common-source D/G admittances from 1 MHz through each limit.
Spreading resistances and non-quasi-static effects are absent from the LTspice model.
No maximum oscillation frequency is claimed.

| Device | ng fT GHz | LT fT GHz | 1 MHz % | 1 GHz % | 10 GHz % | 100 GHz % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| sg13_lv_nmos | 4.33661 | 4.33661 | 0.0002058 | 0.1516 | 0.8 | 8 |
| sg13_lv_pmos | 1.12845 | 1.12845 | 4.192e-05 | 0.005271 | 0.05271 | 0.5271 |
| sg13_hv_nmos | 6.05877 | 6.016 | 1.293 | 2.632 | 6.472 | 33.65 |
| sg13_hv_pmos | 2.18097 | 2.17933 | 0.0262 | 1.562 | 6.719 | 45.17 |

## Gate pulse

Full-swing gate pulse with 2 ns edges and a 2 ns plateau, fixed drain bias.
Maximum current error as a percentage of each reference peak on a 10 ps grid.
Interior values exclude samples within 25 ps of slope changes. The full columns
include these points, where the ideal input creates displacement current steps.

| Device | Drain full % | Drain interior % | Gate full % | Gate interior % |
| --- | ---: | ---: | ---: | ---: |
| sg13_lv_nmos | 0.036854 | 0.01915 | 2.52 | 1.5773 |
| sg13_lv_pmos | 0.13036 | 0.12992 | 2.571 | 2.5623 |
| sg13_hv_nmos | 0.031179 | 0.031179 | 5.8658 | 2.2955 |
| sg13_hv_pmos | 0.1362 | 0.1362 | 7.2015 | 4.5108 |

## Drain noise

An ideal 1 ohm transresistance converts drain current to voltage for noise analysis.
Spectral amplitudes below are in pA per square root Hz. The behavioral model has
no channel thermal or flicker noise sources. Do not use it for noise predictions.

| Device | ng 10 Hz | LT 10 Hz | ng 1 GHz | LT 1 GHz |
| --- | ---: | ---: | ---: | ---: |
| sg13_lv_nmos | 1576.1 | 0 | 1.9317 | 0 |
| sg13_lv_pmos | 1076.1 | 0 | 1.305 | 0 |
| sg13_hv_nmos | 1663.4 | 0 | 1.6878 | 0 |
| sg13_hv_pmos | 1408.3 | 0 | 0.95301 | 0 |

## Signed matrices in fF

Rows are current terminals and columns are driven terminals. Each cell is ngspice / LTspice.
See [machine-readable results](results.json) for full precision, gm, gds and current balance.

### sg13_lv_nmos

| | D | G | S | B |
| --- | ---: | ---: | ---: | ---: |
| D | 0.928857 / 0.926798 | -3.972605 / -3.941633 | 3.731951 / 3.704107 | -0.688202 / -0.689272 |
| G | -0.649890 / -0.649890 | 9.775678 / 9.775678 | -8.788171 / -8.788171 | -0.337616 / -0.337616 |
| S | 0.015898 / 0.017957 | -5.314583 / -5.345556 | 6.265428 / 6.293271 | -0.966742 / -0.965673 |
| B | -0.294865 / -0.294865 | -0.488489 / -0.488489 | -1.209207 / -1.209207 | 1.992561 / 1.992561 |

### sg13_lv_pmos

| | D | G | S | B |
| --- | ---: | ---: | ---: | ---: |
| D | 0.728181 / 0.728155 | -3.440535 / -3.440030 | 3.462313 / 3.461870 | -0.749959 / -0.749996 |
| G | -0.467197 / -0.467197 | 9.173590 / 9.173590 | -8.035056 / -8.035056 | -0.671336 / -0.671336 |
| S | 0.004548 / 0.004573 | -4.933709 / -4.934214 | 6.031073 / 6.031515 | -1.101911 / -1.101874 |
| B | -0.265531 / -0.265531 | -0.799345 / -0.799345 | -1.458329 / -1.458329 | 2.523206 / 2.523206 |

### sg13_hv_nmos

| | D | G | S | B |
| --- | ---: | ---: | ---: | ---: |
| D | 0.620725 / 0.602716 | -1.592423 / -1.639261 | 1.724358 / 1.590102 | -0.752659 / -0.553556 |
| G | -0.363780 / -0.363301 | 4.224217 / 4.223998 | -3.433113 / -3.433415 | -0.427324 / -0.427283 |
| S | -0.024223 / -0.005077 | -2.111739 / -2.065467 | 2.706425 / 2.839739 | -0.570463 / -0.769195 |
| B | -0.232721 / -0.234337 | -0.520055 / -0.519270 | -0.997670 / -0.996427 | 1.750446 / 1.750034 |

### sg13_hv_pmos

| | D | G | S | B |
| --- | ---: | ---: | ---: | ---: |
| D | 0.412600 / 0.406759 | -1.278778 / -1.314712 | 1.742100 / 1.648807 | -0.875922 / -0.740854 |
| G | -0.182388 / -0.182387 | 3.731116 / 3.731115 | -3.148729 / -3.148729 | -0.399999 / -0.399999 |
| S | -0.003619 / 0.002225 | -1.904595 / -1.868662 | 2.913100 / 3.006391 | -1.004886 / -1.139955 |
| B | -0.226593 / -0.226597 | -0.547743 / -0.547741 | -1.506471 / -1.506470 | 2.280808 / 2.280808 |
