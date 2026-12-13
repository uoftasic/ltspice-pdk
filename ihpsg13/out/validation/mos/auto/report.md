# Automatic MOS bias extraction compared with ngspice PSP

Worst DC node difference, complex voltage gain error from 1 MHz to 100 GHz,
and output noise amplitude error from 10 Hz to 1 GHz. AC excitation is 1 V.
The LV check covers out and other. The HV check covers out, ref and src.
Both noise checks use out.

| Circuit | DC (uV) | AC (%) | Noise (%) |
| --- | ---: | ---: | ---: |
| LV stages, TT 27 C | 0.0035169 | 1.9327e-08 | 0.00056864 |
| HV mirror amplifier, FF 85 C | 0.055411 | 1.9169e-07 | 0.0012121 |
