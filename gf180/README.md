# GF180MCU device library for LTspice

This library ports the nominal GF180D primitive models to LTspice 24.1.9 for Windows. The reference is ngspice 47 in iic-osic-tools, using the original `gf180mcuD` five-metal PDK with 1.1 µm top metal. The library preserves the PDK device names and uses SI geometry.

[Download GF180 for LTspice](../downloads/gf180.zip?raw=true)

| Family | Devices | LTspice sections |
|---|---|---|
| Core MOSFETs | `nfet_03v3`, `pfet_03v3`, `nfet_06v0`, `pfet_06v0`, `nfet_06v0_nvt`, and the `nfet_05v0` / `pfet_05v0` aliases | `tt ss ff sf fs` |
| Asymmetric MOSFETs | Four `*_dss` devices and the two `*_10v0_asym` models | `tt ss ff sf fs` |
| Junction diodes | Nine, including `diode_nd2ps_03v3`, `diode_pw2dw`, `diode_dw2ps`, and `sc_diode` | `ss` and `ff` follow the respective diode corners. `tt`, `sf`, and `fs` use typical. |
| Bipolars | Six vertical NPNs and four vertical PNPs | `ss` and `ff` follow the respective BJT corners. `tt`, `sf`, and `fs` use typical. |
| Resistors | Diffusion, n-well, poly, metal, and eFuse | Typical in all five sections |
| MIM capacitors | Twelve stack-specific models and the three legacy `cap_mim_*ff` names | Typical in all five sections |
| MOS capacitors | Eight `cap_nmos_*` and `cap_pmos_*` models | Typical in all five sections |

[Complete source inventory](out/inventory.md) · [Conversion log](out/convert_log.md)

## Install

1. In LTspice, find your **User Files** folder under **Settings → Search Paths**. On Windows it is usually `Documents\LTspice`.
2. Extract [`gf180.zip`](../downloads/gf180.zip?raw=true) and merge its `lib` folder into **User Files**.
3. Open `lib\sub\gf180\examples\inverter_tt.net` in LTspice and click **Run**. The same folder contains `all_families_tt.net`.

The symbols install under `lib\sym\gf180`. Press **F2** and browse to `gf180`. If the folder does not appear, add the installed `lib\sym` folder under **Settings → Search Paths → Symbol Search Paths**. Each primitive symbol uses `Prefix X` and the model's subcircuit pin order.

In your own schematic, add a quoted `.lib` directive using your **User Files** path and the corner you want.

```spice
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\gf180\gf180_ltspice.lib" tt
```

The model files are loaded through relative includes. Keep their directory structure. Run each corner in a separate simulation since a `.step` cannot select a `.lib` section.

## Usage

GF180 lengths and perimeters are in metres, and areas are in square metres. Use `u` for micrometres and `p` for square micrometres. Sky130's library uses numerical micrometre and square-micrometre arguments. GF180 keeps its original short device names and maps the PDK's `typical` corner to `tt`, with typical R/C included in each section.

```spice
* MOSFETs: drain gate source body
XN d g 0 0 nfet_03v3 l=0.28u w=1.2u nf=2 m=1
XP d g vdd vdd pfet_03v3 l=0.28u w=2u ad=-1 as=-1 pd=-1 ps=-1
* Diode: anode cathode
XD a k diode_nd2ps_03v3 area=4p pj=8u
* Three-terminal resistor: terminal 1, terminal 2, body
XR a b 0 ppolyf_u_1k r_length=10u r_width=1u
* Capacitors: pin 1 then pin 2 (B then G on installed xschem symbols)
XC 0 v cap_mim_2f0_m4m5_noshield c_length=10u c_width=10u
XM 0 g cap_nmos_03v3 c_length=10u c_width=4u
* BJT: C B E S for NPN, C B E for PNP
XQ c b e s npn_05p00x05p00 m=2
```

The translated diode models use the `X` element format. Change the leading `D` in a reference netlist to `X` and keep the model name, node order and geometry.

The MOS symbol defaults include the xschem junction geometry. Directly written core MOS wrappers default to zero for junction areas, perimeters and diffusion squares, as in the source subcircuits. Negative values for individual geometry arguments select the xschem formula for that argument. For example, `ad=-1` gives `floor((nf+1)/2)*W/nf*0.18u`. The xschem symbol shipped for `nfet_06v0_nvt` names `nfet_06v0`; the LTspice native symbol names `nfet_06v0_nvt`.

## 5 V standard cells

The GF180D foundry 7-track and 9-track libraries each provide 229 transistor-level subcircuits. The ZIP installs their symbol folders under `lib\sym\gf180` and their model decks under `lib\sub\gf180\stdcells`. Include the deck that matches the symbol library, along with the primitive models.

```spice
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\gf180\gf180_ltspice.lib" tt
.include "C:\Users\<you>\Documents\LTspice\lib\sub\gf180\stdcells\gf180mcu_fd_sc_mcu7t5v0.lib"
* Pin order: I ZN VDD VNW VPW VSS
XU1 in out vdd vdd 0 0 gf180mcu_fd_sc_mcu7t5v0__inv_1
```

