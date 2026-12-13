# IHP SG13G2 in LTspice

## Start with a working circuit

1. In LTspice, find **Settings → Search Paths → User Files**. Extract the ZIP and merge its `lib` folder into that directory. Check that the result contains `lib\sym\ihp-sg13g2` and `lib\sub\ihp-sg13g2` at the same depth.
2. Open `lib\sub\ihp-sg13g2\examples\logic_divider.cir` in place. Click **Run**, then **Plot Settings → Add Trace** and enter `V(clk)`, `V(half)` and `V(quarter)`. The last two traces divide the input frequency by two and four. The example needs no Python, Docker or external PDK.
3. For a schematic press **F2**, open **ihp-sg13g2** and choose a device. Logic symbols are in **sg13g2_stdcell**. If those folders are missing, add the installed `lib\sym` directory to **Symbol Search Paths**.
4. Place a SPICE directive for each library you actually use. Quoted paths are important. The paths below assume `lib\sub` is on the library search path. If LTspice reports “File not found”, use the full quoted path, for example `.lib "C:\Users\YOUR_NAME\Documents\LTspice\lib\sub\ihp-sg13g2\stdcells\sg13g2_logic.lib" tt`. Substitute your actual User Files directory. Keep the `models` and `stdcells` folders intact.

## Choose the library

| Use | Typical directive | Sections |
| --- | --- | --- |
| Logic gates, storage, physical cells | `.lib "ihp-sg13g2\stdcells\sg13g2_logic.lib" tt` | tt ss ff sf fs |
| MOS DC, small-signal AC, capacitance, noise and clamps | `.lib "ihp-sg13g2\ihp_sg13g2_mos.lib" tt` | tt ss ff sf fs |
| Simplified MOS switching | `.lib "ihp-sg13g2\ihp_sg13g2_mos_qs.lib" tt` | tt ss ff sf fs |
| HBTs, PNP, diodes, experimental HV varactor | `.lib "ihp-sg13g2\ihp_sg13g2.lib" tt` | tt ss ff sf fs |
| Resistors, taps, MIM, MOM, parasitics, bond pad | `.lib "ihp-sg13g2\ihp_sg13g2_passives.lib" typ` | typ bcs wcs |
| Fitted MOS capacitors | `.lib "ihp-sg13g2\ihp_sg13g2_moscaps.lib" typ` | typ only |

**Use one section per library.** Choose one of the two MOS libraries because their four transistor names are identical. The native logic library works alone, including its antenna cell. It can coexist with a MOS library for separate analog devices. Loading a MOS library does not change the transistor models inside native logic cells. Set supply voltages and `.temp` separately. Switching sections does not change them automatically.

For passives, bcs means lower R and C, wcs higher R and C. The mixed sf and fs sections use typical bipolar and diode models. Use typ for MOS capacitors even in a fast or slow circuit.

## Wiring and parameters

