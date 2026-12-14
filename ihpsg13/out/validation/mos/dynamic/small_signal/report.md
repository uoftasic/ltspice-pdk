# Fixed-bias PSP model compared with ngspice OSDI

Each device was generated directly from PSP at each bias. No fitting to these sweeps.
The nominal case uses TT at 27 C, 1 um square, one finger, zero body bias,
75% gate and 100% drain bias. The hot case uses FF at 85 C, L = 0.5 um,
W = 4 um total, two fingers, 0.2 V reverse body bias, 65% gate and 55% drain bias.
Percentages refer to 1.5 V (LV) or 3.3 V (HV), with signs reversed for pMOS.

C is the maximum absolute error across all 16 signed entries of Im(Y)/(2 pi f)
at 1 MHz. Y is the maximum relative complex error across the common-source
drain/gate two-port from 1 MHz through 100 GHz (1 fS denominator floor).
Noise is the worst relative drain current amplitude error from 10 Hz to 1 GHz.
The drain is voltage-clamped and all other terminals are AC grounded for noise.

| Case and device | C error (fF) | Y error (%) | Noise error (%) | ng fT (GHz) | LT fT (GHz) |
| --- | ---: | ---: | ---: | ---: | ---: |
| nominal sg13_lv_nmos | 7.603e-09 | 1.954e-06 | 0.00056728 | 4.336615 | 4.336615 |
| nominal sg13_lv_pmos | 6.363e-09 | 2.841e-06 | 0.00056469 | 1.12845 | 1.12845 |
| nominal sg13_hv_nmos | 3.453e-09 | 2.488e-06 | 0.00056678 | 6.058766 | 6.058766 |
| nominal sg13_hv_pmos | 2.397e-09 | 9.795e-06 | 0.0014324 | 2.18097 | 2.18097 |
| hot sg13_lv_nmos | 1.071e-08 | 2.071e-07 | 0.00057096 | 10.86255 | 10.86255 |
| hot sg13_lv_pmos | 6.115e-09 | 7.331e-07 | 0.00056931 | 2.906537 | 2.906537 |
| hot sg13_hv_nmos | 4.676e-09 | 6.515e-07 | 0.00056608 | 15.5204 | 15.5204 |
| hot sg13_hv_pmos | 8.268e-09 | 2.877e-07 | 0.0014302 | 6.438709 | 6.438709 |

[Full capacitance matrices and spectra](results.json). These results apply
to the linearized library only. The nonlinear QS library has separate limits.
