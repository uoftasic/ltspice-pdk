# HBT DC thermal balance

LTspice isothermal VBIC sweeps at 2 K intervals from 0 to 80 K rise. At each collector current
the solver finds the rise equal to Rth times (Vce * Ic + Vbe * Ib). The substrate and emitter are grounded.
G2l and G2v use 1 to 10 uA base drive because the longer G2l reference sweep aborted at 21 uA.
CSV curves cover 1 uA to 3 mA per finger. Comparisons use ngspice selft=1 at TT in the overlapping range.
Voltage drive checks Ic at fixed Vbe. Current drive checks Vbe at the reference Ic, not fixed Ib.
Targets are 3% and 0.5 mV. This offline steady-state calculation excludes transient thermal response.

| Case | Voltage points | Worst Ic error (%) | Current points | Worst Vbe error (mV) |
| --- | ---: | ---: | ---: | ---: |
| [npn13G2_nx1_T27_V1](npn13G2_nx1_T27_V1.csv) | 215 | 0.005608 | 15 | 0.000997 |
| [npn13G2_nx1_T27_V1.6](npn13G2_nx1_T27_V1.6.csv) | 215 | 0.005983 | 17 | 0.001095 |
| [npn13G2_nx1_T125_V1.6](npn13G2_nx1_T125_V1.6.csv) | 221 | 2.634 | 29 | 2.473 |
| [npn13G2_nx10_T27_V1](npn13G2_nx10_T27_V1.csv) | 215 | 0.005537 | 16 | 0.0007687 |
| [npn13G2_nx10_T27_V1.6](npn13G2_nx10_T27_V1.6.csv) | 215 | 0.005922 | 19 | 0.0008058 |
| [npn13G2_nx10_T125_V1.6](npn13G2_nx10_T125_V1.6.csv) | 210 | 3.712 | 31 | 3.141 |
| [npn13G2l_nx1_T27_V1](npn13G2l_nx1_T27_V1.csv) | 231 | 0.005814 | 18 | 0.001119 |
| [npn13G2l_nx1_T27_V1.6](npn13G2l_nx1_T27_V1.6.csv) | 226 | 0.006245 | 18 | 0.0009407 |
| [npn13G2l_nx1_T125_V1.6](npn13G2l_nx1_T125_V1.6.csv) | 150 | 1.868 | 37 | 0.926 |
| [npn13G2v_nx1_T27_V1](npn13G2v_nx1_T27_V1.csv) | 231 | 0.006029 | 37 | 0.003266 |
| [npn13G2v_nx1_T27_V1.6](npn13G2v_nx1_T27_V1.6.csv) | 231 | 0.01219 | 37 | 0.009578 |
| [npn13G2v_nx1_T125_V1.6](npn13G2v_nx1_T125_V1.6.csv) | 174 | 1.311 | 37 | 0.7903 |
