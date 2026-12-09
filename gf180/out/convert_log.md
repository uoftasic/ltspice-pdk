# GF180MCU conversion log

The build uses deterministic GF180D corners and nominal flicker-noise settings.

## MOS card expressions baked by corner

- `nfet_03v3` `noia`
- `nfet_03v3` `noib`
- `nfet_03v3` `noic`
- `nfet_06v0_nvt` `cgdo`
- `nfet_06v0_nvt` `cgso`
- `nfet_06v0_nvt` `noia`
- `nfet_06v0_nvt` `noib`
- `nfet_06v0_nvt` `noic`
- `nfet_06v0_nvt` `toxe`
- `nfet_06v0_nvt` `u0`
- `nfet_06v0_nvt` `vth0`
- `nfet_06v0_nvt` `xl`
- `nfet_06v0_nvt` `xw`
- `nfet_06v0` `cgdl`
- `nfet_06v0` `cgdo`
- `nfet_06v0` `cgsl`
- `nfet_06v0` `cgso`
- `nfet_06v0` `lvsat`
- `nfet_06v0` `noia`
- `nfet_06v0` `noib`
- `nfet_06v0` `noic`
- `nfet_06v0` `pvsat`
- `nfet_06v0` `toxe`
- `nfet_06v0` `toxm`
- `nfet_06v0` `toxp`
- `nfet_06v0` `vsat`
- `nfet_06v0` `vth0`
- `nfet_06v0` `wvsat`
- `nfet_06v0` `xl`
- `nfet_06v0` `xw`
- `pfet_03v3` `noia`
- `pfet_03v3` `noib`
- `pfet_03v3` `noic`
- `pfet_06v0` `cgdl`
- `pfet_06v0` `cgdo`
- `pfet_06v0` `cgsl`
- `pfet_06v0` `cgso`
- `pfet_06v0` `noia`
- `pfet_06v0` `noib`
- `pfet_06v0` `noic`
- `pfet_06v0` `pvth0`
- `pfet_06v0` `toxe`
- `pfet_06v0` `vth0`
- `pfet_06v0` `xl`
- `pfet_06v0` `xw`

## MOS bin bounds adjusted for ngspice 47

