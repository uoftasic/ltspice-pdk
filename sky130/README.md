# sky130A device library for LTspice

An LTspice port of the SkyWater sky130A device models. It is tested on **LTspice 24.1.9** for
Windows. A deterministic Python converter generates it from the PDK, and it is checked against
ngspice-47 running the original PDK.

* **MOSFETs:** the five 1.8 V devices, the native `nfet_03v3_nvt` / `nfet_05v0_nvt` and the
  5 V / 10.5 V `n/pfet_g5v0d10v5`. **Every BSIM4 bin** is kept, for the process corners
  **tt, ff, ss, fs, sf**.
* **Junction diodes, varactors and bipolars:** follow the same MOSFET corners.
* **Resistors, MIM and VPP capacitors:** in a separate library, for the R/C corners
  **typical, ll, hh, hl, lh**.

| family | devices | library | corners |
|---|---|---|---|
| MOSFETs | `nfet_01v8` (180 bins), `pfet_01v8` (108), `nfet_01v8_lvt` (88), `pfet_01v8_lvt` (48), `pfet_01v8_hvt` (198) | `sky130_ltspice.lib` | tt ff ss fs sf |
| MOSFETs, native / 10.5 V | `nfet_03v3_nvt` (9 sizes), `nfet_05v0_nvt` (11 sizes), `nfet_g5v0d10v5` (88 bins), `pfet_g5v0d10v5` (88) | `sky130_ltspice.lib` | tt ff ss fs sf |
| junction diodes | 18 (`diode_pd2nw_*`, `diode_pw2nd_*`, parasitic `ps2nw/ps2dn/pw2dn`, and the extended-drain / 20 V / g5v0d16v0 drain diodes) | `sky130_ltspice.lib` | tt ff ss fs sf |
| varactors | `cap_var_lvt`, `cap_var_hvt` | `sky130_ltspice.lib` | tt ff ss fs sf (series R at typical) |
| bipolars | `npn_05v5_W1p00L1p00`, `npn_05v5_W1p00L2p00`, `npn_11v0_W1p00L1p00`, `pnp_05v5_W0p68L0p68`, `pnp_05v5_W3p40L3p40` | `sky130_ltspice.lib` | tt ff ss fs sf |
| resistors | 19 precision / poly / well subcircuits (`res_high_po*`, `res_xhigh_po*`, `res_iso_pw`, `res_generic_nd/pd(__hv)`), plus 9 generic layer resistors (`res_generic_po/l1/m1…m5/nw/r1`) | `sky130_passives.lib` | typical ll hh hl lh |
| capacitors | 2 MIM (`cap_mim_m3_1/2`), 29 VPP (`cap_vpp_*`, incl. the two `_nhv` cells) | `sky130_passives.lib` | typical ll hh hl lh |

