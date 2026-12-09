# convert.py log

## bins written (device x corner)
- nfet_01v8: tt=180, ff=180, ss=180, fs=180, sf=180
- pfet_01v8: tt=108, ff=108, ss=108, fs=108, sf=108
- nfet_01v8_lvt: tt=88, ff=88, ss=88, fs=88, sf=88
- pfet_01v8_lvt: tt=48, ff=48, ss=48, fs=48, sf=48
- pfet_01v8_hvt: tt=198, ff=198, ss=198, fs=198, sf=198
- nfet_03v3_nvt: tt=9, ff=9, ss=9, fs=9, sf=9
- nfet_05v0_nvt: tt=11, ff=11, ss=11, fs=11, sf=11
- nfet_g5v0d10v5: tt=88, ff=88, ss=88, fs=88, sf=88
- pfet_g5v0d10v5: tt=88, ff=88, ss=88, fs=88, sf=88

## parameters dropped (not supported by LTspice)
- none

## parameters translated
- lmax (largest value x(1+1e-06), to accept l/w at the top edge): 475
- wmax (largest value x(1+1e-06), to accept l/w at the top edge): 315

## expressions baked to numbers (mismatch/MC switches = 0)
- a0: 100 cards
- ags: 100 cards
- b0: 100 cards
- b1: 100 cards
- cgdl: 100 cards
- cgdo: 100 cards
- cgsl: 100 cards
- cgso: 100 cards
- cjs: 100 cards
- cjswgs: 100 cards
- cjsws: 100 cards
- dlc: 100 cards
- dwc: 100 cards
- eta0: 101 cards
- k2: 100 cards
- keta: 100 cards
- kt1: 100 cards
- ku0: 2200 cards
- kvsat: 2200 cards
- kvth0: 2200 cards
- lint: 100 cards
- lku0: 2200 cards
- lkvth0: 2200 cards
- nfactor: 3190 cards
- pclm: 100 cards
- pdits: 100 cards
- pditsd: 100 cards
- rdsw: 100 cards
- rsh: 100 cards
- toxe: 4090 cards
- tvoff: 100 cards
- u0: 100 cards
- ua: 100 cards
- ub: 100 cards
- voff: 4090 cards
- vsat: 100 cards
- vth0: 4090 cards
- wint: 100 cards
- wku0: 2200 cards
- wkvth0: 2200 cards
- wlod: 2200 cards

## diode params not needed
- area: model default area, only used when the instance gives none (wrapper always passes area)
- gap1: only used by tlev=1/2 or tlevc=0
- gap2: only used by tlev=1/2 or tlevc=0
- level: 3 (geometry diode; geometry terms are all zero)
- scalm: HSPICE model scale; ngspice ignores it (checked by validation)
- tlevc: 1 (handled: linear Cj/Vj temperature model)
- xoi: overlap-cap oxide, no effect with lm=lp=wm=wp=0
- xom: overlap-cap oxide, no effect with lm=lp=wm=wp=0

## varactors: charge-defined capacitors
- count: 1

## varactors: behavioural resistors (v()-dependent, noiseless as in ngspice)
- count: 1

## varactors: header expression defaults moved into the body
- sky130_fd_pr__cap_var_hvt: wc, lc
- sky130_fd_pr__cap_var_lvt: wc, lc

## bjts: tempered by tX1/tX2 (expression of temp)
- bf: 15
- ikf: 25
- nf: 30
- nr: 15
- rb: 5
- rbm: 5
- rc: 5
- re: 10

## bjts: dropped
- ctc: only used by tlevc=1
- cte: only used by tlevc=1
- cts: only used by tlevc=1
- dcap: not an ngspice BJT parameter (ignored by ngspice)
- gap1: only used by tlev=1/2
- gap2: only used by tlev=1/2
- ibc: 0 = 'use is' in ngspice; LTspice would read 0 literally
- level: 1 = Gummel-Poon
- nkf: high-injection roll-off exponent, not in LTspice (standard Gummel-Poon = 0.5); cards with nkf != 0.5 differ above ikf
- subs: vertical/lateral switch: only selects areab/areac (all 1); LTspice substrate junction is vertical
- tlev: 0 (checked)
- tlevc: 0 (checked)
- tvjc: only used by tlevc=1
- tvje: only used by tlevc=1
- tvjs: only used by tlevc=1

## bjts: nkf != 0.5 -> ikf, ikr divided by fitted k(T) (see convert_bjts.py)
- sky130_fd_pr__npn_11v0_w1p00l1p00__base: nkf=0.31875, k(T)=(0.372981+-0.00100286*(temp-30.0)+5.58769e-06*(temp-30.0)**2)
- sky130_fd_pr__pnp_05v5_w3p40l3p40__model: nkf=0.426, k(T)=(0.651588+-0.000215806*(temp-30.0)+-3.0509e-07*(temp-30.0)**2)

## bjts: nkf != 0.5 (high-injection roll-off differs from ngspice)
- sky130_fd_pr__npn_11v0_w1p00l1p00__base: 0.31875
- sky130_fd_pr__pnp_05v5_w0p68l0p68__polyhv: 0.41826
- sky130_fd_pr__pnp_05v5_w3p40l3p40__model: 0.426
