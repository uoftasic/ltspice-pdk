# Direct LTspice MOS sweeps against ngspice PSP

TT at 27 C. Each cell gives the maximum error in percent.

| Device | DC full scale | DC on | Ydg | Cgg | Drain noise density |
| --- | ---: | ---: | ---: | ---: | ---: |
| sg13_lv_nmos | 5.3665e-06 | 5.7899e-06 | 2.7043e-13 | 1.5543e-13 | 0.12032 |
| sg13_lv_pmos | 5.3349e-06 | 5.4367e-06 | 4.7745e-13 | 1.7764e-13 | 2.1069 |
| sg13_hv_nmos | 5.1728e-06 | 5.5174e-06 | 4.8176e-13 | 1.3323e-13 | 0.17371 |
| sg13_hv_pmos | 5.3986e-06 | 5.8973e-06 | 4.3325e-13 | 1.1102e-13 | 0.30465 |

Each device has six 101-point gate sweeps from zero to the supply at 50 mV and full drain bias (magnitudes).
Lengths increase from minimum by 0, 0.5 and 1 um, widths by 0, 1 and 2 um, and reverse body bias by 0, 0.1 and 0.2 V together.
Full scale uses the peak on each curve. On-current error is relative above 5% of that peak.
AC and noise use L = W = 1 um, bulk tied to source, full drain bias and 55%, 70% and 85% gate bias.
AC compares complex drain response and Cgg from Im(Ygg)/(2 pi f) at 51 frequencies from 1 MHz to 100 GHz.
Noise compares drain current amplitude spectral density at 41 frequencies from 10 Hz to 1 GHz.

- sg13_hv_nmos curve 2 was repeated with 1001 gate points after nonfinite currents. Every tenth point was compared.
- sg13_hv_pmos curve 5 was repeated with 1001 gate points after incorrect terminal bias. Every tenth point was compared.
- sg13_hv_pmos curve 6 was repeated with 1001 gate points after a timeout. Every tenth point was compared.
