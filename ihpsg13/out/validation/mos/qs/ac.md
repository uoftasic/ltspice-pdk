# Gate capacitance spot check

TT, 27 C, 1 um square, bulk tied to source, |Vds| = supply, |Vgs| = 0.75 supply.
LTspice gate susceptance at 1 MHz compared with a central difference of
the same compiled PSP terminal charge (100 uV step). This checks the LTspice
charge implementation only. An independent OSDI comparison is still needed.

| Device | LTspice Cgg (fF) | Compiler Cgg (fF) | Error (%) |
| --- | ---: | ---: | ---: |
| sg13_lv_nmos | 9.7756778 | 9.7756778 | 2.66315e-08 |
| sg13_lv_pmos | 9.1735897 | 9.1735897 | 1.71898e-08 |
| sg13_hv_nmos | 4.2239983 | 4.2239983 | 3.47886e-09 |
| sg13_hv_pmos | 3.7311153 | 3.7311153 | 8.62288e-10 |
