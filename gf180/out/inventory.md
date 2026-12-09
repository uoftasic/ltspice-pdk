# GF180MCU device inventory

Phase 1 of the GF180 device library for LTspice. `inventory.json` lists every physical card,
its source line, owner, declared level/version and parameter names. It also records the exact
bin rectangles by resolved corner, all subcircuit headers, section imports and xschem templates.

Regenerate from the local `pdk/` snapshot and the running iic-osic-tools container with
`python tools/inventory.py --probe --bintest`.

## Reference PDK and file layout

Variant `gf180mcuD`. The installed `nodeinfo.json` identifies `METAL5`, 1.1 µm-thick top metal,
and `MIM_2P0` (2 fF/µm²). The Magic technology file independently declares Metal5 routing.
The build is open_pdks `1.0.608` (`1689ac3f2dc763876eaf967227c7dfe831b031ae`), with
primitive models `4d0b4cef59c7686fac5fd3f4c6fb41d251d1f90c`.

Reference `ngspice-47` ran in iic-osic-tools container `iic-osic-tools_xvnc`.
`gf180mcuC` was absent from `/foss/pdks`. The program matched the snapshot metadata and the four
canonical source file hashes and their four `.spice` aliases against the running container. In Docker the decks are at
`/foss/pdks/gf180mcuD/libs.tech/ngspice` under the installed `gf180mcuD` symlink.

| Files in `libs.tech/ngspice/` | Role | Source SHA-256 |
|---|---|---|
| `design.ngspice`, `design.spice` | Global settings and statistics/noise switches | `7e222f050318388f37543a64fbd0be55cc15e4b93f57501a09f7c159c4c9e561` |
| `sm141064.ngspice`, `sm141064.spice` | Core devices and family corners | `69a7ab877344a6d477fdd11440457f64e7ad88a624504a737a161da463de8bc8` |
| `sm141064_mim.ngspice`, `sm141064_mim.spice` | MIM subcircuits imported by `sm141064` | `9b85cd009968d9aeb6b61046b24a63f39d6a463c4e4aee3949c8fd183c06666f` |
| `smbb000149.ngspice`, `smbb000149.spice` | Asymmetric 10 V MOS and its own corners | `8a8d44d5f13d4a097e86fab598e97e82bb726af1cc01eb6d500739766dfd9363` |

The `.spice` files are byte-identical twins and required by the internal `.lib` directives.
The installed xschem device symbols are under `libs.tech/xschem/gf180mcu_fd_pr/`.

## Corner sections

Start the ngspice deck with `.include …/design.ngspice`, then select a `.lib` section for
each family in use. The proposed LTspice library maps the following source sections.

| Family | Entry file | Available deterministic sections | Proposed LTspice behavior |
|---|---|---|---|
| Core MOS | `sm141064.ngspice` | `typical`, `ss`, `ff`, `sf`, `fs` | `tt→typical`, `ss`, `ff`, `sf`, `fs` |
| BJT | `sm141064.ngspice` | `bjt_typical`, `bjt_ss`, `bjt_ff` | Typical at `tt/sf/fs`, matching `ss/ff` at those corners |
| Diode | `sm141064.ngspice` | `diode_typical`, `diode_ss`, `diode_ff` | Typical at `tt/sf/fs`, matching `ss/ff` at those corners |
| Resistor and eFuse | `sm141064.ngspice` | `res_typical`, `res_ss`, `res_ff` | `res_typical` for all five |
| MIM | `sm141064.ngspice` | `mimcap_typical`, `mimcap_ss`, `mimcap_ff` | `mimcap_typical` for all five |
| MOS cap | `sm141064.ngspice` | `moscap_typical`, `moscap_ss`, `moscap_ff` | `moscap_typical` for all five |
| Asymmetric 10 V MOS | `smbb000149.ngspice` | `typical`, `ss`, `ff`, `sf`, `fs` | Own five sections, if validated |

The 3.3 V core decks have separate bin cards for all five corners. The 6 V families
reuse their `_t` card sections across all five and change the corner parameters upstream of those cards.
The shared access resistors in the DSS cards also have their own corner parameters.

