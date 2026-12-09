# Resistor validation: LTspice library vs ngspice PDK

PDK commit `e73adb4045731ddec21634146d536380057f6a26`. Reference: ngspice-47, PDK `cornerRES.lib` (rsil/rhigh/rppd: PDK R3-CMC OSDI; ngspice deck defines `.param res_rpara=1`, which the PDK leaves undefined).

## Worst case against targets

| metric | worst | target | pass |
|---|---|---|---|
| dc | 5.86e-08 | 1e-05 | yes |
| dc_abs | 6.10e-17 | 1e-14 | yes |
| y | 8.71e-13 | 1e-05 | yes |
| noise_th | 6.78e-07 | 1e-05 | yes |
| noise_db | 2.36e-05 | 5e-01 | yes |

- `dc`: I(V) of terminal 1 and of bn, V(1,2) = -2..2 V in 0.1 V steps, bn at 0 V and 1 V; relative where the reference exceeds 1e-10 A, else absolute (`dc_abs`).
- `y`: full terminal admittance matrix at V(1,2) = 1 V, 1 kHz - 100 GHz; error of each entry relative to the largest entry of its column.
- `noise_th`: noise voltage at terminal 1 (current-source drive, 0 A), 1 Hz - 10 GHz, relative.
- `noise_db`: the same with a DC bias current (rsil 10 mA, rppd 1 mA, rhigh 100 uA): thermal + 1/f, worst |dB|.

## Named exceptions

None.

## All runs

