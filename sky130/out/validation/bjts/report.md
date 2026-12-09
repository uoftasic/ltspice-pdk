# Bipolar + _nhv VPP validation: LTspice vs ngspice (original sky130A PDK)

gummel: Vcb = 0, Vbe 0.2..1.1 V; rel = max relative error where |I| > 1 pA (rel 1n-1m: only 1 nA..1 mA). output: Vce 0..5 V at Vbe 0.65..0.8 V, % of full scale. cbe/cbc/C-V: AC 1 MHz capacitance vs bias, worst |dC| / max C. Temps [-40, 27, 125] °C (C at 27 °C); BJT corners tt ff ss fs sf, _nhv R/C corners typical ll hh hl lh.

## Warnings

- `nhv__typical__cv__T27: LTspice: Warning: Drain conductance reset to 1e3 mho.; Warning: Source conductance reset to 1e3 mho.`
- `nhv__ll__cv__T27: LTspice: Warning: Drain conductance reset to 1e3 mho.; Warning: Source conductance reset to 1e3 mho.`
- `nhv__hh__cv__T27: LTspice: Warning: Drain conductance reset to 1e3 mho.; Warning: Source conductance reset to 1e3 mho.`
- `nhv__hl__cv__T27: LTspice: Warning: Drain conductance reset to 1e3 mho.; Warning: Source conductance reset to 1e3 mho.`
- `nhv__lh__cv__T27: LTspice: Warning: Drain conductance reset to 1e3 mho.; Warning: Source conductance reset to 1e3 mho.`
- `nhv__typical__cv__T-40: LTspice: Warning: Drain conductance reset to 1e3 mho.; Warning: Source conductance reset to 1e3 mho.`
- `nhv__typical__cv__T125: LTspice: Warning: Drain conductance reset to 1e3 mho.; Warning: Source conductance reset to 1e3 mho.`

## Worst error per device and metric (all corners and temperatures)

| device | metric | worst | at | worst 1 nA..1 mA |
|---|---|---|---|---|
| npn_05v5_W1p00L1p00 | gummel ic | 0.00388 % | ss 27 °C | 0.00388 % |
| npn_05v5_W1p00L1p00 | gummel ib | 0.00396 % | ss 125 °C | 0.00396 % |
| npn_05v5_W1p00L1p00 | output | 0.00318 % | ss -40 °C |  |
| npn_05v5_W1p00L2p00 | gummel ic | 0.00381 % | ss 27 °C | 0.00381 % |
| npn_05v5_W1p00L2p00 | gummel ib | 0.00389 % | tt 125 °C | 0.00389 % |
| npn_05v5_W1p00L2p00 | output | 0.0033 % | ss -40 °C |  |
| npn_11v0_W1p00L1p00 | gummel ic | 273 % | tt 27 °C | 12.6 % |
| npn_11v0_W1p00L1p00 | gummel ib | 1.84e+03 % | ff 27 °C | 12.8 % |
| npn_11v0_W1p00L1p00 | output | 4.03 % | ss 125 °C |  |
| pnp_05v5_W0p68L0p68 | gummel ic | 0.00373 % | ss -40 °C | 0.00373 % |
| pnp_05v5_W0p68L0p68 | gummel ib | 0.00394 % | ss 125 °C | 0.00394 % |
| pnp_05v5_W0p68L0p68 | output | 0.00292 % | ss -40 °C |  |
| pnp_05v5_W3p40L3p40 | gummel ic | 21.3 % | ss 125 °C | 5.23 % |
| pnp_05v5_W3p40L3p40 | gummel ib | 6.11 % | ff 27 °C | 5.18 % |
| pnp_05v5_W3p40L3p40 | output | 8.6 % | ff 125 °C |  |
| npn_05v5_W1p00L1p00 | cbe | 0.0167 % | ss 27 °C |  |
| npn_05v5_W1p00L2p00 | cbe | 0.0166 % | ss 27 °C |  |
| npn_11v0_W1p00L1p00 | cbe | 0.02 % | sf 27 °C |  |
| pnp_05v5_W0p68L0p68 | cbe | 0.00234 % | ss 27 °C |  |
| pnp_05v5_W3p40L3p40 | cbe | 0.232 % | ff 27 °C |  |
| npn_05v5_W1p00L1p00 | cbc | 0.00716 % | ff 27 °C |  |
| npn_05v5_W1p00L2p00 | cbc | 0.00739 % | sf 27 °C |  |
| npn_11v0_W1p00L1p00 | cbc | 0.00738 % | sf 27 °C |  |
| pnp_05v5_W0p68L0p68 | cbc | 0.00537 % | ff 27 °C |  |
| pnp_05v5_W3p40L3p40 | cbc | 0.00557 % | ff 27 °C |  |
| cap_vpp_11p3x11p8_l1m1m2m3m4_shieldm5_nhv c0-c1 | C-V | 0.000138 % | typical 125 °C |  |
| cap_vpp_11p3x11p8_l1m1m2m3m4_shieldm5_nhv c0-(b,m5) | C-V | 3.35e-09 % | typical 27 °C |  |

