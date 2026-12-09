# GF180D standard-cell validation

Verified all 458 symbols against the foundry subcircuit pin orders.
The symbols use 298 adapted Sky130 drawings and 160 boxes.
Each SPICE deck differs from its reference by two antenna diode instance prefixes.

Transient fixtures run at TT, 5 V and 27 °C. They check settled inverter, NAND2 and
active-low-reset D flip-flop levels, plus the current through both forward-biased antenna clamps.
The inverter, NAND2 and flip-flop use 10 fF output loads.

| Library | Max settled logic error | High clamp ngspice / LTspice | Low clamp ngspice / LTspice |
|---|---:|---:|---:|
| mcu7t5v0 | 0.0547 mV | -7.307 / -7.307 µA | 5.796 / 5.796 µA |
| mcu9t5v0 | 0.0591 mV | -7.262 / -7.262 µA | 5.761 / 5.761 µA |
