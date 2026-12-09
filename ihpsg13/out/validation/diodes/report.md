# Diode validation: LTspice library vs ngspice PDK

PDK commit `e73adb4045731ddec21634146d536380057f6a26`. Reference: ngspice-47, PDK `cornerDIO.lib` (sf/fs = dio_tt).
Both simulators: gmin = 1e-12, reltol = 1e-7 (library: sg13_dio_reltol = 1e-7).

## Worst case against targets

| metric | worst | target | pass |
|---|---|---|---|
| dc | 5.74e-06 | 1e-04 | yes |
| dc_abs | 1.44e-15 | 1e-14 | yes |
| y | 8.09e-06 | 1e-04 | yes |
| g_lf | 1.74e-06 | 1e-05 | yes |
| noise | 7.75e-04 | 1e-03 | yes |
| y_e_d1 | 1.38e-03 | 1e-04 | named exception |
| pdk_raw | 1.40e-02 | 1e-04 | named exception |
| noise_e_h5 | 8.18e-03 | 1e-03 | named exception |

`dc`: relative error where |I| > 1e-10 A; `dc_abs`: absolute error below that (feasibility.md 5.1).

## Named exceptions

- `y_e_d1`: E-D1: ngspice-47 dioload.c computes the recombination-current (isr) conductance wrongly: gen_fac_vd lacks the 1/vj factor and multiplies cdb_rec after it has already been scaled by gen_fac (lines 397-401); in reverse the generation-current conductance is left out. ngspice's DC current is right, its small-signal conductance (AC, noise transfer) is not. The library uses the exact derivative. `y_e_d1` is the admittance difference at the biases where ngspice's 1 Hz conductance departs from its own DC finite difference; `g_lf` shows LTspice's 1 Hz conductance equals ngspice's DC finite difference.
- `noise_e_h5`: E-H5 (Schottky's mod1_pnp): ngspice-47's Gummel-Poon flicker noise kf*Ib^af/f uses a base current that includes the gmin currents gmin*(Vbe+Vbc); LTspice's uses the device base current. In the Schottky test Q1 is saturated at Ib = 3.6e-11 A, so gmin = 1e-12 adds 2.1 % to Ib. The Schottky `noise` metric is therefore run at gmin = 1e-15 in both simulators (agrees to ~1e-5); `noise_e_h5` is the difference at gmin = 1e-12.
- `pdk_raw`: E-H2 and E-H4 (Schottky's mod1_pnp). E-H2: ngspice-47 scales the Gummel-Poon base-collector saturation current by area^2 (area = 0.3 here). E-H4: ngspice treats a pnp as lateral and adds gmin (1e-12 S here) across its base-substrate junction, with the substrate on ground when the Q line has 3 nodes; LTspice has no such path (a numerical artifact, measured on a bare pnp). All Schottky metrics are taken against the PDK subckt with `areac=1` and the substrate tied to the base on Q1 (exact: mod1_pnp has no BC or substrate capacitance); `pdk_raw` is the largest DC difference against the unmodified PDK.

## All runs

| case | corner | T | dc | dc_abs | y | g_lf | noise | y_e_d1 | pdk_raw | noise_e_h5 |
|---|---|---|---|---|---|---|---|---|---|---|
| dantenna | tt | -40 | 1.4e-07 | 3.4e-18 |  |  |  |  |  |  |
| dantenna | tt | 27 | 1.3e-07 | 2.2e-18 | 8.1e-06 | 7.8e-09 | 5.9e-07 |  |  |  |
| dantenna | tt | 125 | 1.4e-07 | 1.7e-18 |  |  |  |  |  |  |
| dantenna_10u | tt | -40 | 1.1e-07 | 3.4e-18 |  |  |  |  |  |  |
| dantenna_10u | tt | 27 | 1.2e-07 | 2.6e-18 | 7.9e-07 | 9.7e-09 | 4.0e-06 |  |  |  |
| dantenna_10u | tt | 125 | 1.4e-07 | 2.6e-18 |  |  |  |  |  |  |
| dantenna_m3 | tt | -40 | 1.0e-07 | 1.6e-18 |  |  |  |  |  |  |
| dantenna_m3 | tt | 27 | 1.2e-07 | 3.4e-18 | 5.2e-06 | 2.2e-09 | 4.3e-07 |  |  |  |
| dantenna_m3 | tt | 125 | 1.2e-07 | 3.4e-18 |  |  |  |  |  |  |
| dpantenna | tt | -40 | 1.2e-07 | 1.7e-18 |  |  |  |  |  |  |
| dpantenna | tt | 27 | 1.0e-07 | 2.6e-18 | 2.7e-06 | 1.9e-09 | 1.6e-06 |  |  |  |
| dpantenna | tt | 125 | 1.1e-07 | 3.0e-18 |  |  |  |  |  |  |
| isolbox | tt | -40 | 9.1e-08 | 3.5e-18 |  |  |  |  |  |  |
| isolbox | tt | 27 | 7.0e-08 | 3.5e-18 | 2.5e-07 | 4.1e-09 | 9.0e-06 |  |  |  |
| isolbox | tt | 125 | 8.8e-08 | 3.5e-18 |  |  |  |  |  |  |
| isolbox_20u_xd | tt | -40 | 7.6e-08 | 3.5e-18 |  |  |  |  |  |  |
| isolbox_20u_xd | tt | 27 | 7.4e-08 | 3.4e-18 | 6.1e-07 | 1.2e-08 | 1.2e-05 |  |  |  |
| isolbox_20u_xd | tt | 125 | 7.8e-08 | 4.1e-19 |  |  |  |  |  |  |
| dpwdnw | tt | -40 | 8.8e-08 | 3.5e-18 |  |  |  |  |  |  |
| dpwdnw | tt | 27 | 9.6e-08 | 3.4e-18 | 2.8e-06 | 2.2e-08 | 8.3e-06 |  |  |  |
| dpwdnw | tt | 125 | 1.1e-07 | 3.5e-18 |  |  |  |  |  |  |
| ddnwpsub_xd0 | tt | -40 | 7.1e-08 | 2.9e-18 |  |  |  |  |  |  |
| ddnwpsub_xd0 | tt | 27 | 1.1e-07 | 2.9e-18 | 1.6e-07 | 7.4e-09 | 1.1e-05 |  |  |  |
| ddnwpsub_xd0 | tt | 125 | 8.6e-08 | 8.2e-19 |  |  |  |  |  |  |
| ddnwpsub_xd0p4 | tt | -40 | 7.1e-08 | 2.1e-18 |  |  |  |  |  |  |
| ddnwpsub_xd0p4 | tt | 27 | 1.1e-07 | 1.7e-18 | 1.6e-07 | 7.9e-09 | 1.1e-05 |  |  |  |
| ddnwpsub_xd0p4 | tt | 125 | 9.5e-08 | 8.2e-19 |  |  |  |  |  |  |
| ddnwpsub_xd2 | tt | -40 | 1.2e-07 | 3.5e-18 |  |  |  |  |  |  |
| ddnwpsub_xd2 | tt | 27 | 1.1e-07 | 3.5e-18 | 2.5e-07 | 1.9e-09 | 1.1e-05 |  |  |  |
| ddnwpsub_xd2 | tt | 125 | 1.2e-07 | 1.1e-19 |  |  |  |  |  |  |
| diodevdd_2kv_pad | tt | -40 | 1.1e-07 | 4.0e-16 |  |  |  |  |  |  |
| diodevdd_2kv_pad | tt | 27 | 1.0e-07 | 4.5e-16 | 2.0e-10 | 6.1e-08 | 3.6e-04 | 1.4e-03 |  |  |
| diodevdd_2kv_pad | tt | 125 | 1.9e-06 | 4.3e-16 |  |  |  |  |  |  |
| diodevdd_2kv_vdd | tt | -40 | 1.1e-07 | 1.7e-18 |  |  |  |  |  |  |
| diodevdd_2kv_vdd | tt | 27 | 1.1e-07 | 2.2e-18 | 2.5e-07 | 5.5e-08 | 1.3e-05 |  |  |  |
| diodevdd_2kv_vdd | tt | 125 | 1.0e-07 | 6.3e-23 |  |  |  |  |  |  |
| diodevdd_4kv_pad | tt | -40 | 4.3e-07 | 1.4e-15 |  |  |  |  |  |  |
| diodevdd_4kv_pad | tt | 27 | 1.0e-07 | 1.4e-15 | 2.0e-10 | 6.1e-08 | 7.8e-04 | 1.4e-03 |  |  |
| diodevdd_4kv_pad | tt | 125 | 5.7e-06 | 6.7e-22 |  |  |  |  |  |  |
| diodevss_2kv_pad | tt | -40 | 8.4e-08 | 3.5e-18 |  |  |  |  |  |  |
| diodevss_2kv_pad | tt | 27 | 1.0e-07 | 2.3e-18 | 1.8e-15 | 6.0e-08 | 1.7e-04 | 5.5e-04 |  |  |
| diodevss_2kv_pad | tt | 125 | 9.6e-08 | 3.4e-18 |  |  |  |  |  |  |
| diodevss_4kv_pad | tt | -40 | 1.4e-07 | 2.3e-18 |  |  |  |  |  |  |
| diodevss_4kv_pad | tt | 27 | 1.3e-07 | 3.0e-18 | 8.6e-16 | 6.0e-08 | 2.3e-04 | 5.5e-04 |  |  |
| diodevss_4kv_pad | tt | 125 | 1.2e-07 | 3.5e-18 |  |  |  |  |  |  |
| schottky_a | tt | -40 | 5.9e-08 | 3.3e-18 |  |  |  |  | 5.1e-05 |  |
| schottky_a | tt | 27 | 7.1e-08 | 3.1e-18 | 1.1e-09 | 5.8e-09 | 2.0e-05 |  | 8.4e-05 | 2.0e-05 |
| schottky_a | tt | 125 | 8.7e-08 | 1.0e-19 |  |  |  |  | 1.6e-04 |  |
| schottky_a | ss | -40 | 1.1e-07 | 3.1e-18 |  |  |  |  | 5.3e-05 |  |
| schottky_a | ss | 27 | 9.1e-08 | 2.4e-18 | 1.1e-09 | 1.1e-08 | 2.0e-05 |  | 8.8e-05 | 2.0e-05 |
| schottky_a | ss | 125 | 6.7e-08 | 6.7e-20 |  |  |  |  | 1.7e-04 |  |
| schottky_a | ff | -40 | 1.6e-07 | 3.0e-18 |  |  |  |  | 5.0e-05 |  |
| schottky_a | ff | 27 | 6.8e-08 | 1.9e-21 | 1.1e-09 | 5.8e-09 | 2.0e-05 |  | 8.1e-05 | 2.0e-05 |
| schottky_a | ff | 125 | 5.7e-08 | 1.5e-19 |  |  |  |  | 1.5e-04 |  |
| schottky_c | tt | -40 | 1.1e-06 | 1.7e-18 |  |  |  |  | 1.4e-02 |  |
| schottky_c | tt | 27 | 1.4e-06 | 1.8e-24 | 1.7e-06 | 1.7e-06 | 1.2e-05 |  | 1.6e-03 | 5.7e-03 |
| schottky_c | tt | 125 | 1.9e-06 | 1.9e-22 |  |  |  |  | 8.0e-05 |  |
| schottky_c | ss | -40 | 1.1e-06 | 2.2e-18 |  |  |  |  | 1.4e-02 |  |
| schottky_c | ss | 27 | 1.4e-06 | 8.5e-19 | 1.7e-06 | 1.7e-06 | 1.0e-05 |  | 1.8e-03 | 3.9e-03 |
| schottky_c | ss | 125 | 1.9e-06 | 1.3e-22 |  |  |  |  | 8.4e-05 |  |
| schottky_c | ff | -40 | 1.1e-06 | 4.0e-18 |  |  |  |  | 1.4e-02 |  |
| schottky_c | ff | 27 | 1.4e-06 | 2.6e-24 | 1.7e-06 | 1.7e-06 | 1.4e-05 |  | 1.3e-03 | 8.2e-03 |
| schottky_c | ff | 125 | 1.8e-06 | 3.5e-21 |  |  |  |  | 7.6e-05 |  |
| schottky_nx2ny2 | tt | -40 | 6.0e-08 | 3.6e-18 |  |  |  |  | 7.6e-05 |  |
| schottky_nx2ny2 | tt | 27 | 5.8e-08 | 1.4e-20 | 2.2e-09 | 5.7e-08 | 2.0e-05 |  | 1.2e-04 | 2.0e-05 |
| schottky_nx2ny2 | tt | 125 | 7.2e-08 | 8.0e-19 |  |  |  |  | 2.3e-04 |  |
| schottky_nx2ny2 | ss | -40 | 1.1e-07 | 2.9e-18 |  |  |  |  | 7.8e-05 |  |
| schottky_nx2ny2 | ss | 27 | 7.2e-08 | 6.3e-21 | 2.3e-09 | 6.6e-08 | 2.0e-05 |  | 1.3e-04 | 2.0e-05 |
| schottky_nx2ny2 | ss | 125 | 6.3e-08 | 5.4e-19 |  |  |  |  | 2.5e-04 |  |
| schottky_nx2ny2 | ff | -40 | 8.6e-08 | 3.8e-18 |  |  |  |  | 7.3e-05 |  |
| schottky_nx2ny2 | ff | 27 | 9.7e-08 | 3.8e-20 | 2.2e-09 | 5.7e-08 | 2.0e-05 |  | 1.2e-04 | 2.0e-05 |
| schottky_nx2ny2 | ff | 125 | 6.7e-08 | 1.2e-18 |  |  |  |  | 2.2e-04 |  |
| schottky_m2 | tt | -40 | 6.2e-08 | 5.6e-18 |  |  |  |  | 5.1e-05 |  |
| schottky_m2 | tt | 27 | 7.4e-08 | 1.9e-21 | 1.6e-10 | 6.7e-09 | 2.0e-05 |  | 8.4e-05 | 2.0e-05 |
| schottky_m2 | tt | 125 | 9.5e-08 | 2.0e-19 |  |  |  |  | 1.6e-04 |  |
| schottky_m2 | ss | -40 | 1.1e-07 | 4.3e-18 |  |  |  |  | 5.3e-05 |  |
| schottky_m2 | ss | 27 | 9.4e-08 | 1.1e-21 | 1.6e-10 | 1.4e-08 | 2.0e-05 |  | 8.8e-05 | 2.0e-05 |
| schottky_m2 | ss | 125 | 6.9e-08 | 1.3e-19 |  |  |  |  | 1.7e-04 |  |
| schottky_m2 | ff | -40 | 1.6e-07 | 5.7e-18 |  |  |  |  | 5.0e-05 |  |
| schottky_m2 | ff | 27 | 7.1e-08 | 3.9e-21 | 1.6e-10 | 5.0e-08 | 2.0e-05 |  | 8.1e-05 | 2.0e-05 |
| schottky_m2 | ff | 125 | 7.1e-08 | 3.0e-19 |  |  |  |  | 1.5e-04 |  |