## Vbe at fixed Ic (worst |LTspice - ngspice| over corners)

| device | Ic | -40 °C: ngspice Vbe (tt) / worst dVbe | 27 °C: ngspice Vbe (tt) / worst dVbe | 125 °C: ngspice Vbe (tt) / worst dVbe |
|---|---|---|---|---|
| npn_05v5_W1p00L1p00 | 1 µA | 835.25 mV / 0.776 µV | 718.01 mV / 0.994 µV | 539.11 mV / 1.31 µV |
| npn_05v5_W1p00L1p00 | 10 µA | 883.82 mV / 0.844 µV | 780.61 mV / 1.08 µV | 622.24 mV / 1.42 µV |
| npn_05v5_W1p00L2p00 | 1 µA | 823.77 mV / 0.76 µV | 702.77 mV / 0.973 µV | 518.43 mV / 1.28 µV |
| npn_05v5_W1p00L2p00 | 10 µA | 872.38 mV / 0.83 µV | 765.30 mV / 1.06 µV | 601.40 mV / 1.39 µV |
| npn_11v0_W1p00L1p00 | 1 µA | 808.94 mV / 2.46 µV | 682.24 mV / 13.6 µV | 485.75 mV / 32.8 µV |
| npn_11v0_W1p00L1p00 | 10 µA | 857.06 mV / 30.9 µV | 744.52 mV / 137 µV | 568.71 mV / 321 µV |
| pnp_05v5_W0p68L0p68 | 1 µA | 856.22 mV / 0.808 µV | 744.49 mV / 1.04 µV | 568.22 mV / 1.35 µV |
| pnp_05v5_W0p68L0p68 | 10 µA | 911.52 mV / 0.882 µV | 816.10 mV / 1.13 µV | 665.63 mV / 1.5 µV |
| pnp_05v5_W3p40L3p40 | 1 µA | 806.27 mV / 9.53 µV | 681.35 mV / 15 µV | 486.02 mV / 28.2 µV |
| pnp_05v5_W3p40L3p40 | 10 µA | 853.36 mV / 99 µV | 742.10 mV / 152 µV | 566.93 mV / 282 µV |

## Beta (worst relative difference over corners and temperatures)

| device | Ic | ngspice beta (tt 27 °C) | worst rel |
|---|---|---|---|
| npn_05v5_W1p00L1p00 | 1 µA | 35.91 | 5.83e-06 % |
| npn_05v5_W1p00L1p00 | 10 µA | 36.64 | 4.82e-06 % |
| npn_05v5_W1p00L1p00 | 100 µA | 33.59 | 1.87e-05 % |
| npn_05v5_W1p00L2p00 | 1 µA | 33.43 | 2.8e-06 % |
| npn_05v5_W1p00L2p00 | 10 µA | 34.39 | 4.87e-06 % |
| npn_05v5_W1p00L2p00 | 100 µA | 32.41 | 1.89e-05 % |
| npn_11v0_W1p00L1p00 | 1 µA | 117.2 | 2.63 % |
| npn_11v0_W1p00L1p00 | 10 µA | 126.8 | 0.893 % |
| npn_11v0_W1p00L1p00 | 100 µA | 120.5 | 5.68 % |
| pnp_05v5_W0p68L0p68 | 1 µA | 13.8 | 3.67e-05 % |
| pnp_05v5_W0p68L0p68 | 10 µA | 10.5 | 8.39e-05 % |
| pnp_05v5_W0p68L0p68 | 100 µA | 2.95 | 8.96e-05 % |
| pnp_05v5_W3p40L3p40 | 1 µA | 14.25 | 0.0843 % |
| pnp_05v5_W3p40L3p40 | 10 µA | 14.37 | 0.82 % |
| pnp_05v5_W3p40L3p40 | 100 µA | 11.83 | 4.63 % |
