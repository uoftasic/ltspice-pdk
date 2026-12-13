# Varactor well-current control

Default dimensions, TT, 27 C. The first column uses the unmodified PDK. For the second,
a temporary ngspice wrapper reads W and bn directly in the behavioral resistor expression.
This removes two open-ended 100 microohm probes. The pinned source and production library stay unchanged.
The [original comparison](report.md) remains the acceptance test. Errors use the same definitions.
The last column reconstructs the original reference's driven current from the negative sum
of all other terminal currents by Kirchhoff's current law. LTspice values stay unchanged.
This diagnostic tests whether the disagreement is concentrated in the driven terminal.

| Metric | Original | Direct sensing | Reference by current balance |
| --- | ---: | ---: | ---: |
| dc | 0.005888 | 0.005294 | 3.398e-08 |
| dc_abs | 6.108e-11 | 5.138e-11 | 1.449e-15 |
| c | 1.41e-14 | 1.41e-14 | 1.543e-14 |
| q | 1.492e-06 | 1.492e-06 | 1.028e-09 |
| y | 1 | 0.3662 | 0.01282 |

At 5 V the absolute sum of the two DC terminal currents was 5.32e-11 A in the original, 5.14e-11 A with direct sensing and 1.45e-15 A in LTspice.

## Raw admittance by frequency band

Maximum normalized error across all 16 matrix entries and seven bias points,
from each lower limit through 100 GHz. Both simulators use the original measurements.
The target is 0.0001. These discrete samples do not define a continuous frequency limit.

| Lower limit (Hz) | Frequencies | Worst error |
| ---: | ---: | ---: |
| 0.001 | 71 | 1 |
| 1 | 56 | 0.998 |
| 1000 | 41 | 0.01588 |
| 100000 | 31 | 0.0001606 |
| 1e+06 | 26 | 6.326e-06 |
| 1e+09 | 11 | 1.309e-08 |
