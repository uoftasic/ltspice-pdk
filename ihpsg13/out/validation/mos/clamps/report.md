# IHP MOS clamps vs ngspice PSP

TT, 27 C. DC current from 0 to 1.5 V, maximum error relative to peak current.
AC admittance at 1 V from 1 MHz to 10 GHz, maximum relative complex error.
These checks do not validate breakdown or ESD pulse behavior.

| Device | Sweep | Points | Reference peak (A or S) | Error (%) |
| --- | --- | ---: | ---: | ---: |
| nmoscl_2 | dc | 101 | 4.81612e-07 | 4.79365e-05 |
| nmoscl_4 | dc | 101 | 4.81612e-07 | 6.42703e-05 |
| nmoscl_2 | ac | 21 | 0.0088667 | 1.10149e-07 |
| nmoscl_4 | ac | 21 | 0.0119216 | 8.27897e-08 |
