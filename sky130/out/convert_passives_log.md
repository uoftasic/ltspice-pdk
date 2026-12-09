# convert_passives.py log

Subcircuits: 50 translated + 9 generic-resistor wrappers
Global corner parameters per corner: 111

## resistors with tc folded into expression
- count: 28

## resistor .model inlined
- rbody_model: 1
- reshead: 2
- rhead_model: 1
- sky130_fd_pr__res_generic_l1: 1
- sky130_fd_pr__res_generic_m1: 1
- sky130_fd_pr__res_generic_m2: 1
- sky130_fd_pr__res_generic_m3: 1
- sky130_fd_pr__res_generic_m4: 1
- sky130_fd_pr__res_generic_m5: 1
- sky130_fd_pr__res_generic_nd: 1
- sky130_fd_pr__res_generic_nd__hv: 1
- sky130_fd_pr__res_generic_nw: 1
- sky130_fd_pr__res_generic_pd: 1
- sky130_fd_pr__res_generic_pd__hv: 1
- sky130_fd_pr__res_generic_po: 1
- sky130_fd_pr__res_generic_r1: 1

## behavioural resistors (v()-dependent, noiseless as in ngspice)
- count: 14

## dropped R model param (ignored by ngspice and LTspice)
- isnoisy: 2
- p2: 2
- p3: 1
- q2: 2
- q3: 1
- sw_et: 2

## diodes inside passives (baked at tt, private name)
- sky130_fd_pr__diode_pd2nw_11v0: 2
- sky130_fd_pr__diode_pw2nd_05v5: 2
- sky130_fd_pr__diode_pw2nd_11v0: 2
- sky130_fd_pr__model__parasitic__diode_ps2nw: 2

## embedded MOSFET cards (baked at MOSFET corner tt)
- sky130_fd_pr__cap_vpp_11p3x11p8_l1m1m2m3m4_shieldm5_nhv__base: 1

## PDK noise variant: isnoisy=0 -> noiseless
- rbody_model: 1
- rhead_model: 1

## full-noise variant: thermal noise added to behavioural R
- count: 14

## deferred
