# Direct MOS corner checks against IHP PSP

Each row is one operating point and a 51-point AC sweep from 1 MHz to 100 GHz.
Drain bias is full supply and gate bias is 70% of supply, with polarity reversed for PMOS.
LV uses 1.5 V and HV uses 3.3 V. Width is total across fingers. Body bias is reverse bias.
Id is signed. Cgg is shown at 1 MHz. Errors are relative to ngspice, maximized across frequency
for complex drain response Ydg and Cgg from the imaginary gate admittance.
These are selected conditions. See the [TT sweeps](../direct/report.md) for noise and DC curves.

| Corner | Device | C | L/W (um) | Fingers | Body (V) | Id (uA) | Cgg (fF) | Id error (%) | Ydg error (%) | Cgg error (%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ss | sg13_lv_nmos | 125 | 0.13/0.6 | 2 | 0 | 122.67 | 0.89865 | 2.28e-06 | 2.01e-13 | 2.22e-14 |
| ss | sg13_lv_pmos | 125 | 0.13/0.6 | 2 | 0 | -70.083 | 0.73167 | 1.5e-06 | 2.65e-13 | 8.88e-14 |
| ss | sg13_hv_nmos | 125 | 0.45/1.2 | 2 | 0 | 258.97 | 2.5154 | 5.39e-06 | 2.95e-13 | 8.88e-14 |
| ss | sg13_hv_pmos | 125 | 0.4/1.2 | 2 | 0 | -108.92 | 1.9421 | 2.94e-06 | 3.46e-13 | 6.66e-14 |
| ff | sg13_lv_nmos | -40 | 0.13/0.15 | 1 | 0 | 86.427 | 0.28214 | 2.58e-06 | 1.49e-13 | 4.44e-14 |
| ff | sg13_lv_pmos | -40 | 0.13/0.15 | 1 | 0 | -45.594 | 0.21312 | 8.83e-07 | 1.87e-13 | 7.77e-14 |
| ff | sg13_hv_nmos | -40 | 0.45/0.3 | 1 | 0 | 131.5 | 0.76186 | 2.11e-06 | 3e-13 | 1.33e-13 |
| ff | sg13_hv_pmos | -40 | 0.4/0.3 | 1 | 0 | -54.9 | 0.58038 | 2.2e-06 | 4.72e-13 | 1.89e-13 |
| sf | sg13_lv_nmos | 27 | 0.63/0.9 | 2 | 0.1 | 115.58 | 5.5429 | 2.69e-07 | 2.15e-13 | 8.88e-14 |
| sf | sg13_lv_pmos | 27 | 0.63/0.9 | 2 | 0.1 | -32.781 | 5.2222 | 2.76e-06 | 3.56e-13 | 5.55e-14 |
| sf | sg13_hv_nmos | 27 | 0.95/1.8 | 2 | 0.1 | 261.86 | 6.9388 | 5.05e-06 | 5.48e-13 | 2.89e-13 |
| sf | sg13_hv_pmos | 27 | 0.9/1.8 | 2 | 0.1 | -84.776 | 6.1945 | 1.34e-07 | 3.03e-13 | 5.55e-14 |
| fs | sg13_lv_nmos | 27 | 0.63/0.9 | 2 | 0.1 | 140.45 | 5.6826 | 1.4e-06 | 3.66e-13 | 4.44e-14 |
| fs | sg13_lv_pmos | 27 | 0.63/0.9 | 2 | 0.1 | -27.795 | 5.0703 | 1.16e-06 | 2.68e-13 | 8.88e-14 |
| fs | sg13_hv_nmos | 27 | 0.95/1.8 | 2 | 0.1 | 295.61 | 7.1582 | 3.01e-06 | 2.75e-13 | 6.66e-14 |
| fs | sg13_hv_pmos | 27 | 0.9/1.8 | 2 | 0.1 | -74.655 | 5.9829 | 3.53e-06 | 2.49e-13 | 1.33e-13 |