For a single 5 V domain, connect `VDD` and `VNW` to 5 V and `VSS` and `VPW` to ground where those pins are present. The [pin and source manifest](out/stdcells/MANIFEST.json) gives the PDK pin order for every cell. Symbols reuse matching Sky130 HD drawings with GF180 pin names and order. Other cells use labeled boxes. The GF180 decks retain their transistor connections and geometry, with the two antenna diodes in each deck using the primitive port's `X` prefix.

To regenerate, place both foundry `.spice` decks under their original `pdk/libs.ref/<library>/spice/` paths and run `python tools/convert_stdcells.py`. The converter looks for Sky130 HD LTspice artwork in the adjacent `sky130/` directory. Use `--sky-symbols` to point at a different copy. Run `python tools/validate_stdcells.py` to check the pin orders and run the reference comparisons. [Standard-cell validation](out/validation/stdcells/report.md)

## How it works

### MOSFETs

BSIM4 level and version selectors are carried over from the source. The converter bakes corner-dependent model parameters with the GF180 statistics and mismatch switches at zero. Card evaluation runs without access to instance geometry. There are 16 bins each for the 3.3 V N and P models, two for `nfet_06v0`, and one each for `pfet_06v0` and `nfet_06v0_nvt`. The 5 V aliases use the corresponding 6 V cores at their own published dimensions.

Both simulators use total `W` for bin selection in native mode. The LTspice card boundaries reproduce ngspice 47's 1 nm boundary tolerance and source-model precedence while preserving physical `l`, `w` and `nf`. Every card has `rbodymod=0`. The 10 V models also preserve the external drift network's `W/nf` dependence. DSS and 10 V networks use the source multiplicity rules. `m` scales the BSIM4 core while the explicit access or drift network follows the PDK expressions. [Finger and bin verification](out/nf_bins/report.md)

### Diodes and capacitors

The diode junction uses explicit DC current and depletion charge with separate bottom and sidewall terms, including tunneling, injection knees, series resistance and their temperature coefficients. C(V) sits behind series resistance. `d_gmin` defaults to 1 pS to match the reference's shunt conductance and can be set per instance for comparisons with a different ngspice `gmin`. `perim=` is an alias for `pj=`.

MIM capacitors retain the active area, perimeter, temperature and leakage terms. MOS-cap charge is the analytic integral of the source differential capacitance. Reverse the MOS-cap nodes only when you intend to reverse its bias convention. Pin 1 is the xschem `B` terminal and pin 2 is `G`.

### Resistors and noise

Body, contact and parasitic terms are translated from the source. Explicit voltage-dependent resistors retain their noiseless behavioral implementation. This includes the metal resistors in the installed ngspice models, whose expressions contain voltage terms even when the associated coefficients are zero.

`gf180_fullnoise.lib` supplies thermal noise to the behavioral passive resistors using their zero-bias resistance. Load it in place of `gf180_ltspice.lib` with the same corner name. The source GF180 models have no `isnoisy=0` cases, so the sky130 `pdknoise` option does not apply. Resistor flicker, diode shot noise and the external DSS/LDMOS behavioral-resistor noise are outside this variant.

### Bipolars

Both polarities use vertical Gummel–Poon models. The converter explicitly applies ngspice temperature relations to the junction potentials, capacitances, saturation currents and temperature coefficients. LTspice uses a fixed 0.5 high-injection exponent. The source uses `nkf=0.584` for NPN and `0.4` for PNP, so the converter fits `ikf` and `ikr` over 1 µA to 1 mA and −40 to 125 °C. This is an approximation. [Per-device fit coefficients](out/convert_log.md)

## Regenerating

Use Python 3.10 or newer and NumPy. Run `python ../tools/fetch_pdks.py gf180` first to fill `pdk/` from an installed PDK or a container (see the top-level README). The model inputs are copied from the installed PDK's `libs.tech/ngspice` into `pdk/libs.tech/ngspice` alongside `pdk/.config/nodeinfo.json` and `pdk/libs.tech/xschem/gf180mcu_fd_pr`. Keep the `.spice` twins because ngspice's `.lib` statements reference them. The container must have the original `gf180mcuD` and its ngspice executable under `/foss`.

```powershell
python tools/inventory.py --probe --bintest
python tools/verify_nf_bins.py
python tools/convert.py
python tools/validate.py
python tools/validate_noise.py
python tools/validate_extra.py
python tools/validate_closeout.py
```

The converter writes the nominal library, optional full-noise library, per-corner models, symbols, examples and conversion log. `out/MANIFEST.json` hashes the source snapshot and generated outputs. The validation commands accept the LTspice path and container name as flags. They run LTspice serially.

## Validation