- All symbols are X subcircuits. Keep **Prefix** and **Value** intact. Right-click the symbol to edit instance parameters in **SpiceLine**. In text netlists the instance name must start with X. Use SI values such as `l=0.13u w=1u`. A bare 1 means one metre for a length. In SPICE `m` as a suffix means milli and `Meg` means mega.
- Both MOS polarities use drain, gate, source, bulk in that order. On the unrotated symbol D is above S, G is at left and the separate B pin is at right. For a simple LV inverter connect the NMOS source and bulk to ground and the PMOS source and bulk to VDD. Verify connections after rotation or mirroring. Use total width `w`, finger count `ng` and parallel multiplier `m`. For example, use `XN out in 0 0 sg13_lv_nmos l=0.13u w=1u ng=1 m=1`.
- The MOS symbols start at 1 µm by 1 µm. The characterization grid starts at L/W of 0.13/0.15 µm for both LV devices, 0.45/0.30 µm for HV NMOS and 0.40/0.30 µm for HV PMOS. The test supplies were 1.5 V LV and 3.3 V HV. These are simulation conditions, not device ratings.
- For logic connect both VDD and VSS, give the circuit a ground reference and drive all inputs. Connect active-low reset and set high when inactive. Ground SCE for ordinary operation and give SCD a defined level. Use a reset pulse for flip-flops, an enabled write phase for latches, and an initial driven state for a keeper. Release a tri-state output with TE_B high and provide a receiver or pull resistor. A floating bus has no guaranteed logic level.
- Standard-cell pins often begin with the output. For example `X1 y a b rail 0 sg13g2_nand2_1` and `X2 q qb clk d reset_b rail 0 sg13g2_dfrbp_1`. Check the exact `.subckt` header before writing a netlist. The schematic symbol handles pin order automatically.
- Connect substrate and well pins explicitly. The MOS capacitor second terminal is SUB for n and NW for p. The four-pin HBT order is C B E substrate. On five-pin variants the last terminal reports zero temperature rise in this isothermal port. Use `Nx` or parallel HBT instances for scaling. Rparasitic and cparasitic symbols start at 100 Ω and 1 pF. The bond pad and logic fillers are electrically empty.

## What to plot

Open these files in the installed examples directory. A copied example needs its relative paths updated. Results below are checks from LTspice 24.1.9 on Windows.

| File | Trace or measurement | Expected result |
| --- | --- | --- |
| `logic_divider.cir` | `V(clk)`, `V(half)`, `V(quarter)` | 32, 16 and 8 transitions over 34 ns |
| `hbt_bias.cir` | `-I(VC)` and `-I(VB)` | Supply current reaches about 514 µA at 0.85 V base bias |
| `mos_sweep.cir` | `-I(VD)` | At 1.5 V gate bias, about 0.331, 0.688 and 1.438 mA for 0.5, 1 and 2 µm widths |
| `mos_inverter.cir` | `V(out)` against input | Falling transfer curve crosses 0.75 V near 0.766 V input |
| `mos_capacitance.cir` | `-im(I(VG))/(2*pi*frequency)` with linear vertical scale | About 9.21 to 9.97 fF across three biases. The gate excitation is AC 1 with the other terminals AC grounded |
| `mos_noise.cir` | `V(onoise)` | The 1 Ω transresistance makes the numerical value equal to drain noise in A/√Hz. This is amplitude spectral density, not integrated noise |
| `mos_qs_switching.cir` | `V(in)`, `V(out)` | One falling and one rising output edge with a 50 fF load. Measure delay at the 0.75 V crossings |

## Convergence and unexpected results

Start with **View → SPICE Error Log** (Ctrl+L). Check the last accepted time or sweep point, the expected number of curves and the actual input and output voltages. A completed log alone cannot establish a valid waveform.

