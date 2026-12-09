# Diode validation: LTspice vs ngspice

I–V -16.0..1.0 V at [-40, 27, 125] °C (forward: V>0, |I|>1 pA; reverse: −5<V<0, |I|>1 fA; breakdown: V≤−5 V, |I|>1 µA; bd onset: breakdown knee 1 nA–1 µA, where ngspice switches abruptly between its reverse and breakdown formulas while LTspice blends them); C–V at −5…−0.25 V from a -6.0→0 V ramp (C = ΔQ/ΔV per 0.25 V) at the same temperatures. Geometries (area µm², pj µm, m): [(100.0, 40.0, 1), (4.0, 8.0, 2)].

| diode | forward | reverse | breakdown | bd onset | C(V) | worst at (excl. onset) |
|---|---|---|---|---|---|---|
| diode_pd2nw_05v5 | 4.07e-05 | 4.10e-03 | 1.66e-03 | 1.93e+00 | 2.53e-04 | reverse tt 27°C a4_p8_m2 V=-0.18 ng=-8.214e-15 lt=-8.247e-15 |
| diode_pd2nw_05v5_hvt | 4.08e-05 | 4.10e-03 | 7.82e-04 | 6.64e-01 | 2.47e-04 | reverse tt 27°C a4_p8_m2 V=-0.17 ng=-8.649e-15 lt=-8.684e-15 |
| diode_pd2nw_05v5_lvt | 4.06e-05 | 4.19e-03 | 2.99e-04 | 2.89e-01 | 2.41e-04 | reverse tt 27°C a4_p8_m2 V=-0.18 ng=-1.578e-15 lt=-1.585e-15 |
| diode_pd2nw_11v0 | 4.16e-05 | 4.19e-03 | 3.60e-05 | 5.06e-02 | 2.19e-04 | reverse tt 27°C a100_p40_m1 V=-0.18 ng=-1.569e-15 lt=-1.576e-15 |
| diode_pw2nd_05v5 | 5.75e-05 | 4.08e-03 | 1.15e-03 | 1.25e+00 | 2.13e-04 | reverse tt 27°C a4_p8_m2 V=-0.17 ng=-2.195e-14 lt=-2.204e-14 |
| diode_pw2nd_05v5__extended_drain | 5.75e-05 | 4.08e-03 | 1.15e-03 | 1.25e+00 | 1.59e-04 | reverse tt 27°C a4_p8_m2 V=-0.17 ng=-2.195e-14 lt=-2.204e-14 |
| diode_pw2nd_05v5_lvt | 5.75e-05 | 4.08e-03 | 1.15e-03 | 1.25e+00 | 2.15e-04 | reverse tt 27°C a4_p8_m2 V=-0.17 ng=-2.195e-14 lt=-2.204e-14 |
| diode_pw2nd_05v5_nvt | 3.36e-05 | 4.10e-03 | 4.01e-04 | 4.60e-01 | 2.62e-04 | reverse tt 27°C a4_p8_m2 V=-0.21 ng=-1.116e-14 lt=-1.121e-14 |
| diode_pw2nd_11v0 | 6.00e-05 | 4.12e-03 | 9.47e-05 | 1.14e-01 | 2.06e-04 | reverse tt 27°C a4_p8_m2 V=-0.14 ng=-2.771e-15 lt=-2.783e-15 |
| model__parasitic__diode_ps2dn | 4.03e-05 | 4.08e-03 | - | 2.57e-05 | 1.40e-04 | reverse tt 27°C a4_p8_m2 V=-0.14 ng=-8.442e-15 lt=-8.476e-15 |
| model__parasitic__diode_ps2nw | 4.40e-05 | 4.08e-03 | - | - | 1.62e-04 | reverse tt 125°C a100_p40_m1 V=-0.19 ng=-6.632e-11 lt=-6.659e-11 |
| model__parasitic__diode_pw2dn | 4.09e-05 | 4.41e-03 | 7.58e-05 | 7.04e-02 | 2.04e-04 | reverse tt 27°C a100_p40_m1 V=-4.99 ng=-1.133e-15 lt=-1.138e-15 |
| nfet_20v0_zvt__parasitic__diode_ps2dn__extended_drain | 4.19e-05 | 4.09e-03 | - | 3.62e-06 | 6.97e-04 | reverse tt 27°C a4_p8_m2 V=-0.13 ng=-8.433e-15 lt=-8.468e-15 |
| pfet_20v0__parasitic__diode_pw2dn | 3.44e-05 | 4.08e-03 | - | - | 4.52e-04 | reverse tt 125°C a100_p40_m1 V=-0.19 ng=-1.519e-10 lt=-1.525e-10 |
| pfet_g5v0d16v0__parasitic__diode_pw2dn | 4.03e-05 | 4.08e-03 | - | 3.58e-06 | 1.40e-04 | reverse tt 27°C a4_p8_m2 V=-0.14 ng=-8.442e-15 lt=-8.476e-15 |

## Varactors (AC admittance at 0.1/1/10/100 GHz, DC bias [-1.5, -0.75, -0.25, 0.0, 0.25, 0.5, 0.75, 1.5] V)

| varactor | C worst rel | R worst rel | worst at | C @1 GHz, 0 V, tt 27 °C (ng / lt) |
|---|---|---|---|---|
| cap_var_lvt | 2.85e-09 | 2.10e-09 | tt 125°C w5_l0.5_vm1 +0.25V var C | 4.868 / 4.868 fF |
| cap_var_hvt | 6.79e-10 | 4.22e-10 | tt 125°C w5_l0.5_vm1 +0.25V var C | 7.672 / 7.672 fF |
