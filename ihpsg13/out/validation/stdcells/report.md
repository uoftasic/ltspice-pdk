# IHP SG13G2 standard-cell validation

The ZIP passed the source, pin-order and transistor connectivity audit. Each simulated cell used explicit supply pins.
LTspice used the native logic deck. ngspice used the original IHP cell deck and PSP cards.
Each simulator was checked independently against the expected sequence. Outputs must be within 20% of the intended rail at 0.9 ns in each 1 ns slot.
Inputs change over 50 ps. Loads are 5 fF. Tests use Gear integration and a 20 ps maximum step.
Recovery counts are LTspice batches that used automatic operating-point stepping. All completed with finite data and no tolerance-relaxation warnings.

| Corner | VDD (V) | Temperature (C) | Cells | Test slots | Recovered batches |
| --- | ---: | ---: | ---: | ---: | ---: |
| tt | 1.5 | 27 | 84 | 711 | 0 |
| ss | 1.35 | 125 | 84 | 711 | 3 |
| ff | 1.65 | -40 | 84 | 711 | 0 |
| sf | 1.2 | 27 | 84 | 711 | 1 |
| fs | 1.2 | 27 | 84 | 711 | 2 |

At TT, a second run of every batch omitted the integration method and tolerance overrides. All cells met the same output limits.

## Feedback example

The two-stage divider completed 34 ns at TT and 1.5 V with normal solver settings. Both simulators produced 32 input transitions, 16 half-rate transitions and 8 quarter-rate transitions.
Clock-to-Q delays use the first stage and half-supply crossings. Average power uses the entire supply trace including reset. These are example comparisons, not timing or power guarantees.

| Simulator | Q rise (ps) | Q fall (ps) | Power (uW) |
| --- | ---: | ---: | ---: |
| ngspice PSP | 138.396 | 124.839 | 62.371 |
| LTspice logic | 144.813 | 130.860 | 62.968 |

## Cell coverage

Combinational cells cover every input word. Tri-state outputs have a 20 kohm pull in each direction. Storage tests cover transparency, hold, capture, reset, scan and set where present. Clock enables change during both clock phases.
Physical checks use a supply ramp for decaps and fillers, antenna charging current and forced then released keeper states. A dash indicates no digital output.

