# Experimental PSP library in LTspice

TT, 27 C, bulk tied to source. Absolute voltages. Reference is the saved
ngspice PSP up/down gate ramp. LTspice DC step is 10 mV. On-state means
Id above 5% of the reference peak per curve (floor 100 pA). FS uses that
peak and includes all gate points. This is a DC screen only.

| Device | L (um) | W (um) | ng | Vds (V) | On points | Max on (%) | Max FS (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sg13_lv_nmos | 1 | 1 | 1 | 0.05 | 117 | 0.00179479 | 0.000133616 |
| sg13_lv_nmos | 1 | 1 | 1 | 1.5 | 102 | 0.000761661 | 3.83861e-05 |
| sg13_lv_nmos | 0.13 | 0.15 | 1 | 0.05 | 96 | 0.0020273 | 0.000130395 |
| sg13_lv_nmos | 0.13 | 0.15 | 1 | 1.5 | 92 | 0.00129608 | 9.53614e-05 |
| sg13_lv_pmos | 1 | 1 | 1 | 0.05 | 109 | 0.00170619 | 0.00018356 |
| sg13_lv_pmos | 1 | 1 | 1 | 1.5 | 93 | 0.00100935 | 5.14381e-05 |
| sg13_lv_pmos | 0.13 | 0.15 | 1 | 0.05 | 99 | 0.00223042 | 0.000168717 |
| sg13_lv_pmos | 0.13 | 0.15 | 1 | 1.5 | 89 | 0.00104315 | 6.10144e-05 |
| sg13_hv_nmos | 1 | 1 | 1 | 0.05 | 129 | 0.00168131 | 0.000278345 |
| sg13_hv_nmos | 1 | 1 | 1 | 3.3 | 112 | 0.0610434 | 0.00681741 |
| sg13_hv_nmos | 0.45 | 0.3 | 1 | 0.05 | 127 | 0.00235644 | 0.000250057 |
| sg13_hv_nmos | 0.45 | 0.3 | 1 | 3.3 | 118 | 0.166283 | 0.0263938 |
| sg13_hv_pmos | 1 | 1 | 1 | 0.05 | 127 | 0.00227388 | 0.00029893 |
| sg13_hv_pmos | 1 | 1 | 1 | 3.3 | 107 | 0.0017742 | 0.000102675 |
| sg13_hv_pmos | 0.4 | 0.3 | 1 | 0.05 | 130 | 0.0025344 | 0.000134744 |
| sg13_hv_pmos | 0.4 | 0.3 | 1 | 3.3 | 113 | 0.00336746 | 0.000297298 |

The LV inverter passed the 3,001-point finite and monotonic sweep check. Vin = Vout at 0.765151 V.
