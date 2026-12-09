# Capacitor validation: LTspice library vs ngspice PDK

PDK commit `e73adb4045731ddec21634146d536380057f6a26`. Reference: ngspice-47, PDK `cornerCAP.lib` (MOM: PDK OSDI).

## Worst case against targets

| metric | worst | target | pass |
|---|---|---|---|
| y | 6.00e-10 | 1e-06 | yes |
| dc_abs | 0.00e+00 | 1e-18 | yes |
| dc_model | 7.99e-21 | 1e-18 | yes |
| noise | 6.96e-07 | 1e-06 | yes |
| dc_e_c1 | 1.78e-16 | 1e-18 | named exception |

DC: current at 1 V. `dc_model` is LTspice against the analytic value (GLEAK*m*V for MOM, else 0); `dc_abs` is LTspice against ngspice.

## Named exceptions

- `dc_e_c1`: E-C1: ngspice-47 with the PDK's cap_cmomi OSDI object conducts GLEAK*V + 8.89e-17 S*V at DC (linear in V, scales with m, independent of gmin: measured at gmin 1e-12/1e-15/1e-18 and 1/2 V). The Verilog-A source's only DC path is GLEAK = 1e-12 S (PLUS-SUB, MINUS-SUB); the LTspice port follows the source (`dc_model`). 8.9e-17 A is 8.9e-5 of the 1 pA anchor current.

## All runs

| case | corner | T | y | dc_abs | dc_model | noise | dc_e_c1 |
|---|---|---|---|---|---|---|---|
| cmomi_m2x | typ | 27 | 6.0e-10 |  | 8.0e-21 | 7.0e-07 | 1.8e-16 |
