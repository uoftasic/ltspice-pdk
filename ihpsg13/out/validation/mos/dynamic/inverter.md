# LV inverter switching

TT, 27 C, 1.5 V, 50 fF and 1 Gohm load. Both lengths are 0.13 um.
Widths are 1 um (n) and 2 um (p). Both input edges take 2 ns.
Delay uses the 0.75 V input and output crossings.

| Output edge | ngspice (ps) | LTspice (ps) | Difference (ps) |
| --- | ---: | ---: | ---: |
| Fall | 307.836 | 307.431 | -0.405 |
| Rise | 268.811 | 268.562 | -0.249 |

Maximum output mismatch on a 10 ps grid was 1.797 mV.