- `nfet_03v3.0` `lmax` 5e-07 m → 4.99e-07 m
- `nfet_03v3.0` `lmin` 2.8e-07 m → 2.79e-07 m
- `nfet_03v3.0` `wmax` 5e-07 m → 4.99e-07 m
- `nfet_03v3.0` `wmin` 2.2e-07 m → 2.19e-07 m
- `nfet_03v3.10` `lmax` 1e-05 m → 9.999e-06 m
- `nfet_03v3.10` `lmin` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.10` `wmax` 1e-05 m → 9.999e-06 m
- `nfet_03v3.10` `wmin` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.11` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `nfet_03v3.11` `lmin` 1e-05 m → 9.999e-06 m
- `nfet_03v3.11` `wmax` 1e-05 m → 9.999e-06 m
- `nfet_03v3.11` `wmin` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.12` `lmax` 5e-07 m → 4.99e-07 m
- `nfet_03v3.12` `lmin` 2.8e-07 m → 2.79e-07 m
- `nfet_03v3.12` `wmax` 0.000100001 m → 0.000100002 m
- `nfet_03v3.12` `wmin` 1e-05 m → 9.999e-06 m
- `nfet_03v3.13` `lmax` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.13` `lmin` 5e-07 m → 4.99e-07 m
- `nfet_03v3.13` `wmax` 0.000100001 m → 0.000100002 m
- `nfet_03v3.13` `wmin` 1e-05 m → 9.999e-06 m
- `nfet_03v3.14` `lmax` 1e-05 m → 9.999e-06 m
- `nfet_03v3.14` `lmin` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.14` `wmax` 0.000100001 m → 0.000100002 m
- `nfet_03v3.14` `wmin` 1e-05 m → 9.999e-06 m
- `nfet_03v3.15` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `nfet_03v3.15` `lmin` 1e-05 m → 9.999e-06 m
- `nfet_03v3.15` `wmax` 0.000100001 m → 0.000100002 m
- `nfet_03v3.15` `wmin` 1e-05 m → 9.999e-06 m
- `nfet_03v3.1` `lmax` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.1` `lmin` 5e-07 m → 4.99e-07 m
- `nfet_03v3.1` `wmax` 5e-07 m → 4.99e-07 m
- `nfet_03v3.1` `wmin` 2.2e-07 m → 2.19e-07 m
- `nfet_03v3.2` `lmax` 1e-05 m → 9.999e-06 m
- `nfet_03v3.2` `lmin` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.2` `wmax` 5e-07 m → 4.99e-07 m
- `nfet_03v3.2` `wmin` 2.2e-07 m → 2.19e-07 m
- `nfet_03v3.3` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `nfet_03v3.3` `lmin` 1e-05 m → 9.999e-06 m
- `nfet_03v3.3` `wmax` 5e-07 m → 4.99e-07 m
- `nfet_03v3.3` `wmin` 2.2e-07 m → 2.19e-07 m
- `nfet_03v3.4` `lmax` 5e-07 m → 4.99e-07 m
- `nfet_03v3.4` `lmin` 2.8e-07 m → 2.79e-07 m
- `nfet_03v3.4` `wmax` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.4` `wmin` 5e-07 m → 4.99e-07 m
- `nfet_03v3.5` `lmax` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.5` `lmin` 5e-07 m → 4.99e-07 m
- `nfet_03v3.5` `wmax` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.5` `wmin` 5e-07 m → 4.99e-07 m
- `nfet_03v3.6` `lmax` 1e-05 m → 9.999e-06 m
- `nfet_03v3.6` `lmin` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.6` `wmax` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.6` `wmin` 5e-07 m → 4.99e-07 m
- `nfet_03v3.7` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `nfet_03v3.7` `lmin` 1e-05 m → 9.999e-06 m
- `nfet_03v3.7` `wmax` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.7` `wmin` 5e-07 m → 4.99e-07 m
- `nfet_03v3.8` `lmax` 5e-07 m → 4.99e-07 m
- `nfet_03v3.8` `lmin` 2.8e-07 m → 2.79e-07 m
- `nfet_03v3.8` `wmax` 1e-05 m → 9.999e-06 m
- `nfet_03v3.8` `wmin` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.9` `lmax` 1.2e-06 m → 1.199e-06 m
- `nfet_03v3.9` `lmin` 5e-07 m → 4.99e-07 m
- `nfet_03v3.9` `wmax` 1e-05 m → 9.999e-06 m
- `nfet_03v3.9` `wmin` 1.2e-06 m → 1.199e-06 m
- `nfet_06v0.0` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `nfet_06v0.0` `lmin` 7e-07 m → 7.01e-07 m
- `nfet_06v0.0` `wmax` 0.000100001 m → 0.000100002 m
- `nfet_06v0.0` `wmin` 3e-07 m → 2.99e-07 m
- `nfet_06v0.1` `lmax` 7e-07 m → 7.01e-07 m
- `nfet_06v0.1` `lmin` 6e-07 m → 5.99e-07 m
- `nfet_06v0.1` `wmax` 0.000100001 m → 0.000100002 m
- `nfet_06v0.1` `wmin` 3e-07 m → 2.99e-07 m
- `nfet_06v0_nvt.0` `lmax` 5.001e-05 m → 5.0011e-05 m
- `nfet_06v0_nvt.0` `lmin` 1.8e-06 m → 1.799e-06 m
- `nfet_06v0_nvt.0` `wmax` 0.00010001 m → 0.000100011 m
- `nfet_06v0_nvt.0` `wmin` 8e-07 m → 7.99e-07 m
- `pfet_03v3.0` `lmax` 5e-07 m → 4.99e-07 m
- `pfet_03v3.0` `lmin` 2.8e-07 m → 2.79e-07 m
- `pfet_03v3.0` `wmax` 5e-07 m → 4.99e-07 m
- `pfet_03v3.0` `wmin` 2.2e-07 m → 2.19e-07 m
- `pfet_03v3.10` `lmax` 1e-05 m → 9.999e-06 m
- `pfet_03v3.10` `lmin` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.10` `wmax` 1e-05 m → 9.999e-06 m
- `pfet_03v3.10` `wmin` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.11` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `pfet_03v3.11` `lmin` 1e-05 m → 9.999e-06 m
- `pfet_03v3.11` `wmax` 1e-05 m → 9.999e-06 m
- `pfet_03v3.11` `wmin` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.12` `lmax` 5e-07 m → 4.99e-07 m
- `pfet_03v3.12` `lmin` 2.8e-07 m → 2.79e-07 m
- `pfet_03v3.12` `wmax` 0.000100001 m → 0.000100002 m
- `pfet_03v3.12` `wmin` 1e-05 m → 9.999e-06 m
- `pfet_03v3.13` `lmax` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.13` `lmin` 5e-07 m → 4.99e-07 m
- `pfet_03v3.13` `wmax` 0.000100001 m → 0.000100002 m
- `pfet_03v3.13` `wmin` 1e-05 m → 9.999e-06 m
- `pfet_03v3.14` `lmax` 1e-05 m → 9.999e-06 m
- `pfet_03v3.14` `lmin` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.14` `wmax` 0.000100001 m → 0.000100002 m
- `pfet_03v3.14` `wmin` 1e-05 m → 9.999e-06 m
- `pfet_03v3.15` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `pfet_03v3.15` `lmin` 1e-05 m → 9.999e-06 m
- `pfet_03v3.15` `wmax` 0.000100001 m → 0.000100002 m
- `pfet_03v3.15` `wmin` 1e-05 m → 9.999e-06 m
- `pfet_03v3.1` `lmax` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.1` `lmin` 5e-07 m → 4.99e-07 m
- `pfet_03v3.1` `wmax` 5e-07 m → 4.99e-07 m
- `pfet_03v3.1` `wmin` 2.2e-07 m → 2.19e-07 m
- `pfet_03v3.2` `lmax` 1e-05 m → 9.999e-06 m
- `pfet_03v3.2` `lmin` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.2` `wmax` 5e-07 m → 4.99e-07 m
- `pfet_03v3.2` `wmin` 2.2e-07 m → 2.19e-07 m
- `pfet_03v3.3` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `pfet_03v3.3` `lmin` 1e-05 m → 9.999e-06 m
- `pfet_03v3.3` `wmax` 5e-07 m → 4.99e-07 m
- `pfet_03v3.3` `wmin` 2.2e-07 m → 2.19e-07 m
- `pfet_03v3.4` `lmax` 5e-07 m → 4.99e-07 m
- `pfet_03v3.4` `lmin` 2.8e-07 m → 2.79e-07 m
- `pfet_03v3.4` `wmax` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.4` `wmin` 5e-07 m → 4.99e-07 m
- `pfet_03v3.5` `lmax` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.5` `lmin` 5e-07 m → 4.99e-07 m
- `pfet_03v3.5` `wmax` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.5` `wmin` 5e-07 m → 4.99e-07 m
- `pfet_03v3.6` `lmax` 1e-05 m → 9.999e-06 m
- `pfet_03v3.6` `lmin` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.6` `wmax` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.6` `wmin` 5e-07 m → 4.99e-07 m
- `pfet_03v3.7` `lmax` 5.0001e-05 m → 5.0002e-05 m
- `pfet_03v3.7` `lmin` 1e-05 m → 9.999e-06 m
- `pfet_03v3.7` `wmax` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.7` `wmin` 5e-07 m → 4.99e-07 m
- `pfet_03v3.8` `lmax` 5e-07 m → 4.99e-07 m
- `pfet_03v3.8` `lmin` 2.8e-07 m → 2.79e-07 m
- `pfet_03v3.8` `wmax` 1e-05 m → 9.999e-06 m
- `pfet_03v3.8` `wmin` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.9` `lmax` 1.2e-06 m → 1.199e-06 m
- `pfet_03v3.9` `lmin` 5e-07 m → 4.99e-07 m
- `pfet_03v3.9` `wmax` 1e-05 m → 9.999e-06 m
- `pfet_03v3.9` `wmin` 1.2e-06 m → 1.199e-06 m
- `pfet_06v0.0` `lmax` 5.001e-05 m → 5.0011e-05 m
- `pfet_06v0.0` `lmin` 5e-07 m → 4.99e-07 m
- `pfet_06v0.0` `wmax` 0.00010001 m → 0.000100011 m
- `pfet_06v0.0` `wmin` 3e-07 m → 2.99e-07 m