**Digital standard cells:** all 446 `sky130_fd_sc_hd` cells (incl. the `sky130_ef_sc_hd` decap /
fill cells) and all 69 `sky130_fd_sc_hvl` cells, transistor level, on top of the MOSFET library.
See [Standard cells](#standard-cells).

All names carry the `sky130_fd_pr__` prefix, exactly as in the PDK. A netlist written for
ngspice/xschem therefore needs no renaming.

MOSFET geometry ranges (µm):

| device | L | W per finger |
|---|---|---|
| `nfet_01v8` | 0.15 – 100 | 0.36 – 100 |
| `pfet_01v8` | 0.15 – 100 | 0.42 – 100 |
| `nfet_01v8_lvt` | 0.15 – 100 | 0.42 – 100 |
| `pfet_01v8_lvt` | 0.35 – 100 | 0.42 – 100 |
| `pfet_01v8_hvt` | 0.15 – 100 | 0.36 – 100 |
| `nfet_g5v0d10v5`, `pfet_g5v0d10v5` | 0.5 – 100 | 0.42 – 100 |
| `nfet_03v3_nvt` | discrete sizes only (L/W): 0.5/0.42, 0.5/0.7, 0.5/1, 0.5/4, 0.5/10, 0.6/0.42, 0.6/0.7, 0.6/1, 0.8/0.42 | |
| `nfet_05v0_nvt` | discrete sizes only (L/W): 0.9/0.42, 0.9/0.7, 0.9/1, 0.9/10, 1/0.42, 2/1, 2/10, 4/1, 4/10, 8/1, 25/1 | |

The native devices are characterised only at those sizes (each bin is ±5 nm wide); W is per finger.

The older community port uses one fixed model card per polarity, taken from the L=0.15/W=1 bin.
Away from that geometry its Id is off by up to ~100 %. This library tracks ngspice to well below
1 % everywhere (see [Validation](#validation)).

Read [Pitfalls](#pitfalls--things-to-watch-out-for) before relying on results near the edges.

## Install

For the copy-in ZIP, follow the [repository installation guide](../README.md#install-on-windows). The steps below apply when using the converter output directly.

1. Copy the whole `out/` folder somewhere permanent, e.g. `Documents\LTspice\sky130\`.
   * Keep `sky130_ltspice.lib` next to `models/`.
   * Keep `sky130_passives.lib` next to `passives/`.
2. Optional symbols, one per device (80):
   * Copy `out/symbols/*.asy` into `Documents\LTspice\lib\sym\sky130\`, or next to your schematic.
   * All use `Prefix X` and pass their parameters on the `SpiceLine`; pins and defaults are taken
     from the subcircuit headers, so they always match the library.
   * MOSFETs: D G S B, `l w nf m`. Diodes: anode (top), cathode. Varactors: c0 c1 b.
     Resistors: r0 r1 (or p n / t1 t2) plus a body pin on the right where the device has one.
     Capacitors: c0 c1, plus b and the m4/m5 shield pin on the right where present.
     Bipolars: C B E (+ S, substrate, on the npns).
3. Optional standard-cell symbols: copy the four folders `out/symbols/sky130_fd_sc_hd`,
   `sky130_fd_sc_hd_global`, `sky130_fd_sc_hvl`, `sky130_fd_sc_hvl_global` into
   `Documents\LTspice\lib\sym\` (see [Standard cells](#standard-cells)).
4. Add the corner directives to every schematic or netlist. **The file names must be in quotes**;
   without them LTspice reports "File not found".

```
.lib "C:\Users\<you>\Documents\LTspice\sky130\sky130_ltspice.lib" tt
.lib "C:\Users\<you>\Documents\LTspice\sky130\sky130_passives.lib" typical
```

Load only the libraries you use. A MOSFET-only design needs only the first line.

Relative paths work too and are resolved from the schematic's folder. The includes inside each
library resolve from the library's own folder.

## Usage

All lengths are in µm, areas in µm² (the sky130 convention). Every device accepts `m=`
(multiplicity).

```
* MOSFETs: X d g s b <name> l w [nf m ad as pd ps nrd nrs sa sb sd]
X1 d g s b sky130_fd_pr__nfet_01v8 l=0.15 w=1
X2 d g s b sky130_fd_pr__pfet_01v8 l=0.15 w=4 nf=2 m=2
X3 d g s b sky130_fd_pr__nfet_01v8_lvt l=0.5 w=2 ad=0.6 as=0.6 pd=4.6 ps=4.6

* Diodes: X anode cathode <name> area=<um^2> pj=<um> [m]      (perim= is an alias of pj)
XD1 a 0 sky130_fd_pr__diode_pw2nd_05v5 area=4 pj=8

* Varactor: X c0 c1 b <name> w l [vm m]
XV1 g w 0 sky130_fd_pr__cap_var_lvt w=10 l=2 vm=2

* Resistors
XR1 a b 0 sky130_fd_pr__res_high_po w=0.35 l=5           r0 r1 body
XR2 a b 0 sky130_fd_pr__res_xhigh_po_0p69                r0 r1 body (width fixed, see Pitfalls)
XR3 a b   sky130_fd_pr__res_generic_m1 w=1 l=10          p n (no body)
XR4 a b 0 sky130_fd_pr__res_generic_nd w=1 l=10          t1 t2 body (diffusion R, with junction diodes)

* Capacitors
XC1 top bot sky130_fd_pr__cap_mim_m3_1 w=10 l=10         c0 c1
XC2 a b 0 sky130_fd_pr__cap_vpp_11p5x11p7_m1m2m3_shieldl1   c0 c1 b (+ m4/m5 shield pin on some)
```

Examples:
* `out/examples/inverter_tt.net`: an inverter with propagation-delay measurements.
* `out/examples/all_devices_tt.net`: one instance of every family, loading both libraries.

### MOSFET wrapper parameters

Defined in `out/models/sky130_ltspice_subckts.lib`.

| param | default | meaning |
|---|---|---|
| `l`, `w` | 0.15 (0.35 for pfet_01v8_lvt), 1 | gate length and **total** width, in µm |
| `nf` | 1 | number of fingers |
| `m` | 1 | multiplicity: number of parallel devices |
| `mult` | 1 | accepted, no effect. In the PDK it only feeds the mismatch terms (off here); xschem netlists write `mult=N m=N`, which gives N devices, as in ngspice |
| `ad as pd ps` | auto | total junction area (µm²) and perimeter (µm); see the formulas below |
| `nrd nrs` | auto = 0.29/W | diffusion squares (xschem default) |
| `sa sb sd` | 0 | LOD stress distances in µm; 0 turns the stress model off (PDK default) |

The automatic `ad as pd ps` values use the xschem sky130 formulas with 0.29 µm diffusion:

* `ad = int((nf+1)/2)·W/nf·0.29`
* `as = int((nf+2)/2)·W/nf·0.29`
* `pd = 2·int((nf+1)/2)·(W/nf+0.29)`
* `ps = 2·int((nf+2)/2)·(W/nf+0.29)`

### Other devices

**Diodes**
* Pins: anode first, then cathode.
* `area` in µm² and `pj` in µm, as with ngspice `D … area= pj=`.
* Defaults: `area=1 pj=4`.

**Varactors**
* Pins and parameters: `c0 c1 b`, `w l vm m`.
* Defaults: `w=5 l=0.5 vm=1`.

**Resistors**
* `res_high_po`, `res_xhigh_po` and `res_generic_*` take `w l`.
* The generic layer resistors also take `mult`.
* The `_0pNN` / `_NpNN` variants, and `res_iso_pw`, have a width fixed by the PDK.

**MIM capacitors**
* Parameters: `w l` (µm) and `mf`.

**VPP capacitors**
* These are fixed layout cells; they take no geometry parameters.

**Bipolars**
* Fixed layout cells, like the PDK: the size is in the name, there are no geometry parameters.
  Use `m=` for parallel copies.
* npn pins: `c b e s` (s = substrate, normally tied to ground). pnp pins: `c b e` (the substrate is
  the collector).
* `npn_11v0` is a composite: the npn, a 440 Ω collector resistor, a parasitic poly pnp and a
  substrate diode, exactly as in the PDK subcircuit.

### Standard cells

The cell libraries sit on top of the MOSFET library; load a MOSFET corner first.

```
.lib "…/sky130_ltspice.lib" tt
.lib "…/sky130_passives.lib" typical            (only needed for conb: it uses res_generic_po)
.include "…/stdcells/sky130_fd_sc_hd.lib"        explicit supply pins
.include "…/stdcells/sky130_fd_sc_hd_global.lib" or: global supplies (also loads the line above)

X1 a b VGND VNB VPB VPWR y sky130_fd_sc_hd__nand2_1      ports exactly as in the PDK
X2 a b y sky130_fd_sc_hd__nand2_1_g                      global flavour
Vdd $G_VPWR 0 1.8                                        supply of every _g cell
```

Two flavours, from the same cell netlists:

| | explicit supplies | global supplies |
|---|---|---|
| library | `stdcells/sky130_fd_sc_hd.lib`, `…_hvl.lib` | `stdcells/sky130_fd_sc_hd_global.lib`, `…_hvl_global.lib` |
| cell name | `sky130_fd_sc_hd__nand2_1` | `sky130_fd_sc_hd__nand2_1_g` |
| ports | inputs, `VGND VNB VPB VPWR`, outputs (PDK order) | inputs, outputs |
| supplies | wired by you | VGND = VNB = ground (node 0); VPWR = VPB = `$G_VPWR` (hd) or `$G_VPWR_HV` (hvl) |
| symbols | `out/symbols/sky130_fd_sc_hd/`, `…_hvl/`: VPWR VPB on top, VGND VNB at the bottom | `…_hd_global/`, `…_hvl_global/` |

* **Global supplies.** LTspice treats any node whose name starts with `$G_` as global, also inside
  subcircuits. Put a voltage source on a net labelled `$G_VPWR` (or `$G_VPWR_HV`) in the schematic.
  There is one supply domain per library and the wells cannot be biased separately; use the
  explicit flavour for anything else. Extra supply ports (`KAPWR` on the hd `lpflow` cells,
  `LVPWR` / `LOWHVPWR` on the hvl level shifters) stay pins in both flavours. Cells with only
  supply ports (decap, fill, tap) exist only in the explicit flavour.
* **Symbols.** One per cell family; the drive strengths share it. Change the drive by editing
  the Value (`sky130_fd_sc_hd__nand2_1` → `…_nand2_4`); the Description lists the strengths that
  exist. The hd drawings are converted from the xschem sky130 symbol library (gate shapes; the
  AOI/OAI cells as gate combinations; flip-flops, adders and muxes as boxes). hvl families with
  the same name and logic pins as an hd family reuse its drawing; the rest (level shifters,
  `schmittbuf`, `sdlxtp`, decap/fill and a few hd cells without an xschem symbol) get a generated
  box. The symbols carry no `ModelFile`: load the libraries with the directives above.
* **hvl supply.** `sky130_fd_sc_hvl` runs on the 5 V devices (`g5v0d10v5`, `nfet_05v0_nvt`).
  The level shifters take the low supply on `LVPWR` (1.8 V domain); `lsbufhv2hv_*` take
  `LOWHVPWR`.

### Corners

```
.lib "…/sky130_ltspice.lib"  tt | ff | ss | fs | sf          (n-device first: fs = fast nMOS, slow pMOS)
.lib "…/sky130_passives.lib" typical | ll | hh | hl | lh     (R/C corners: low/high R, low/high C)
```

* Each section includes the corner-independent wrappers plus that corner's parameters.
* `sky130_passives_pdknoise.lib` and `sky130_passives_fullnoise.lib` are opt-in alternatives to
  `sky130_passives.lib`, with the same sections. They differ only in resistor noise: see
  [Resistor noise](#resistor-noise).
* Use exactly one section of each library per simulation.
* For corner sweeps, run the schematic once per corner. LTspice cannot `.step` a `.lib` section.
* The PDK's own full corners pair the libraries like this:
  * tt/ff/ss/fs/sf use the typical R/C values.
  * ll/hh/hl/lh use tt MOSFETs.

## How it works

### MOSFETs

* **Binning:**
  * LTspice selects the `<base>.<n>` cards from `lmin/lmax/wmin/wmax` by itself.
  * Verified in `tools/bintest.py`: the correct bin on both sides of every probed edge, and a clean
    error outside all bins.
  * Cards keep the PDK names (e.g. `sky130_fd_pr__nfet_01v8__model.12`).
* **Bin edges:**
  * The wrapper nudges l and w by (1 + 1e-9), so an exact-edge size picks the upper bin, as in
    ngspice.
  * The largest lmax/wmax of each device are extended by 1e-6.
* **Fingers:**
  * LTspice bins on the *total* W of a device; ngspice (the PDK reference) bins on W/nf.
  * The wrapper therefore builds a device as `nf` parallel single-finger devices
    (`w=W/nf, m=nf·m`), so it uses the same bin as ngspice.
  * It splits ad/as/pd/ps per finger and scales nrd/nrs.
* **Expressions:**
  * All `.param` expressions are evaluated per corner and baked to numbers, with
    `mc_mm_switch = mc_pr_switch = 0` (no mismatch or Monte-Carlo).
  * Only `toxe vth0 voff nfactor` (mismatch terms) and the LOD `*_diff` parameters were
    expressions.
  * The converter checks that no baked value depends on instance geometry.
* **Parameters:**
  * Cards stay BSIM4 `level=54 version=4.5`. LTspice accepts 54 as its BSIM4, with results
    identical to `level=14`.
  * `tools/convert.py --probe` asks LTspice which of the 384 parameters it does not know. With
    24.1.9 the answer is none, so nothing is dropped (`out/convert_log.md`).
* **Scale:** sky130 uses `.option scale=1u` and LTspice does not, so the wrappers convert µm to m.

### Passives

`tools/convert_passives.py` translates the PDK subcircuits nearly line by line:

* `temper` becomes `temp`.
* `^` becomes `**`, because `^` is XOR in LTspice.
* `tc1/tc2` are folded into the resistor expressions, because LTspice rejects tc on behavioural
  resistors.
* `q='…'` capacitors become `Q={…}`.
* µm values are kept, as the PDK expressions expect.

The corner values (sheet resistances, cap densities, tolerances) are `.param`s in
`passives/<corner>/params.lib`. The R `.model` parameters `p2 q2 p3 q3 sw_et` are dropped, because
both simulators ignore them (see [Open items](#roadmap--open-items)).

#### Resistor noise

LTspice's behavioural resistor (`R={…}`) is noiseless; its plain-value resistor (`{…}`) has thermal
noise. ngspice behaves the same way: `.model` resistors and resistors with a constant expression have
thermal noise, and resistors whose value depends on node voltages have none. The converter
therefore writes:

* a plain-value resistor wherever the value has no `v()`/`i()`, so it has thermal noise;
* a behavioural `R={…}` only where the value depends on node voltages, so it is noiseless, as in
  ngspice.

The PDK marks the head and body resistors of `res_high_po` with `isnoisy=0` (noiseless). Neither
simulator reads that flag, so by default they are noisy, like ngspice. The opt-in
`sky130_passives_pdknoise.lib` honours it by adding LTspice's `noiseless` flag to those two
resistors; nothing else differs. To use it, swap the file name:

```
.lib "…/sky130_passives_pdknoise.lib" typical
```

The opt-in `sky130_passives_fullnoise.lib` does the opposite: it gives the voltage-dependent
resistors, noiseless in ngspice and in the default library, the thermal noise of their 0 V
resistance. Each such resistor gets a plain copy of itself, with the voltage terms set to 0, in a
loop shorted by a 0 V source; an F source mirrors that loop's noise current across the real
resistor. No DC current flows in the loop, so DC, AC and transient results are bit-identical to the
default library (checked); only `.noise` changes.

| library | `res_high_po` head/body | voltage-dependent resistors | everything else |
|---|---|---|---|
| `sky130_passives.lib` (default, = ngspice) | noisy | noiseless | noisy |
| `sky130_passives_pdknoise.lib` | noiseless (PDK `isnoisy=0`) | noiseless | noisy |
| `sky130_passives_fullnoise.lib` | noisy | noisy (0 V resistance) | noisy |

### Diodes

LTspice's `D` element has no per-instance perimeter, and it scales Cj/Vj with temperature the
classic way, not ngspice's `tlevc=1` way. Each PDK diode model therefore becomes a subcircuit
(`tools/convert_diodes.py`), built as follows:

* **The per-instance `.model`:**
  * It has `Tnom={temp}`, so LTspice applies no temperature scaling of its own.
  * Is and Isw are written out with ngspice's area, perimeter and temperature formulas.
  * The breakdown knee is solved as in ngspice's `diotemp.c`.
* **Junction charge:**
  * A separate `C … Q={…}` element carries it, with `Cjo=Cjsw=0` in the model.
  * Its equations are ngspice's depletion charge with linear `cta/ctp/tpb/tphp` shifts.

### Varactors

The PDK `cap_var_lvt/hvt` subcircuits are translated like the passives:

* The varactor (cnwvc) parameters are baked per MOSFET corner.
* The series-resistance parameters are baked at typical, exactly as the PDK's tt/ff/ss/fs/sf
  sections do.

### Bipolars

`tools/convert_bjts.py` writes `models/<corner>/sky130_fd_pr__bjts.lib`. Each PDK subcircuit keeps
its own Gummel-Poon `.model` card(s), with all parameters evaluated per corner. Three things need
translating:

* **Temperature.** The PDK cards use ngspice's `tX1`/`tX2` linear/quadratic coefficients
  (`tlev=0`) on `bf nf nr ikf rb re rc rbm …`. LTspice has no such parameters, so each affected
  value is written as an expression of `temp`, e.g. `bf={38.69*(1+0.00776*(temp-30)+…)}`, with
  `tnom` = the PDK `tref`. Saturation currents keep LTspice's own `xti`/`eg` scaling, which is the
  same formula.
* **`ibe=0` / `ibc=0`.** In ngspice 0 means "not given, use `is`". LTspice takes 0 literally and
  switches the junction off (a saturated npn then has the wrong sign of Ic). They are dropped.
* **`nkf` → fitted `ikf`/`ikr`.** ngspice's base-charge factor is
  `qb = q1/2·(1 + (1 + 4·q2)^nkf)`, with `q2 = If/ikf + Ir/ikr`. LTspice has no `nkf` and always
  uses 0.5, so with the PDK's `nkf` < 0.5 its Ic rolls off too early above `ikf`. For a card
  with `nkf ≠ 0.5`, the converter divides `ikf` and `ikr` by a factor k(T). That scales `q2`
  by k, so that LTspice's `qb(k·q2, 0.5)` tracks ngspice's `qb(q2, nkf)`:
  * At each temperature from −40 to 125 °C (5 °C steps), k is chosen to minimise the worst
    relative Ic error of the intrinsic transistor for **Ic = 1 µA – 1 mA** (per `m`).
  * k(T) is the least-squares quadratic `c0 + c1·dt + c2·dt²` (dt = T − tnom) through those
    optima, written into the card as an expression of `temp`, like the PDK temperature
    coefficients.
  * This applies to `npn_11v0` (`nkf` = 0.319, k ≈ 0.37) and `pnp_05v5_W3p40L3p40` (`nkf` = 0.426,
    k ≈ 0.65); the coefficients are in `out/convert_log.md`.
  * The parasitic pnp inside `npn_11v0` (`nkf` = 0.418) is left alone. Its `ikf` is 100 A, and
    forcing its `nkf` to 0.5 in ngspice changes the terminal currents by < 0.3 %.
  * The fit is plain Python with rounded coefficients, so the output stays deterministic.
  * It is an approximation: one exponent cannot reproduce another over all currents (see
    [Validation](#bipolars-and-_nhv-vpp-capacitors) and [Pitfalls](#bipolars-1)).
* **Dropped parameters** (logged in `out/convert_log.md`): `subs` (all cells are vertical, LTspice's
  substrate junction is vertical too), `nkf` (replaced by the fit above), and the `tlev=1/2/3`-only
  coefficients, which ngspice ignores at `tlev=0`.

The `_nhv` VPP capacitors contain a one-bin `g5v0d10v5`-type nMOS; `convert_passives.py` bakes that
BSIM4 card at typical into the passives library.

### Standard cells

* **Source.** `convert_stdcells.py` reads a snapshot of the open_pdks install in the container
  (`out/stdcells/_src`, commit recorded in `out/stdcells/convert_stdcells_log.md`): the PDK cell
  netlists `libs.ref/sky130_fd_sc_{hd,hvl}/spice/*.spice` (SkyWater, Apache-2.0) and the xschem
  symbols `libs.tech/xschem/sky130_stdcells/*.sym` (S. Schippers, Apache-2.0). `--fetch` refreshes
  the snapshot; otherwise the converter only reads the snapshot, so it is deterministic.
* **Netlists.** The cells are copied as they are, with two changes:
  * `special_nfet_01v8` / `special_pfet_01v8_hvt` (211 instances) are renamed to the plain
    devices. In the PDK they are one-line aliases of them.
  * MOSFETs without junction geometry (all except the `ef` decaps) get `ad=as=pd=ps=0 nrd=nrs=0`.
    That is what ngspice uses for these netlists; without it this library's MOSFET wrappers would
    fill in the xschem area formulas (see [MOSFET wrapper parameters](#mosfet-wrapper-parameters)).
  * Sizes need no scaling: the netlists write `w=420000u`, which is 0.42 — the µm number the
    wrappers expect (ngspice gets the same value through the PDK's `.option scale=1u`).
* **Symbols.** xschem lines, arcs and pins map one-to-one onto LTspice's; coordinates are scaled
  by 0.8 so xschem's 20-unit pin pitch lands on LTspice's 16-unit grid, and each symbol is
  shifted so its logic pins sit on that grid. Pins are matched to the cell's ports by name
  (`SpiceOrder`), so the xschem port order does not matter. The explicit flavour adds the supply
  pins; their leads touch the drawing only where its outline lies directly beneath them.

## Regenerating

**Requirements:**
* Python ≥ 3.10 with numpy (matplotlib is optional, for plots).
* The PDK in `./pdk`: `libs.ref/sky130_fd_pr/spice` contents at the top level, and
  `libs.tech/ngspice` as `./pdk/ngspice`. Run `python ../tools/fetch_pdks.py sky130` to fill it
  and the standard-cell sources in `out/stdcells/_src` from an installed PDK or a container
  (see the top-level README).

```powershell
python tools/inventory.py           # PDK inventory  -> out/inventory.md
python tools/bintest.py             # LTspice binning feasibility -> out/bintest/summary.txt
python tools/convert.py --probe     # MOSFET/diode/varactor lib -> out/sky130_ltspice.lib, out/models/, out/symbols/
                                    #   add --hv for the shelved 16 V / 20 V MOSFETs
python tools/convert_passives.py    # passives lib  -> out/sky130_passives.lib, out/passives/ (+ symbols)
python tools/symbols.py             # symbols only  -> out/symbols/ (both converters also run it)
python tools/validate.py            # MOSFETs   LTspice vs ngspice -> out/validation/report.md
python tools/validate_passives.py   # R and C   -> out/validation/passives/report.md
python tools/validate_diodes.py     # diodes + varactors -> out/validation/diodes/report.md
python tools/validate_noise.py      # resistor thermal noise -> out/validation/noise/report.md (needs the passives run)
python tools/validate_bjts.py       # bipolars + _nhv VPP caps -> out/validation/bjts/report.md
python tools/convert_stdcells.py    # standard cells -> out/stdcells/, out/symbols/sky130_fd_sc_*/
                                    #   --fetch refreshes the source snapshot from the container
python tools/validate_stdcells.py   # standard cells -> out/validation/stdcells/report.md
```

**Converters:**
* Both converters are deterministic: they give byte-identical output for the same PDK.
* Source and output SHA-256 are recorded in `out/models/MANIFEST.json` and
  `out/passives/MANIFEST.json`.
* Every translation, dropped parameter and skipped device is listed in `out/convert_log.md` and
  `out/convert_passives_log.md`.
* To add MOSFETs, edit `tools/devices.py`.

**Validation scripts and ngspice:**
* The validation scripts run ngspice in an iic-osic-tools Docker container, named by
  `LTSPICE_PDK_CONTAINER` (default `chipalooza-sky130`). `LTSPICE_EXE` sets the LTspice executable.
* They copy `./pdk` to `/tmp/sky130A` in the original PDK layout, use the PDK `spinit` as
  `.spiceinit`, and run the decks there.
* Without Docker, the decks and `run_ngspice.sh` are still written to the `…/ngspice/` folder.
  To finish the comparison:
  1. Run them wherever ngspice and the PDK live.
  2. Copy the `.raw` files back.
  3. Run the script with `--ng-results-only --skip-lt`.
* LTspice is always run serially.

## Validation

The same decks are simulated in LTspice 24.1.9 (this library) and ngspice-47 (the original PDK,
`sky130.lib.spice`), for every corner.

### MOSFETs

Run by `tools/validate.py`. The full report is `out/validation/report.md`.

**Coverage:**
* All five devices and all five corners.
* 77–165 geometries per device:
  * L from the minimum to 20 µm, and W from the minimum to 50 µm.
  * Multi-finger cases.
  * Sizes just either side of a bin edge, and exactly on one.

**Measurements:**
* Id–Vgs at |Vds| = 0.05 and 1.8 V.
* Id–Vds at |Vgs| = 0.6, 1.0, 1.4 and 1.8 V.
* gm/Id.
* Cgg and Cdd, by small-signal AC (C = Im(I)/2πf at 1 MHz) at 23 bias points. Cdd excludes the
  Vds = 0 point ². Quasi-static ramps were used at first, but slow ramps make LTspice's
  trapezoidal integration ring (the 1.8 V ramp figures were ≤ 0.06 % / ≤ 0.23 %).

| metric (worst case, all devices × corners × geometries) | LTspice vs ngspice |
|---|---|
| Id–Vgs, % of full scale | ≤ 6e-5 % |
| Id–Vgs, relative (incl. subthreshold down to 1 nA) | ≤ 0.54 % (nf = 4 multi-finger case; single-finger ≤ 0.01 %) |
| Id–Vds, % of full scale | ≤ 0.27 % |
| gm/Id, relative | ≤ 0.54 % |
| Cgg / Cdd, % of full scale | ≤ 1e-6 % / ≤ 2e-4 % |
| sizes exactly on a bin edge | ≤ 0.001 % (same bin as ngspice) |
| LTspice warnings | none |

**Native and 10.5 V devices** (`validate.py --name nvt --devices nfet_03v3_nvt nfet_05v0_nvt
nfet_g5v0d10v5 pfet_g5v0d10v5`, report `out/validation/nvt/report.md`). Same measurements, with
sweeps to 3.3 / 5 / 10.5 V (|Vgs| up to 3.3 / 5 / 5 V). The native devices are tested at their
characterised sizes (18 / 22 geometries); g5v0d10v5 on the usual grid (99 geometries). C-V is
measured by AC at 23 bias points; Cdd excludes the Vds = 0 point ².

| device (worst case, all corners × geometries) | Id %FS (Vgs / Vds sweeps) | Id rel | Cgg %FS | Cdd %FS |
|---|---|---|---|---|
| `nfet_03v3_nvt` | ≤ 2e-6 % / ≤ 6e-6 % | ≤ 0.007 % | ≤ 3e-7 % | ≤ 6e-7 % |
| `nfet_05v0_nvt` | ≤ 1e-5 % / ≤ 7e-5 % | ≤ 0.49 % | ≤ 3e-7 % | ≤ 7e-8 % |
| `nfet_g5v0d10v5` | ≤ 0.0001 % / ≤ 0.0002 % | ≤ 3.2 % ¹ | ≤ 3e-7 % | ≤ 8e-5 % |
| `pfet_g5v0d10v5` | ≤ 0.0004 % / ≤ 0.0005 % | ≤ 0.28 % ¹ | ≤ 3e-7 % | ≤ 7e-5 % |

¹ Off-state points at Vds = 10.5 V on nf = 2 / 4 devices: the extra (nf−1)·gmin·Vds ≈ 3e-11 A of
LTspice's per-finger gmin (see pitfalls). The report's gm/Id column (up to 21 %) is at the
leakage minimum, where gm/Id crosses zero (e.g. 0.019 vs 0.023 V⁻¹ against a peak of 18 V⁻¹).

² **Cdd at exactly Vds = 0** differs: by 30–45 % on the native / 10.5 V devices (up to several ×
on some g5v0d10v5 geometries), and on some 1.8 V geometries (most agree exactly); see Pitfalls.
From the next bias point (Vds = 0.08 V for 1.8 V; 0.15 / 0.23 / 0.48 V for the others) the two
agree to ≤ 2e-4 %. An earlier ramp-based run showed g5v0d10v5 Cdd off by up to 58 % above 5 V. That was
LTspice's trapezoidal integration ringing on the slow 10.5 V ramp, not a model difference: AC
gives identical Cdd.

**Comparison with the old library:**
* The old fixed-card library is off by up to 107 % (Id–Vgs) / 488 % (Id–Vds) of full scale.
* It is off by more than 10 % on 60 of 155 nfet_01v8 geometries.

### Passives

Run by `tools/validate_passives.py`, for all five R/C corners. The report is
`out/validation/passives/report.md`.

**Resistors:**
* I(V) swept from −2 to 2 V at −40, 27 and 125 °C.
* The parasitic capacitance to the body comes from a body ramp.

**MIM and VPP capacitors:**
* C from slow ramps, both total and c0–c1.

**Resistor noise** (`tools/validate_noise.py`, report `out/validation/noise/report.md`):
* Every resistor case, typical corner, 27 °C.
* Output noise density at 1 kHz, compared with ngspice and with sqrt(4kTR).
* The PDK-noise variant is checked too: `res_high_po` must be noiseless there.
* The full-noise variant must give sqrt(4kTR) for every resistor, and its DC, capacitance-ramp and
  transient results must be identical to the default library.

### Diodes and varactors

Run by `tools/validate_diodes.py`, for all five MOSFET corners. The report is
`out/validation/diodes/report.md`.

**Diodes:**
* Two geometries: area/pj = 100 µm²/40 µm with m=1, and 4 µm²/8 µm with m=2.
* I(V) from −16 to 1 V at −40, 27 and 125 °C.
* C(V) from −5 to 0 V, as ΔQ/ΔV over 0.25 V steps.

**Varactors:**
* AC admittance from 100 MHz to 100 GHz, at 8 bias points and 2 geometries.

| device group | quantity | worst relative difference |
|---|---|---|
| resistors (high/xhigh/iso/generic) | I(V), all temps | ≤ 7e-8 |
| `res_generic_nd/pd(__hv)` | I(V) incl. body (diode) current | ≤ 5e-5 |
| resistors | parasitic C to body | ≤ 2e-13 |
| MIM / VPP capacitors | C | ≤ 1.4e-5 |
| resistors | thermal noise density | ≤ 4e-6 (fixed-width and xhigh types: noiseless in both, see Pitfalls) |
| full-noise library | noise vs sqrt(4kTR) / DC, C vs default library | ≤ 3.5e-4 / identical |
| diodes | forward I | ≤ 6e-5 |
| diodes | reverse leakage (fA level) | ≤ 0.45 % |
| diodes | breakdown, \|I\| > 1 µA | ≤ 1.7e-3 |
| diodes | breakdown onset, 1 nA – 1 µA | up to ~2× (see Pitfalls) |
| diodes | C(V), −40 / 27 / 125 °C | ≤ 7e-4 |
| varactors | C and series R | ≤ 3e-9 |
| `m=` on any device | scaling | exact (2.0×, 3.0× checked) |

### Bipolars and `_nhv` VPP capacitors

Run by `tools/validate_bjts.py`. The report is `out/validation/bjts/report.md`.

* All five bipolar cells, all five MOSFET corners, at −40, 27 and 125 °C:
  * Gummel plot: Vbe 0.2 – 1.1 V in 5 mV steps, Vcb = 0.
  * Output curves: Vce 0 – 5 V at Vbe = 0.65 / 0.70 / 0.75 / 0.80 V.
  * Derived: Vbe at Ic = 1 µA and 10 µA, β at Ic = 1, 10 and 100 µA.
* Cbe (−1 … 0.7 V) and Cbc (0 … 5 V) by AC at 1 MHz, 27 °C.
* `_nhv` VPP capacitors: C-V by AC from −5 to 5 V, all R/C corners at 27 °C and typical at
  −40 / 125 °C.
* Each DC deck holds a single device (see [Convergence](#convergence)).

| device | Ic, Ib (1 pA – 2 mA) | output curves, %FS | Vbe at 1 / 10 µA | β at 1 / 10 / 100 µA | Cbe / Cbc |
|---|---|---|---|---|---|
| `npn_05v5_W1p00L1p00` | ≤ 0.004 % | ≤ 0.0032 % | ≤ 1.5 µV | ≤ 2e-5 % | ≤ 0.017 % / ≤ 0.0072 % |
| `npn_05v5_W1p00L2p00` | ≤ 0.004 % | ≤ 0.0033 % | ≤ 1.4 µV | ≤ 2e-5 % | ≤ 0.017 % / ≤ 0.0074 % |
| `pnp_05v5_W0p68L0p68` | ≤ 0.004 % | ≤ 0.0029 % | ≤ 1.5 µV | ≤ 1e-4 % | ≤ 0.0023 % / ≤ 0.0054 % |
| `pnp_05v5_W3p40L3p40` | ≤ 5.2 % (1 nA – 1 mA); 21 % at 2 mA ³ | ≤ 8.6 % ³ | ≤ 28 / 282 µV ³ | 0.08 / 0.8 / 4.6 % ³ | ≤ 0.18 % / ≤ 0.0056 % |
| `npn_11v0_W1p00L1p00` | Ic ≤ 6.1 %, Ib ≤ 13 % (1 nA – 1 mA) ³ ⁴ | ≤ 4.0 % ³ | ≤ 33 / 321 µV ³ | 0.1 (2.6 ⁴) / 0.9 / 5.7 % ³ | ≤ 0.055 % / ≤ 0.0074 % |
| `cap_vpp_…_nhv` | | | | | C-V ≤ 0.00014 % |

The β column is the worst over 1, 10 and 100 µA for the 5 V devices; Vbe and β are over all corners
and temperatures.

³ **`nkf`, fitted `ikf`.** LTspice's Gummel-Poon model has no `nkf` (the high-injection roll-off
exponent); it is fixed at the standard 0.5. The PDK uses `nkf = 0.426` on `pnp_05v5_W3p40L3p40` and
`0.319` on `npn_11v0`. The converter compensates with a fitted `ikf`/`ikr` scale k(T) (see
[Bipolars](#bipolars)), tuned for Ic = 1 µA – 1 mA. Before and after the fit, worst case over all
corners and temperatures:

| | `npn_11v0` before → after | `pnp_05v5_W3p40L3p40` before → after |
|---|---|---|
| Ic, 1 nA – 1 mA | 19 % → 6.1 % | 21 % → 5.2 % |
| output curves, %FS (Vce 0 – 5 V, Vbe ≤ 0.8 V) | 15 % → 4.0 % | 24 % → 8.6 % |
| β at 1 / 10 / 100 µA | 1.1 / 1.1 / 11 % → 0.1 / 0.9 / 5.7 % | 0.06 / 0.6 / 6.6 % → 0.08 / 0.8 / 4.6 % |
| Vbe at 1 / 10 µA | 42 / 408 µV → 33 / 321 µV | 21 / 208 µV → 28 / 282 µV |

* **The remaining difference** is the shape mismatch between the two exponents. It is largest
  around Ic ≈ `ikf` (0.3 – 1 mA) and at 125 °C. Above the fit range it grows again: the W3p40 pnp
  is 21 % off at 2 mA.
* **The fit trades accuracy at 10 µA for accuracy at 100 µA – 1 mA.** The W3p40 Vbe at 10 µA moves
  from 0.21 to 0.28 mV off.
* **Validation of the fit itself:** with `nkf` forced to 0.5 in ngspice and no fit, the W3p40 pnp
  matches to 0.004 % over the whole sweep and `npn_11v0` Ic to 0.34 % over 1 nA – 1 mA. So `nkf`
  is the only model difference.

⁴ **`npn_11v0` below ~1 nA.** ngspice's own solution for this cell is noisy at the ±1e-10 A level at
the tight validation tolerances: the sign of Ib flips from point to point, while LTspice gives a
smooth exponential. So Ib is compared only above 1 nA; the residual Ib differences (with `nkf` = 0.5: up to ~10 %
near 1 nA, < 0.1 % above 100 nA) are that noise. The same noise shows in the 27 °C decks: β at 1 µA
(Ib ≈ 9 nA) is up to 2.6 % off, and ngspice's β differs between tt, fs and sf by that much even
though the `npn_11v0` model is identical in those three corners (LTspice gives the same β in all
three). It also explains the one Ic outlier, 12.6 % at sf 125 °C; tt and fs at 125 °C, with the same
model, give 4.1 %.

### Standard cells

`python tools/validate_stdcells.py`, report `out/validation/stdcells/report.md`. LTspice runs the
converted libraries; ngspice runs the **original PDK cell netlists** with the original models.
22 representative cells, corners tt ff ss fs sf at 27 °C and tt at −40 / 125 °C:

* **Transient:** every input combination in Gray-code order (one input toggles per step).
  hd at 1.8 V (50 ps edges, 10 fF load), hvl at 5 V (100 ps edges, 20 fF load; level shifters with
  LVPWR = 1.8 V). Flip-flops: 6 clock cycles with a D pattern. Max time step 2 ps / 4 ps.
* **Leakage:** a DC operating point in every input state.
* `inv_1` is also run through the global-supply wrapper (`_g`).

| metric (worst case over cells × conditions) | LTspice vs ngspice |
|---|---|
| propagation delay (50 %) | ≤ 0.055 ps, ≤ 0.16 % (`inv_4`; others ≤ 0.03 %) |
| output slew (20–80 %) | ≤ 1.2 % (`inv_4`, a ~14 ps edge; others ≤ 0.25 %) |
| output levels | ≤ 2e-5 mV |
| leakage, every input state | ≤ 0.05 % |
| switching charge from the supply | ≤ 0.18 % (hd `dfxtp_1`; others ≤ 0.002 %) |
| `diode_2` DC current | ≤ 0.41 % ⁵ |
| LTspice warnings | only the harmless `nrd=nrs=0` conductance resets (see Pitfalls) |

Cells: hd `inv_1` (+ `_g`), `inv_4`, `buf_2`, `nand2_1`, `nor2_1`, `xor2_1`, `mux2_1`, `a21oi_1`,
`o21ai_1`, `dlygate4sd3_1`, `dfxtp_1`, `conb_1`, `diode_2`; hvl `inv_1`, `nand2_1`, `xor2_1`,
`schmittbuf_1`, `dfxtp_1`, `lsbuflv2hv_1`, `lsbufhv2lv_1`, `conb_1`. The flip-flop comparison
starts after the first clock edge: before it the stored state is arbitrary, and the two simulators
may pick different initial states.

⁵ Excluding |V| < 50 mV (zero crossing) and one ngspice point at 125 °C, +0.1 V reverse, where
ngspice returns −89 A between neighbours of +6 A and −3 A. Note that the cell itself is
unrealistically large in both simulators (see Pitfalls).

## Pitfalls / things to watch out for

### Loading the libraries

* **Quote the `.lib` path.** LTspice reports "File not found" for an unquoted path.
* **Two libraries, two corner names.**
  * `sky130_ltspice.lib` takes MOSFET corners (tt/ff/ss/fs/sf).
  * `sky130_passives.lib` takes R/C corners (typical/ll/hh/hl/lh).
  * A full PDK corner is a pair of these. Simulating `ff` MOSFETs with `hh` resistors is a
    combination the PDK itself never defines.
  * Load each library once, with one section.
* **No `.step` over corners.** LTspice cannot step a `.lib` section. Run one simulation per corner,
  or copy the netlist.
* **Keep the folder structure.** The libraries include `models/…` and `passives/…` by relative
  path.

### MOSFETs

* **PDK bin-edge steps.** The PDK itself has Id steps between some bins, and LTspice reproduces
  them exactly:
  * nfet_01v8 at W = 0.54–0.65 µm: up to 3.1 %.
  * nfet_01v8_lvt at W = 3 µm: 5 %.
  * pfet_01v8_hvt at L = 0.18 µm: +15 % on-current at |Vgs| = 1.8 V, and about 2× in
    subthreshold.

  The steps are largest near threshold. A sweep across those sizes shows a kink that is not a
  port error. Avoid sizing exactly at them if matching across a sweep matters.
* **Sizes exactly on a bin edge** (W = 0.42, 0.54, 0.65 …, L = 0.18, 0.25 …) select the bin
  *above* the edge, as in ngspice. The wrappers nudge l and w by 1e-9 for this, because LTspice's
  bin test is a strict floating-point comparison: without the nudge, `w=0.42` became
  4.1999999999999995e-7 and matched no bin. Where an edge is also a PDK step, the two simulators
  may still pick different neighbours, because ngspice uses a small tolerance.
* **Out-of-range geometry is an error**, as in ngspice: "model … is defined, but length/width
  don't match". Examples:
  * L < 0.15 µm.
  * W/nf < 0.36 µm (0.42 µm for most devices).
  * pfet_01v8_lvt with L < 0.35 µm.
  * Any dimension above 100 µm.

  One deliberate difference: exactly 100 µm is accepted here, whereas ngspice rejects it.
* **`w` is the total width.**
  * Fingers split it: `w=4 nf=2` gives two 2 µm fingers, as in xschem/ngspice.
  * Each finger must fit a bin, so W/nf ≥ the minimum width.
* **Multi-finger devices are nf parallel devices.**
  * They match ngspice to ≤ 0.5 % (worst subthreshold point).
  * The models' body-resistor network (`rbodymod=1`, 50 Ω) is per instance, one for all fingers
    in ngspice. The wrapper gives each finger nf × 50 Ω so the parallel combination is the same.
    Before 2026-12-08 it did not, and nf > 1 devices came out up to 3 % (nfet) / 10 % (pfet) of full scale
    low at high Vds, where impact-ionisation current flows through the body (g5v0d10v5 at
    10.5 V); at 1.8 V the effect was negligible.
  * LOD stress (`sa/sb/sd > 0`) is applied per finger, which differs from BSIM4's internal
    multi-finger averaging.
* **Off-state leakage grows with nf.** LTspice adds `gmin` (1e-12 S) per device, so an nf-finger
  wrapper leaks about (nf−1)·1e-12 S·|Vds| more. This is pA level; it matters only for
  leakage/hold studies. Lower `gmin` with `.options gmin=` if needed.
* **`mult` no longer multiplies.** Before 2026-12-08 the wrapper used `m=nf·mult·m`, so an xschem
  netlist (`mult=N m=N`) got N² devices. Now `mult` is ignored, as in the PDK/ngspice. Re-check
  netlists that relied on `mult` alone.
* **Native devices exist only at their characterised sizes** (table above). Any other L or W/nf is
  "length/width don't match", as in ngspice. Sizes exactly on a bin limit (e.g. W = 0.415) can
  also fail in ngspice through rounding; use the nominal size.
* **ad/as/pd/ps are totals for the whole device**, as in xschem, not per finger. If you omit them
  the xschem formulas are used, not zero. Pass 0 explicitly to get ngspice's no-junction default.
* **Drain capacitance at exactly Vds = 0 differs.** BSIM4 swaps drain and source at Vds = 0, and
  the drain charge has a kink there. LTspice and ngspice evaluate the small-signal Cdd on
  different sides of it, so at an operating point with Vds = 0 exactly (a MOS capacitor with D = S,
  an idle pass gate or transmission gate, a switch in its on state with no current), the two can
  disagree. On the native / 10.5 V devices LTspice's Cdd is 30–45 % higher on every geometry
  (several × on some g5v0d10v5 geometries). On the 1.8 V devices most geometries agree exactly,
  but some differ, in either direction, by up to ~80 % (pfet_01v8), ~1.5× (pfet_01v8_lvt) and
  ~18× (nfet_01v8). Cgg, Id and Cdd at any non-zero Vds agree to < 2e-4 % (the lowest non-zero
  bias tested is 0.08 V on the 1.8 V devices, 0.15 V on the others). If Vds is exactly 0 by
  symmetry, treat the AC drain-node capacitance as uncertain.

### Passives

* **Fixed-width resistors ignore `w`/`l`.**
  * The `res_high_po_0p35 … _5p73`, `res_xhigh_po_0p35 … _5p73` and `res_iso_pw` subcircuits set
    their own width, and a fixed length, as `.param`s inside the PDK subckt.
  * An `l=` or `w=` on the instance has no effect: the subckt does not declare them.
  * For a chosen length, use `res_high_po` / `res_xhigh_po` with `w=0.35 l=…`.
* **Resistor body pins matter.** The voltage coefficients (high/xhigh poly) and the junction
  diodes (`res_generic_nd/pd`) depend on the body node. Tie it where the layout ties it.
* **`res_generic_nd/pd` contain diodes, baked at tt.** Their junction diodes are private copies
  (`…__in_passives`), fixed at the tt MOSFET corner, which matches the PDK's R/C corner sections.
* **`res_generic_pd__hv` has both of its diodes on terminal t1.** The PDK defines it this way, and
  it is reproduced as is. `res_generic_pd` (non-hv) has one diode per terminal.
* **Many sky130 resistors are (almost) noiseless, in ngspice too.** Their body resistance
  depends on the terminal voltage (voltage coefficients), so it is a behavioural resistor. ngspice
  and LTspice both give such resistors no thermal noise. This is the PDK as written, and the library
  reproduces ngspice exactly, but it underestimates real noise. Affected (typical, 27 °C, noise
  density compared with an ideal sqrt(4kTR)):
  * `res_xhigh_po` with `w/l`: about 7–8 % of the ideal; only the contact resistances are noisy.
  * `res_xhigh_po__base`, every fixed-width `res_xhigh_po_*` and `res_high_po_*`, and `res_iso_pw`:
    effectively zero.

  These have full thermal noise: `res_high_po` with `w/l`, all `res_generic_*` resistors, and the
  series resistance of MIM capacitors. For noise work, load `sky130_passives_fullnoise.lib`, which
  gives every resistor its thermal noise ([Resistor noise](#resistor-noise)). Its noise uses the 0 V
  resistance, so at a bias of a few volts it is off by the resistor's voltage coefficient
  (around 1 %/V for the poly body).
  The varactors' internal gate resistance (in `sky130_ltspice.lib`) is voltage dependent too and
  stays noiseless.
* **`isnoisy=0` on `res_high_po`.** The PDK marks its head/body resistors noiseless. By default they
  are noisy here, like ngspice. Load `sky130_passives_pdknoise.lib` instead to follow the PDK flag
  ([Resistor noise](#resistor-noise)).
* **Ignored R model parameters.** `p2 q2 p3 q3 sw_et` on the `res_high_po` models are dropped.
  ngspice-47 ignores them too, so results match ngspice. Their meaning is undocumented (see open
  items).
* **`_nhv` VPP capacitors** contain a small 5 V nMOS. The LTspice log shows "conductance
  reset to 1e3 mho" warnings for it: the PDK gives it `nrd=nrs=0`. They are harmless.

### Diodes

* **Always give `area` and `pj`.**
  * The defaults (`area=1` µm², `pj=4` µm) are a 1 µm × 1 µm diode.
  * They differ from the defaults of the PDK diode cards, which expect `area`/`pj` to be given.
  * Units are µm² and µm, the same as in xschem netlists.
* **Pin order is anode, cathode.** For `diode_pw2nd` the p-well is the anode; for `diode_pd2nw`
  the p+ diffusion is the anode.
* **Breakdown onset differs.**
  * ngspice switches abruptly into its breakdown equation at the knee; LTspice blends smoothly.
  * Between about 1 nA and 1 µA reverse current, just at the knee, the two can differ by up to 2×.
  * Above 1 µA they agree to ≤ 0.2 %.
  * Breakdown voltage itself is unaffected.
* **Femtoamp reverse leakage** differs by ≤ 0.45 %. ngspice uses the SPICE2 cubic reverse formula
  and LTspice an exponential.
* **Junction C sits outside Rs.** The depletion-charge capacitor is across the outer terminals.
  ngspice puts it inside the series resistance. The difference is an Rs·C time constant of about
  1 ps, which matters only near 100 GHz.
* **`area=0` gives no diode** (zero current and charge). ngspice instead puts the series
  resistance `rs/area` on an internal node, which can make its operating point fail.
* **Extended-drain and 20 V drain diodes** (`*__extended_drain`, `nfet_20v0_*`, `pfet_20v0_*`,
  `pfet_g5v0d16v0_*`) are converted like the others but were not part of the diode validation.

### Varactors

* **Series R is fixed at typical.** The capacitance follows the MOSFET corner (tt/ff/ss/fs/sf). The
  series resistance does not, exactly as in the PDK's MOSFET corner sections.
* **`wc`/`lc` cannot be overridden.** The PDK defaults them from `w`/`l` in the subckt header.
  Here they are internal `.param`s, so they always equal `w`, `l`.

### Bipolars

* **Fixed cells only.** Only the PDK's characterised sizes exist; parallel copies with `m=`.
* **No `nkf` in LTspice: `npn_11v0` and `pnp_05v5_W3p40L3p40` are approximations at high current.**
  * The PDK gives them a non-standard high-injection exponent. The converter replaces it with a
    temperature-dependent `ikf`/`ikr` scale fitted for **Ic = 1 µA – 1 mA** per device (per `m`).
  * Inside that range, Ic is within ~6 % of ngspice and β at 100 µA within 5.7 % (npn_11v0) /
    4.6 % (W3p40). At 1 – 10 µA, β is within 1 % and Vbe within 0.33 mV.
  * Outside the range the error grows: the W3p40 pnp is 21 % off at 2 mA.
  * For accurate high-current behaviour of these two cells (Ic ≳ `ikf`, ~0.3 – 0.5 mA), check
    against ngspice.
  * The other three cells use the standard 0.5, need no fit, and match ngspice to ≤ 0.004 %.
* **Temperature coefficients become expressions of `temp`.** The model cards therefore follow
  `.temp` and `.step temp`, but not a per-instance `temp=` or `dtemp=`.
* **The npn substrate pin matters.** Tie `s` to the lowest supply. The collector–substrate
  junction (`cjs`) and its capacitance are connected there.

### Standard cells

* **No layout parasitics.** The PDK cell netlists are schematic-level: no wiring capacitance and
  zero junction area. Delays are therefore shorter than in the PDK's Liberty timing (which is
  extracted from layout) — the same as simulating these netlists in ngspice/xschem.
* **"Source/Drain conductance reset to 1e3 mho" warnings**, two per transistor, in every cell
  simulation. They come from `nrd=nrs=0`: LTspice replaces a zero source/drain resistance with
  1 mΩ, ngspice omits it. The effect is negligible (well below the validation tolerances);
  ignore the warnings.
* **Global flavour needs the `$G_` net name.** A net labelled `VPWR` in the schematic is *not*
  the supply of the `_g` cells; it must be `$G_VPWR` (hd) or `$G_VPWR_HV` (hvl). VGND of every
  `_g` cell is ground.
* **Load both a MOSFET corner and the cell library.** The cell libraries contain no models;
  `conb` also needs `sky130_passives.lib` (its tie-off resistors are `res_generic_po`).
* **`diode_2` (hd and hvl) is ~10¹² times too large, in ngspice too.** The PDK netlist gives the
  antenna diode `area=4.347e+11 perim=2.64e+06` (hvl: `6.072e+11`, `3.16e+06`); the intended
  values are presumably 0.4347 µm² and 2.64 µm. Neither simulator scales a diode's
  `area`/`perim` by `.option scale`, so in ngspice the cell also conducts megaamps when forward
  biased (10 MA at −0.8 V). The converter copies the netlist unchanged and matches ngspice. For
  a realistic antenna diode, instantiate the device directly:
  `XD1 VNB DIODE sky130_fd_pr__diode_pw2nd_05v5 area=0.4347 pj=2.64`.

### Convergence

* **No convergence options are needed** for any device in this library in LTspice 24.1.9. Every
  validation deck converged directly, with the default solver and no `.options` other than the
  tightened tolerances used for the comparison.
* **`_nhv` VPP capacitors** log "Drain/Source conductance reset to 1e3 mho". The PDK gives their
  nMOS `nrd = nrs = 0`; LTspice replaces the zero resistance with a 1 mΩ conductance limit. It is
  harmless and does not change the result (C-V matches to ≤ 0.00014 %).
* **ngspice side (reference only):** at `abstol=1e-18` ngspice cannot find the operating point
  of `npn_11v0` without falling back to a transient OP (gmin and source stepping both fail). With
  default options it converges normally. The fallback leaves ~1e-10 A noise in its solution, which
  also disturbs other devices in the same deck. The bipolar validation therefore puts each device
  in its own DC deck.
* **Comparison tolerances.** The validation decks use `reltol=1e-6 abstol=1e-18 vntol=1e-9
  gmin=1e-15` (bipolar Gummel), `reltol=1e-5 abstol=1e-15 vntol=1e-9` (MOSFETs). These are for the
  comparison only; normal designs do not need them.

### Everything

* **`m=` works on every device in this library**, because every subckt declares `m`. LTspice
  *silently ignores* `m=` on a subcircuit that does not declare it. This matters if you mix in
  other models.
* **Temperature** was validated at −40, 27 and 125 °C for passives, diodes, varactors and bipolars. MOSFETs
  were validated at 27 °C; their temperature behaviour uses the same BSIM4 parameters but was not
  separately compared. Resistor thermal noise was compared at 27 °C; MOSFET, diode and varactor
  noise were not.
* **No mismatch / Monte-Carlo.**
  * `mc_mm_switch = mc_pr_switch = 0` are baked in.
  * There are no `leak`, `wafer`, discrete or correlated corners.
* **LTspice version.** Only 24.1.9 was tested. After an upgrade, re-run `convert.py --probe` and
  the validation scripts.

## Known limits

* **Not ported:**
  * The 16 V / 20 V MOSFETs (`g5v0d16v0`, `20v0` families): shelved, see the roadmap.
  * `pfet_01v8_mvt` and other special devices.
  * The ESD and RF devices.
* **Fixed-card devices** are not affected by the binning work. This covers the diodes and passives.
* **License:** the model data is © SkyWater PDK Authors, Apache-2.0. The notice is in the header of
  every generated file.

## Roadmap / open items

* **Ignored resistor model parameters `p2 q2 p3 q3 sw_et`.**
  * They sit on the two `.model` cards inside `res_high_po`.
  * Both ngspice-47 ("unrecognized parameter – ignored") and LTspice 24.1.9 ignore them, so
    dropping them reproduces ngspice exactly.
  * No public documentation defines them; they come from the foundry's commercial-simulator flow.
  * The PDK also sets `sw_et=0`, which reads as "electro-thermal model off", and the size of `p2`
    (about 1700 for W = 1 µm, L = 10 µm) looks like a thermal resistance in K/W. If so, they had no
    effect in the original simulator either. This is an inference, not confirmed.
  * They are logged, with their values, in `out/convert_passives_log.md` and in the header of
    `passives/sky130_passives_subckts.lib`. They can be implemented if a definition of the model
    equations turns up.
  * `isnoisy` is implemented as the opt-in PDK-noise library.
* **16 V / 20 V MOSFETs, shelved.** `tools/convert_hv.py` translates `n/pfet_g5v0d16v0` and the
  `20v0` family (`nfet_20v0`, `_nvt`, `_zvt`, `_iso`, `_reverse_iso`, `pfet_20v0`) as
  subcircuits: core MOSFET + drain drift resistor + junction diodes, corner parameters baked per
  corner. Build them with `python tools/convert.py --hv` (adds `sky130_fd_pr__hv.lib` to each
  corner and their 8 symbols). They load and converge in LTspice, but are **not validated**:
  * `tools/validate_hv.py` is written but has not completed a run.
  * In ngspice the PDK's g5v0d16v0 subckts fail to converge with their default `ad=pd=0`
    (zero-area junction diode with `rs/area`); the script passes xschem-style junction areas.
  * The 20v0 devices have a fixed PDK geometry (instance `w`, `l` ignored); their drift resistor
    is behavioural and therefore noiseless.
  * The g5v0d16v0 drift resistor is not divided by `m` in the PDK; this port reproduces that.

