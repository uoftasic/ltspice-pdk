# MOS capacitor fit against PSP

PDK commit `e73adb4045731ddec21634146d536380057f6a26`.

Train and holdout grids use different geometry and temperature points. Both include
`pre_layout=0` and `pre_layout=1` and span the nominal 3 V gate-voltage window.

| Device | Worst C(V) error | Worst Cmax/Cmin error | Worst leakage factor above 1 pA |
| --- | ---: | ---: | ---: |
| `sg13_moscap_n` | 0.509% | 0.141% | 1.071 |
| `sg13_moscap_p` | 1.954% | 0.486% | 1.059 |

The acceptance limits are 2% for capacitance and capacitance ratio, and a factor of 2 for leakage.

Devices meeting the held-out targets require LTspice verification before release.
Accepted on the PSP holdout grid: sg13_moscap_n, sg13_moscap_p.