All `.lib` headers, including helper and statistical sections, in file order

- `design.ngspice` — global settings only
- `sm141064.ngspice` — `typical`, `ff`, `ss`, `fs`, `sf`, `bjt_typical`, `bjt_ss`, `bjt_ff`, `diode_typical`, `diode_ss`, `diode_ff`, `res_typical`, `res_ss`, `res_ff`, `mimcap_typical`, `mimcap_ss`, `mimcap_ff`, `moscap_typical`, `moscap_ff`, `moscap_ss`, `statistical`, `noise_corner`, `nfet_03v3_t`, `nfet_03v3_f`, `nfet_03v3_s`, `nfet_03v3_fs`, `nfet_03v3_sf`, `pfet_03v3_t`, `pfet_03v3_f`, `pfet_03v3_s`, `pfet_03v3_fs`, `pfet_03v3_sf`, `nfet_06v0_t`, `nfet_06v0_nvt_t`, `pfet_06v0_t`, `dio`, `res`, `cap_mim`, `moscap`, `nfet_03v3_stat`, `pfet_03v3_stat`, `nfet_06v0_nvt_stat`, `pfet_06v0_stat`, `efuse`, `fets_mm`, `res_statistical_par`, `res_statistical`, `bjt_statistical`, `bjt_mc`, `mimcap_statistical`
- `sm141064_mim.ngspice` — `cap_mim_new`
- `smbb000149.ngspice` — `typical`, `ss`, `ff`, `sf`, `fs`, `statistical`, `noise_corner`, `nfet_10v0_asym_t`, `pfet_10v0_asym_t`

## Devices, model levels and geometry

| Model/wrapper base | Cards per corner | L bounds (µm) | W bounds (µm) | Card level/version | `rbodymod` |
|---|---:|---|---|---|---|
| `nfet_03v3` | 16 | 0.28–0.5, 0.5–1.2, 1.2–10, 10–50.001 | 0.22–0.5, 0.5–1.2, 1.2–10, 10–100.001 | `54/4.5` | `0` |
| `pfet_03v3` | 16 | 0.28–0.5, 0.5–1.2, 1.2–10, 10–50.001 | 0.22–0.5, 0.5–1.2, 1.2–10, 10–100.001 | `54/4.5` | `0` |
| `nfet_06v0` | 2 | 0.6–0.7, 0.7–50.001 | 0.3–100.001 | `54/4.5` | `0` |
| `pfet_06v0` | 1 | 0.5–50.01 | 0.3–100.01 | `54/4.6` | `0` |
| `nfet_06v0_nvt` | 1 | 1.8–50.01 | 0.8–100.01 | `54/4.6` | `0` |
| `nfet_10v0_asym_core` | 1 | 0.6–20.01 | 4–50.01 | `54/4.6` | `0` |
| `pfet_10v0_asym_core` | 1 | 0.6–20.01 | 4–50.01 | `54/4.6` | `0` |

A geometry must fit a rectangle from the JSON. The ranges above list distinct intervals
on each axis. The published maximum limits already include small offsets on several cards.
The native 6 V device has one continuous rectangle.

The regular 3.3/6 V parts are `X` wrappers around top-level binned cards. `fets_mm` adds
mismatch through `delvto` and `mulu0`. `nfet_06v0_nvt` wraps its card directly. The 5 V
aliases `nfet_05v0` and `pfet_05v0` have their own wrappers and use the corresponding 6 V
core cards at their 5 V dimensions. The four additional wrappers `nfet_03v3_dss`,
`pfet_03v3_dss`, `nfet_06v0_dss`, and `pfet_06v0_dss` add source/drain access resistors
and body junctions through private `nplus_u_m1`, `pplus_u_m1`, `nplus_u_m2`, `pplus_u_m2`.

