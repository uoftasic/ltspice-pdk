# IHP SG13G2 models for LTspice

Start with the [ZIP](../downloads/ihpsg13.zip?raw=true) and the [usage and convergence guide](USAGE.md), also included as `IHP-USAGE.md`. It covers installation, F2, pin order, library choices, expected plots and how to diagnose stalled or invalid sweeps. Paths containing `path/to/out` refer to the source checkout. In an installation, replace that directory with the full path to `lib\sub\ihp-sg13g2`.

### Verification at a glance

The [package verification](out/validation/package.md) covers all eight examples and 122 symbols. LTspice netlisted each symbol at four rotations with and without mirroring. The 84 logic cells were tested on both Normal and Alternate matrix solvers. Each solver completed 65 batches across five conditions and another 13 nominal batches without integration or tolerance overrides. Six of the 65 batches on each solver used automatic Gmin stepping. No final failure or relaxed-tolerance warning was accepted. This verifies the tested circuits and input sequences. It does not establish convergence for arbitrary feedback networks.

The MOS and HBT examples used the Alternate solver. In the earlier four-device [direct MOS comparison](out/validation/mos/direct/report.md) at TT and 27 °C, on-current errors stayed below 0.000006% after retries. Gate capacitance and complex drain response agreed to numerical precision on the sampled grid. Drain noise differed by up to 2.11%. The [updated direct library](out/validation/mos/direct/convergence/report.md) completed all three previously problematic HV curves individually at the original 33 mV spacing. See the [troubleshooting table](USAGE.md#convergence-and-unexpected-results) before relying on a completed log.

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

The [symbol gallery](out/validation/stdcells/symbols.svg) shows all 49 families. The converter reads the [IHP Xschem symbols](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13g2/libs.ref/sg13g2_stdcell/sym/xschem) and checks their signal names against SPICE. It adapts the gate and multiplexer drawings to the LTspice grid, adds explicit power pins and draws clock, polarity and function marks for storage and physical cells. The new artwork preserves existing LTspice pin positions and netlist order.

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

For feedback circuits that need Gmin stepping, try `.options itl1=500` on the schematic after checking reset, supplies and input states. This allows more DC iterations without changing the transient tolerances. In the [startup retest](out/validation/stdcells/startup.md), all six affected batches and the divider started directly on each solver. The library leaves the circuit-wide setting to the user. Run `python -B tools/check_logic_startup.py` after package verification to repeat those checks.

The [delay and power comparison](out/validation/stdcells/metrics.md) measures 203 output transitions per corner across 74 nonphysical cells. Median absolute delay differences ranged from 4.13 to 19.14 ps. The worst difference was 74.80 ps. The [divider flip-flop capture sweep](out/validation/stdcells/capture/report.md) agreed with PSP on all 34 TT trials at 5 fF per output. Data changing 75 ps before the clock was captured for both polarities. At 50 ps before the clock both models retained the previous value. This brackets a single test condition. Use characterized cell data for setup, hold and power budgets.

Run `python -B tools/logic_metrics.py` after the two-simulator vector tests to process their saved waveforms. Run `python -B tools/check_capture.py` to repeat the independent data timing sweep.

The [five-corner capture sweep](out/validation/stdcells/capture/corners.md) agreed on 102 of 106 trials. At a 100 ps data lead, PSP captured the new value and LTspice retained the old one for both data polarities at SS and rising data at SF and FS. Reproduce with `python -B tools/check_capture_corners.py`. Increasing the operating-point iteration limit does not correct timing differences.

## MOSFETs in the ZIP

Open [mos_sweep.cir](out/examples/mos_sweep.cir) and plot `-I(VD)` to compare three widths. Try [mos_inverter.cir](out/examples/mos_inverter.cir) for a CMOS transfer curve. The same four-pin X device computes its own operating point, terminal charges and noise inside LTspice. No extraction script is needed. The [capacitance](out/examples/mos_capacitance.cir) and [noise](out/examples/mos_noise.cir) examples each sweep three gate biases.

```spice
.lib "path/to/out/ihp_sg13g2_mos.lib" tt
X1 drain gate source bulk sg13_lv_nmos l=0.13u w=1u ng=1 m=1
X2 supply ground nmoscl_2
```

Use SI dimensions, total width `w`, finger count `ng` and multiplicity `m`. The five generated sections are `tt ss ff sf fs`. The [direct sweeps](out/validation/mos/direct/report.md) cover TT at 27 °C. They compare transfer curves, complex drain response, gate capacitance and drain noise. [Clamp checks](out/validation/mos/clamps/report.md) cover low-voltage DC and small-signal admittance only. They do not establish breakdown or pulse behavior.

The [LTspice sweep comparison](out/validation/mos/ltspice_sweeps/report.md) runs the installed ZIP in LTspice 26.2.1 under Wine with default tolerances. It covers 192 Id-Vg and Id-Vd curves for the four devices: four sizes including minimum L at TT, all four other corners at minimum L, and -40 °C and 125 °C. Every curve completed. The largest difference from ngspice PSP was 0.100% of |Id| where |Id| is above 1 nA and 0.1% of the curve's peak. The decks step by a 500th of the supply and sweep Id-Vd downward from the supply, because coarser or upward sweeps failed to converge (see the [troubleshooting table](USAGE.md#convergence-and-unexpected-results)). Run `make test-ihp-mos` from the repository root to repeat it.

The [additional corner checks](out/validation/mos/corners/report.md) compare DC operating current and 1 MHz to 100 GHz gate capacitance and complex drain response with ngspice PSP. Each of the four devices has one bias point per corner at SS (125 °C), FF (−40 °C), SF and FS (27 °C). The SS case uses two fingers at minimum length. FF uses minimum dimensions. Both mixed corners use two fingers, an extra 0.5 µm of length and 0.1 V reverse body bias. Geometry, temperature and process vary together, so these samples cannot isolate temperature dependence. Run `python -B tools/validate_mos_corners.py` to reproduce the comparisons.

- This quasi-static translation uses the standard PSP card. RF cards, non-quasi-static effects, correlated induced gate noise and mismatch are outside its scope. Frequency sweeps compare simulators and do not establish physical accuracy at 100 GHz.
- Large behavioral networks can take minutes to solve. The MOS library raises circuit-wide `itl1` and `itl2` to 300 to initialize helper nodes. Give high-impedance nodes a realistic DC path. A hot FF current-mirror amplifier timed out in direct noise analysis.
- For output curves, sweep the drain from the supply down to 0 V in steps of about a 500th of the supply.
- Use a single gate ramp and `.step` the drain bias separately. Large bias jumps in nested DC sweeps can produce nonfinite currents even if the LTspice log reports success. Check terminal biases as well as currents. At minimum HV NMOS size and 3.3 V drain bias the updated 101-point run took 18.84 s on the test machine. The earlier 1001-point retry took 115.15 s. These timings cover different point counts and do not predict a general speedup.

To reproduce the comparisons from `ihpsg13`, run `python -B tools/validate_mos_direct.py` and `python -B tools/validate_clamps.py` in the simulator environment below. After packaging, run `python -B tools/audit_coverage.py` to compare the source inventory, ZIP, symbol pins and validation reports.

## Experimental MOSFETs

Start with the [direct switching example](out/examples/mos_switching.cir). It completed a 9 ns inverter transient with 50 fF and 1 GΩ at TT, 27 °C. The maximum output difference from ngspice was 0.6302 mV on a 10 ps grid. The [simplified QS model](#nonlinear-dc-and-transient) remains available. Load only one MOS library at a time because both define the same transistor names. The source tree also offers [automatic bias extraction](#automatic-ac-and-noise) and [fixed-bias models](#fixed-bias-ac-and-noise) for AC and noise studies.

The direct inverter uses `.nodeset` so LTspice can solve the initial output voltage. The [current balance audit](out/validation/mos/balance/report.md) compares the previous forced initial voltage, shunt values and divider settings. Run `python -B tools/audit_mos_balance.py` against the ZIP. Shared generator settings live in [convergence.py](tools/convergence.py).

The direct converter floors the denominator inside the PSP impact-ionization exponent at 100 µV. This prevents a separate helper voltage of order 10³¹ near zero drain bias. The original current enable condition remains in place. The HV NMOS also bounds internal helper voltages at ±10⁵⁰ to keep intermediate Newton iterates finite. Neither change relaxes solver tolerances. The [convergence tests](out/validation/mos/direct/convergence/report.md) use saved ngspice references from `validate_mos_direct.py ng` and `validate_mos_switching.py`. Run `python -B tools/check_mos_convergence.py` after package verification. The extended geometry and corner results below predate these changes.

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
- The default varactor at `tt`, 27 °C meets its capacitance, RF Q and noise targets. The well resistance follows the PDK behavioral branch's noise behavior. The shot-noise bias circuit now rejects signal feedthrough down to 1 mHz. [Raw DC currents and full admittance](out/validation/varactor/report.md) still miss their targets. At 5 V, the ngspice terminal currents sum to 53.2 pA in magnitude. [Reconstructing the driven current](out/validation/varactor/sense.md) brings the DC errors within target but leaves 1.28% worst admittance error. Cold SS and hot FF spot checks lacked usable ngspice references.
- The ZIP contains deterministic corners. The optional [MOS sampling tool](#mos-process-and-mismatch-samples) generates separate libraries from the statistical cards.
- Packaged HBTs are isothermal. The [first thermal pilot](out/validation/hbt_selfheat/summary.json) missed both targets. The [DC thermal balance tool](out/validation/hbt_selfheat/balance/report.md) solves for steady-state junction temperature using LTspice VBIC sweeps and the PDK thermal resistance. All eight 27 °C cases passed the 3% collector-current and 0.5 mV base-emitter-voltage targets. At 125 °C the largest errors were 3.71% and 3.14 mV. Run `python -B tools/hbt_thermal_dc.py` to reproduce the CSV curves. They assume grounded emitter and substrate, fixed collector voltage and no thermal transients.
- The earlier native MOSFET fits missed the 3% on-current limit. The experimental PSP translation is separate from these fits. [MOSFET reference and fit results](out/validation/mos/report.md) · [BSIM4, ACM3, and HiSIM-HV investigation](out/validation/mos/model_investigation.md) · [Accuracy targets](out/feasibility.md)
- The MOS capacitor fits cover quasi-static charge and gate leakage from −1.5 to 1.5 V, with length and width from 1 to 30 µm, `ng=1`, `rfmode=0`, and temperatures from −40 to 125 °C. Both `pre_layout` settings are supported. Worst-case capacitance error on the held-out PSP grid was 0.51% for the n-type and 1.95% for the p-type. The 30 independent LTspice comparisons had a worst-case capacitance error of 1.02% and a worst-case leakage factor of 1.034. [MOS capacitor fit report](out/validation/moscap/report.md) · [LTspice comparisons](out/validation/moscap/ltspice.json)

## MOS process and mismatch samples

From `ihpsg13`, generate two independent shared process draws, each with two optional local offsets per device type.

```powershell
python -B tools/mos_process.py --seed 13 --count 2 --local 2
```

Use **one** generated file in place of the direct MOS library. For a netlist saved in `ihpsg13`, a matched-pair test can use the following circuit.

```spice
* Same process draw, independent local offsets
.include "out/process/13_local2/sample_0000.lib"
VG g 0 1.05
VD1 d1 0 1.5
VD2 d2 0 1.5
X1 d1 g 0 0 sg13_lv_nmos l=1u w=1u mm_id=1
X2 d2 g 0 0 sg13_lv_nmos l=1u w=1u mm_id=2
.op
.end
```

Compare `-I(VD1)` and `-I(VD2)`. Change the filename to `sample_0001.lib` for the next process draw. The same four MOS names and pin orders work with the existing symbols. Append `mm_id` to **SpiceLine**. Use integers from 1 through the requested local count. Reusing an ID on the same MOS type shares its offsets. Omitting the ID or using zero leaves only the shared process draw. LTspice interpolates fractional table indices and clamps out-of-range values, so avoid both. Keep drawn dimensions inside the model range.

The generator uses IHP's `mos_tt_stat` factors and independent standard normals for the mismatch wrapper's width, length, threshold and mobility offsets. Threshold and mobility spread scale with nominal area and multiplicity. The JSON beside each library records the draws. This experimental combination covers only the four direct MOS models. The checks replay fixed draws, without qualifying correlations, yield, RF behavior or statistical tails.

For the [shared process check](out/validation/mos/process/report.md), run `python -B tools/mos_process.py --count 2` then `python -B tools/check_mos_process.py`. For [local mismatch](out/validation/mos/process/local.md), generate the example above and run `python -B tools/check_mos_process.py --local`.

## Build and validate

Run `python -B tools/build.py` from `ihpsg13`. The build needs Python 3.10 or newer, NumPy, SciPy, the pinned `pdk` sources, the checked-in MOS capacitor and logic coefficients under `tools/fits`, and the sibling GF180 MOS templates. The [manifest](out/models/MANIFEST.json) records SHA-256 hashes, and the [conversion log](out/convert_log.md) records model details.

After rebuilding the ZIP at the repository root, run these checks from `ihpsg13`. The package tests use LTspice directly, without Docker. The coverage audit also reads existing comparison summaries.

```powershell
python -B tools/audit_coverage.py
python -B tools/verify_package.py
```

For the schematic check alone run `python -B tools/verify_symbols.py`. For a repeat score of the same extracted models and test decks use `python -B tools/verify_package.py --cached`. The cache lives in `out/.build`. Rerun the full verification after model or simulator changes.

The comparison scripts need NumPy, the local LTspice executable, and Docker with an iic-osic-tools container providing ngspice and the PDK's compiled OSDI models. Set the container name with `LTSPICE_PDK_CONTAINER` (default `chipalooza-sky130`) and the LTspice executable with `LTSPICE_EXE`. Run `python ../tools/fetch_pdks.py ihpsg13` first to fill `pdk/`. LTspice tests request six threads, and ngspice jobs use one worker thread each. The simulator paths are set in [tools/sim.py](tools/sim.py).

```powershell
python -B tools/validate_resistors.py
python -B tools/validate_capacitors.py
python -B tools/validate_diodes.py
python -B tools/validate_hbt.py
python -B tools/validate_varactor.py
```

To reproduce the MOS capacitor fit and its independent checks, run `tools/reference_moscap.py --resume`, `tools/fit_moscap.py`, `tools/convert_moscap.py`, and `tools/validate_moscap.py` in that order with Python.

The comparisons produce reports under `out/validation`, with separate rows for each geometry, corner, and temperature run. See the [resistor report](out/validation/resistors/report.md), [capacitor report](out/validation/capacitors/report.md), [diode report](out/validation/diodes/report.md), and [HBT report](out/validation/hbt/report.md) for measured errors and simulator differences.
