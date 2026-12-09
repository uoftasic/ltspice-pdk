# MOSFET feasibility checks

These are nominal `tt`, 27 °C DC checks against the pinned SG13G2 PSP models. Each reference covers 144 geometry and finger-count combinations at a linear drain bias and at the nominal supply. The fitted cards remain in this validation directory.

| Device | Reference | Held-out single-finger geometries over 3% | Worst on-state drain-current error |
| --- | --- | ---: | ---: |
| `sg13_lv_nmos` | DC sweep | 42 / 42 | 58.92% |
| `sg13_lv_pmos` | Bidirectional transient ramp | 42 / 42 | 43.09% |
| `sg13_hv_nmos` | Bidirectional transient ramp | 42 / 42 | 42.92% |
| `sg13_hv_pmos` | Bidirectional transient ramp | 42 / 42 | 17.07% |

The reference ramp starts with all terminals at zero and settles the drain bias before sweeping the gate. Averaging both directions cancels the first-order displacement current. On the LV nMOS cross-check, the maximum ramp-to-DC difference was 0.0045% in the reported on-state window and 3.4% over all points above 100 pA. The ramp data is suitable for on-state screening. Weak-inversion validation needs direct DC checks.

The reported on-state screening window uses currents above both 100 pA and 5% of the peak current at the same drain bias and geometry. Five held-out LV nMOS geometries were also tested in LTspice. The maximum error was 58.92%, and the simulator log confirmed a six-thread limit.

The fits still exceed the on-state target. Full release validation also requires the inversion-region, body bias, temperature, corner, AC, and noise checks in the [accuracy plan](../../feasibility.md).