| Family | Devices in deterministic sections | Cards |
|---|---|---|
| BJT | `pnp_10p00x00p42`, `pnp_05p00x00p42`, `pnp_10p00x10p00`, `pnp_05p00x05p00`, `npn_10p00x10p00`, `npn_05p00x05p00`, `npn_00p54x16p00`, `npn_00p54x08p00`, `npn_00p54x04p00`, `npn_00p54x02p00` | 10 Gummel–Poon cards, level 1, version implicit |
| Diode | `diode_nd2ps_03v3`, `diode_pd2nw_03v3`, `diode_nd2ps_06v0`, `diode_pd2nw_06v0`, `diode_nw2ps_03v3`, `diode_nw2ps_06v0`, `diode_pw2dw`, `diode_dw2ps`, `sc_diode` | 9 standalone D cards, level 3, version implicit |
| Resistor and eFuse | `nplus_u`, `pplus_u`, `nplus_s`, `pplus_s`, `nwell`, `npolyf_u`, `ppolyf_u`, `npolyf_s`, `ppolyf_s`, `ppolyf_u_1k`, `ppolyf_u_2k`, `ppolyf_u_1k_6p0`, `ppolyf_u_2k_6p0`, `ppolyf_u_3k`, `rm1`, `rm2`, `rm3`, `rm4`, `tm6k`, `tm9k`, `tm11k`, `tm30k`, `efuse` | 23 R and 9 C cards (implicit level/version), 5 embedded level-3 diodes |
| MIM | `cap_mim_1f5_m2m3_noshield`, `cap_mim_1f0_m2m3_noshield`, `cap_mim_2f0_m2m3_noshield`, `cap_mim_1f5_m3m4_noshield`, `cap_mim_1f0_m3m4_noshield`, `cap_mim_2f0_m3m4_noshield`, `cap_mim_1f5_m4m5_noshield`, `cap_mim_1f0_m4m5_noshield`, `cap_mim_2f0_m4m5_noshield`, `cap_mim_1f5_m5m6_noshield`, `cap_mim_1f0_m5m6_noshield`, `cap_mim_2f0_m5m6_noshield` | 12 C cards, implicit level/version |
| MOS cap | `cap_nmos_03v3`, `cap_pmos_03v3`, `cap_nmos_06v0`, `cap_pmos_06v0`, `cap_nmos_03v3_b`, `cap_pmos_03v3_b`, `cap_nmos_06v0_b`, `cap_pmos_06v0_b` | 8 behavioral C elements, no cards |

