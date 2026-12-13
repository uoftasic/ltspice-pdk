# Standard-cell delay and supply power

The [per-cell CSV](metrics.csv) compares LTspice with ngspice PSP using the [logic vectors](report.md).
Delay is measured from the midpoint of a single changing input to the half-supply output crossing.
Only driven transitions with a single crossing are included. Both complementary outputs count.
Power is the signed mean drawn from the cell supply over its vector sequence including initialization.
Sequences can end in a different state. Stored charge and input coupling can return net energy to VDD.
Negative entries indicate net energy returned during that window. Input driver energy is excluded.
Physical cells are excluded. Delays and powers depend on the vectors, 50 ps edges and 5 fF loads.
These samples do not characterize setup, hold, leakage or all timing arcs.

| Corner | Output edges | Median absolute delay error (ps) | Worst absolute delay error (ps) | Median absolute power difference (uW) |
| --- | ---: | ---: | ---: | ---: |
| tt | 203 | 4.13 | 54.39 | 0.25 |
| ss | 203 | 19.14 | 74.80 | 0.27 |
| ff | 203 | 8.48 | 58.80 | 0.91 |
| sf | 203 | 10.43 | 48.22 | 0.18 |
| fs | 203 | 7.44 | 50.15 | 0.19 |
