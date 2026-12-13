# IHP SG13G2 -> LTspice conversion log

PDK: IHP-Open-PDK `e73adb4045731ddec21634146d536380057f6a26` (local copy `63b8b4c493f8822b3fd3c1797a21e2768e7a1ad5`, identical model files).

## Capacitors

- Inductors have `Rser=0` (ngspice inductors are ideal; LTspice's default is 1 mOhm).
- The PDK's `ic` instance parameter (initial voltage, used by ngspice only with `uic`) is accepted but not applied: LTspice enforces a capacitor `ic` in every operating point (measured: 1 V across ic=0 draws 1000 A). Use `.ic V(node)=...` in LTspice instead.
- `bondpad` is empty, as in the PDK.
- `cap_cmomi` / `cap_cmomf`: re-implemented from the PDK Verilog-A as the same RLC network (SUB tied to ground as in the PDK wrapper); resistors `noiseless` (no noise in the Verilog-A).
- `cmim_core` (ngspice C model: CJ, CJSW, TC1/TC2, TNOM=27) is written out as C = (CJ*l*w + 2*CJSW*(l+w))*(1+TC1*dT+TC2*dT^2), l and w in um.
- `m` multiplies every element (C*m, R/m, L/m): ngspice multiplies these subcircuit instances by `m`.

## Diodes

- BJT instances with `m` get (m-1)*sg13_dio_gmin across BC and BE: LTspice 24.1.9 adds the junction gmin once per Q regardless of m, ngspice once per parallel device (measured on a bare pnp: difference exactly gmin*V per missing device).
- Every ngspice diode card is a behavioural junction subcircuit `sg13dj_<scope>_<model>` (ngspice-47 equations); the PDK subcircuits keep their names, pins and parameters.
- Resistor tc1/tc2 are written out as R(T) = R*(1+tc1*(T-27)+tc2*(T-27)^2) (ngspice tnom = 27 C).
- Shot and flicker noise come from a native diode biased at |I| through a DC-frozen source; series-resistance noise from native resistors.
- Subcircuit-level `.param`/`.params` become header parameters with the same defaults (ngspice lets an instance override them; measured).
- `ddnwpsub`: ngspice `.if ((xds<0.6))` becomes two instances weighted 1/0 (LTspice has no netlist .if); the de-selected one has area = perimeter = 1e-30 and gmin = 0 (contributes < 1e-40 A).
- `ddnwpsub`: the de-selected `.if` copy takes benign finite values for its expression-valued parameters (e.g. bv = 1000 V): the PDK expressions can be undefined outside their branch (log(xds) at xd = 0), which made LTspice's operating point fail. The copy carries area = perimeter = 1e-30 and gmin = 0, so this changes nothing electrically.
- `m` is a header parameter of every diode subcircuit and multiplies every element (ngspice multiplies a subcircuit instance by `m`; measured on diodevdd_2kv).
- `mod1_pnp` (Gummel-Poon pnp, Schottky parasitic) is a native LTspice BJT model (translation).

## HBT model parameters dropped

- `npn13G2_5t`: `cth='1.60E-12*(Nx*0.25)**0.95'`
- `npn13G2_5t`: `rth='1*selft*3.26E+03*(4.0/Nx)**0.9'`
- `npn13G2_5t`: `vbc_max=5.1`
- `npn13G2_5t`: `vbe_max=1.6`
- `npn13G2_5t`: `vce_max=1.6`
- `npn13G2`: `cth='1.60E-12*(Nx*0.25)**0.95'`
- `npn13G2`: `rth='1*selft*3.26E+03*(4.0/Nx)**0.9'`
- `npn13G2`: `vbc_max=5.1`
- `npn13G2`: `vbe_max=1.6`
- `npn13G2`: `vce_max=1.6`
- `npn13G2l_5t`: `cth='4.18E-12*(El/2.5)**0.8*(Nx*0.25)**0.8'`
- `npn13G2l_5t`: `rth='selft*1.63E+03*(2.5/El)**0.85*(4.0/Nx)**0.8'`
- `npn13G2l_5t`: `vbc_max=5.1`
- `npn13G2l_5t`: `vbe_max=1.6`
- `npn13G2l_5t`: `vce_max=1.6`
- `npn13G2l`: `cth='4.18E-12*(El/2.5)**0.8*(Nx*0.25)**0.8'`
- `npn13G2l`: `rth='selft*1.63E+03*(2.5/El)**0.85*(4.0/Nx)**0.8'`
- `npn13G2l`: `vbc_max=5.1`
- `npn13G2l`: `vbe_max=1.6`
- `npn13G2l`: `vce_max=1.6`
- `npn13G2v_5t`: `cth='4.40E-12*(El/2.5)**1*(Nx*0.25)**0.8'`
- `npn13G2v_5t`: `rth='selft*1.55E+03*(2.5/El)**1*(4.0/Nx)**0.88'`
- `npn13G2v_5t`: `vbc_max=7.0`
- `npn13G2v_5t`: `vbe_max=1.6`
- `npn13G2v_5t`: `vce_max=2.2`
- `npn13G2v`: `cth='4.40E-12*(El/2.5)**1*(Nx*0.25)**0.8'`
- `npn13G2v`: `rth='selft*1.55E+03*(2.5/El)**1*(4.0/Nx)**0.88'`
- `npn13G2v`: `vbc_max=7.0`
- `npn13G2v`: `vbe_max=1.6`
- `npn13G2v`: `vce_max=2.2`

## HBT model parameters renamed

- `xrb` -> `xrbx` (ngspice alias, measured)
- `xrc` -> `xrcx` (ngspice alias, measured)

## HBTs

- Mismatch (`mm_ok`, `agauss`) removed; the `*_fac_mm` factors are 1 (PDK with `mm_ok=0`).
- The VBIC thermal node is dropped (no self-heating in LTspice); the `_5t` variants' `t` pin reads 0 V (no temperature rise).
- `cbco` (VBIC overlap capacitance) is ignored by LTspice's VBIC; it is an explicit capacitor between the transistor terminals instead (times `m`).
- `cbeo` (VBIC overlap capacitance) is ignored by LTspice's VBIC; it is an explicit capacitor between the transistor terminals instead (times `m`).
- `dtemp` becomes the LTspice instance temperature `temp={temp+dtemp}`.
- `npn13G2_5t`: `m` is accepted but has no electrical effect, exactly as in the PDK (the PDK subckt declares `m` for mismatch scaling only and its Q has `m=1`; ngspice then treats an instance `m` as that parameter, measured). Use `Nx` or parallel instances.
- `npn13G2`: `m` is accepted but has no electrical effect, exactly as in the PDK (the PDK subckt declares `m` for mismatch scaling only and its Q has `m=1`; ngspice then treats an instance `m` as that parameter, measured). Use `Nx` or parallel instances.
- `npn13G2l_5t`: `m` is accepted but has no electrical effect, exactly as in the PDK (the PDK subckt declares `m` for mismatch scaling only and its Q has `m=1`; ngspice then treats an instance `m` as that parameter, measured). Use `Nx` or parallel instances.
- `npn13G2l`: `m` is accepted but has no electrical effect, exactly as in the PDK (the PDK subckt declares `m` for mismatch scaling only and its Q has `m=1`; ngspice then treats an instance `m` as that parameter, measured). Use `Nx` or parallel instances.
- `npn13G2v_5t`: `m` is accepted but has no electrical effect, exactly as in the PDK (the PDK subckt declares `m` for mismatch scaling only and its Q has `m=1`; ngspice then treats an instance `m` as that parameter, measured). Use `Nx` or parallel instances.
- `npn13G2v`: `m` is accepted but has no electrical effect, exactly as in the PDK (the PDK subckt declares `m` for mismatch scaling only and its Q has `m=1`; ngspice then treats an instance `m` as that parameter, measured). Use `Nx` or parallel instances.
- `pnpMPA`: `m` is applied as a factor on the Q area, not as LTspice's Q `m`: LTspice 24.1.9 scales the base-resistance thermal noise of a BJT with m incorrectly (m=3 against three parallel devices: +3.9e-3 in output noise, measured; ngspice's m equals the parallel devices). The area factor is exact for this model (kf = 0): DC, AC and noise equal m parallel devices (measured).
- `pnpMPA`: `m` multiplies the transistor (ngspice multiplies a subcircuit instance without an `m` parameter; LTspice does not, so it is applied inside).
- `selft` is accepted and ignored: the library is isothermal (= PDK with `selft=0`).
- `sw_nqs=1` (excess phase `td`) is passed to LTspice's VBIC unchanged; LTspice's help says its VBIC has no excess-phase network. Default `sw_nqs=0` gives `td=0` in both.