BJTs are six vertical NPN and four vertical PNP layouts, including both PNP stripe sizes.
The NPN cards specify `subs=1` and have `C B E S` pins. The PNP cards omit `subs`
and have `C B E` pins. `nkf=0.584` (NPN) and `0.4` (PNP) appear on all ten cards.
[GF180MCU BJT model documentation](https://gf180mcu-pdk.readthedocs.io/en/latest/analog/model_parameters/LV/LV_5.html)

The legacy MIM helper section `cap_mim` defines three more names, `cap_mim_1f0ff`,
`cap_mim_1f5ff`, and `cap_mim_2f0ff`, which ship with the xschem symbols. The normal
MIM sections instead import the 12 `*_m2m3/m3m4/m4m5/m5m6_noshield` variants. The M5–M6
models exist in the deck even though D has five routing metals.

## Units, xschem and multiplicity

There is no `.option scale` in these decks. Use SI lengths/perimeters and square metres for
areas throughout the library (e.g. `l=0.28u`, `w=1u`, `ad=0.18p`). This differs from sky130's
numeric micrometre and square-micrometre convention. Core MOS pins are `D G S B`, while the
two-pin diode primitive takes anode then cathode. The MIM and MOS-cap symbols map pin 1 to
`B` and pin 2 to `G`; preserve the netlisted order and verify biased MOS-cap orientation.

The core MOS xschem formats pass `L W nf ad as pd ps nrd nrs sa sb sd m`. There is no
`mult` field. PDK MOS wrappers pass `m` to the core and use `par` in mismatch geometry.
The wrapper headers accept `dtemp`, but the ordinary MOS `m0` lines do not pass it through.
With `wf=W/nf` and `d=0.18u`, the installed symbols emit the following geometry.

- `ad=int((nf+1)/2)*wf*d`, `as=int((nf+2)/2)*wf*d`.
- `pd=2*int((nf+1)/2)*(wf+d)`, `ps=2*int((nf+2)/2)*(wf+d)`.
- `nrd=nrs=d/W`, `sa=sb=sd=0` by default.

The installed `nfet_06v0_nvt.sym` actually names `nfet_06v0`
in its template. The standalone native wrapper in the deck is `nfet_06v0_nvt`.
Keep both model names distinct and generate the native LTspice symbol from its actual wrapper.
Diode symbols emit a `D` element with `area=W*L`, `pj=2*W+2*L`, and `m`. A translated
diode subcircuit needs an `X` instance with the same model name, pin order and geometry.

### Measured width used for bin selection

`nfet_03v3`, typical, L = 0.30 µm. ngspice `show` reads the actual model name from the
original PDK wrapper. LTspice compares the binned instance against matching unbounded
copies of the real cards, with a 50 mV threshold marker on `.12` to resolve the edge.

| W total (µm) | `nf` | W/`nf` (µm) | ngspice | LTspice |
|---:|---:|---:|---|---|
| 9.999 | 1 | 9.999 | `nfet_03v3.8` | `nfet_03v3.8` |
| 10 | 1 | 10 | `nfet_03v3.12` | `nfet_03v3.8` |
| 10.00000001 | 1 | 10.00000001 | `nfet_03v3.12` | `nfet_03v3.12` |
| 10.001 | 1 | 10.001 | `nfet_03v3.12` | `nfet_03v3.12` |
| 12 | 1 | 12 | `nfet_03v3.12` | `nfet_03v3.12` |
| 12 | 4 | 3 | `nfet_03v3.12` | `nfet_03v3.12` |
| 3 | 1 | 3 | `nfet_03v3.8` | `nfet_03v3.8` |

Both simulators select by total W in this test. The four-finger device selects the
same card as the 12 µm single-finger control. The 3 µm single-finger control selects
the other card.
At exactly 10 µm ngspice selects the upper bin and LTspice selects the lower one.
Multiplying W by `1+1e-9` aligns the selection in this fixture.
Multi-finger currents and capacitances require separate comparison.

## 10 V asymmetric topology

`smbb000149.ngspice` defines `nfet_10v0_asym` and `pfet_10v0_asym` as four-pin subcircuits.
Each has one level-54 version-4.6 BSIM4 core, a temperature-dependent drain drift resistor
in series with a second resistor that depends on `V(d,s)` or `V(s,d)`, and four external
capacitors. The drift path uses `w/nf`, even though this is independent of core binning.
The wrappers use different drain lengths in their default junction geometry: 1.48 µm (N)
and 1.78 µm (P), with 0.48 µm at the source for each. The xschem 10 V symbols reproduce
those formulas with total W, leave `nrd/nrs=0`, and use the same `nf`/`m` fields as core MOS.

## Constructs to resolve for LTspice

Counts are per canonical `.ngspice` file, including helper and statistical sections. Each
identical `.spice` twin has the same counts. SPICE comment lines are excluded. The `tc1/tc2`
row counts assignments on R elements separately from model-card temperature coefficients.

| Construct | `design.ngspice` | `sm141064.ngspice` | `sm141064_mim.ngspice` | `smbb000149.ngspice` |
|---|---:|---:|---:|---:|
| `agauss()` | 0 | 121 | 0 | 12 |
| `gauss()` | 0 | 0 | 0 | 0 |
| `aunif()` | 0 | 0 | 0 | 0 |
| `unif()` | 0 | 0 | 0 | 0 |
| `nint()` | 0 | 0 | 0 | 0 |
| `int()` | 0 | 0 | 0 | 0 |
| `tanh()` | 0 | 8 | 0 | 2 |
| `.if` | 0 | 0 | 0 | 0 |
| `.elseif` | 0 | 0 | 0 | 0 |
| `.else` | 0 | 0 | 0 | 0 |
| `.endif` | 0 | 0 | 0 | 0 |
| `.func` | 0 | 0 | 0 | 0 |
| `.option` | 0 | 0 | 0 | 0 |
| `q=` | 0 | 0 | 0 | 0 |
| `dtemp=` | 0 | 168 | 28 | 2 |
| `tlev=` | 0 | 9 | 0 | 0 |
| `tlevc=` | 0 | 33 | 0 | 0 |
| `tref=` | 0 | 39 | 0 | 0 |
| `nkf=` | 0 | 10 | 0 | 0 |
| `subs=` | 0 | 6 | 0 | 0 |
| `area=` | 0 | 26 | 0 | 0 |
| `pj=` | 0 | 26 | 0 | 0 |
| `perim=` | 0 | 0 | 0 | 0 |
| `isnoisy=` | 0 | 0 | 0 | 0 |
| `noise=` | 0 | 13 | 0 | 0 |
| `delvto=` | 0 | 21 | 0 | 0 |
| `mulu0=` | 0 | 21 | 0 | 0 |
| `par=` | 0 | 66 | 12 | 2 |
| `mult=` | 0 | 0 | 0 | 0 |
| `temper` | 0 | 111 | 0 | 4 |
| `^` | 0 | 0 | 0 | 0 |
| `**` | 0 | 2 | 0 | 0 |
| `ternary ?` | 0 | 30 | 0 | 0 |
| `== or !=` | 0 | 60 | 0 | 12 |
| `zero ibe or ibc` | 0 | 0 | 0 | 0 |
| `BJT tX1/tX2` | 0 | 56 | 0 | 0 |
| `diode tunneling assignments` | 0 | 16 | 0 | 0 |
| `$ comments` | 0 | 0 | 0 | 0 |
| `; comments` | 0 | 0 | 0 | 0 |
| `tc1/tc2 on R element` | 0 | 2 | 8 | 4 |
| `tc1/tc2 on V/I-dependent R` | 0 | 0 | 0 | 0 |
| `voltage/current-dependent R element` | 0 | 37 | 0 | 2 |
| `C= on C element` | 0 | 8 | 0 | 6 |
| `voltage/current-dependent C element` | 0 | 8 | 0 | 0 |
| `quoted assignments` | 0 | 1892 | 76 | 111 |

`temper+dtemp` occurs in devices with explicit temperature equations. Diode cards
add level-3 tunneling and sidewall parameters (`jtun`, `jtunsw`, `ntun`, `xtitun`, `jsw`,
`cjp`, `php`) as well as diode temperature coefficients. Many resistor bodies look
voltage-dependent syntactically but their nominal `r_vc1/r_vc2` values are zero. The model
cards also specify flicker-noise coefficients, so thermal and flicker noise need direct tests.

## LTspice parameter probes

LTspice 24.1.9 for Windows ran the cases serially. Each probe tries the union of names
from all physical cards in a model type/level/version group, with one name on each source line.
An intentionally invalid sentinel confirms that the parser reports unknown parameters.
Each usable probe also completed an operating point. Recognition alone does not establish
that LTspice applies the same equations or accepts all parameter values.

| Card group | Names tested | Source level/version | LTspice outcome |
|---|---:|---|---|
| `c` | 5 | implicit / implicit | Rejected `cap`. Follow-up: All names recognized. [Deck](probe/c_retry_1.net) |
| `d` | 36 | 3 / implicit | Rejected `level`. Follow-up: Unknown `area`, `cjp`, `cta`, `ctp`, `ikr`, `js`, `jsw`, `jtun`, `jtunsw`, `ntun`, `pb`, `php`, `pj`, `tcv`, `tlev`, `tlevc`, `tpb`, `tphp`, `trs`, `xtitun`. [Deck](probe/d_3_retry_1.net) |
| `nmos` | 387 | 54 / 4.5 | All names recognized. [Deck](probe/nmos_54_4p5.net) |
| `nmos` | 366 | 54 / 4.6 | All names recognized. [Deck](probe/nmos_54_4p6.net) |
| `npn` | 46 | 1 / implicit | Unknown `nkf`, `tbf1`, `tbf2`, `tbr1`, `tne1`, `tnf1`, `tnr1`. [Deck](probe/npn_1.net) |
| `pmos` | 251 | 54 / 4.5 | All names recognized. [Deck](probe/pmos_54_4p5.net) |
| `pmos` | 270 | 54 / 4.6 | All names recognized. [Deck](probe/pmos_54_4p6.net) |
| `pnp` | 51 | 1 / implicit | Unknown `ctc`, `cte`, `nkf`, `tbf1`, `tbf2`, `tlevc`, `tvjc`, `tvje`. [Deck](probe/pnp_1.net) |
| `r` | 7 | implicit / implicit | All names recognized. [Deck](probe/r.net) |

## Conversion and validation plan

1. **Core MOS first.** Use the shape of the sky130 wrappers with SI geometry and the name-preserving
   GF180 entry points. Select bins using the measured width basis and preserve native `nf` if both
   simulators agree. Apply the `1+1e-9` nudge where needed for edge parity. Compare maxima first,
   because the source already extends several bounds. Retain the intended out-of-range behavior.
   Every inventoried card has `rbodymod=0`, so no body-resistance scaling is expected. Bake card
   expressions by corner with both statistical switches off and assert that no baked card value
   references instance geometry. Keep `m` as the electrical multiplicity. Use the 0.18 µm formulas on
   generated symbols and preserve PDK zero junction defaults for direct `X` netlists. Carry the 5 V
   aliases with their own wrapper defaults. Track DSS separately from the five core devices and
   apply the diode/resistor translations to its access network before testing it. Validate Id–Vgs,
   Id–Vds, gm/Id, Cgg and Cdd across all five corners, through both dimensions' bin edges, at minimum
   and large geometries, and for multiple `nf` and `m`. Spot-check at −40 and 125 °C.
2. **Junction diodes.** Port SI area/perimeter, `tlev` and `tlevc` explicitly. Start with the sky130
   temperature and depletion-charge treatment, and derive the GF180 level-3 tunneling contribution
   from the ngspice implementation. Compare forward, leakage, breakdown and C–V at several temperatures
   and geometries. Prove that the converted `X` syntax fits the xschem import flow.
3. **Resistors and MIM.** Use typical R/C inside `tt ss ff sf fs` as the contract requests. Preserve
   contact/body partitioning, junctions and capacitor density/edge terms. Test `s`, `par`, `dtemp`
   and electrical `m` independently. Measure I–V and body capacitance, including at temperature
   extremes, plus thermal and flicker noise. Add noise variants only if measurements establish the
   same issue as sky130. Verify the legacy MIM names used by installed symbols against the `cap_mim`
   helper and restrict physical stack claims to GF180D. Include or explicitly log other stack cells
   and the eFuse.
4. **BJTs.** Preserve the substrate connection and verify vertical PNP saturation behavior.
   Implement the source temperature coefficients, confirm `dtemp` behavior, and fit `nkf` only after
   establishing the error without a fit. Compare Gummel and output sweeps, Vbe, beta, and Cbe/Cbc
   at the specified temperatures. Log any high-injection approximation and its current range.
5. **MOS caps and 10 V last.** Establish whether ngspice's voltage-dependent `C=` is equivalent
   to the specified differential charge before implementing LTspice `Q=`. Check fixed-bias C–V
   and transient charge. For the asymmetric MOS models, port the drift path and added capacitors,
   then test full 10 V drain sweeps, forward/reverse orientation, multi-finger and temperature cases.
   Defer devices whose current or charge cannot be matched with a documented error envelope.
6. **Packaging and final validation.** Keep the exact PDK device names and generate one `Prefix X`
   symbol per released device from its pin order. Record source/output SHA-256 and every conversion,
   approximation, dropped parameter and skipped device. Run the original PDK in container ngspice
   and LTspice serially. Report worst cases per metric and explain each outlier above 1% in Pitfalls.
   Write the final README using sky130's structure, with GF180 units, corner names and pin orders.
