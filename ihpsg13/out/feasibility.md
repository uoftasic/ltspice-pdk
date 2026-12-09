# IHP SG13G2 → LTspice 24.1.9: Phase 0 feasibility study

Date: 2026-12-08. Status: **study only; nothing has been built.** This study changes two premises of
the brief. Read [Corrections to the brief](#0-corrections-to-the-brief) first.

| item | value |
|---|---|
| PDK studied | IHP-Open-PDK `main` @ `e73adb4045731ddec21634146d536380057f6a26` (2026-11-10). The container's copy (`/foss/pdks/ihp-sg13g2`, `COMMIT` = `63b8b4c4…`) has **byte-identical** `libs.tech/ngspice/models` (compared with CRLF normalised). `dev` @ `e10b639` differs only in `sg13g2_svaricaphv_mod*.lib`: three zero-valued `rwell*vw` coefficients are removed, with no electrical effect. |
| Local copies | `pdk/` (container copy: ngspice, verilog-a, xyce, qucs-s), `pdk_main/` (sparse clone of upstream `main`) |
| Reference simulator | ngspice-47 + the PDK OSDI files in container `chipalooza-sky130` (iic-osic-tools). The PSP reference runs: `sg13_lv_nmos` Id–Vgs in 0.35 s |
| LTspice | 24.1.9, `C:\Program Files\ADI\LTspice\LTspice.exe` |
| Scripts | `tools/probe_ltspice.py` (LTspice level probes → `out/probe/`), `tools/hbt_crosscheck.py` (VBIC LTspice vs ngspice → `out/phase0/hbt/`), `tools/showlog.py` |

---

## 0. Corrections to the brief

1. **The HBTs are not HICUM/L2. They are VBIC** (`level = 9` in ngspice, "VBIC Rev. 1.15" in the card
   headers, 2018 extraction). Xyce gets the same cards as `level = 12`. No file in the PDK mentions
   HICUM: `grep -ri hicum` over `libs.tech` returns nothing. IHP has shown HICUM/L2 models for its
   0.13 µm BiCMOS before (a 2011 AK-Bipo talk), but that is the commercial flow. **LTspice 24.1.9
   implements VBIC** (probed, §2.1), and on the real SG13G2 cards it matches ngspice to
   ≤ 1.5e-4 relative (§2.2). **The HBTs are therefore a translation, not a fit.** The one gap is
   self-heating (§4.4).
2. **`cornerRES.lib` and `cornerCAP.lib` also have `bcs`/`wcs` sections**, not only `typ`:
   `res_typ/bcs/wcs` (+ `_mismatch`, `res_stat`) and `cap_typ/bcs/wcs` (+ `_mismatch`, `cap_typ_stat`).
   The xschem-tools proposal (`docs/proposals/contract-three-pdks.md`) already lists these; the
   brief's table does not.

### The `hbt_bcs` / `hbt_wcs` question (contract open item): settled

The multipliers in `cornerHBT.lib` say it outright. `bcs` = **best-case speed, i.e. fast (→ `ff`)**;
`wcs` = **worst-case speed, i.e. slow (→ `ss`)**.

| VBIC multiplier | `hbt_bcs` | `hbt_wcs` | effect of bcs |
|---|---|---|---|
| `vbic_is` | 1.26 | 0.74 | more Ic at a given Vbe |
| `vbic_ibei` | 0.67 | 1.33 | less base current, higher β |
| `vbic_re`, `vbic_rcx`, `vbic_rbx` | 0.73 / 0.79 / 0.88 | 1.27 / 1.21 / 1.12 | lower parasitic R |
| `vbic_tf` | 0.89 | 1.11 | shorter transit time, higher fT |
| `vbic_cje`, `vbic_cjc`, `vbic_cjcp` | 0.83 / 0.87 / 0.89 | 1.17 / 1.13 / 1.11 | lower junction C |
| pnpMPA `sgp_mpa_bf`, `sgp_mpa_is` | 1.24, 1.13 | 0.76, 0.87 | more gain |

Every bcs multiplier moves toward higher fT, higher β and lower R and C. The R/C files use the same
convention: `res_bcs` has lower sheet resistance (rhigh 1160 vs 1360 Ω/□), and `cap_bcs` has
0.9 × the MIM density. So for R/C too, "best case" means low R and low C.

---

## 1. Inventory

### 1.1 Corner files and sections (verified in the PDK)

| file | sections | what changes |
|---|---|---|
| `cornerMOSlv.lib` | `mos_tt/ss/ff/sf/fs` (+ `_mismatch` each, `mos_tt_stat`) | PSP multipliers (vfbo, ctl, rsw1, muew, dphib*, themuo, thesat*, toxo, cjor*) for lv nmos/pmos |
| `cornerMOShv.lib` | same | same for hv nmos/pmos, **plus the HV varactor** (`sg13_hv_svaricap`: vfbo, toxo, dlq, dwq). The varactor therefore follows the HV MOS corner |
| `cornerHBT.lib` | `hbt_typ/bcs/wcs` (+ `_mismatch`, `hbt_typ_stat`) | VBIC multipliers above; pnpMPA multipliers |
| `cornerRES.lib` | `res_typ/bcs/wcs` (+ `_mismatch`, `res_stat`, `res_stat_mismatch`) | rsh, dw (`*_par`) per resistor type |
| `cornerCAP.lib` | `cap_typ/bcs/wcs` (+ `_mismatch`, `cap_typ_stat`) | `cap_carea` (MIM F/m² scale), `cap_cpara` (cparasitic) |
| `cornerDIO.lib` | `dio_tt/ss/ff` (+ `dio_tt_stat`) | **only the Schottky** (`schottky_nbl1_is`, `_kf`). `diodes.lib` and `sg13g2_esd.lib` have no corner parameters |
| `cornerMOSCAP.lib` | `moscap_tt` (+ `_mismatch`, `_stat`) | typical only |

Proposed LTspice sections, so the importer maps 1:1:

| LTspice section | MOS lv/hv (+ varactor) | HBT | DIO | MOSCAP | R / C |
|---|---|---|---|---|---|
| `tt` | `mos_tt` | `hbt_typ` | `dio_tt` | `moscap_tt` | `res_typ`, `cap_typ` |
| `ss` | `mos_ss` | `hbt_wcs` | `dio_ss` | `moscap_tt` | typ |
| `ff` | `mos_ff` | `hbt_bcs` | `dio_ff` | `moscap_tt` | typ |
| `sf` | `mos_sf` | `hbt_typ` | `dio_tt` | `moscap_tt` | typ |
| `fs` | `mos_fs` | `hbt_typ` | `dio_tt` | `moscap_tt` | typ |

As in the sky130 port, R/C get a separate passives library with sections `typ bcs wcs`, because the PDK
varies them independently of the MOS corner. `_mismatch`, `_stat` and Monte-Carlo are not ported.

### 1.2 Devices

"Kind" means how ngspice simulates the device. "SPICE" is a built-in ngspice element, which LTspice may
or may not share.

| device (subckt) | file | kind / model | pins | instance parameters | geometry range (source) |
|---|---|---|---|---|---|
| `sg13_lv_nmos`, `sg13_lv_pmos` | `sg13g2_moslv_mod.lib` / `_parm.lib` | **OSDI PSP 103.6** (`psp103va`; `pspnqs103va` when `rfmode=1`), global geometry scaling (`swgeo=1`), **no bins**, JUNCAP2 (`swjuncap=3`) | d g s b | `w l ng m as ad ps pd trise z1 z2 wmin rfmode pre_layout mm_ok`; as/ad/ps/pd computed from ng, z1, z2 when 0 | L 0.13–10 µm, W 0.15–10 µm (card header); Vds max 1.5 V |
| `sg13_hv_nmos`, `sg13_hv_pmos` | `sg13g2_moshv_*` | **OSDI PSP 103.6**, as above | d g s b | same | L 0.45 (n) / 0.40 (p) – 10 µm, W 0.30–10 µm; Vds max 3.3 V |
| `nmoscl_2`, `nmoscl_4` (ESD clamps) | `sg13g2_moslv_mod.lib` | **OSDI PSP** (`nmoscl_psp`) | VDD VSS | `l w m ng trise as ad pd ps rfmode` (fixed defaults, e.g. L 0.36 µm W 168 µm) | fixed cells |
| `sg13_moscap_n`, `sg13_moscap_p` | `sg13g2_moscap_mod.lib` | **OSDI PSP** with D=S=B tied | G SUB / G NW | `w l m ng rfmode pre_layout mm_ok` | not stated in the card (default 1 µm × 1 µm) |
| `sg13_hv_svaricap` | `sg13g2_svaricaphv_mod.lib` | **OSDI `mosvar`** (CMC MOSVAR 1.3, PSP-based surface potential) ×2, plus SPICE diode, R and C parasitics | G1 W G2 bn | `l w Nx Ny trise ic_ mm_ok` | L 0.30–0.80 µm, W 3.74–9.74 µm, Nx 1–10, Ny = 1 (paramtest lines; model lmin/lmax/wmin/wmax) |
| `rsil`, `rppd`, `rhigh` | `resistors_mod.lib` | **OSDI R3-CMC** (`r3_cmc`, 3-terminal + thermal node `dt`) | 1 2 bn | `w l b (bends, rppd/rhigh) ps m trise sw_et mm_ok postsim` | defaults 0.5 × 0.5 µm (rhigh l 0.96 µm). Ranges are not in the models; take them from the layout rules in Phase 1 |
| `ptap1`, `ntap1` | `resistors_mod.lib` | SPICE R (`R`, default 262.8 Ω) | 1 2 | `R` (w, l unused) | n/a |
| `Rparasitic`, `cparasitic` | res / cap mod | SPICE R / C × corner scale | 1 2 | `R w l TC1 TC2` / `c w l ic tc1 tc2` | n/a |
| `cap_cmim` | `capacitors_mod.lib` | SPICE C (`.model C` CJ, CJSW, TC1, TC2) + 55 mΩ | PLUS MINUS | `w l mm_ok ic` | default 7 × 7 µm |
| `cap_rfcmim` | `capacitors_mod.lib` | SPICE RLC network, geometry formulas | PLUS MINUS bn | `w l wfeed ic mm_ok` | default 7 × 7 µm |
| `cap_cmomi`, `cap_cmomf` | `cap_cmomi.lib`, `cap_cmomf.lib` | **OSDI** (IHP's own Verilog-A, Apache-2.0): a **linear** RLC network (Lskin, Rskin, Cmain, Lcore, Rseries, Cox, Rsub, Csub, GLEAK) whose values are geometry formulas | PLUS MINUS (cmomi: + internal substrate to 0) | `w l mmin mmax feed subblock m` (`mmin/mmax` 1–8, `feed` 0–2) | default 5 × 5 µm |
| `npn13G2` (`_5t`) | `sg13g2_hbt_mod.lib` | **SPICE VBIC level 9**, 5-node (thermal node `t`), substrate R/C network | c b e bn (+ t) | `Nx (1–10) dtemp selft(=1) sw_nqs(=0) mm_ok m`; le 0.96 µm fixed | Nx 1–10; valid Ic < 3 mA·Nx, Vbe 0.65–0.96 V, Vce 0.4–2.0 V, −40…125 °C |
| `npn13G2l` (`_5t`) | same | VBIC level 9 | same | `Nx (1–4) le (1–2.5 µm)` + the above | Nx 1–4, El 1–2.5 |
| `npn13G2v` (`_5t`) | same | VBIC level 9 | same | as npn13G2l | Nx 1–?, El 1–2.5 |
| `pnpMPA` | `sg13g2_hbt_mod.lib` | SPICE **Gummel-Poon level 1** | c b e | `a p ac pc` | area-scaled |
| `dantenna`, `dpantenna` | `diodes.lib` | SPICE diodes, ngspice **level 3** (area / perimeter / corner) | 1 2 | `l w` | default 0.78 µm |
| `isolbox` (`dpwdnw` + `ddnwpsub`) | `diodes.lib` | SPICE diodes, level 1/3, `tlev=2 tlevc=0`, `ik`, `isr`, `nbv`, `tcv` | isosub NWell bn | `l w` (+ derived area / perimeter) | default 3 µm |
| `schottky_nbl1` | `sg13g2_dschottky_nbl1_mod.lib` | SPICE diodes + **GP pnp** + R/C network | A C S | `l w Nx Ny` | default 1 µm × 0.3 µm |
| `diodevdd_2kv/4kv`, `diodevss_2kv/4kv` (ESD) | `sg13g2_esd.lib` | SPICE diodes level 1 (`isr`, `ikf`, `nbv`) | VDD PAD VSS | `m` | fixed cells |
| `bondpad` | `sg13g2_bondpad.lib` | empty subckt (no elements) | PAD | `size shape padtype` | n/a |

**Summary of model kinds:** OSDI = PSP103 (all MOSFETs, ESD clamps, MOS capacitors), R3-CMC (3 poly
resistors), mosvar (varactor), cap_cmomi / cap_cmomf (MOM). Plain SPICE = all diodes, ESD diodes,
Schottky, MIM / RF-MIM, tap and parasitic R/C, pnpMPA (GP), and **all three HBT families (VBIC)**.
The six OSDI files the contract lists are confirmed in `.spiceinit`. `psp103_nqs` is used only when
`rfmode=1`.

Notes:
* The `trise` instance parameter (local temperature rise) is on every MOSFET, resistor and varactor,
  and `dtemp` on the HBTs. LTspice rejects `dtemp=` on a `Q` ("Unknown parameter", probed). Its help
  says the instance `TEMP` works only for MOS levels 1/2/3/6, which is **not yet probed** for BSIM4.
  Expect per-instance temperature offsets to be unsupported, or to need per-instance model copies.
* The VBIC cards carry SOA limits (`vbe_max`, `vbc_max`, `vce_max`) that only produce warnings.

---

## 2. LTspice probes

All probes are tiny netlists run with `LTspice.exe -b`. They are in `out/probe/*.net|.log`, summarised
in `out/probe/summary.json`; re-run them with `python tools/probe_ltspice.py`. A level counts as
implemented only if it changes the answer in a way only that model can.

### 2.1 Bipolar (`Q`) levels

Test card: `is=1e-16 ibei=1e-19 nei=1` at Vbe = 0.75 V. Gummel-Poon ignores `ibei` and gives β = `bf`
(default) = 100. VBIC gives β = is/ibei = 1000.

| level | LTspice 24.1.9 result | conclusion |
|---|---|---|
| 1 | β = 100.0; `ibei`/`nei` "Ignoring unknown model parameter" | Gummel-Poon |
| **4, 9** | **β = 999.997, no warnings** | **VBIC** (4 is a synonym of 9) |
| 2, 6, 504 | β = 153.5, identical Ic in all three; `ibei`/`nei` unknown | one other model, the same for 2, 6 and 504. The help says level 504 is **Mextram 504**; 2 and 6 behave as aliases of it (not separately confirmed with Mextram-only parameters) |
| 3, 5, 7, **8**, 10, 11, 12, 23, 500, 502, 503, 505, 600, 701, 77 | "Invalid level parameter" | not implemented. **ngspice's HICUM level 8 is not available** |

* **HICUM: absent** (no level found, and none is documented). It is not needed anyway, see §0.
* **VBIC details** (`vbic_*` probes):
  * **No self-heating.** `rth=1e4 cth=1.6e-12` is accepted, but Ic at 1.5 V / 9 mA is bit-identical
    with and without it.
  * **No thermal node.** A 5-node `Q c b e s t` fails with `Undefined model "t"`.
  * Instance `dtemp=` is rejected ("Unknown parameter").
  * Of the 87 parameters of the real `npn13G2` card, LTspice flags only `vbe_max vbc_max vce_max`
    (SOA, harmless) and `xrb xrc` as unknown. ngspice treats `xrb` as an alias of `xrbx` and `xrc` of
    `xrcx` (measured in ngspice: `xrb=2` ≡ `xrbx=2` ≠ `xrbi=2`; `xrc=2` ≡ `xrcx=2` ≠ `xrci=2`). The
    translation therefore renames them, and nothing is lost.
  * `td` (excess phase) is not in LTspice's VBIC (help: "without excess phase network"). The PDK sets
    `td = sw_nqs·…` with `sw_nqs = 0` by default, so the default devices lose nothing.

### 2.2 VBIC equivalence on the real cards (ngspice vs LTspice)

`tools/hbt_crosscheck.py` flattens the PDK cards (typ, mismatch off) and compares Gummel plots
(Vcb = 0, Vbe 0.3–1.05 V) and output curves (Vbe = 0.85 V, Vce 0–2 V). The comparison is restricted
to the PDK's valid range Ic < 3 mA·Nx.

| case | Ic rel. | Ib rel. | output curve %FS | Vbe at 1 / 10 µA·Nx |
|---|---|---|---|---|
| npn13G2 Nx=1, 27 / 125 °C | 4.5e-6 / 1.1e-6 | 7.5e-7 / 3.3e-7 | 1e-8 / 9e-7 | < 0.01 µV |
| npn13G2 Nx=10, 27 / 125 °C | 4.5e-6 / 1.1e-6 | 2.3e-6 / 2.7e-7 | 1e-8 / 3e-8 | < 0.01 µV |
| npn13G2l Nx=1, 27 / 125 °C | 5.6e-6 / 1.4e-6 | 1.1e-6 / 2.2e-7 | 8e-8 / 1e-8 | < 0.01 µV |
| npn13G2v Nx=1, 27 / 125 °C | 1.1e-4 / 1.5e-4 | 1.7e-6 / 5.8e-7 | 7e-8 / 1.2e-7 | < 0.01 µV |

These are isothermal: ngspice with `rth = 0`, against LTspice, which has no self-heating. **LTspice's
VBIC is the same model as ngspice's VBIC**; both come from D. Warning's code. Capacitances and AC
(fT, fmax) are not compared yet. The same code makes a match likely, but Phase 3 must show it.

**Cost of the missing self-heating**, measured in ngspice. This is PDK default (`selft=1`, 5-node
instance) minus isothermal; it is what LTspice will miss unless it is modelled separately (§4.4).

| case | ΔIc, Gummel (Vbe forced) | Δ output curve, Vbe = 0.85 V | ΔVbe at 1 / 10 µA·Nx |
|---|---|---|---|
| npn13G2 Nx=1 27 / 125 °C | 24 % / 20 % | 30 % / 50 % FS | 99 / 86 µV |
| npn13G2 Nx=10 27 / 125 °C | 32 % / 27 % | 41 % / 74 % FS | 125 / 108 µV |
| npn13G2l Nx=1 27 / 125 °C | 18 % / 26 % | 34 % / 60 % FS | 43 / 34 µV |
| npn13G2v Nx=1 27 / 125 °C | 11 % / 10 % | 34 % / 21 % FS | 46 / 39 µV |

The large numbers are voltage-forced worst cases at the top of the valid current range, where the
heating feeds back through Vbe. **At bandgap currents self-heating is ≤ 0.13 mV**, so the
isothermal model already meets the brief's 1 mV Vbe target there.

### 2.3 MOSFET (`M`) levels

Test card: `vto=0.5 kp=1e-4 tox=5e-9`, W/L = 10, Vgs = Vds = 1.5 V. Level 1 gives 0.500 mA.

| level(s) | result | model (per help, consistent with the probe) |
|---|---|---|
| 1, 2, 3 | 0.500 mA | SPICE MOS1–3 |
| 4 / 5 / 6 | 3 pA / 1.2 kA / 1.94 mA | BSIM1 / BSIM2 / MOS6 (they run, with meaningless output on this card) |
| 7, 8, 49 | 0.8436 mA (identical) | BSIM3v3.3 |
| 9 | 0.882 mA | BSIM-SOI 3.2 |
| 12, 44, 55 | 0.2936 mA (identical) | EKV 2.6 |
| **14, 54** | **2.776 mA (identical)** | **BSIM4.6.1** (the sky130 port showed it is identical to ngspice BSIM4 to ≤ 0.5 %) |
| 73 | runs; "HiSIM_HV: effective channel length is negative" | HiSIM-HV 1.2 (surface-potential model, but not PSP) |
| 60, 61, 64, 68, 69, 70, 102, **103**, **1031**, 77 | "Invalid level parameter" | no PSP |
| `.model x psp103va …` | "Expected model definition here" | **no PSP model type** |

### 2.4 Verilog-A / OSDI: impossible, on record

Every route fails in 24.1.9: `.hdl "x.va"` ("Expected device instantiation or directive"),
`.include "x.va"` (the Verilog-A is parsed as a netlist, giving syntax errors), an ngspice
`.control … pre_osdi … .endc` block (rejected), an `N` element instance (`N1 a 0 0 dt rm`: syntax
error), and `.model rm r3_cmc` on an `R` (syntax error). LTspice has no compiled-model loader. Every
OSDI device must be re-implemented with LTspice primitives and B-sources, or fitted.

---

## 3. Prior art

| what | found | licence |
|---|---|---|
| LTspice port of SG13G2 | **None.** Search across GitHub, the IHP-Open-PDK issues, readthedocs and FOSSi material found only ngspice / Xyce / VACASK / Spectre flows. One tool (aispice) explicitly refuses LTspice for PDK projects | – |
| BSIM4 (or any non-OSDI) SG13G2 MOS cards | **None.** All public material uses PSP 103.6 through OSDI / ADMS | – |
| HICUM → VBIC / GP conversions | Not needed: the open PDK ships VBIC (§0) | – |
| Qucs-S library (`libs.tech/qucs-s`) | Wraps the same ngspice netlists; no own models | Apache-2.0 |
| Xyce models (`libs.tech/xyce`) | Same cards; VBIC as `level=12`; PSP103, R3, mosvar as ADMS plugins. R3 is still a plugin there (`resistors_parm.lib` holds only parameters) | Apache-2.0 |
| Verilog-A sources in the PDK | `psp103` (Si2 CMC), `r3_cmc` (Si2, **ECL-2.0**), `mosvar` (ASU + Si2, permissive with notice), `vbic_1p3` (ECL-2.0), `cap_cmomi/f` (IHP, Apache-2.0) | as listed |
| Upstream change in flight | PSP Verilog-A moved from 103.6 toward 103.8.2 (`releasenotesPSP103.8.2.txt` in the tree; cards still say `level = 103.60`). **The reference must be regenerated whenever the OSDI build changes** | – |

The model data is © IHP PDK Authors, Apache-2.0, and that notice goes in every generated file, as in
sky130. A behavioural re-implementation of R3 or mosvar is a derivative of ECL-2.0 / Si2-licensed
equations. ECL-2.0 is Apache-2.0 with a narrower patent clause, so keep its notice in those files.

---

## 4. Options per family, with a pick for each

"Exact" means the same equations as the PDK reference, expected to match ngspice to well below 1 %.
"Fitted" means different equations, tuned to the PDK reference; residual error is reported.

### 4.1 Resistors (R3-CMC): **exact behavioural re-implementation** (pick)

At the PDK's settings, R3 reduces to closed-form expressions with no loops (checked in
`r3_cmc.va`: `r3Ibody`, `psibi`, explicit velocity saturation):
* body current with depletion pinching (`dp = 1000 V`, `dfinf = 1e-4`) and velocity saturation
  (`ecrit = 1000 V/µm`). Both are tiny here but are kept exactly;
* contact resistances `rc` with their own `tc1rc/tc2rc`;
* `tc1/tc2`;
* parasitic C to `bn`, area `ca·a` + perimeter `cp·p`, split to both ends (`c1 = c2 = 1`);
* no junction diodes (poly);
* self-heating off by default (`sw_et = 0`);
* thermal noise and **1/f noise** (`kfn afn bfn`).

| option | effort | expected accuracy |
|---|---|---|
| **B/R expressions, sky130-passives style** (plain R where the value is constant, so it has thermal noise; behavioural where V-dependent; Q={…} caps) | 3–4 days incl. validation | ≤ 1e-5 on I(V) and C; thermal noise exact |
| Fitted linear R + C | 1 day | ~0.1 % (drops the V-dependence) |

The catch is **flicker noise.** LTspice resistors and B-sources have no 1/f noise. The plan is an
auxiliary generator: a diode with `KF/AF`, biased by a noiseless copy of |I_R| in its own loop, with
its noise mirrored by an F source and the DC part cancelled. Prove it on `rppd`; if it cannot be
made DC-neutral and exact, ship without R flicker noise and say so. `sw_et = 1` (electro-thermal) is
**not ported**: it needs a thermal node driving the temperature of the expressions, which is possible
with B-sources but out of scope, so it is documented as a limit.

### 4.2 MIM, diodes, ESD, Schottky, taps, pnpMPA, MOM: **direct translation** (pick)

* **MIM / RF-MIM**: plain C with CJ/CJSW/TC and an RLC network → exact (sky130 passives converter).
* **Diodes / ESD / Schottky**: ngspice level 1/3 diodes with `tlev = 2`, `tlevc = 0`, `ik`, `isr`,
  `nbv`, `tcv`, `area`/`pj`. Reuse the sky130 diode converter: per-instance `.model` with
  `Tnom = {temp}`, Is/Isw written out, junction charge as `C … Q={…}`. `tlev = 2` (a different
  bandgap-vs-T form from sky130's `tlev = 0`) needs its formula added. Expect sky130-level agreement
  (forward ≤ 1e-4, breakdown onset the known ~2× knee difference). The Schottky's GP pnp and the
  pnpMPA are level 1: exact with the sky130 GP handling (`nkf` is not used here).
* **MOM caps** (`cap_cmomi/f`) are OSDI, but **linear**: the Verilog-A only builds an RLC network
  from geometry formulas. Re-implement it as a subckt with `.param` formulas → **exact**, 1–2 days.
* **bondpad**: empty subckt, copied as is.

### 4.3 Varactor (`sg13_hv_svaricap`, CMC mosvar 1.3): **behavioural Q(V) re-implementation** (pick), fallback fitted C(V)

mosvar is explicit: a PSP-style surface-potential solution, no loops, and a single controlling voltage
per gate (Vg–Vwell). It also has an inversion-charge time-constant node (`tau`), gate tunnelling
`Igc/Igov`, linear series resistances and their thermal noise.

| option | effort | expected accuracy |
|---|---|---|
| **B-source port of `mosvar.va` + `mosvarpspMacros.va`** (≈ 1200 lines, with `.func`s for the surface potential; ~1 internal node per gate) | 5–7 days | exact (≤ 1e-4 C, R) if done carefully; thermal noise of the resistances exact; shot noise of Igc approximated (negligible) |
| Fitted C(V) per geometry (tanh sum) + series R from the PDK formulas | 3 days | 1–2 % C(V); frequency behaviour of tau lost |

Pick the port. Fall back to the fit only if it fails to converge robustly in LTspice.

### 4.4 HBTs (VBIC): **(a′) native VBIC translation** (pick), plus an opt-in self-heating macro

The brief's (a) native HICUM does not apply, and (b) a VBIC fit is unnecessary: the PDK *is* VBIC.

| option | effort | expected accuracy |
|---|---|---|
| **Translate the cards** (evaluate per corner, `xrb→xrbx`, `xrc→xrcx`, drop SOA limits, `temper`→`temp` in `tf`, keep the Rsub/Csub network). **Isothermal.** | 3 days incl. validation | measured ≤ 1.5e-4 (DC); AC expected the same |
| **Self-heating add-on**: a thermal RC (Rth, Cth from the card) driven by a B-source P = Ic·Vce + Ib·Vbe; ΔT applied as a Vbe shift (E source in the base lead, coefficient dVbe/dT|Ic from the card's `is/xis/ea`) | 4–6 days | **fitted**, an approximation: target Ic within 3 % of ngspice `selft=1` up to peak-fT current. It does not move rb/rc/re/β with temperature |
| GP fit | – | rejected: strictly worse than the native VBIC |

**Pick:** ship the translation as the default, **labelled "exact (isothermal; = PDK with
`selft=0`)"**, and the self-heating wrapper as an opt-in library labelled "fitted". Make the wrapper
the default only if Phase 3 shows it meets its targets. The wrapper is the only part where the HBT
port departs from the PDK equations. `sw_nqs=1` (excess phase) is not supported and is documented.

### 4.5 MOSFETs (PSP103): **(a) global scalable BSIM4 fit** (pick)

**(a) BSIM4 fit, done in ngspice, used in LTspice.**
* LTspice level 14/54 = BSIM4.6.1. sky130 showed LTspice BSIM4 ≡ ngspice BSIM4 (≤ 0.5 % incl.
  subthreshold), so the fit loop can run in ngspice next to the PSP reference: both in one deck, one
  process, ~0.3 s per sweep.
* PSP here is a **single global geometrical model with no bins**, so the target is smooth in L and W.
  That favours the brief's "one global card first, bins only where needed".
* Effort:
  * LV nmos + pmos, 5 corners: **3–5 weeks**. That covers reference generation ~3 days, the staged
    extraction framework ~1 week, iterations and the report ~1–2 weeks, and corners (re-fitting a
    subset of parameters per corner) ~3 days.
  * HV: +1.5–2 weeks.
  * ESD clamps (`nmoscl_*`, fixed geometry, single card each): +1 day.
* Expected accuracy (honest guess, to be confirmed):
  * Id 2–3 % strong/moderate inversion over most of the grid, 3–6 % at min L in weak inversion;
  * gm/Id 3–5 %;
  * gds is the hardest, 10–20 % (BSIM4 CLM/DIBL/SCBE vs PSP's);
  * Cgg ≤ 5 %;
  * Cdd 5–10 % (BSIM4 junction model vs JUNCAP2);
  * flicker corner within 2×.
* Known hard spots: narrow-W (W = 0.15 µm), min-L DIBL, GIDL and gate leakage (PSP has `swigate =
  swgidl = 1`; BSIM4 `igcmod/igbmod/gidlmod` can follow, roughly), and temperature at both ends.

**(b) Behavioural PSP in B-sources: impractical** (not impossible). PSP103 is explicit, so in
principle it is exactly portable. But:
* it is ≈ 3,300 lines of Verilog-A for PSP + 1,300 for JUNCAP2, with ~800 parameters;
* LTspice B-sources have no local variables. Every reused intermediate has to be either re-expanded
  inline (expressions grow combinatorially) or carried on an extra circuit node (hundreds of nodes
  per transistor, a large Jacobian, a 10–100× slowdown, convergence risk);
* B-sources are noiseless, so PSP's correlated channel / induced-gate noise cannot be expressed;
* the NQS model would need its own node network;
* estimated 2–3 months to port and validate one device type, for a library too slow for circuits.

It could serve as a single-device cross-check, not as a library.

**(c) Lookup tables: impractical.**
* LTspice's `table()` is 1-D piecewise-linear. Id and the four terminal charges depend on
  (Vgs, Vds, Vbs, T, L, W) per corner: 4–6-D interpolation built from nested 1-D tables, with
  millions of entries.
* Piecewise-linear tables make gm and gds discontinuous (gm/Id sizing, the main use case, breaks)
  and lose charge conservation.
* There is no noise.
* It is feasible only for a handful of fixed sizes, which breaks the "continuous in L and W"
  requirement.

**(d) Other LTspice models.** HiSIM-HV (73) is surface-potential based, but extraction tooling and
an LTspice-vs-ngspice equivalence check would both have to be built from scratch, so it gains
nothing over BSIM4. EKV 2.6 is too weak at short L. Both are rejected.

### 4.6 MOS capacitors (`sg13_moscap_n/p`, PSP with D=S=B): **fitted** (pick)

Only C(V) and gate leakage matter. Two candidates:
* a dedicated small BSIM4 card per type, fitted only on C-V (reuses the Phase 2 engine);
* a fitted area/perimeter-scaled Q(V) B-source.

Pick the Q(V) fit: 2–3 days, expected ≤ 2 % C(V) over the PDK's bias range, documented as fitted.

### 4.7 Summary

| family | devices | approach | label | effort | expected accuracy |
|---|---|---|---|---|---|
| poly resistors | rsil, rppd, rhigh | R3 re-implemented (B/R) | **exact** | 3–4 d | ≤ 1e-5; flicker noise TBD |
| taps / parasitic R, C | ptap1, ntap1, Rparasitic, cparasitic | translation | **exact** | <1 d | exact |
| MIM | cap_cmim, cap_rfcmim | translation | **exact** | 1 d | ≤ 1e-5 |
| MOM | cap_cmomi, cap_cmomf | Verilog-A RLC re-implemented | **exact** | 1–2 d | ≤ 1e-5 |
| diodes, ESD, Schottky | dantenna, dpantenna, isolbox, diodevdd/vss_*, schottky_nbl1 | sky130 diode converter + `tlev=2` | **exact** | 3–4 d | ≤ 1e-4 (breakdown knee: sky130-type caveat) |
| pnp | pnpMPA | GP translation | **exact** | ½ d | ≤ 1e-5 |
| varactor | sg13_hv_svaricap | mosvar re-implemented (B-sources) | **exact** (fallback: fitted) | 5–7 d | ≤ 1e-4 |
| HBTs | npn13G2, npn13G2l, npn13G2v (+ `_5t`) | VBIC translation | **exact, isothermal** | 3 d | ≤ 2e-4 measured |
| HBT self-heating | same | thermal RC + Vbe shift | **fitted** (opt-in) | 4–6 d | target ≤ 3 % Ic |
| MOS caps | sg13_moscap_n/p | Q(V) fit | **fitted** | 2–3 d | ≤ 2 % C |
| MOSFETs LV | sg13_lv_nmos/pmos | global BSIM4 fit (+ bins if needed) | **fitted** | 3–5 wk | see §5 |
| MOSFETs HV, ESD clamps | sg13_hv_nmos/pmos, nmoscl_2/4 | same | **fitted** | +2 wk | see §5 |

Overall: **feasible.** About 60 % of the device list, including all HBTs, is exact. The MOSFETs, the
family designers use most, are the one large fitting job, and they will be labelled "fitted"
everywhere.

---

## 5. Accuracy targets (revised)

Revision 2, 2026-12-08. It replaces the first draft and changes four things:
1. The operating regions are defined by **inversion coefficient**, not by an absolute current.
2. Each MOSFET target is stated in the **quantity a designer uses** (Vgs offset, gm/Id, intrinsic
   gain, Vth), with the reason for the number.
3. It fixes an error: 6 % of weak-inversion Id is ≈ 2 mV of Vgs, not 1.5 mV.
4. It adds pass rules, so "meets target" has one meaning.

The library is for hand-off checks, bias design and gm/Id sizing, not sign-off. Every target is
against ngspice-47 + the PDK (pinned commit) at the **same corner and temperature**. Each corner is
fitted and scored on its own.

### 5.1 Pass rules (all families)

* **Worst case, not average.** A target is met only if the **worst point over the whole grid**
  meets it. The report names that geometry and bias, as in sky130.
* **Exceptions are named, never averaged away.** A region that misses goes in a numbered exception
  list (README Pitfalls) with its own measured number, geometry range and bias range. If any one
  metric needs more than 3 exceptions per device and corner, the fit fails and goes back for bins.
* **Bias window** = the PDK's own validity range:
  * LV MOS |Vgs|, |Vds| ≤ 1.5 V, Vsb 0 … 1.2 V;
  * HV MOS ≤ 3.3 V, Vsb 0 … 3.3 V;
  * HBTs per card header: Vbe 0.65–0.96 V, Vce 0.4–2.0 V (Vce ≤ 1.6 V for "peak-fT" metrics),
    Ic < 3 mA·Nx (npn13G2);
  * temperature −40 / 27 / 125 °C.
* **Current floor.** Relative errors are taken only where the reference current exceeds
  **max(100 pA, 1e-3 · I_spec)**. Below that, compare absolutes and report them as leakage.
* **Continuity.** Wherever bins are introduced, Id and gm/Id must be continuous to **≤ 0.1 %** across
  every edge, checked at ±1 nm. No steps of our own making.

Inversion coefficient: IC = Id / I_spec, with I_spec = 2·n·µ·Cox·(W/L)·Ut², extracted per
geometry and corner from the PSP reference (the gm/Id plateau gives n; the gm/Id = 0.5·plateau
crossing gives I_spec). The regions are weak IC < 0.1, moderate 0.1–10, strong > 10. These are the
coordinates gm/Id sizing uses, and the Id floor stays meaningful for both W = 0.15 µm and W = 10 µm.

### 5.2 MOSFETs (fitted)

| # | metric | where | target | why this number |
|---|---|---|---|---|
| M1 | Id | moderate + strong inversion, Vds sweeps and Vgs sweeps | **±3 %** | Smaller than the tt→ss/ff spread (≈ ±10–15 % Ion), so the corner ranking is preserved. Bias currents set from it land within 3 % |
| M2 | Id, as an equivalent Vgs offset ΔVgs = ΔId/gm | weak inversion (IC < 0.1) | **≤ 2 mV** (≈ 6 % of Id at n ≈ 1.3) | In weak inversion a designer thinks in Vgs. 2 mV is below σ(Vth) mismatch of a min-size device and ≪ the corner Vth spread (tens of mV). A percentage would be either meaningless or unachievable there |
| M3 | Vth (constant-current, at IC = 1; Vds = 50 mV and Vdd) | all geometries | **±5 mV** | Hand-off and bias checks quote Vth. Covers the reverse short-channel and narrow-W effects, the riskiest BSIM4-vs-PSP shape |
| M4 | ΔVth between corners (ss−tt, ff−tt, sf, fs) | all geometries | **±5 mV, and ≤ 10 % of the PDK shift** | A corner fit must move like the PDK corner, not only sit near it |
| M5 | gm/Id vs IC | weak + moderate | **±3 %** | The sizing quantity. Weak inversion reduces to matching n (the gm/Id plateau) |
| M5b | gm/Id vs IC | strong | **±5 %** | Velocity saturation and series R differ in form between the models. In strong inversion gm/Id is small and is used less for sizing |
| M6 | intrinsic gain gm/gds | Vds ≥ Vdsat + 0.1 V, IC 0.1–10 | **±15 % for L ≥ 3·Lmin; ±25 % for Lmin ≤ L < 3·Lmin** | Output conductance is the hardest quantity to move between models. A 15 % gain error is ≈ 1.2 dB of an OTA's DC gain, acceptable before sign-off. Short L is listed separately so it is visible, not hidden in an %FS number |
| M7 | Id–Vds family | whole bias window | **≤ 2 % of full scale** | A readable summary of M1/M6, as in the sky130 report |
| M8 | Cgg, Cgs | all regions, by AC | **±5 %** | Sets fT and settling, where 5 % is below layout-parasitic uncertainty |
| M9 | Cgd | saturation | **±10 %** | Miller capacitance. Overlap/fringe partitioning differs between the models |
| M10 | Cdd, Csb (incl. junctions) | Vdb 0 … Vdd | **±10 %** | BSIM4 junction charge vs JUNCAP2 |
| M11 | thermal noise S_id | moderate + strong, Vds ≥ Vdsat | **±10 % (±0.4 dB)** | LNA/OTA noise budgets |
| M12 | flicker noise S_id at 1 kHz, and the 1/f corner | IC 0.1–10 | **within 2× (±3 dB)** in power, corner within 2× | Flicker data itself varies ±3 dB lot to lot. This is the brief's target, stated as power |
| M13 | off current (Vgs = 0, Vds = Vdd), gate current | all geometries | **within 2×** (absolute where < 100 pA) | Leakage spans decades and is a hold-time / sample-and-hold check, not a precision quantity |
| M14 | Vth temperature coefficient | −40 … 125 °C | **±0.1 mV/K** (≈ ±10 mV over the range) | Bandgap and PTAT designs use it |
| M15 | M1–M12 at −40 / 125 °C | | **M1/M5: +2 % absolute; others unchanged** | The temperature parameters are fitted last, on fewer data |

**Coverage.** All geometries from Lmin to 10 µm and W 0.15 (HV 0.30) to 10 µm, with ng = 1, 2, 8.
At least: min-L, min-W, min-L × min-W, 2×Lmin, 1 µm, 10 µm, on a log grid of ≥ 7 L × 6 W per
device.

**Fallback.** If a global card plus bins in L cannot meet M1–M6 within 3 exceptions per device and
corner, report the achieved numbers and stop for a decision. Do not loosen targets silently.

### 5.3 HBTs: translation (exact, isothermal)

The measured Phase 0 numbers are already within these. They become regression limits.

| # | metric | reference | target |
|---|---|---|---|
| H1 | Ic, Ib (Gummel, Vcb = 0 and 0.5 V) | ngspice, `selft = 0` | **≤ 0.05 %** (measured ≤ 0.015 %) |
| H2 | β at Ic = 1 µA·Nx … peak-fT current | `selft = 0` | **≤ 0.05 %** |
| H3 | Vbe at Ic = 1, 10, 100 µA·Nx | `selft = 0` | **≤ 10 µV** |
| H4 | output curves | `selft = 0` | **≤ 0.05 % FS** |
| H5 | Cbe, Cbc, Ccs (substrate network) vs V | `selft = 0` | **≤ 0.1 %** |
| H6 | fT, fmax vs Ic (S-parameters → h21, U) up to 1.2 × peak-fT current | `selft = 0` | **≤ 1 %** |
| H7 | corners bcs/wcs → ff/ss | same as H1–H6 | same |
| H8 | what isothermal costs vs the PDK default (`selft = 1`) | ngspice `selft = 1` | **reported, not a target**: Vbe at 1–10 µA·Nx must stay ≤ 0.2 mV (measured ≤ 0.13 mV); Ic/output-curve errors are tabulated per device in Pitfalls |

### 5.4 HBT self-heating wrapper (opt-in, fitted)

Against ngspice `selft = 1`, current-driven and voltage-driven:

| # | metric | where | target | why |
|---|---|---|---|---|
| S1 | Ic (Vbe forced) | Ic ≤ peak-fT current, Vce ≤ 1.6 V | **±3 %** | Bias-point accuracy for CML/ECL tails and current mirrors |
| S2 | Vce at fixed Ib (Ib forced output curves) | same | **±2 % FS** | Shape of the thermally induced output conductance |
| S3 | Vbe at fixed Ic | Ic ≤ peak-fT current | **±0.5 mV** | Vbe-referenced circuits at high current |
| S4 | fT, fmax | up to peak-fT current | **±5 %** | Heating shifts the fT peak |
| S5 | thermal time constant (Ic step response) | | **±20 %** | First-order RC; transient thermal tails only |

If S1–S3 are not met, the wrapper is not shipped. The isothermal library stays the only HBT option,
and its H8 numbers are documented.

### 5.5 Exact families (translations and behavioural re-implementations)

| family | metric | target | named model-form exceptions (allowed, reported with numbers) |
|---|---|---|---|
| R3 resistors | I(V) −Vmax…Vmax, −40/27/125 °C; C to body; thermal noise | **≤ 1e-5** relative | none expected |
| R3 resistors | 1/f noise (if the generator is shipped) | **±0.5 dB** | if not shippable: "no R flicker noise" documented, not counted as a miss |
| taps, parasitic R/C, MIM, RF-MIM, MOM | I, C(V), AC impedance up to 100 GHz | **≤ 1e-5** | none |
| diodes, ESD, Schottky, pnpMPA | forward I; C(V); −40/27/125 °C | **≤ 1e-4** | reverse leakage at fA level (≤ 1 %); breakdown onset at 1 nA–1 µA (≤ 2×, the sky130 knee difference); above 1 µA ≤ 2e-3 |
| varactor (mosvar port) | C(V), Q-factor at 1–100 GHz, gate leakage | **≤ 1e-4** C, **≤ 1e-3** Q | if the fallback fit is used, the label becomes "fitted" and the targets become those of 5.6 |

### 5.6 Fitted passives

| family | metric | target |
|---|---|---|
| MOS capacitors | C(V) over −Vdd … Vdd; Cmax, Cmin | **±2 %**; Cmax/Cmin ratio ±2 % |
| MOS capacitors | gate leakage | within 2× |
| varactor fallback (fitted C(V)) | C(V); series R; Q at 10 GHz | **±2 %**, ±1 %, ±10 % |

### 5.7 Changes from the brief, in one table

| brief | revised | reason |
|---|---|---|
| MOS Id 3 % above 100 nA | 3 % moderate/strong; **2 mV ΔVgs** in weak; floor from I_spec | percentages break down in weak inversion; 100 nA is a different region for W = 0.15 vs 10 µm |
| gm/Id 3 % | 3 % weak+moderate, **5 % strong** | strong-inversion forms differ; little sizing done there |
| — | **Vth ±5 mV, corner shifts, gm/gds 15/25 %, Cgd 10 %, S_id 10 %, leakage 2×, Vth TC** | the quantities hand-off checks actually use were missing |
| Cgg/Cdd 5 % | Cgg/Cgs 5 %, **Cdd/Csb 10 %** | junction model differs (JUNCAP2 vs BSIM4) |
| flicker corner 2× | same, stated as power (±3 dB) at 1 kHz too | unambiguous |
| HBT Ic/Ib 2 %, β 5 %, fT 10 %, Vbe 1 mV | **0.05 %, 0.05 %, 1 %, 10 µV** (isothermal) + separate self-heating targets | the HBTs are a translation, not a fit (§2.2) |

---

## 6. Risks and open points

1. **MOSFET gds and min-L weak inversion** may need bins in L. Continuity across bin edges will be
   checked as the brief requires.
2. **R3 flicker noise in LTspice** is unproven (§4.1).
3. **Self-heating wrapper:** a Vbe-shift model is a first-order approximation; Phase 3 decides with
   numbers.
4. **Per-instance temperature** (`trise`, `dtemp`) is likely unsupported for BSIM4/VBIC in LTspice;
   still to be probed for BSIM4.
5. **PDK churn.** The PSP source is moving to 103.8.2. Pin the commit in every generated header and
   in the manifest, and regenerate the reference on any change.
6. **Ranges.** Resistor and MOS-cap geometry ranges are not in the model files; take them from the
   layout rules / pcells in Phase 1.

## 7. Plan (on approval)

* **Phase 1** (~2 weeks): resistors, taps, MIM, MOM, diodes / ESD / Schottky, pnpMPA, varactor,
  plus the **HBT translation**, moved here from Phase 3 because it is exact and cheap. Library
  sections `tt ss ff sf fs` + passives `typ bcs wcs`.
* **Phase 2** (~5–7 weeks): BSIM4 fits, LV then HV, as in the brief.
* **Phase 3** (~1 week): HBT self-heating wrapper, plus AC/fT validation of the translated HBTs.
