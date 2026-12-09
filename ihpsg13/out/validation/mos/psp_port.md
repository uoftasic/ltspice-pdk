# PSP 103.6 port: status

The MOSFETs are now ported by compiling the PDK's own `psp103.va` instead of fitting another model to it.

## How it works

- [tools/va_compile.py](../../../tools/va_compile.py) is a compiler for the Verilog-A subset that PSP 103.6 and JUNCAP200 use. It handles the preprocessor, the parser and symbolic execution into a hash-consed expression DAG. Model parameters fold to constants. Instance geometry and temperature stay symbolic. Conditions that depend on bias become `if()`. It also has a numpy evaluator.
- [tools/psp_card.py](../../../tools/psp_card.py) loads the pinned PDK card for a corner and compiles one device. Card entries that depend on the wrapper (`lov`, `cfrw`, `dlq`, `iginvlw`) stay symbolic.
- [tools/convert_psp.py](../../../tools/convert_psp.py) emits an LTspice subckt. Bias-independent values become `.param` lines. Shared bias-dependent subexpressions become helper nodes. Each Verilog-A contribution becomes a B current source, and linear branches become resistors. It reproduces the PDK wrapper's diffusion-geometry formulas.

## Results

| Check | Scope | Worst relative drain-current difference |
| --- | --- | ---: |
| Compiled model (numpy) vs ngspice OSDI, DC sweep | `sg13_lv_nmos`, all 144 geometries, Vds 0.05 / 1.5 V, full Vgs sweep, \|Id\| > 100 fA | 2.3e-8 |
| Compiled model vs ngspice OSDI, direct DC | `sg13_lv_nmos`, 4 geometries × {Vsb 0, 0.6 V} and {−40, 27, 125 °C}, Vds −0.2…1.5 V, \|Id\| > 1 pA | 2.9e-8 |
| Compiled model vs ramp references | other three devices, on-state | 3e-5 – 6e-4 (the ramp method's own error, see report.md) |
| LTspice vs ngspice, DC sweep | `sg13_lv_nmos`, 4 geometries, gate node collapsed | 3.2e-7 (float32 raw-file precision) |

The compiler output matches the PDK model at the precision of the reference. The direct-DC references for `sg13_lv_pmos`, `sg13_hv_nmos` and `sg13_hv_pmos` are being captured with [tools/psp_dc_reference.py](../../../tools/psp_dc_reference.py).

## Open problems

1. **Newton robustness in LTspice.** The helper nodes are separate Newton unknowns that start at 0. Early iterates evaluate PSP at inconsistent inputs. With the gate resistor (≈13 Ω, an internal node `gp`), the gate-tunnelling current feeds back and the iteration overflows to NaN. The LTspice check above collapses `gp` into `g`. The HV devices also keep the bulk resistor network (internal nodes `bp`, `bi`, `bs`, `bd`). LTspice's `if()` is value- and derivative-selective, so a non-finite value in an untaken branch is harmless (tested). Candidates: start the helpers from consistent zero-bias values (compiled as instance `.param`s), normalise helper magnitudes, and bound the currents during iteration.
2. **Speed.** About 60 ms per device per bias point in LTspice (8 instances × 151 DC points in 70 s). The helper threshold only moves this between 70 and 290 s. Candidates: emit only the enabled physics per output (Ids core vs gate current, GIDL, JUNCAP), find cheaper equivalent forms for the hot paths, and drop gate tunnelling and GIDL behind a switch for fast simulations.
3. **Not yet emitted:** charges (the `ddt()` contributions are already compiled into `Model.charges`), noise, corners other than `tt` (corner parameters are folded per corner today), the ESD clamps, and `rfmode = 1`.