| Symptom | Action |
| --- | --- |
| Missing model, unknown subcircuit or duplicate definition | Check the selected library and section, symbol Value, and quoted path. Remove the second MOS or cell deck. Avoid directly including internal files from `models` or `sg13g2_logic_cells.lib`. |
| Direct Newton iteration failed | Read the next lines. If Gmin stepping succeeded and the run finished, verify the resulting bias and transitions. Some storage, multiplexer and divider tests needed automatic recovery. A final unresolved singular matrix, failed stepping, relaxed tolerance or premature stop needs investigation. |
| Logic starts at an intermediate voltage or has the wrong state | Check supply polarity, reset timing, data stability around clock edges, unused inputs and opposing bus drivers. Give feedback a defined state. A valid DC solution can still be the wrong stored state. |
| Switching stalls or produces narrow spikes | Start with finite edges, realistic load and a maximum step small enough to resolve the edge. The logic tests used 50 ps edges, 5 fF loads and at most 20 ps steps. The divider uses 10 ps. Repeat with a smaller step before trusting edge timing. |
| Logic is slow or shows repeated tolerance relaxation | Confirm that only the native logic deck supplies the cells. The original PSP network is expensive, and its behavioral antenna diodes stalled a transient test. The native logic antenna uses six native junctions. |
| Analog MOS startup is slow or singular | Check floating nodes, body ties, DC return paths and ideal-source conflicts. Use a physically justified load. A plausible `.nodeset` can help a DC solve. The direct MOS deck sets circuit-wide `itl1=300 itl2=300` to initialize its helper equations. Multiple devices can take minutes. Avoid increasing limits or relaxing accuracy blindly. |
| A DC curve contains zeros, NaN, missing points or unexpected jumps | Use one gate ramp and a separate `.step` for drain bias. Compare actual gate, drain and body voltages with the requested values. Rerun suspect curves individually. A 3.3 mV gate step recovered a minimum-size HV NMOS curve that failed at 33 mV. HV PMOS also required individual retries after an incorrect bias point and a timeout. The LV inverter uses a finer 0.5 mV input step. |
| Direct inverter transient fails | Select only the QS MOS library. The direct model hit a singular matrix with the 1 GΩ load and timed out in a 1 MΩ retry. For the supplied QS inverter keep `.ic V(out)=1.499999`, Gear integration, 10 ps maximum step and the stated tolerances. This initial voltage assumes a 1.5 V rail and low input. Recalculate it for other circuits. |
| AC or noise looks wrong | Check the DC operating point before interpreting the linearization. Set a nonzero small-signal excitation. Use the direct MOS library for noise. A hot FF current-mirror amplifier timed out in direct noise analysis. The source repository offers `tools/mos_auto.py` as a separate bias-extraction fallback. Regenerate after every bias or circuit change. |

The logic library does not change global solver options. The verification decks used Gear with `reltol=1e-4 abstol=1e-13 vntol=1e-6` for the five-corner sweep and repeated TT without method or tolerance overrides. Gear is a time-integration method. Normal and Alternate are matrix solvers. Both Normal and Alternate passed the 84-cell checks. With each solver, automatic Gmin recovery was needed in three SS batches, one SF batch and two FS batches. The nominal and FF logic batches needed none. The standalone divider example also used automatic recovery. No tested batch needed tolerance relaxation.

| Logic corner | VDD | Temperature |
| --- | --- | --- |
| TT | 1.5 V | 27 °C |
| SS | 1.35 V | 125 °C |
| FF | 1.65 V | −40 °C |
| SF and FS | 1.2 V | 27 °C |

These are tested combinations. The mixed corners were not swept at every temperature. The analog examples were checked with Alternate. If an analog run differs, compare its log and settings to the example before changing the circuit.

## Boundaries of the models

- Native logic uses the original cell connections and a Level 1 switching approximation fitted to IHP PSP for each geometry and corner. It is intended for logic behavior. Independently check timing, power, leakage and setup/hold margins. The separate `sg13g2_stdcell.lib` preserves the original transistor calls for research. It needs a MOS library and the active library for the antenna cell. Never load both cell decks together.
- The direct MOS port is quasi-static. RF cards, NQS, induced gate-noise correlation, mismatch and statistical corners are outside the verified scope. AC sweeps through 100 GHz check agreement with the reference model, not silicon accuracy. The direct four-device comparison was at TT and 27 °C. The QS switching alternative omits gate and bulk spreading resistance, noise and clamps.
- MOS clamps were compared at low DC bias and small signal only. The HV varactor met nominal gate-capacitance and RF Q targets but missed current, full admittance and noise targets. HBT self-heating is absent and VBIC noise differs between simulators. MOS capacitor fits cover 1 to 30 µm dimensions, ±1.5 V and one finger. These models do not establish breakdown, ESD performance or sign-off accuracy.

See the [IHP project guide](https://github.com/roshan0282/LTSpice-PDKs/tree/main/ihpsg13) for build instructions and detailed comparisons.