## Core MOS wrappers

- Geometry defaults match the PDK. Negative junction/square values opt into the installed xschem 0.18 µm formulas.
- Mismatch instance terms `delvto=mis_vth*sw_stat_mismatch` and `mulu0=1-mis_k*sw_stat_mismatch` fold to their neutral values. `par` and compatibility `mult` have no nominal effect. Source `dtemp` is accepted by the wrapper and unused by its M element.
- Native `nf`, total width, and direct instance `m` are retained. `rbodymod=0` on all cards.

## Diode model aliases

- `diode_dw2ps` `cjo` → `cj`
- `diode_dw2ps` `cjp` → `cjsw`
- `diode_nd2ps_03v3` `cjo` → `cj`
- `diode_nd2ps_03v3` `cjp` → `cjsw`
- `diode_nd2ps_06v0` `cjo` → `cj`
- `diode_nd2ps_06v0` `cjp` → `cjsw`
- `diode_nw2ps_03v3` `cjo` → `cj`
- `diode_nw2ps_03v3` `cjp` → `cjsw`
- `diode_nw2ps_03v3` `vj` → `pb`
- `diode_nw2ps_06v0` `cjo` → `cj`
- `diode_pd2nw_03v3` `cjo` → `cj`
- `diode_pd2nw_03v3` `cjp` → `cjsw`
- `diode_pd2nw_06v0` `cjo` → `cj`
- `diode_pw2dw` `cjo` → `cj`
- `diode_pw2dw` `cjp` → `cjsw`
- `sc_diode` `cjo` → `cj`
- `sc_diode` `cjp` → `cjsw`
- `sc_diode` `js` → `is`

