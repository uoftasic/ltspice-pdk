# Shared MOS process draws

Seed 13, two fixed draws from mos_tt_stat. The ngspice model receives the same sampled factors.
Checks use 1 x 1 um at 27 C, full drain bias and 70% gate bias. Currents are magnitudes.
This checks translation at fixed draws. It does not validate the distribution or local mismatch.

| Draw | Device | PSP (uA) | LTspice (uA) | Relative error (%) |
| ---: | --- | ---: | ---: | ---: |
| 0 | sg13_lv_nmos | 101.007 | 101.007 | 1.08e-07 |
| 0 | sg13_lv_pmos | 21.8711 | 21.8711 | 2.39e-06 |
| 0 | sg13_hv_nmos | 152.221 | 152.221 | 3.12e-06 |
| 0 | sg13_hv_pmos | 39.0738 | 39.0738 | 2.16e-08 |
| 1 | sg13_lv_nmos | 112.586 | 112.586 | 1.61e-06 |
| 1 | sg13_lv_pmos | 22.0531 | 22.0531 | 1.09e-06 |
| 1 | sg13_hv_nmos | 149.529 | 149.529 | 3.94e-06 |
| 1 | sg13_hv_pmos | 41.868 | 41.868 | 4.05e-06 |
