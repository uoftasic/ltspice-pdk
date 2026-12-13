# Direct MOS convergence checks

TT, 27 C. Each previously problematic HV curve ran separately, with 101 points at 33 mV increments.
The [earlier grouped sweep](../report.md) needed 1001-point retries. Each new run checks actual gate,
drain and body biases and compares all currents to the corresponding ngspice PSP sweep.
Time is the elapsed time from each LTspice log on this machine. Other workloads can affect it.

| Device | Curve | Seconds | Worst current error (% full scale) |
| --- | ---: | ---: | ---: |
| sg13_hv_nmos | 2 | 18.84 | 3.7234e-06 |
| sg13_hv_pmos | 5 | 21.57 | 3.3772e-06 |
| sg13_hv_pmos | 6 | 23.22 | 4.6693e-06 |

## Loaded LV inverter

The [direct example](../../../../examples/mos_switching.cir) uses the original 1 Gohm and 50 fF load,
2 ns input edges, Gear integration, 10 ps maximum step and the initial high output.
The initial Newton solve succeeded directly.
The maximum difference over 901 samples was 0.6302 mV.

| Edge | PSP delay (ps) | LTspice delay (ps) |
| --- | ---: | ---: |
| Fall | 307.836 | 307.691 |
| Rise | 268.811 | 268.656 |

## Small-signal regression

TT, 27 C, L = W = 1 um, full drain bias, 70% gate bias. Worst errors in percent against ngspice.
51 AC points from 1 MHz to 100 GHz and 41 noise points from 10 Hz to 1 GHz per device.

| Device | Ydg | Cgg | Drain noise amplitude |
| --- | ---: | ---: | ---: |
| sg13_lv_nmos | 2.0103e-13 | 1.5543e-13 | 0.082051 |
| sg13_lv_pmos | 4.4418e-13 | 1.5543e-13 | 1.1105 |
| sg13_hv_nmos | 4.8176e-13 | 1.3323e-13 | 0.085601 |
| sg13_hv_pmos | 3.3417e-13 | 8.8818e-14 | 0.174 |
