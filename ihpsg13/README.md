# IHP SG13G2 models for LTspice

Start with the [ZIP](../downloads/ihpsg13.zip?raw=true) and the [usage and convergence guide](USAGE.md), also included as `IHP-USAGE.md`. It covers installation, F2, pin order, library choices, expected plots and how to diagnose stalled or invalid sweeps. Paths containing `path/to/out` refer to the source checkout. In an installation, replace that directory with the full path to `lib\sub\ihp-sg13g2`.

### Verification at a glance

The [package verification](out/validation/package.md) covers all seven examples and 122 symbols. LTspice netlisted each symbol at four rotations with and without mirroring. The 84 logic cells were tested on both Normal and Alternate matrix solvers. Each solver completed 65 batches across five conditions and another 13 nominal batches without integration or tolerance overrides. Six of the 65 batches on each solver used automatic Gmin stepping. No final failure or relaxed-tolerance warning was accepted. This verifies the tested circuits and input sequences. It does not establish convergence for arbitrary feedback networks.

The MOS and HBT examples used the Alternate solver. In the four-device [direct MOS comparison](out/validation/mos/direct/report.md) at TT and 27 °C, on-current errors stayed below 0.000006% after retries. Gate capacitance and complex drain response agreed to numerical precision on the sampled grid. Drain noise differed by up to 2.11%. The two high-voltage devices needed finer or separate DC sweeps. See the [troubleshooting table](USAGE.md#convergence-and-unexpected-results) before relying on a completed log.

The libraries use IHP-Open-PDK model data pinned to `e73adb4045731ddec21634146d536380057f6a26`. They target LTspice 24.1.9. Keep the `out/models` directory beside the active and passive libraries when moving them into a project. The MOS capacitor library is standalone.

The preview includes symbols for [all 38 public subcircuits](out/validation/coverage.md) in the pinned ngspice models. The MOSFETs, MOS clamps and HV varactor are experimental. In LTspice press **F2**, select **ihp-sg13g2**, place the devices, and add the relevant library directives. Use one section per library.

```spice
.lib "path/to/out/ihp_sg13g2.lib" tt
.lib "path/to/out/ihp_sg13g2_mos.lib" tt
.lib "path/to/out/ihp_sg13g2_passives.lib" typ
.lib "path/to/out/ihp_sg13g2_moscaps.lib" typ
XQ collector base emitter substrate npn13G2 Nx=2
XR plus minus substrate rsil l=2u w=0.5u
XC plus minus cap_cmim l=7u w=7u
XM gate substrate sg13_moscap_n l=3u w=5u
```

Open [the example netlist](out/examples/hbt_bias.cir) in LTspice and run the DC sweep. Plot `-I(VC)` for collector current and `-I(VB)` for base current. The example exercises both libraries.

## Standard cells

The ZIP contains 84 [IHP standard cells](out/validation/stdcells/report.md), including drive variants, sequential cells and physical cells. Press **F2** and browse to **ihp-sg13g2 → sg13g2_stdcell**. Connect VDD and VSS explicitly. Open the [two-stage divider](out/examples/logic_divider.cir) and plot `V(clk)`, `V(half)` and `V(quarter)`. For a standalone logic circuit use just the logic library.

```spice
.lib "ihp-sg13g2\stdcells\sg13g2_logic.lib" tt
VDD rail 0 1.5
VA a 0 PULSE(0 1.5 1n 50p 50p 950p 2n)
X1 y a rail 0 sg13g2_inv_1
Cload y 0 5f
.tran 10p 10n 0 10p
```

Select `tt`, `ss`, `ff`, `sf` or `fs`. The logic library preserves transistor connections and uses native LTspice MOS devices to avoid large behavioral PSP networks in feedback loops. Each of the 46 geometry and diffusion combinations has its own per-corner drive fit to PSP at 27 °C. Width and length on the internal Level 1 device are normalized to equal values because the fitted gain already includes geometry. Fixed capacitors come from 1 MHz admittance at 0.75 V gate and drain bias magnitudes. A 1 TΩ drain-source path provides DC continuity. The antenna cell uses native area, perimeter and corner diodes. Fillers are electrically empty as in the PDK.

Use this approximation for logic function. Timing, energy, leakage, analog transfer curves, noise, setup and hold margins and antenna breakdown require independent verification. Apply reset to initialize flip-flops and provide a pull or receiver on tri-state buses. The library leaves global solver settings unchanged.

For separate research on PSP connectivity, `.include "ihp-sg13g2\stdcells\sg13g2_stdcell.lib"` with a MOS library and the active device library for the antenna cell. This alternative preserves IHP's original X instances and can encounter slow or failed transient solves. Load only one standard-cell deck. The file `sg13g2_logic_cells.lib` is internal to the native library.

Run `python -B tools/build_stdcells.py` for just the logic build. The checked-in coefficients are reproducible with `python -B tools/fit_logic.py` and the simulator environment below. For validation run `python -B tools/validate_stdcells.py` from `ihpsg13`, then rebuild the ZIP and run `python -B tools/report_stdcells.py`.

## MOSFETs in the ZIP

Open [mos_sweep.cir](out/examples/mos_sweep.cir) and plot `-I(VD)` to compare three widths. Try [mos_inverter.cir](out/examples/mos_inverter.cir) for a CMOS transfer curve. The same four-pin X device computes its own operating point, terminal charges and noise inside LTspice. No extraction script is needed. The [capacitance](out/examples/mos_capacitance.cir) and [noise](out/examples/mos_noise.cir) examples each sweep three gate biases.

```spice
.lib "path/to/out/ihp_sg13g2_mos.lib" tt
X1 drain gate source bulk sg13_lv_nmos l=0.13u w=1u ng=1 m=1
X2 supply ground nmoscl_2
```

Use SI dimensions, total width `w`, finger count `ng` and multiplicity `m`. The five generated sections are `tt ss ff sf fs`. The [direct sweeps](out/validation/mos/direct/report.md) cover TT at 27 °C. They compare transfer curves, complex drain response, gate capacitance and drain noise. [Clamp checks](out/validation/mos/clamps/report.md) cover low-voltage DC and small-signal admittance only. They do not establish breakdown or pulse behavior.

- This quasi-static translation uses the standard PSP card. RF cards, non-quasi-static effects, correlated induced gate noise and mismatch are outside its scope. Frequency sweeps compare simulators and do not establish physical accuracy at 100 GHz.
- Large behavioral networks can take minutes to solve. The MOS library raises circuit-wide `itl1` and `itl2` to 300 to initialize helper nodes. Give high-impedance nodes a realistic DC path. A hot FF current-mirror amplifier timed out in direct noise analysis.
- Use a single gate ramp and `.step` the drain bias separately. Large bias jumps in nested DC sweeps can produce nonfinite currents even if the LTspice log reports success. At minimum HV NMOS size and 3.3 V drain bias, reducing the gate step from 33 mV to 3.3 mV recovered a full sweep.

To reproduce the comparisons from `ihpsg13`, run `python -B tools/validate_mos_direct.py` and `python -B tools/validate_clamps.py` in the simulator environment below. After packaging, run `python -B tools/audit_coverage.py` to compare the source inventory, ZIP, symbol pins and validation reports.

## Experimental MOSFETs

For transient switching use the [simplified QS model](#nonlinear-dc-and-transient) included in the ZIP. Load only one MOS library at a time because both define the same transistor names. The direct library encountered a singular matrix on the loaded inverter and timed out on a second test with a 1 MΩ load. The source tree also offers [automatic bias extraction](#automatic-ac-and-noise) and [fixed-bias models](#fixed-bias-ac-and-noise) for AC and noise studies.

### Automatic AC and noise

Use a normal LTspice text netlist with the QS library, DC bias sources, an AC excitation and one active `.ac` or `.noise` directive. From `ihpsg13`, run either example with Python, NumPy, the local PDK sources and LTspice installed. Docker is only used for independent validation.

```powershell
python -B tools/mos_auto.py out/examples/mos_auto.cir
python -B tools/mos_auto.py out/examples/mos_auto_noise.cir
```

The [generator](tools/mos_auto.py) leaves the input alone and writes a sibling `*_linear.cir` and LTspice `.raw` file. Open the [LV stages](out/examples/mos_auto_linear.cir) and plot `V(out)` and `V(other)`, or open the [HV current-mirror amplifier](out/examples/mos_auto_noise_linear.cir) and plot `V(onoise)`. Use `--generate-only` to skip the final sweep. Edit the [AC input](out/examples/mos_auto.cir) or [noise input](out/examples/mos_auto_noise.cir) and rerun after changing the circuit, geometry, bias, temperature or corner. Generated decks contain fixed small-signal models and are replaced on the next run.

LTspice evaluates the geometry expressions and solves the surrounding circuit. Python updates each device's PSP currents and derivatives until the largest terminal bias change is below 0.1 µV. The final check includes charge and noise circuitry and rejects bias shifts above 0.5 µV. The header records signed source-referenced voltages and dimensions for every instance. DC offsets maintain the bias of other components. A 1 PΩ noiseless drain-source path prevents false floating-node errors on controlled-source loads.

Use a SPICE title line, one `.lib ..\ihp_sg13g2_mos_qs.lib tt` selection with the desired section, one temperature and top-level four-pin MOS instances. Parameters `l`, `w`, `ng` and `m` may use `.param` expressions. Flatten MOS hierarchy first, including MOS devices inside included files. Run separate decks for parameter sweeps. The tool accepts text netlists rather than schematic files. Review the bias values for circuits with multiple operating points. A failed or non-finite solve stops generation.

The [circuit comparison](out/validation/mos/auto/report.md) checks node voltages, gain and output noise against ngspice PSP. Reproduce it with `python -B tools/validate_mos_auto.py`.

### Fixed-bias AC and noise

Open [current gain](out/examples/mos_ac_gain.cir) and plot `dB(I(VD)/I(VG))`, or run [drain noise](out/examples/mos_ac_noise.cir) and plot `V(onoise)`. The 1 Ω transresistance makes the noise trace numerically equal to drain current noise in A/√Hz.

```spice
.include "path/to/out/ihp_sg13g2_mos_ac.lib"
.temp 27
X1 d g s b sg13_lv_nmos_ac
```

The [default library](out/ihp_sg13g2_mos_ac.lib) adds `_ac` to each of the four device names. It uses TT at 27 °C, L = W = 1 µm, one finger and source tied to bulk at DC. The built-in |Vgs| and |Vds| are 1.125 V and 1.5 V for LV, 2.475 V and 3.3 V for HV. The ports carry small-signal variations. **External DC voltages do not rebias this model.** Use an incremental circuit with bias supplies AC grounded. Do not use these subcircuits to calculate DC currents or transients.

To change bias or dimensions, first obtain the desired operating point, then generate one named model per distinct operating point. For example, from `ihpsg13` run

```powershell
python -B tools/build_mos_ac.py --device sg13_lv_nmos --name input_pair --length 0.13 --width 2 --gate 0.6 --drain 0.5
```

Include `out/input_pair.lib` and instantiate `X1 d g s b input_pair`. Length and total width are in µm. Use `--ng` for fingers, `--gate` and `--drain` for positive fractions of the LV or HV supply, and `--body` for reverse body bias in volts. Match `--corner` and `--temp` to the intended conditions and set LTspice's `.temp` to the same temperature. Regenerate when any of these values change.

The generator solves internal DC voltages, differentiates PSP currents and charges and retains gate and bulk resistances. It uses Johnson sources for the PSP noise terms, a shared source for correlated gate and drain noise, and an RC approximation for flicker noise. This avoids the invalid operating points observed when directly reconnecting those resistors in the nonlinear behavioral circuit.

The [independent AC and noise checks](out/validation/mos/dynamic/small_signal/report.md) cover nominal and hot fast-corner operating points for each device. They compare all 16 capacitance entries at 1 MHz, two-port admittance through 100 GHz and drain noise from 10 Hz to 1 GHz with the quasi-static ngspice PSP reference. They do not establish non-quasi-static accuracy or agreement with silicon. Run `python -B tools/build_mos_ac.py` and `python -B tools/validate_mos_ac.py` to reproduce the default library and comparisons.

### Nonlinear DC and transient

Open the [LV CMOS inverter](out/examples/mos_qs_inverter.cir) in LTspice and plot `V(out)`. To use the [standalone library](out/ihp_sg13g2_mos_qs.lib) from a custom path, select one section and connect drain, gate, source and bulk in that order.

```spice
.lib "path/to/out/ihp_sg13g2_mos_qs.lib" tt
XN out in 0 0 sg13_lv_nmos l=0.13u w=1u
XP out in vdd vdd sg13_lv_pmos l=0.13u w=2u
```

The four names are `sg13_lv_nmos`, `sg13_lv_pmos`, `sg13_hv_nmos` and `sg13_hv_pmos`. Specify length and total width explicitly. Minimum lengths are 0.13 µm for LV, 0.45 µm for HV nMOS and 0.40 µm for HV pMOS. The library translates PSP branch currents and quasi-static charges directly from the pinned Verilog-A and model cards. It shorts the internal gate and bulk resistance networks to their terminals. Noise, NQS and mismatch are absent.

**Validation scope.** At `tt`, 27 °C, with source and bulk tied and one finger, the worst on-current error was 0.167% or less across [16 LTspice transfer curves](out/validation/mos/qs/report.md) compared with saved ngspice PSP ramps. Each device was tested at minimum size and 1 × 1 µm, at 50 mV and full drain bias. More geometry, bias and temperature checks are needed. Sections `ss`, `ff`, `sf` and `fs` are generated but unverified.

**QS limitations.** The [independent ngspice comparison](out/validation/mos/dynamic/report.md) covers all four terminal excitations at one bias per 1 × 1 µm device. At 1 MHz, Cgg agrees within 0.006%, but the HV source-to-bulk entries miss the 10% target for both polarities. At 100 GHz the worst HV pMOS two-port error reaches 45.2%. Do not use the nonlinear QS library for RF sign-off or noise prediction. The earlier [compiler derivative check](out/validation/mos/qs/ac.md) tests the charge implementation internally.

**Transient.** Open the [loaded inverter](out/examples/mos_qs_switching.cir) and plot `V(in)` and `V(out)`. Keep Gear integration, the initial output voltage and the 10 ps maximum step. The default solver produced a non-finite operating point in an earlier attempt. With the example settings, both [propagation delays](out/validation/mos/dynamic/inverter.md) agreed with ngspice within 0.41 ps for 2 ns input edges and a 50 fF load.

**Convergence.** Keep the inverter's 1 GΩ load, initial output estimate and 0.5 mV step. All 3,001 points were finite and the input and output crossed at 0.765 V. A 10 mV step produced NaNs even though LTspice reported completion. Check traces for invalid values. The behavioral implementation can take tens of seconds for a single sweep.

The main build generates this library. From `ihpsg13`, run `python -B tools/build_psp.py` to rebuild it alone. Run `python -B tools/validate_psp_qs.py` and `python -B tools/validate_psp_qs_ac.py` for the checks. If the nominal DC references are missing, generate them with `python -B tools/reference_mos.py --quick --ramp` in the simulator environment described below.

To repeat the dynamic comparisons with the current library, run the following commands in order. The report reads local raw files from both simulators. Regenerate both sets whenever the model changes.

```powershell
python -B tools/validate_mos_dynamic.py ng
python -B tools/validate_mos_dynamic.py lt
python -B tools/report_mos_dynamic.py
python -B tools/validate_mos_switching.py
```

## Library coverage

| Library | Devices |
| --- | --- |
| `ihp_sg13g2.lib` | `npn13G2`, `npn13G2l`, `npn13G2v` and their `_5t` variants, `pnpMPA`, `dantenna`, `dpantenna`, `isolbox`, `dpwdnw`, `ddnwpsub`, `schottky_nbl1`, `diodevdd_2kv`, `diodevdd_4kv`, `diodevss_2kv`, `diodevss_4kv`, `sg13_hv_svaricap` |
| `ihp_sg13g2_passives.lib` | `rsil`, `rppd`, `rhigh`, `ptap1`, `ntap1`, `Rparasitic`, `cparasitic`, `cap_cmim`, `cap_rfcmim`, `cap_cmomi`, `cap_cmomf`, `bondpad` |
| `ihp_sg13g2_mos.lib` | `sg13_lv_nmos`, `sg13_lv_pmos`, `sg13_hv_nmos`, `sg13_hv_pmos`, `nmoscl_2`, `nmoscl_4` |
| `ihp_sg13g2_mos_qs.lib` | The same four MOSFET names for simplified switching, without clamps |
| `stdcells/sg13g2_logic.lib` | All 84 standard cells with native switching models |
| `stdcells/sg13g2_stdcell.lib` | Alternative cell deck for research using the original transistor calls |
| `ihp_sg13g2_moscaps.lib` | `sg13_moscap_n`, `sg13_moscap_p` |

The generated `.subckt` headers give the pin order and parameter defaults. Use one section per library. The passive corner is independent of the active corner. MOS capacitors use the PDK's typical `moscap_tt` reference in every circuit corner.

| Active section | HBT and PNP | Diodes | HV varactor |
| --- | --- | --- | --- |
| `tt` | `hbt_typ` | `dio_tt` | `mos_tt` |
| `ss` | `hbt_wcs` | `dio_ss` | `mos_ss` |
| `ff` | `hbt_bcs` | `dio_ff` | `mos_ff` |
| `sf` | `hbt_typ` | `dio_tt` | `mos_sf` |
| `fs` | `hbt_typ` | `dio_tt` | `mos_fs` |

For passives, `typ` selects `res_typ` and `cap_typ`. The `bcs` corner gives lower R and C and `wcs` gives higher R and C.

## Model limits

- HBTs are isothermal, equivalent to the PDK with `selft=0`. On `_5t` variants the final pin reports zero temperature rise. Instance temperature offset `dtemp` still applies. Use `Nx` or parallel instances to scale the HBTs. The VBIC excess-phase network is unavailable.
- In the [HBT comparison](out/validation/hbt/report.md), the worst absolute base-current difference was 13 fA against a 10 fA target. Review the named VBIC noise and PNP exceptions when using very small currents or comparing noise spectra.
- The varactor is a behavioral implementation of MOSVAR. Gate initial conditions from `ic_` and capacitor initial voltages from `ic` can be set with an LTspice `.ic` directive.
- The default varactor at `tt`, 27 °C meets its capacitance and RF Q targets. DC terminal currents, full admittance, and noise still show discrepancies. The cold slow-corner and hot fast-corner spot checks could not produce a usable ngspice reference. [Varactor comparison](out/validation/varactor/report.md)
- The library covers deterministic process corners. PDK mismatch, statistical corners, and Monte Carlo remain outside this release.
- In the HBT self-heating pilot, the voltage-shift prototype missed the 3% collector-current and 0.5 mV base-emitter-voltage targets. Isothermal HBTs remain the available model. [Self-heating pilot results](out/validation/hbt_selfheat/summary.json)
- The earlier native MOSFET fits missed the 3% on-current limit. The experimental PSP translation is separate from these fits. [MOSFET reference and fit results](out/validation/mos/report.md) · [BSIM4, ACM3, and HiSIM-HV investigation](out/validation/mos/model_investigation.md) · [Accuracy targets](out/feasibility.md)
- The MOS capacitor fits cover quasi-static charge and gate leakage from −1.5 to 1.5 V, with length and width from 1 to 30 µm, `ng=1`, `rfmode=0`, and temperatures from −40 to 125 °C. Both `pre_layout` settings are supported. Worst-case capacitance error on the held-out PSP grid was 0.51% for the n-type and 1.95% for the p-type. The 30 independent LTspice comparisons had a worst-case capacitance error of 1.02% and a worst-case leakage factor of 1.034. [MOS capacitor fit report](out/validation/moscap/report.md) · [LTspice comparisons](out/validation/moscap/ltspice.json)

## Build and validate

Run `python -B tools/build.py` from `ihpsg13`. The build needs Python 3.10 or newer, NumPy, SciPy, the pinned `pdk` sources, the checked-in MOS capacitor and logic coefficients under `tools/fits`, and the sibling GF180 and SKY130 symbol templates. The [manifest](out/models/MANIFEST.json) records SHA-256 hashes, and the [conversion log](out/convert_log.md) records model details.

After rebuilding the ZIP at the repository root, run these checks from `ihpsg13`. The package tests use LTspice directly, without Docker. The coverage audit also reads existing comparison summaries.

```powershell
python -B tools/audit_coverage.py
python -B tools/verify_package.py
```

For the schematic check alone run `python -B tools/verify_symbols.py`. For a repeat score of the same extracted models and test decks use `python -B tools/verify_package.py --cached`. The cache lives in `out/.build`. Rerun the full verification after model or simulator changes.

The comparison scripts need NumPy, the local LTspice executable, and Docker with the `chipalooza-sky130` container providing ngspice and the PDK's compiled OSDI models. LTspice tests request six threads, and ngspice jobs use one worker thread each. The simulator paths are set in [tools/sim.py](tools/sim.py).

```powershell
python -B tools/validate_resistors.py
python -B tools/validate_capacitors.py
python -B tools/validate_diodes.py
python -B tools/validate_hbt.py
python -B tools/validate_varactor.py
```

To reproduce the MOS capacitor fit and its independent checks, run `tools/reference_moscap.py --resume`, `tools/fit_moscap.py`, `tools/convert_moscap.py`, and `tools/validate_moscap.py` in that order with Python.

The comparisons produce reports under `out/validation`, with separate rows for each geometry, corner, and temperature run. See the [resistor report](out/validation/resistors/report.md), [capacitor report](out/validation/capacitors/report.md), [diode report](out/validation/diodes/report.md), and [HBT report](out/validation/hbt/report.md) for measured errors and simulator differences.
