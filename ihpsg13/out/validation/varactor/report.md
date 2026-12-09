# Varactor validation: LTspice library vs ngspice PDK

PDK commit `e73adb4045731ddec21634146d536380057f6a26`. Reference: ngspice-47, PDK `cornerMOShv.lib` (mosvar: PDK OSDI).

## Worst case against targets

| metric | worst | target | pass |
|---|---|---|---|
| dc | 5.89e-03 | 1e-04 | **no** |
| dc_abs | 6.11e-11 | 1e-14 | **no** |
| c | 1.41e-14 | 1e-04 | yes |
| q | 1.49e-06 | 1e-03 | yes |
| y | 1.01e+00 | 1e-04 | **no** |
| noise | 5.27e-02 | 1e-04 | **no** |

- `dc`: I(W), I(bn) for V(W) = -0.8..5 V with both gates tied to W; relative above 1e-10 A, absolute below (`dc_abs`).
- `c`: gate-1 capacitance from the imaginary part of Y11, 1 mHz - 100 GHz.
- `q`: gate-1 quality factor from the ratio of imaginary and real parts of Y11, 1 - 100 GHz.
- `y`: 4x4 admittance (G1, W, G2, bn) at V(G)-V(W) = -3, -1, -0.3, 0, 0.3, 1, 3 V, V(W) = 1 V, 1 mHz - 100 GHz; each entry relative to the largest of its column.
- `noise`: noise voltage at G1 through 1 kOhm at V(G)-V(W) = -1 and 0.3 V, 1 Hz - 100 GHz.

## Named exceptions

None.

## All runs

| case | corner | T | dc | dc_abs | c | q | y | noise |
|---|---|---|---|---|---|---|---|---|
| default | tt | 27 | 5.9e-03 | 6.1e-11 | 1.4e-14 | 1.5e-06 | 1.0e+00 | 5.3e-02 |