| case | corner | T | dc | dc_abs | y | noise_th | noise_db |
|---|---|---|---|---|---|---|---|
| rsil | typ | -40 | 3.8e-08 | 3.2e-17 | 1.8e-14 |  |  |
| rsil | typ | 27 | 5.3e-08 | 2.6e-17 | 1.8e-14 | 9.5e-08 | 2.2e-05 |
| rsil | typ | 125 | 4.3e-08 | 2.0e-17 | 1.7e-14 |  |  |
| rsil | bcs | -40 | 4.9e-08 | 3.4e-17 | 5.8e-13 |  |  |
| rsil | bcs | 27 | 5.2e-08 | 2.7e-17 | 5.8e-13 | 4.4e-08 | 2.2e-05 |
| rsil | bcs | 125 | 5.7e-08 | 2.1e-17 | 5.8e-13 |  |  |
| rsil | wcs | -40 | 4.9e-08 | 3.1e-17 | 4.3e-13 |  |  |
| rsil | wcs | 27 | 5.4e-08 | 2.4e-17 | 2.0e-14 | 6.2e-08 | 2.2e-05 |
| rsil | wcs | 125 | 5.8e-08 | 1.9e-17 | 2.0e-14 |  |  |
| rsil_2x10 | typ | -40 | 4.9e-08 | 2.0e-17 | 5.9e-14 |  |  |
| rsil_2x10 | typ | 27 | 5.4e-08 | 1.6e-17 | 5.6e-14 | 8.7e-08 | 2.2e-05 |
| rsil_2x10 | typ | 125 | 4.7e-08 | 1.2e-17 | 5.6e-14 |  |  |
| rsil_2x10 | bcs | -40 | 5.4e-08 | 2.4e-17 | 5.5e-14 |  |  |
| rsil_2x10 | bcs | 27 | 5.1e-08 | 1.9e-17 | 5.5e-14 | 1.0e-07 | 2.2e-05 |
| rsil_2x10 | bcs | 125 | 5.5e-08 | 1.4e-17 | 5.6e-14 |  |  |
| rsil_2x10 | wcs | -40 | 5.4e-08 | 1.8e-17 | 5.7e-14 |  |  |
| rsil_2x10 | wcs | 27 | 4.8e-08 | 1.4e-17 | 5.7e-14 | 1.0e-07 | 2.2e-05 |
| rsil_2x10 | wcs | 125 | 4.1e-08 | 1.1e-17 | 5.7e-14 |  |  |
| rsil_m2 | typ | -40 | 5.4e-08 | 5.4e-17 | 1.1e-13 |  |  |
| rsil_m2 | typ | 27 | 4.0e-08 | 4.3e-17 | 3.1e-14 | 1.1e-07 | 2.1e-05 |
| rsil_m2 | typ | 125 | 4.2e-08 | 3.3e-17 | 1.1e-13 |  |  |
| rsil_m2 | bcs | -40 | 4.8e-08 | 6.1e-17 | 5.4e-14 |  |  |
| rsil_m2 | bcs | 27 | 5.6e-08 | 4.8e-17 | 6.5e-14 | 1.1e-07 | 2.1e-05 |
| rsil_m2 | bcs | 125 | 5.6e-08 | 3.7e-17 | 5.5e-14 |  |  |
| rsil_m2 | wcs | -40 | 5.1e-08 | 4.8e-17 | 5.1e-14 |  |  |
| rsil_m2 | wcs | 27 | 5.5e-08 | 3.8e-17 | 5.1e-14 | 1.2e-07 | 2.1e-05 |
| rsil_m2 | wcs | 125 | 4.2e-08 | 2.9e-17 | 5.2e-14 |  |  |
| rsil_trise | typ | -40 | 5.9e-08 | 2.5e-17 | 1.2e-13 |  |  |
| rsil_trise | typ | 27 | 5.4e-08 | 2.0e-17 | 4.4e-14 | 9.2e-08 | 2.2e-05 |
| rsil_trise | typ | 125 | 4.5e-08 | 1.6e-17 | 1.2e-13 |  |  |
| rsil_trise | bcs | -40 | 5.1e-08 | 2.8e-17 | 7.3e-14 |  |  |
| rsil_trise | bcs | 27 | 5.5e-08 | 2.3e-17 | 6.0e-14 | 1.1e-07 | 2.2e-05 |
| rsil_trise | bcs | 125 | 4.8e-08 | 1.8e-17 | 4.2e-14 |  |  |
| rsil_trise | wcs | -40 | 5.3e-08 | 2.2e-17 | 9.6e-14 |  |  |
| rsil_trise | wcs | 27 | 5.2e-08 | 1.8e-17 | 5.9e-14 | 1.0e-07 | 2.2e-05 |
| rsil_trise | wcs | 125 | 5.2e-08 | 1.4e-17 | 5.9e-14 |  |  |
| rsil_et | typ | -40 | 4.7e-08 | 1.8e-17 | 4.5e-14 |  |  |
| rsil_et | typ | 27 | 4.6e-08 | 1.4e-17 | 7.5e-14 | 7.9e-08 | 2.2e-05 |
| rsil_et | typ | 125 | 5.7e-08 | 1.1e-17 | 3.8e-14 |  |  |
| rsil_et | bcs | -40 | 5.5e-08 | 2.0e-17 | 7.7e-14 |  |  |
| rsil_et | bcs | 27 | 5.2e-08 | 1.6e-17 | 7.7e-14 | 1.0e-07 | 2.2e-05 |
| rsil_et | bcs | 125 | 4.7e-08 | 1.2e-17 | 7.7e-14 |  |  |
| rsil_et | wcs | -40 | 5.8e-08 | 1.6e-17 | 1.2e-13 |  |  |
| rsil_et | wcs | 27 | 4.5e-08 | 1.2e-17 | 1.2e-13 | 1.0e-07 | 2.2e-05 |
| rsil_et | wcs | 125 | 4.5e-08 | 9.5e-18 | 1.2e-13 |  |  |
| rhigh | typ | -40 | 5.1e-08 | 1.7e-19 | 2.4e-13 |  |  |
| rhigh | typ | 27 | 4.0e-08 | 2.0e-19 | 2.4e-13 | 1.0e-07 | 2.2e-05 |
| rhigh | typ | 125 | 4.0e-08 | 2.5e-19 | 2.0e-13 |  |  |
| rhigh | bcs | -40 | 5.2e-08 | 2.2e-19 | 1.9e-13 |  |  |
| rhigh | bcs | 27 | 5.1e-08 | 2.5e-19 | 2.4e-13 | 1.1e-07 | 2.2e-05 |
| rhigh | bcs | 125 | 5.8e-08 | 3.2e-19 | 2.4e-13 |  |  |
| rhigh | wcs | -40 | 4.8e-08 | 1.4e-19 | 2.6e-13 |  |  |
| rhigh | wcs | 27 | 5.3e-08 | 1.6e-19 | 2.6e-13 | 1.2e-07 | 2.2e-05 |
| rhigh | wcs | 125 | 5.4e-08 | 2.1e-19 | 2.6e-13 |  |  |
| rhigh_b2 | typ | -40 | 5.6e-08 | 2.2e-20 | 2.2e-13 |  |  |
| rhigh_b2 | typ | 27 | 5.4e-08 | 2.6e-20 | 2.2e-13 | 1.1e-07 | 2.2e-05 |
| rhigh_b2 | typ | 125 | 4.5e-08 | 3.2e-20 | 2.2e-13 |  |  |
| rhigh_b2 | bcs | -40 | 5.7e-08 | 2.7e-20 | 2.2e-13 |  |  |
| rhigh_b2 | bcs | 27 | 4.2e-08 | 3.1e-20 | 2.2e-13 | 1.2e-07 | 2.2e-05 |
| rhigh_b2 | bcs | 125 | 5.5e-08 | 3.9e-20 | 2.2e-13 |  |  |
| rhigh_b2 | wcs | -40 | 5.4e-08 | 1.8e-20 | 2.2e-13 |  |  |
| rhigh_b2 | wcs | 27 | 4.4e-08 | 2.1e-20 | 2.2e-13 | 1.1e-07 | 2.2e-05 |
| rhigh_b2 | wcs | 125 | 5.2e-08 | 2.7e-20 | 2.2e-13 |  |  |
| rhigh_m3 | typ | -40 | 5.4e-08 | 2.6e-19 | 1.4e-13 |  |  |
| rhigh_m3 | typ | 27 | 3.7e-08 | 3.1e-19 | 1.2e-13 | 1.1e-07 | 2.1e-05 |
| rhigh_m3 | typ | 125 | 5.3e-08 | 3.9e-19 | 1.4e-13 |  |  |
| rhigh_m3 | bcs | -40 | 4.4e-08 | 3.3e-19 | 1.4e-13 |  |  |
| rhigh_m3 | bcs | 27 | 4.4e-08 | 3.9e-19 | 1.4e-13 | 1.1e-07 | 2.1e-05 |
| rhigh_m3 | bcs | 125 | 5.5e-08 | 4.9e-19 | 1.2e-13 |  |  |
| rhigh_m3 | wcs | -40 | 5.4e-08 | 2.1e-19 | 1.2e-13 |  |  |
| rhigh_m3 | wcs | 27 | 4.8e-08 | 2.5e-19 | 1.4e-13 | 1.0e-07 | 2.1e-05 |
| rhigh_m3 | wcs | 125 | 5.3e-08 | 3.1e-19 | 1.4e-13 |  |  |
| rhigh_et | typ | -40 | 4.9e-08 | 1.8e-19 | 2.1e-13 |  |  |
| rhigh_et | typ | 27 | 5.3e-08 | 2.1e-19 | 2.2e-13 | 1.0e-07 | 2.2e-05 |
| rhigh_et | typ | 125 | 4.5e-08 | 2.7e-19 | 2.1e-13 |  |  |
| rhigh_et | bcs | -40 | 5.2e-08 | 2.2e-19 | 2.1e-13 |  |  |
| rhigh_et | bcs | 27 | 5.0e-08 | 2.6e-19 | 2.0e-13 | 1.0e-07 | 2.2e-05 |
| rhigh_et | bcs | 125 | 5.5e-08 | 3.2e-19 | 2.0e-13 |  |  |
| rhigh_et | wcs | -40 | 5.0e-08 | 1.5e-19 | 2.1e-13 |  |  |
| rhigh_et | wcs | 27 | 4.8e-08 | 1.8e-19 | 2.6e-13 | 1.3e-07 | 2.2e-05 |
| rhigh_et | wcs | 125 | 4.7e-08 | 2.3e-19 | 2.1e-13 |  |  |
| rppd | typ | -40 | 5.5e-08 | 1.6e-18 | 8.7e-13 |  |  |
| rppd | typ | 27 | 5.7e-08 | 1.6e-18 | 1.0e-13 | 8.5e-08 | 2.3e-05 |
| rppd | typ | 125 | 5.3e-08 | 1.6e-18 | 1.1e-13 |  |  |
| rppd | bcs | -40 | 5.5e-08 | 1.7e-18 | 4.7e-13 |  |  |
| rppd | bcs | 27 | 5.0e-08 | 1.8e-18 | 9.8e-14 | 1.2e-07 | 2.4e-05 |
| rppd | bcs | 125 | 4.5e-08 | 1.8e-18 | 1.0e-13 |  |  |
| rppd | wcs | -40 | 5.0e-08 | 1.4e-18 | 1.1e-13 |  |  |
| rppd | wcs | 27 | 5.2e-08 | 1.4e-18 | 4.2e-13 | 1.1e-07 | 2.4e-05 |
| rppd | wcs | 125 | 4.9e-08 | 1.5e-18 | 4.0e-13 |  |  |
| rppd_b1 | typ | -40 | 4.5e-08 | 6.0e-20 | 1.6e-13 |  |  |
| rppd_b1 | typ | 27 | 5.3e-08 | 5.9e-20 | 1.6e-13 | 1.0e-07 | 2.3e-05 |
| rppd_b1 | typ | 125 | 5.1e-08 | 5.8e-20 | 1.6e-13 |  |  |
| rppd_b1 | bcs | -40 | 5.4e-08 | 6.9e-20 | 1.6e-13 |  |  |
| rppd_b1 | bcs | 27 | 5.1e-08 | 6.8e-20 | 1.6e-13 | 1.1e-07 | 2.3e-05 |
| rppd_b1 | bcs | 125 | 5.5e-08 | 6.7e-20 | 1.6e-13 |  |  |
| rppd_b1 | wcs | -40 | 5.4e-08 | 5.3e-20 | 1.6e-13 |  |  |
| rppd_b1 | wcs | 27 | 5.4e-08 | 5.3e-20 | 1.6e-13 | 1.0e-07 | 2.4e-05 |
| rppd_b1 | wcs | 125 | 5.5e-08 | 5.2e-20 | 1.6e-13 |  |  |
| rppd_et_trise | typ | -40 | 5.5e-08 | 2.9e-19 | 1.5e-13 |  |  |
| rppd_et_trise | typ | 27 | 5.1e-08 | 2.9e-19 | 1.5e-13 | 1.1e-07 | 2.4e-05 |
| rppd_et_trise | typ | 125 | 5.0e-08 | 2.9e-19 | 1.5e-13 |  |  |
| rppd_et_trise | bcs | -40 | 5.4e-08 | 3.4e-19 | 1.5e-13 |  |  |
| rppd_et_trise | bcs | 27 | 5.0e-08 | 3.4e-19 | 1.5e-13 | 1.1e-07 | 2.4e-05 |
| rppd_et_trise | bcs | 125 | 5.0e-08 | 3.3e-19 | 1.5e-13 |  |  |
| rppd_et_trise | wcs | -40 | 5.0e-08 | 2.5e-19 | 1.5e-13 |  |  |
| rppd_et_trise | wcs | 27 | 4.5e-08 | 2.5e-19 | 1.5e-13 | 9.6e-08 | 2.4e-05 |
| rppd_et_trise | wcs | 125 | 4.9e-08 | 2.5e-19 | 1.5e-13 |  |  |
| ptap1 | typ | -40 | 5.1e-08 | 4.3e-18 | 0.0e+00 |  |  |
| ptap1 | typ | 27 | 5.1e-08 | 4.3e-18 | 0.0e+00 | 6.5e-07 |  |
| ptap1 | typ | 125 | 5.1e-08 | 4.3e-18 | 0.0e+00 |  |  |
| ptap1 | bcs | -40 | 5.1e-08 | 4.3e-18 | 0.0e+00 |  |  |
| ptap1 | bcs | 27 | 5.1e-08 | 4.3e-18 | 0.0e+00 | 6.5e-07 |  |
| ptap1 | bcs | 125 | 5.1e-08 | 4.3e-18 | 0.0e+00 |  |  |
| ptap1 | wcs | -40 | 5.1e-08 | 4.3e-18 | 0.0e+00 |  |  |
| ptap1 | wcs | 27 | 5.1e-08 | 4.3e-18 | 0.0e+00 | 6.5e-07 |  |
| ptap1 | wcs | 125 | 5.1e-08 | 4.3e-18 | 0.0e+00 |  |  |
| ntap1 | typ | -40 | 4.5e-08 | 2.4e-18 | 0.0e+00 |  |  |
| ntap1 | typ | 27 | 4.5e-08 | 2.4e-18 | 0.0e+00 | 6.8e-07 |  |
| ntap1 | typ | 125 | 4.5e-08 | 2.4e-18 | 0.0e+00 |  |  |
| ntap1 | bcs | -40 | 4.5e-08 | 2.4e-18 | 0.0e+00 |  |  |
| ntap1 | bcs | 27 | 4.5e-08 | 2.4e-18 | 0.0e+00 | 6.8e-07 |  |
| ntap1 | bcs | 125 | 4.5e-08 | 2.4e-18 | 0.0e+00 |  |  |
| ntap1 | wcs | -40 | 4.5e-08 | 2.4e-18 | 0.0e+00 |  |  |
| ntap1 | wcs | 27 | 4.5e-08 | 2.4e-18 | 0.0e+00 | 6.8e-07 |  |
| ntap1 | wcs | 125 | 4.5e-08 | 2.4e-18 | 0.0e+00 |  |  |
| rparasitic | typ | -40 | 4.5e-08 | 7.9e-18 | 1.4e-16 |  |  |
| rparasitic | typ | 27 | 5.4e-08 | 6.4e-18 | 0.0e+00 | 6.5e-07 |  |
| rparasitic | typ | 125 | 4.9e-08 | 4.9e-18 | 0.0e+00 |  |  |
| rparasitic | bcs | -40 | 4.5e-08 | 7.9e-18 | 1.4e-16 |  |  |
| rparasitic | bcs | 27 | 5.4e-08 | 6.4e-18 | 0.0e+00 | 6.5e-07 |  |
| rparasitic | bcs | 125 | 4.9e-08 | 4.9e-18 | 0.0e+00 |  |  |
| rparasitic | wcs | -40 | 4.5e-08 | 7.9e-18 | 1.4e-16 |  |  |
| rparasitic | wcs | 27 | 5.4e-08 | 6.4e-18 | 0.0e+00 | 6.5e-07 |  |
| rparasitic | wcs | 125 | 4.9e-08 | 4.9e-18 | 0.0e+00 |  |  |
