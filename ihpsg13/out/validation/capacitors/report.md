# Capacitor validation: LTspice library vs ngspice PDK

PDK commit `e73adb4045731ddec21634146d536380057f6a26`. Reference: ngspice-47, PDK `cornerCAP.lib` (MOM: PDK OSDI).

## Worst case against targets

| metric | worst | target | pass |
|---|---|---|---|
| y | 9.88e-09 | 1e-06 | yes |
| dc_abs | 4.10e-19 | 1e-18 | yes |
| dc_model | 4.38e-19 | 1e-18 | yes |
| noise | 7.02e-07 | 1e-06 | yes |
| dc_e_c1 | 1.78e-16 | 1e-18 | named exception |

DC: current at 1 V. `dc_model` is LTspice against the analytic value (GLEAK*m*V for MOM, else 0); `dc_abs` is LTspice against ngspice.

## Named exceptions

- `dc_e_c1`: E-C1: ngspice-47 with the PDK's cap_cmomi OSDI object conducts GLEAK*V + 8.89e-17 S*V at DC (linear in V, scales with m, independent of gmin: measured at gmin 1e-12/1e-15/1e-18 and 1/2 V). The Verilog-A source's only DC path is GLEAK = 1e-12 S (PLUS-SUB, MINUS-SUB); the LTspice port follows the source (`dc_model`). 8.9e-17 A is 8.9e-5 of the 1 pA anchor current.

## All runs