## MOS

- Quasi-static PSP with terminal charges and uncorrelated noise. The MOS clamps short gate, source and bulk to VSS.

## MOS capacitors

- `sg13_moscap_n` and `sg13_moscap_p` use charge and gate-leakage fits to the typical PSP reference. The independent `typ` library does not vary with the active or R/C corner.

## Resistors

- Flicker generator: native diode at 1e+06*|Irb| (inductor freeze, as diodes.lib), kf scaled by 1e+12 and mirror gain 1/sqrt(1e+06*1e+12) so its shot noise is 1e-12 of 2q|Irb|; the 1/f^bfn shape is a Laplace source ((s+2*pi*1e-9)/(2*pi))^((1-bfn)/2), exact in .ac/.noise above 1e-6 Hz.
- Mismatch and statistics are not supported: mm_ok and the nsig/sig/smm parameters are accepted but have no effect (they are 0 in res_typ/res_bcs/res_wcs, asserted).
- R3-CMC `m` ($mfactor in ngspice/OSDI) scales every current, capacitance and noise source of rsil/rhigh/rppd; the thermal node sees power and conductance per device (unchanged dt).
- Resistor TC1/TC2 are written out as R(T) = R*(1+TC1*(T-27)+TC2*(T-27)^2) (ngspice tnom = 27 C).
- Thermal noise generators: a 1 Ohm resistor at circuit temperature, injected with gain sqrt(g*Tdev/Tc) (bias-dependent body conductance; contact conductance with tcrc).
- `Rparasitic`: the PDK writes R = r*res_rpara, and no PDK file defines `res_rpara` (ngspice stops with an undefined parameter). Here res_rpara is an instance parameter with default 1 (assumption: nominal aluminium process tolerance).
- `ptap1`, `ntap1`, `Rparasitic` declare no m: ngspice multiplies the instance, so R/m here.
- `rhigh`: VrbEff = |V| exactly for |V(1,2)| below the model's Vsat; with ats = 0 the smoothing is sqrt(x^2). Vsat at leff >= 0.1 um is >= 1705 V (computed from the model card), so the Vsat quartic is not carried.
- `rhigh`: model card parameters outside the implemented set are at their R3-CMC defaults (asserted by the converter): no diode/junction terms (isa, isp, cja, cjp, vbv = 0), no length/width offsets other than xw, ats = 0, sw_accpo = 0, tegth = 0, tc1kfn = 0.
- `rppd`: VrbEff = |V| exactly for |V(1,2)| below the model's Vsat; with ats = 0 the smoothing is sqrt(x^2). Vsat at leff >= 0.1 um is >= 1705 V (computed from the model card), so the Vsat quartic is not carried.
- `rppd`: model card parameters outside the implemented set are at their R3-CMC defaults (asserted by the converter): no diode/junction terms (isa, isp, cja, cjp, vbv = 0), no length/width offsets other than xw, ats = 0, sw_accpo = 0, tegth = 0, tc1kfn = 0.
- `rsil`: VrbEff = |V| exactly for |V(1,2)| below the model's Vsat; with ats = 0 the smoothing is sqrt(x^2). Vsat at leff >= 0.1 um is >= 1705 V (computed from the model card), so the Vsat quartic is not carried.
- `rsil`: model card parameters outside the implemented set are at their R3-CMC defaults (asserted by the converter): no diode/junction terms (isa, isp, cja, cjp, vbv = 0), no length/width offsets other than xw, ats = 0, sw_accpo = 0, tegth = 0, tc1kfn = 0.