## Diodes

- In the shared-resistance breakdown branch ngspice evaluates the sidewall exponential at the separate sidewall voltage initialized to zero. This behavior is preserved; sidewall tunneling continues to use the junction voltage.
- Level-3 current and depletion charge are explicit. Temperature coefficients, SI area and perimeter, reverse cubic law, tunneling, series resistance and separate bottom injection limits are translated. Above its transition the sidewall charge uses the source bulk offset.
- The behavioral junction has no native diode shot noise. A nonzero series resistor retains its thermal noise.
- The breakdown knee uses five fixed-point iterations. Exponent arguments above 80 are limited for convergence. Zero-area series branches use 1 µΩ. `d_gmin` defaults to 1 pS per junction and can be aligned with a custom reference `.options gmin`.
- `diode_dw2ps` `ikr=0` is below the ngspice reference's `epsmin`; the reverse injection knee is disabled.
- `diode_nd2ps_06v0` `ikr=1e-30` is below the ngspice reference's `epsmin`; the reverse injection knee is disabled.
- `diode_nw2ps_06v0` `ikr=0` is below the ngspice reference's `epsmin`; the reverse injection knee is disabled.
- `diode_pd2nw_06v0` `ikr=0` is below the ngspice reference's `epsmin`; the reverse injection knee is disabled.
- `diode_pw2dw` `ikr=0` is below the ngspice reference's `epsmin`; the reverse injection knee is disabled.

## Passives

- R and C card geometry, contacts, temperature factors and junctions are expanded as expressions. SI `r_length/r_width` and `c_length/c_width` are retained and get 1 µm convenience defaults; dimensions should normally be supplied.
- Unused `c_vcr1/c_vcr2` assignments are omitted. The active MIM elements use fixed capacitance with temperature coefficients. Legacy `cap_mim_*ff` sections and the supplied stack-specific models are included.
- `temper` is mapped to `temp` with source `dtemp` where used. Resistor multiplicity scales resistance inversely and capacitor multiplicity scales capacitance directly.

## Passive noise