| Cell | Slots per corner | Worst sampled rail error (%) |
| --- | ---: | ---: |
| sg13g2_a21o_1 | 8 | 0.00026314 |
| sg13g2_a21o_2 | 8 | 0.00014835 |
| sg13g2_a21oi_1 | 8 | 0.013854 |
| sg13g2_a21oi_2 | 8 | 0.0082344 |
| sg13g2_a221oi_1 | 32 | 0.094419 |
| sg13g2_a22oi_1 | 16 | 0.027643 |
| sg13g2_and2_1 | 4 | 0.00018367 |
| sg13g2_and2_2 | 4 | 9.5367e-05 |
| sg13g2_and3_1 | 8 | 0.00018367 |
| sg13g2_and3_2 | 8 | 0.00010158 |
| sg13g2_and4_1 | 16 | 0.00022599 |
| sg13g2_and4_2 | 16 | 0.00051922 |
| sg13g2_antennanp | 3 | - |
| sg13g2_buf_1 | 2 | 0.00018367 |
| sg13g2_buf_16 | 2 | 1.5895e-05 |
| sg13g2_buf_2 | 2 | 9.5367e-05 |
| sg13g2_buf_4 | 2 | 4.2386e-05 |
| sg13g2_buf_8 | 2 | 2.4725e-05 |
| sg13g2_decap_4 | 3 | - |
| sg13g2_decap_8 | 3 | - |
| sg13g2_dfrbp_1 | 14 | 0.00041326 |
| sg13g2_dfrbp_2 | 14 | 0.00096957 |
| sg13g2_dfrbpq_1 | 14 | 0.00018367 |
| sg13g2_dfrbpq_2 | 14 | 9.5367e-05 |
| sg13g2_dlhq_1 | 10 | 0.0001925 |
| sg13g2_dlhr_1 | 11 | 0.0001925 |
| sg13g2_dlhrq_1 | 11 | 0.0001925 |
| sg13g2_dllr_1 | 11 | 0.0001925 |
| sg13g2_dllrq_1 | 11 | 0.0001925 |
| sg13g2_dlygate4sd1_1 | 2 | 0.00018367 |
| sg13g2_dlygate4sd2_1 | 2 | 0.00018367 |
| sg13g2_dlygate4sd3_1 | 2 | 0.00021016 |
| sg13g2_ebufn_2 | 8 | 12.424 |
| sg13g2_ebufn_4 | 8 | 6.3829 |
| sg13g2_ebufn_8 | 8 | 16.394 |
| sg13g2_einvn_2 | 8 | 12.424 |
| sg13g2_einvn_4 | 8 | 6.3829 |
| sg13g2_einvn_8 | 8 | 16.367 |
| sg13g2_fill_1 | 3 | - |
| sg13g2_fill_2 | 3 | - |
| sg13g2_fill_4 | 3 | - |
| sg13g2_fill_8 | 3 | - |
| sg13g2_inv_1 | 2 | 0.00018367 |
| sg13g2_inv_16 | 2 | 1.5895e-05 |
| sg13g2_inv_2 | 2 | 9.5367e-05 |
| sg13g2_inv_4 | 2 | 4.2386e-05 |
| sg13g2_inv_8 | 2 | 2.4725e-05 |
| sg13g2_lgcp_1 | 11 | 0.00018367 |
| sg13g2_mux2_1 | 8 | 0.00022782 |
| sg13g2_mux2_2 | 8 | 0.00013069 |
| sg13g2_mux4_1 | 64 | 0.00057464 |
| sg13g2_nand2_1 | 4 | 0.0022411 |
| sg13g2_nand2_2 | 4 | 0.0011903 |
| sg13g2_nand2b_1 | 4 | 0.00055454 |
| sg13g2_nand2b_2 | 4 | 0.0014023 |
| sg13g2_nand3_1 | 8 | 0.010992 |
| sg13g2_nand3b_1 | 8 | 0.010913 |
| sg13g2_nand4_1 | 16 | 0.026198 |
| sg13g2_nor2_1 | 4 | 0.0035471 |
| sg13g2_nor2_2 | 4 | 0.0021972 |
| sg13g2_nor2b_1 | 4 | 0.00073998 |
| sg13g2_nor2b_2 | 4 | 0.00036911 |
| sg13g2_nor3_1 | 8 | 0.015581 |
| sg13g2_nor3_2 | 8 | 0.010455 |
| sg13g2_nor4_1 | 16 | 0.035108 |
| sg13g2_nor4_2 | 16 | 0.022056 |
| sg13g2_o21ai_1 | 8 | 0.013041 |
| sg13g2_or2_1 | 4 | 0.00020133 |
| sg13g2_or2_2 | 4 | 0.00011303 |
| sg13g2_or3_1 | 8 | 0.00028963 |
| sg13g2_or3_2 | 8 | 0.00018367 |
| sg13g2_or4_1 | 16 | 0.00038677 |
| sg13g2_or4_2 | 16 | 0.00026314 |
| sg13g2_sdfbbp_1 | 17 | 0.0001925 |
| sg13g2_sdfrbp_1 | 14 | 0.00030306 |
| sg13g2_sdfrbp_2 | 14 | 0.0002806 |
| sg13g2_sdfrbpq_1 | 14 | 0.0001925 |
| sg13g2_sdfrbpq_2 | 14 | 0.0001042 |
| sg13g2_sighold | 7 | 0.0024619 |
| sg13g2_slgcp_1 | 11 | 0.00018367 |
| sg13g2_tiehi | 2 | 3.9736e-06 |
| sg13g2_tielo | 2 | 3.5575e-17 |
| sg13g2_xnor2_1 | 4 | 0.0075988 |
| sg13g2_xor2_1 | 4 | 0.015528 |
