# IHP SG13G2 models for LTspice

For the copy-in preview ZIP, follow the [repository installation guide](../README.md#install-on-windows). The paths below apply when using the converter output directly.

The libraries use IHP-Open-PDK model data pinned to `e73adb4045731ddec21634146d536380057f6a26`. They target LTspice 24.1.9. Keep the `out/models` directory beside the active and passive libraries when moving them into a project. The MOS capacitor library is standalone.

The port covers deterministic passive devices, diodes, isothermal HBTs, fitted MOS capacitors, and an experimental HV varactor. The PSP MOSFETs and ESD MOS clamps still need validated fits.

```spice
.lib "path/to/out/ihp_sg13g2.lib" tt
.lib "path/to/out/ihp_sg13g2_passives.lib" typ
.lib "path/to/out/ihp_sg13g2_moscaps.lib" typ
XQ collector base emitter substrate npn13G2 Nx=2
XR plus minus substrate rsil l=2u w=0.5u
XC plus minus cap_cmim l=7u w=7u
XM gate substrate sg13_moscap_n l=3u w=5u
```

Open [the example netlist](out/examples/hbt_bias.cir) in LTspice and run the DC sweep. Plot `-I(VC)` for collector current and `-I(VB)` for base current. The example exercises both libraries.

## Library coverage

| Library | Devices |
| --- | --- |
| `ihp_sg13g2.lib` | `npn13G2`, `npn13G2l`, `npn13G2v` and their `_5t` variants, `pnpMPA`, `dantenna`, `dpantenna`, `isolbox`, `dpwdnw`, `ddnwpsub`, `schottky_nbl1`, `diodevdd_2kv`, `diodevdd_4kv`, `diodevss_2kv`, `diodevss_4kv`, `sg13_hv_svaricap` |
| `ihp_sg13g2_passives.lib` | `rsil`, `rppd`, `rhigh`, `ptap1`, `ntap1`, `Rparasitic`, `cparasitic`, `cap_cmim`, `cap_rfcmim`, `cap_cmomi`, `cap_cmomf`, `bondpad` |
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
- The varactor is a behavioral implementation of MOSVAR. Gate initial conditions from `ic_` and capacitor initial voltages from `ic` can be set with an LTspice `.ic` directive.
- The default varactor at `tt`, 27 °C meets its capacitance and RF Q targets. DC terminal currents, full admittance, and noise still show discrepancies. The cold slow-corner and hot fast-corner spot checks could not produce a usable ngspice reference. [Varactor comparison](out/validation/varactor/report.md)
- The library covers deterministic process corners. PDK mismatch, statistical corners, and Monte Carlo remain outside this release.
- In the HBT self-heating pilot, the voltage-shift prototype missed the 3% collector-current and 0.5 mV base-emitter-voltage targets. Isothermal HBTs remain the available model. [Self-heating pilot results](out/validation/hbt_selfheat/summary.json)
- The PSP-based LV/HV MOSFETs and MOS ESD clamps remain open. Geometry scaling reduced the worst LV nMOS on-current error from 158% to 59%. All four nominal MOSFET candidates still exceed the 3% on-current limit. [MOSFET reference and fit results](out/validation/mos/report.md) · [BSIM4, ACM3, and HiSIM-HV investigation](out/validation/mos/model_investigation.md) · [Accuracy targets](out/feasibility.md)
- The MOS capacitor fits cover quasi-static charge and gate leakage from −1.5 to 1.5 V, with length and width from 1 to 30 µm, `ng=1`, `rfmode=0`, and temperatures from −40 to 125 °C. Both `pre_layout` settings are supported. Worst-case capacitance error on the held-out PSP grid was 0.51% for the n-type and 1.95% for the p-type. The 30 independent LTspice comparisons had a worst-case capacitance error of 1.02% and a worst-case leakage factor of 1.034. [MOS capacitor fit report](out/validation/moscap/report.md) · [LTspice comparisons](out/validation/moscap/ltspice.json)

## Build and validate

Run `python -B tools/build.py` from the project root. The build needs Python 3.10 or newer, NumPy, SciPy, the checked-out `pdk` sources, and the verified MOS capacitor coefficients under `tools/fits`. The [manifest](out/models/MANIFEST.json) records SHA-256 hashes, and the [conversion log](out/convert_log.md) records model details.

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