- The opt-in full-noise library mirrors thermal noise from a shorted resistor at each behavioral resistor's 0 V value. The loop has zero DC bias. DSS access and LDMOS drift noise retain their original treatment.
- `nplus_s` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `nplus_u_m1` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `nplus_u_m2` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `nplus_u` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `npolyf_s` `npolyf_s_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `npolyf_s` `npolyf_s_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `npolyf_s` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `npolyf_u` `npolyf_u_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `npolyf_u` `npolyf_u_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `npolyf_u` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `nwell` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `pplus_s` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `pplus_u_m1` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `pplus_u_m2` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `pplus_u` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `ppolyf_s` `ppolyf_s_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_s` `ppolyf_s_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_s` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `ppolyf_u_1k_6p0` `ppolyf_u_1k_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_1k_6p0` `ppolyf_u_1k_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_1k_6p0` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `ppolyf_u_1k` `ppolyf_u_1k_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_1k` `ppolyf_u_1k_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_1k` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `ppolyf_u_2k_6p0` `ppolyf_u_2k_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_2k_6p0` `ppolyf_u_2k_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_2k_6p0` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `ppolyf_u_2k` `ppolyf_u_2k_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_2k` `ppolyf_u_2k_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_2k` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `ppolyf_u_3k` `ppolyf_u_3k_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_3k` `ppolyf_u_3k_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u_3k` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `ppolyf_u` `ppolyf_u_body` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u` `ppolyf_u_t` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.
- `ppolyf_u` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `rm1` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `rm2` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `rm3` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `rm4` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `tm11k` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `tm30k` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `tm6k` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.
- `tm9k` `rb` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.

## DSS wrappers

- The core receives `m`; the two access resistance values remain unchanged with `m`, as measured in the original wrapper.
- `nfet_03v3_dss` preserves the two access resistors and their body junctions. A zero access length is replaced with the source's 1e-15 m value. Regular core MOS default junction and multiplicity handling is reused.
- `nfet_06v0_dss` preserves the two access resistors and their body junctions. A zero access length is replaced with the source's 1e-15 m value. Regular core MOS default junction and multiplicity handling is reused.
- `pfet_03v3_dss` preserves the two access resistors and their body junctions. A zero access length is replaced with the source's 1e-15 m value. Regular core MOS default junction and multiplicity handling is reused.
- `pfet_06v0_dss` preserves the two access resistors and their body junctions. A zero access length is replaced with the source's 1e-15 m value. Regular core MOS default junction and multiplicity handling is reused.

## BJT model defaults

- All layouts use vertical level-1 Gummel–Poon models. The temperature and `tlevc` selectors are replaced by per-device expressions; `par` has no effect with mismatch off.

## BJT temperature coefficients

- `npn_00p54x02p00` `tbf1/tbf2` applied to `bf`
- `npn_00p54x02p00` `tbr1/tbr2` applied to `br`
- `npn_00p54x02p00` `tne1/tne2` applied to `ne`
- `npn_00p54x02p00` `tnf1/tnf2` applied to `nf`
- `npn_00p54x02p00` `tnr1/tnr2` applied to `nr`
- `npn_00p54x04p00` `tbf1/tbf2` applied to `bf`
- `npn_00p54x04p00` `tbr1/tbr2` applied to `br`
- `npn_00p54x04p00` `tne1/tne2` applied to `ne`
- `npn_00p54x04p00` `tnf1/tnf2` applied to `nf`
- `npn_00p54x04p00` `tnr1/tnr2` applied to `nr`
- `npn_00p54x08p00` `tbf1/tbf2` applied to `bf`
- `npn_00p54x08p00` `tbr1/tbr2` applied to `br`
- `npn_00p54x08p00` `tikf1/tikf2` applied to `ikf`
- `npn_00p54x08p00` `tne1/tne2` applied to `ne`
- `npn_00p54x08p00` `tnf1/tnf2` applied to `nf`
- `npn_00p54x08p00` `tnr1/tnr2` applied to `nr`
- `npn_00p54x08p00` `tre1/tre2` applied to `re`
- `npn_00p54x16p00` `tbf1/tbf2` applied to `bf`
- `npn_00p54x16p00` `tbr1/tbr2` applied to `br`
- `npn_00p54x16p00` `tikf1/tikf2` applied to `ikf`
- `npn_00p54x16p00` `tne1/tne2` applied to `ne`
- `npn_00p54x16p00` `tnf1/tnf2` applied to `nf`
- `npn_00p54x16p00` `tnr1/tnr2` applied to `nr`
- `npn_00p54x16p00` `tre1/tre2` applied to `re`
- `npn_05p00x05p00` `tbf1/tbf2` applied to `bf`
- `npn_05p00x05p00` `tbr1/tbr2` applied to `br`
- `npn_05p00x05p00` `tikf1/tikf2` applied to `ikf`
- `npn_05p00x05p00` `tne1/tne2` applied to `ne`
- `npn_05p00x05p00` `tnf1/tnf2` applied to `nf`
- `npn_05p00x05p00` `tnr1/tnr2` applied to `nr`
- `npn_05p00x05p00` `tre1/tre2` applied to `re`
- `npn_10p00x10p00` `tbf1/tbf2` applied to `bf`
- `npn_10p00x10p00` `tbr1/tbr2` applied to `br`
- `npn_10p00x10p00` `tikf1/tikf2` applied to `ikf`
- `npn_10p00x10p00` `tne1/tne2` applied to `ne`
- `npn_10p00x10p00` `tnf1/tnf2` applied to `nf`
- `npn_10p00x10p00` `tnr1/tnr2` applied to `nr`
- `npn_10p00x10p00` `tre1/tre2` applied to `re`
- `pnp_05p00x00p42` `tbf1/tbf2` applied to `bf`
- `pnp_05p00x00p42` `tikf1/tikf2` applied to `ikf`
- `pnp_05p00x00p42` uses linear `tlevc=1` area capacitance and potential shifts.
- `pnp_05p00x05p00` `tbf1/tbf2` applied to `bf`
- `pnp_05p00x05p00` `tikf1/tikf2` applied to `ikf`
- `pnp_05p00x05p00` uses linear `tlevc=1` area capacitance and potential shifts.
- `pnp_10p00x00p42` `tbf1/tbf2` applied to `bf`
- `pnp_10p00x00p42` `tikf1/tikf2` applied to `ikf`
- `pnp_10p00x00p42` uses linear `tlevc=1` area capacitance and potential shifts.
- `pnp_10p00x10p00` `tbf1/tbf2` applied to `bf`
- `pnp_10p00x10p00` `tikf1/tikf2` applied to `ikf`
- `pnp_10p00x10p00` uses linear `tlevc=1` area capacitance and potential shifts.

## BJT high-injection fit

- `npn_00p54x02p00` `nkf=0.584` → divide `ikf/ikr` by `1.2477400000000001 + (0)*dt + (0)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `npn_00p54x04p00` `nkf=0.584` → divide `ikf/ikr` by `1.23227 + (0)*dt + (0)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `npn_00p54x08p00` `nkf=0.584` → divide `ikf/ikr` by `1.20892 + (0.000124344)*dt + (4.3972799999999998e-07)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `npn_00p54x16p00` `nkf=0.584` → divide `ikf/ikr` by `1.19234 + (7.4857299999999999e-05)*dt + (2.7382e-07)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `npn_05p00x05p00` `nkf=0.584` → divide `ikf/ikr` by `1.1951099999999999 + (0.00014985700000000001)*dt + (1.07756e-06)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `npn_10p00x10p00` `nkf=0.584` → divide `ikf/ikr` by `1.1829400000000001 + (9.0403199999999995e-05)*dt + (7.2040100000000005e-07)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `pnp_05p00x00p42` `nkf=0.4` → divide `ikf/ikr` by `0.52089300000000005 + (-0.00041947499999999999)*dt + (-9.973359999999999e-07)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `pnp_05p00x05p00` `nkf=0.4` → divide `ikf/ikr` by `0.65529199999999999 + (-0.00038038500000000001)*dt + (-1.2596599999999999e-06)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `pnp_10p00x00p42` `nkf=0.4` → divide `ikf/ikr` by `0.61168900000000004 + (-0.00041599999999999997)*dt + (-1.2177400000000001e-06)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.
- `pnp_10p00x10p00` `nkf=0.4` → divide `ikf/ikr` by `0.72366200000000003 + (-0.00026391799999999998)*dt + (-1.10648e-06)*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.

## MOS capacitors

- LTspice `m` scales charge. The reference decks use explicit parallel copies because ngspice 47 fails to parse its expanded behavioral capacitor when this parameter is passed explicitly.
- The eight behavioral `C=` laws are differential capacitances, as verified by a 1 MHz reference at the C–V transition. LTspice `Q=` uses their analytic integral. The stable log-cosh expression preserves the tanh transition; source `dtemp` has no active coefficient.

## Asymmetric 10 V MOS

- Both BSIM4.6 cores are baked at their own corner and the one-bin bounds include the ngspice 1 nm tolerance. The two drain-path resistance expressions and all four added capacitors are carried over. The drift path uses source W/nf; the MOS keeps native `nf` and total W.
- Temperature-dependent drift resistance is explicit. The voltage-dependent drain resistor is behavioral and noiseless.

## Build scope

- BJT and diode sections follow `ss/ff` and use typical for `tt/sf/fs`. R/C is typical in every section.
- Source statistics and local mismatch are disabled. Public LTspice sections are `tt ss ff sf fs`.
