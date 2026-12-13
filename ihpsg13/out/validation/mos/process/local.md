# Local MOS mismatch replay

Seed 13, global draw 0, two independent local offsets per MOS type. The reference substitutes
the same standard normal samples in the original IHP mismatch wrapper at 1 x 1 um and 27 C.
These are fixed-draw current checks. They do not validate statistical yield.

| mm_id | Device | PSP (uA) | LTspice (uA) | Relative error (%) |
| ---: | --- | ---: | ---: | ---: |
| 1 | sg13_lv_nmos | 100.529 | 100.529 | 1.37e-07 |
| 1 | sg13_lv_pmos | 21.9406 | 21.9406 | 3.26e-06 |
| 1 | sg13_hv_nmos | 151.18 | 151.18 | 9.59e-07 |
| 1 | sg13_hv_pmos | 39.1632 | 39.1632 | 3.73e-06 |
| 2 | sg13_lv_nmos | 101.068 | 101.068 | 1.22e-06 |
| 2 | sg13_lv_pmos | 21.867 | 21.867 | 1.84e-06 |
| 2 | sg13_hv_nmos | 151.348 | 151.348 | 4.04e-06 |
| 2 | sg13_hv_pmos | 39.0256 | 39.0256 | 3.23e-06 |