## Standard cells

- Original explicit-supply SPICE connectivity plus a native switching approximation fitted per geometry and corner. Select just one cell deck.

## Varactor

- Rww is noiseless to match the PDK behavioral resistor. The isolated shot-noise bias uses a 1 ohm load behind 1e15 H to reject signal feedthrough down to 1 mHz.
- `dsubw` (ngspice level-1 diode with jsw/ns, cjp/php/mjsw) uses the junction subckt of diodes.lib (`sg13dj_var_dsubw`).
- `m` on sg13_hv_svaricap multiplies every element (as ngspice's subckt m does); the mosvar instances get m = Nx*Ny*m.
- `sg13_hv_svaricap` mosvar card: IGINVLW = IGOVW = IGCHVLW = IGOVHVW = 0, so the gate tunnelling currents and their shot noise are exactly 0 although SWIGATE = 1; NPO = 1e27 (no poly surface-potential correction); DNSUBO = 0 (bias-independent doping); SWRES = 1; RACNOISE = 1 (rac noise at the zero-bias conductance gac0). Asserted by the converter.
- `sg13_hv_svaricap`: `ic_` (initial voltage on the 1 aF cic capacitors, through ngspice `.if`) is accepted and ignored; use `.ic` on the gate nodes instead.
- `sg13_hv_svaricap`: dsubw's `off` (initial-guess hint) is dropped.
- `sg13_hv_svaricap`: the PDK's rww depends on v(2,4) through rwellvw/rwellwvw/rwellnxvw; all three are 0 (asserted), so rww is a fixed resistor. rdummy1/rdummy2 (to the sense nodes 2 and 4, which carry no current) are dropped.