- [Library comparison](out/validation/library/report.md) records the worst values and their bias, geometry, corner and temperature. Core MOS and 10 V sweeps cover all five corners at 27 °C and typical-corner spot checks at −40 and 125 °C. Diode and BJT sweeps cover the three distinct family corners at all three temperatures. Passive and MOS-cap sweeps cover the typical section at all three temperatures. The hot 10 V run uses a 1 pA absolute current tolerance so the ngspice low-drain sweeps converge.
- [Finger and bin verification](out/nf_bins/report.md) covers 2,005 geometries across all core corners as well as representative width-limit cases and native `nf`/`m` measurements.
- [Charge and access-network checks](out/validation/charge/report.md) cover all eight MOS-cap transient ramps from −40 to 125 °C, 10 V drain capacitance at full drain bias, and `m=1`/`m=3` on the asymmetric MOS wrappers. The worst MOS-cap ramp difference was 0.044% of full scale.
- [Model diagnostics](out/validation/model_diagnostics/report.md) compare the fitted BJTs with the original `ikf`/`ikr` values and repeat the cold 10 V gate sweep with lower `gmin`. Both example decks also ran in LTspice 24.1.9.
- [Resistor-noise comparison](out/validation/noise/report.md) covers all 23 resistor and eFuse wrappers at zero DC bias. At 1 kHz the default variant matches the nonzero ngspice densities within 0.00081%. The full-noise variant matches ideal thermal noise within 0.000048%, with identical zero-bias AC impedances. For noiseless reference devices the LTspice residual was at most 0.12 fV/√Hz.

## Pitfalls

- Keep the four MOS pins in D–G–S–B order, and connect the DSS body as in the layout. The 10 V drain and source are asymmetric.
- The NPN substrate is a fourth pin. The PNP uses the three source terminals with the substrate collector.
- The MIM library contains model data for several metal stacks, including M5–M6. Physical layout in GF180D is limited to its five-metal stack and available MIM primitive.
- BJT high-injection error grows outside the fit range. At 125 °C the worst Gummel differences were 20.0% for collector current at 8.84 mA and 14.8% for base current at 4.80 mA. The fit targets intrinsic collector current, and the simulator's fixed 0.5 exponent also affects gain and stored charge through base-charge roll-off.
- The worst BJT gain differences at 1, 10 and 100 µA were 0.26%, 2.38% and 10.47%. The corresponding base-emitter voltage differences were 0.08, 0.75 and 3.59 mV. The 1.14% Cbe outlier occurs at forward bias (0.60 V, FF, 125 °C), where the measurement includes diffusion charge.
- The 131% relative BJT output-current case occurs beside the collector-current sign change in saturation. At SS, 125 °C and |VCE|=0.20 V, `pnp_10p00x00p42` measured 1.51 µA in ngspice and 3.49 µA in LTspice. The 1.98 µA difference is 0.153% of that trace's full scale. Across all output traces the worst full-scale difference is 4.93%.
- The 10 V gate-sweep outliers above 1% occur in the −40 °C, 10 V drain-bias subthreshold samples. The worst relative current error is 1.70% at 1.18 nA, where the absolute difference is 20 pA. The offset affects gm/Id because Id is its denominator. Reducing `gmin` from 1 pS to 1 fS in both simulators removed that offset at the worst point, confirming a difference in simulator leakage conductance.
- Sweep temperature with `.step temp`, not `.dc temp`. LTspice does not re-evaluate parameter or behavioral expressions during a `.dc temp` sweep, so only the core MOSFETs follow the sweep. Diodes, resistors, eFuses, BJTs, the MIM temperature terms and the DSS/LDMOS networks stay at their 27 °C values, and LTspice prints a warning in the log. ngspice's `.dc temp` does track these devices. With `.step temp`, a `diode_nd2ps_03v3` at 0.6 V and a `ppolyf_u_1k` matched the ngspice `.dc temp` currents at −40 and 125 °C to four significant figures. `.temp` and per-instance `dtemp` work as expected.
- Diode sidewall depletion charge steps when the junction crosses half the sidewall built-in potential under forward bias. This happens between 0.19 and 0.47 V, depending on the device. ngspice 47 uses the bottom-junction `F1` constant in its forward sidewall charge, and the port reproduces it. The step is the sidewall zero-bias capacitance multiplied by −0.09 to +0.17 V, and it applies to the standalone diodes and to the junctions inside the resistor wrappers. C(V) is unaffected, and `sc_diode` has no step because its sidewall capacitance is zero. In transient analysis the step produces a short current spike as the forward voltage crosses that point.
- Use the same diode `d_gmin` and ngspice `gmin` when comparing pA-level leakage. The port supplies a standalone charge element and behavioral current law, so diode shot noise is outside the validation scope.

## Known limits

The library uses deterministic corners with mismatch and global statistical variation disabled. It covers the installed GF180 primitive model decks for the named device families. The model data is copyright GlobalFoundries PDK Authors and licensed under Apache-2.0.

## Roadmap

Open items include native-equivalent resistor flicker and diode shot noise, statistical models, and extending the BJT fit for high-injection operating points.
