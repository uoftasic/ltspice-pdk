# sky130A passives: construct inventory

## Subcircuits (tt deck) matching passive/bipolar names

| subckt | pins | elements | nested | constructs |
|---|---|---|---|---|
| short | 1 2 SUB l=0 w=0 | {'r': 1} |  |  |
| sky130_fd_pr__cap_mim_m3_1 | c0 c1 w=1 l=1 mf=1 | {'c': 1, 'r': 2} |  | single-quoted expression '...' |
| sky130_fd_pr__cap_mim_m3_2 | c0 c1 w=1 l=1 mf=1 | {'c': 1, 'r': 2} |  | single-quoted expression '...' |
| sky130_fd_pr__cap_var_hvt | c0 c1 b w=5 l=0.5 vm=1 wc='w*1' lc='l*1' | {'c': 3, 'r': 1} |  | C element with voltage-dependent value; R element with voltage-dependent value; node voltage v(a,b) inside expression; single-quoted expression '...'; temper (circuit temperature) |
| sky130_fd_pr__cap_var_lvt | c0 c1 b w=5 l=0.5 vm=1 wc='w*1' lc='l*1' | {'c': 3, 'r': 1} |  | C element with voltage-dependent value; R element with voltage-dependent value; node voltage v(a,b) inside expression; single-quoted expression '...'; temper (circuit temperature) |
| sky130_fd_pr__cap_vpp_02p7x06p1_m1m2m3m4_shieldl1_fingercap | c0 c1 b | {'c': 6, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_02p7x11p1_m1m2m3m4_shieldl1_fingercap | c0 c1 b | {'c': 6, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_02p7x21p1_m1m2m3m4_shieldl1_fingercap | c0 c1 b | {'c': 6, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_02p7x41p1_m1m2m3m4_shieldl1_fingercap | c0 c1 b | {'c': 6, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_02p9x06p1_m1m2m3m4_shieldl1_fingercap2 | c0 c1 b | {'c': 6, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_04p4x04p6_m1m2_noshield_o1nhv | c0 c1 b | {'r': 7, 'c': 5} |  |  |
| sky130_fd_pr__cap_vpp_04p4x04p6_m1m2_noshield_o1phv | c0 c1 b | {'r': 7, 'c': 5} |  |  |
| sky130_fd_pr__cap_vpp_04p4x04p6_m1m2m3_shieldl1 | c0 c1 b | {'r': 9, 'c': 5} |  |  |
| sky130_fd_pr__cap_vpp_04p4x04p6_m1m2m3_shieldl1m5_floatm4 | c0 c1 b m5 | {'c': 7, 'r': 9} |  |  |
| sky130_fd_pr__cap_vpp_05p9x05p9_m1m2m3m4_shieldl1_wafflecap | c0 c1 b | {'c': 6, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_06p8x06p1_l1m1m2m3_shieldpom4 | c0 c1 b m4 | {'c': 8, 'r': 12} |  |  |
| sky130_fd_pr__cap_vpp_06p8x06p1_m1m2m3_shieldl1m4 | c0 c1 b m4 | {'c': 7, 'r': 9} |  |  |
| sky130_fd_pr__cap_vpp_08p6x07p8_l1m1m2_noshield_o1 | c0 c1 b | {'r': 7, 'c': 5} |  |  |
| sky130_fd_pr__cap_vpp_08p6x07p8_m1m2m3_shieldl1 | c0 c1 b | {'r': 9, 'c': 5} |  |  |
| sky130_fd_pr__cap_vpp_08p6x07p8_m1m2m3_shieldl1m5_floatm4 | c0 c1 b m5 | {'c': 7, 'r': 9} |  |  |
| sky130_fd_pr__cap_vpp_11p3x11p3_m1m2m3m4_shieldl1_wafflecap | c0 c1 b | {'c': 6, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_11p3x11p8_l1m1m2m3m4_shieldm5_nhv | c0 c1 b m5 | {'c': 4, 'r': 6, 'x': 2} | 2.0, 4.0 |  |
| sky130_fd_pr__cap_vpp_11p3x11p8_l1m1m2m3m4_shieldm5_nhv__base | d g s b | {'m': 1} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_l1m1m2m3_shieldm4 | c0 c1 b m4 | {'c': 8, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_l1m1m2m3_shieldpom4 | c0 c1 b m4 | {'c': 8, 'r': 12} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_l1m1m2m3m4_shieldm5 | c0 c1 b m5 | {'c': 9, 'r': 13} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_l1m1m2m3m4_shieldpom5 | c0 c1 b m5 | {'c': 9, 'r': 15} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_l1m1m2m3m4_shieldpom5_x | c0 c1 b m5 | {'c': 9, 'r': 15} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_m1m2m3_shieldl1 | c0 c1 b | {'r': 9, 'c': 5} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_m1m2m3_shieldl1m5_floatm4 | c0 c1 b m5 | {'c': 7, 'r': 9} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_m1m2m3m4_shieldl1m5 | c0 c1 b m5 | {'c': 8, 'r': 12} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_m1m2m3m4_shieldm5 | c0 c1 b m5 | {'c': 8, 'r': 10} |  |  |
| sky130_fd_pr__cap_vpp_11p5x11p7_m1m4_noshield | c0 c1 b | {'r': 10, 'c': 6} |  |  |
| sky130_fd_pr__cap_vpp_44p7x23p1_pol1m1m2m3m4m5_noshield | c0 c1 b mf=1 | {'r': 19, 'c': 9} |  | single-quoted expression '...' |
| sky130_fd_pr__diode_pd2nw_05v5 | N P area=1e12 perim=1e6 | {'d': 1} |  |  |
| sky130_fd_pr__diode_pd2nw_05v5_hvt | N P area=1e12 perim=1e6 | {'d': 1} |  |  |
| sky130_fd_pr__diode_pd2nw_05v5_lvt | N P area=1e12 perim=1e6 | {'d': 1} |  |  |
| sky130_fd_pr__diode_pd2nw_11v0 | N P area=1e12 perim=1e6 | {'d': 1} |  |  |
| sky130_fd_pr__diode_pw2nd | N P a=0 p=0 | {'d': 1} |  |  |
| sky130_fd_pr__diode_pw2nd_05v5 | N P area=1e12 perim=1e6 | {'d': 1} |  |  |
| sky130_fd_pr__diode_pw2nd_05v5_lvt | N P area=1e12 perim=1e6 | {'d': 1} |  |  |
| sky130_fd_pr__diode_pw2nd_05v5_nvt | N P area=1e12 perim=1e6 | {'d': 1} |  |  |
| sky130_fd_pr__diode_pw2nd_11v0 | N P area=1e12 perim=1e6 | {'d': 1} |  |  |
| sky130_fd_pr__model__parasitic__res_po | r0 r1 sub w=1 l=1 | {'c': 2} |  |  |
| sky130_fd_pr__npn_05v5_w1p00l1p00 | c b e s | {'q': 1} |  |  |
| sky130_fd_pr__npn_05v5_w1p00l2p00 | c b e s | {'q': 1} |  |  |
| sky130_fd_pr__npn_11v0_w1p00l1p00 | c b e s | {'q': 2, 'r': 1, 'd': 1} |  |  |
| sky130_fd_pr__pnp_05v5_w0p68l0p68 | Collector Base Emitter | {'q': 1} |  |  |
| sky130_fd_pr__pnp_05v5_w3p40l3p40 | Collector Base Emitter | {'q': 1} |  |  |
| sky130_fd_pr__res_generic_nd | t1 t2 b w=1 l=1 | {'r': 1, 'd': 2} |  | single-quoted expression '...' |
| sky130_fd_pr__res_generic_nd__hv | t1 t2 b w=1 l=1 | {'r': 1, 'd': 2} |  | single-quoted expression '...' |
| sky130_fd_pr__res_generic_pd | t1 t2 b w=1 l=1 | {'r': 1, 'd': 2} |  | single-quoted expression '...' |
| sky130_fd_pr__res_generic_pd__hv | t1 t2 b w=1 l=1 | {'r': 1, 'd': 2} |  | single-quoted expression '...' |
| sky130_fd_pr__res_generic_po | t1 t2 w=1 l=1 | {'r': 1} |  |  |
| sky130_fd_pr__res_high_po | r0 r1 b w=1 l=1 | {'r': 2, 'x': 1} | {l} | ternary ?: |
| sky130_fd_pr__res_high_po_0p35 | r0 r1 b | {'r': 2, 'c': 2} |  | R element with voltage-dependent value; node voltage v(a,b) inside expression; temper (circuit temperature) |
| sky130_fd_pr__res_high_po_0p69 | r0 r1 b | {'r': 2, 'c': 2} |  | R element with voltage-dependent value; node voltage v(a,b) inside expression; temper (circuit temperature) |
| sky130_fd_pr__res_high_po_1p41 | r0 r1 b | {'r': 2, 'c': 2} |  | R element with voltage-dependent value; node voltage v(a,b) inside expression; temper (circuit temperature) |
| sky130_fd_pr__res_high_po_2p85 | r0 r1 b | {'r': 2, 'c': 2} |  | R element with voltage-dependent value; node voltage v(a,b) inside expression; temper (circuit temperature) |
| sky130_fd_pr__res_high_po_5p73 | r0 r1 b | {'r': 2, 'c': 2} |  | R element with voltage-dependent value; node voltage v(a,b) inside expression; temper (circuit temperature) |
| sky130_fd_pr__res_iso_pw | r0 r1 b | {'r': 1} |  | R element with voltage-dependent value |
| sky130_fd_pr__res_xhigh_po | r0 r1 sub w=1 l=1 | {'r': 3, 'x': 1} | {l} | R element with voltage-dependent value; node voltage v(a,b) inside expression; power operator ** or ^ |
| sky130_fd_pr__res_xhigh_po_0p35 | r0 r1 b | {'x': 1} | {mult} |  |
| sky130_fd_pr__res_xhigh_po_0p69 | r0 r1 b | {'x': 1} | {mult} |  |
| sky130_fd_pr__res_xhigh_po_1p41 | r0 r1 b | {'x': 1} | {mult} |  |
| sky130_fd_pr__res_xhigh_po_2p85 | r0 r1 b | {'x': 1} | {mult} |  |
| sky130_fd_pr__res_xhigh_po_5p73 | r0 r1 b | {'x': 1} | {mult} |  |
| sky130_fd_pr__res_xhigh_po__base | r1 r2 b w=1 l=1 mult=1 | {'r': 2, 'c': 2} |  | R element with voltage-dependent value; node voltage v(a,b) inside expression; temper (circuit temperature) |

## Totals
- element letters: {'r': 319, 'c': 208, 'x': 9, 'm': 1, 'd': 18, 'q': 6}
- passive .model types: {'d': 16, 'pnp': 3, 'npn': 3, 'nmos': 1, 'r': 27, 'c': 43}
- R .model parameters used: {'tc1': 4, 'tc2': 4, 'tnom': 26, 'sw_et': 2, 'isnoisy': 2, 'rsh': 15, 'p2': 2, 'q2': 2, 'p3': 1, 'q3': 1, 'tc1r': 22, 'tc2r': 22, 'dw': 13, 'res': 9, 'r': 1}
- functions in expressions: {'agauss': 72, 'sqrt': 90, 'v': 71, 'min': 25, 'log': 5, 'cosh': 6, 'max': 7, 'tanh': 6, 'exp': 13, 'abs': 39, 'floor': 1, 'pwr': 6, 'pow': 29}
- constructs: {"single-quoted expression '...'": 297, 'temper (circuit temperature)': 24, 'node voltage v(a,b) inside expression': 17, 'ternary ?:': 5, 'power operator ** or ^': 1}
- global .params (tt): {'number': 11814, 'expression': 28}

## Global .params that change between corners (vs tt)
- ll: 8948 params, e.g. ['c0m4m3_vpp', 'c0m5m3_vpp', 'c0m5m4_vpp', 'c0m5m4_vpp0p4shield', 'c1m4m3_vpp', 'c1m5m3_vpp', 'c1m5m4_vpp', 'c1m5m4_vpp0p4shield', 'camimc', 'cl1d', 'cl1dsw', 'cl1f']
- hh: 8960 params, e.g. ['c0m4m3_vpp', 'c0m5m3_vpp', 'c0m5m4_vpp', 'c0m5m4_vpp0p4shield', 'c1m4m3_vpp', 'c1m5m3_vpp', 'c1m5m4_vpp', 'c1m5m4_vpp0p4shield', 'camimc', 'cl1d', 'cl1dsw', 'cl1f']
- hl: 8963 params, e.g. ['c0m4m3_vpp', 'c0m5m3_vpp', 'c0m5m4_vpp', 'c0m5m4_vpp0p4shield', 'c1m4m3_vpp', 'c1m5m3_vpp', 'c1m5m4_vpp', 'c1m5m4_vpp0p4shield', 'camimc', 'cl1d', 'cl1dsw', 'cl1f']
- lh: 8966 params, e.g. ['c0m4m3_vpp', 'c0m5m3_vpp', 'c0m5m4_vpp', 'c0m5m4_vpp0p4shield', 'c1m4m3_vpp', 'c1m5m3_vpp', 'c1m5m4_vpp', 'c1m5m4_vpp0p4shield', 'camimc', 'cl1d', 'cl1dsw', 'cl1f']
- ff: 860 params, e.g. ['cnwvc2_cdepmult', 'cnwvc2_cintmult', 'cnwvc2_dlc', 'cnwvc2_dld', 'cnwvc2_dwc', 'cnwvc2_tox', 'cnwvc2_vt1', 'cnwvc2_vt2', 'cnwvc2_vtr', 'cnwvc_cdepmult', 'cnwvc_cintmult', 'cnwvc_dlc']
- ss: 857 params, e.g. ['cnwvc2_cdepmult', 'cnwvc2_cintmult', 'cnwvc2_dlc', 'cnwvc2_dld', 'cnwvc2_dwc', 'cnwvc2_tox', 'cnwvc2_vt1', 'cnwvc2_vt2', 'cnwvc2_vtr', 'cnwvc_cdepmult', 'cnwvc_cintmult', 'cnwvc_dlc']