| case | corner | T | y | dc_abs | dc_model | noise | dc_e_c1 |
|---|---|---|---|---|---|---|---|
| cmim | typ | -40 | 3.0e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim | typ | 27 | 3.1e-09 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim | typ | 125 | 3.1e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim | bcs | -40 | 2.0e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim | bcs | 27 | 2.0e-09 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim | bcs | 125 | 2.0e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim | wcs | -40 | 1.3e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim | wcs | 27 | 1.4e-09 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim | wcs | 125 | 1.4e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_20x10 | typ | -40 | 3.8e-10 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_20x10 | typ | 27 | 4.6e-10 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim_20x10 | typ | 125 | 5.8e-10 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_20x10 | bcs | -40 | 6.8e-10 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_20x10 | bcs | 27 | 7.3e-10 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim_20x10 | bcs | 125 | 8.0e-10 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_20x10 | wcs | -40 | 8.4e-10 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_20x10 | wcs | 27 | 8.0e-10 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim_20x10 | wcs | 125 | 7.2e-10 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_m3 | typ | -40 | 6.5e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_m3 | typ | 27 | 6.4e-09 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim_m3 | typ | 125 | 6.4e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_m3 | bcs | -40 | 9.9e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_m3 | bcs | 27 | 9.9e-09 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim_m3 | bcs | 125 | 9.9e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_m3 | wcs | -40 | 3.4e-09 | 0.0e+00 | 0.0e+00 |  |  |
| cmim_m3 | wcs | 27 | 3.4e-09 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| cmim_m3 | wcs | 125 | 3.4e-09 | 0.0e+00 | 0.0e+00 |  |  |
| rfcmim | typ | -40 | 7.4e-10 | 0.0e+00 | 0.0e+00 |  |  |
| rfcmim | typ | 27 | 4.1e-10 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| rfcmim | typ | 125 | 2.1e-09 | 0.0e+00 | 0.0e+00 |  |  |
| rfcmim | bcs | -40 | 1.4e-09 | 0.0e+00 | 0.0e+00 |  |  |
| rfcmim | bcs | 27 | 4.8e-10 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| rfcmim | bcs | 125 | 1.5e-09 | 0.0e+00 | 0.0e+00 |  |  |
| rfcmim | wcs | -40 | 1.3e-09 | 0.0e+00 | 0.0e+00 |  |  |
| rfcmim | wcs | 27 | 1.5e-09 | 0.0e+00 | 0.0e+00 | 7.0e-07 |  |
| rfcmim | wcs | 125 | 1.5e-09 | 0.0e+00 | 0.0e+00 |  |  |
| rfcmim_20x15 | typ | -40 | 4.4e-10 | 4.1e-19 | 4.1e-19 |  |  |
| rfcmim_20x15 | typ | 27 | 3.4e-10 | 4.1e-19 | 4.1e-19 | 7.0e-07 |  |
| rfcmim_20x15 | typ | 125 | 3.5e-10 | 4.1e-19 | 4.1e-19 |  |  |
| rfcmim_20x15 | bcs | -40 | 3.5e-10 | 4.1e-19 | 4.1e-19 |  |  |
| rfcmim_20x15 | bcs | 27 | 3.4e-10 | 4.1e-19 | 4.1e-19 | 7.0e-07 |  |
| rfcmim_20x15 | bcs | 125 | 1.0e-10 | 4.1e-19 | 4.1e-19 |  |  |
| rfcmim_20x15 | wcs | -40 | 1.4e-10 | 4.1e-19 | 4.1e-19 |  |  |
| rfcmim_20x15 | wcs | 27 | 1.3e-10 | 4.1e-19 | 4.1e-19 | 7.0e-07 |  |
| rfcmim_20x15 | wcs | 125 | 1.4e-10 | 4.1e-19 | 4.1e-19 |  |  |
| cparasitic | typ | -40 | 1.9e-15 | 9.4e-25 | 9.4e-25 |  |  |
| cparasitic | typ | 27 | 1.9e-15 | 1.0e-24 | 1.0e-24 | 7.0e-07 |  |
| cparasitic | typ | 125 | 1.9e-15 | 1.1e-24 | 1.1e-24 |  |  |
| cparasitic | bcs | -40 | 1.9e-15 | 8.4e-25 | 8.4e-25 |  |  |
| cparasitic | bcs | 27 | 2.0e-15 | 9.0e-25 | 9.0e-25 | 7.0e-07 |  |
| cparasitic | bcs | 125 | 1.8e-15 | 1.0e-24 | 1.0e-24 |  |  |
| cparasitic | wcs | -40 | 1.7e-15 | 1.0e-24 | 1.0e-24 |  |  |
| cparasitic | wcs | 27 | 1.8e-15 | 1.1e-24 | 1.1e-24 | 7.0e-07 |  |
| cparasitic | wcs | 125 | 1.7e-15 | 1.2e-24 | 1.2e-24 |  |  |
| cmomi | typ | -40 | 6.6e-09 |  | 4.4e-19 |  | 8.9e-17 |
| cmomi | typ | 27 | 6.6e-09 |  | 4.4e-19 | 7.0e-07 | 8.9e-17 |
| cmomi | typ | 125 | 6.6e-09 |  | 4.4e-19 |  | 8.9e-17 |
| cmomi | bcs | -40 | 6.6e-09 |  | 4.4e-19 |  | 8.9e-17 |
| cmomi | bcs | 27 | 6.6e-09 |  | 4.4e-19 | 7.0e-07 | 8.9e-17 |
| cmomi | bcs | 125 | 6.6e-09 |  | 4.4e-19 |  | 8.9e-17 |
| cmomi | wcs | -40 | 6.6e-09 |  | 4.4e-19 |  | 8.9e-17 |
| cmomi | wcs | 27 | 6.6e-09 |  | 4.4e-19 | 7.0e-07 | 8.9e-17 |
| cmomi | wcs | 125 | 6.6e-09 |  | 4.4e-19 |  | 8.9e-17 |
| cmomi_same_m2 | typ | -40 | 3.8e-10 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_same_m2 | typ | 27 | 3.8e-10 |  | 4.0e-21 | 7.0e-07 | 8.9e-17 |
| cmomi_same_m2 | typ | 125 | 3.8e-10 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_same_m2 | bcs | -40 | 3.8e-10 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_same_m2 | bcs | 27 | 3.8e-10 |  | 4.0e-21 | 7.0e-07 | 8.9e-17 |
| cmomi_same_m2 | bcs | 125 | 3.8e-10 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_same_m2 | wcs | -40 | 3.8e-10 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_same_m2 | wcs | 27 | 3.8e-10 |  | 4.0e-21 | 7.0e-07 | 8.9e-17 |
| cmomi_same_m2 | wcs | 125 | 3.8e-10 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_none_m3m4 | typ | -40 | 3.3e-09 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_none_m3m4 | typ | 27 | 3.3e-09 |  | 4.0e-21 | 7.0e-07 | 8.9e-17 |
| cmomi_none_m3m4 | typ | 125 | 3.3e-09 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_none_m3m4 | bcs | -40 | 3.3e-09 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_none_m3m4 | bcs | 27 | 3.3e-09 |  | 4.0e-21 | 7.0e-07 | 8.9e-17 |
| cmomi_none_m3m4 | bcs | 125 | 3.3e-09 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_none_m3m4 | wcs | -40 | 3.3e-09 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_none_m3m4 | wcs | 27 | 3.3e-09 |  | 4.0e-21 | 7.0e-07 | 8.9e-17 |
| cmomi_none_m3m4 | wcs | 125 | 3.3e-09 |  | 4.0e-21 |  | 8.9e-17 |
| cmomi_dbl_long | typ | -40 | 5.6e-11 |  | 4.0e-21 |  | 2.2e-17 |
| cmomi_dbl_long | typ | 27 | 5.6e-11 |  | 4.0e-21 | 7.0e-07 | 2.2e-17 |
| cmomi_dbl_long | typ | 125 | 5.6e-11 |  | 4.0e-21 |  | 2.2e-17 |
| cmomi_dbl_long | bcs | -40 | 5.6e-11 |  | 4.0e-21 |  | 2.2e-17 |
| cmomi_dbl_long | bcs | 27 | 5.6e-11 |  | 4.0e-21 | 7.0e-07 | 2.2e-17 |
| cmomi_dbl_long | bcs | 125 | 5.6e-11 |  | 4.0e-21 |  | 2.2e-17 |
| cmomi_dbl_long | wcs | -40 | 5.6e-11 |  | 4.0e-21 |  | 2.2e-17 |
| cmomi_dbl_long | wcs | 27 | 5.6e-11 |  | 4.0e-21 | 7.0e-07 | 2.2e-17 |
| cmomi_dbl_long | wcs | 125 | 5.6e-11 |  | 4.0e-21 |  | 2.2e-17 |
| cmomi_m2x | typ | -40 | 6.0e-10 |  | 8.0e-21 |  | 1.8e-16 |
| cmomi_m2x | typ | 27 | 6.0e-10 |  | 8.0e-21 | 7.0e-07 | 1.8e-16 |
| cmomi_m2x | typ | 125 | 6.0e-10 |  | 8.0e-21 |  | 1.8e-16 |
| cmomi_m2x | bcs | -40 | 6.0e-10 |  | 8.0e-21 |  | 1.8e-16 |
| cmomi_m2x | bcs | 27 | 6.0e-10 |  | 8.0e-21 | 7.0e-07 | 1.8e-16 |
| cmomi_m2x | bcs | 125 | 6.0e-10 |  | 8.0e-21 |  | 1.8e-16 |
| cmomi_m2x | wcs | -40 | 6.0e-10 |  | 8.0e-21 |  | 1.8e-16 |
| cmomi_m2x | wcs | 27 | 6.0e-10 |  | 8.0e-21 | 7.0e-07 | 1.8e-16 |
| cmomi_m2x | wcs | 125 | 6.0e-10 |  | 8.0e-21 |  | 1.8e-16 |
| cmomf | typ | -40 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf | typ | 27 | 1.9e-15 | 4.0e-21 | 4.0e-21 | 7.0e-07 |  |
| cmomf | typ | 125 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf | bcs | -40 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf | bcs | 27 | 1.9e-15 | 4.0e-21 | 4.0e-21 | 7.0e-07 |  |
| cmomf | bcs | 125 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf | wcs | -40 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf | wcs | 27 | 1.9e-15 | 4.0e-21 | 4.0e-21 | 7.0e-07 |  |
| cmomf | wcs | 125 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf_m2m4 | typ | -40 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf_m2m4 | typ | 27 | 1.9e-15 | 4.0e-21 | 4.0e-21 | 7.0e-07 |  |
| cmomf_m2m4 | typ | 125 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf_m2m4 | bcs | -40 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf_m2m4 | bcs | 27 | 1.9e-15 | 4.0e-21 | 4.0e-21 | 7.0e-07 |  |
| cmomf_m2m4 | bcs | 125 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf_m2m4 | wcs | -40 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
| cmomf_m2m4 | wcs | 27 | 1.9e-15 | 4.0e-21 | 4.0e-21 | 7.0e-07 |  |
| cmomf_m2m4 | wcs | 125 | 1.9e-15 | 4.0e-21 | 4.0e-21 |  |  |
