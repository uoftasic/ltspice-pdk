# SG13G2 public subcircuit audit

All 38 public subcircuits in the pinned ngspice model directory have a packaged model and an ordered X symbol.
Checks establish coverage. See linked reports for individual targets, failures and exceptions.
The bond pad is layout-only. Internal model cards, RF modes and statistical variants are outside this count.
See the separate [standard-cell audit and logic tests](stdcells/report.md) for the 84 library cells.

| Device | Pins | Model file | Check |
| --- | --- | --- | --- |
| `Rparasitic` | 1 2 | resistors.lib | [resistors](resistors/report.md) |
| `bondpad` | PAD | capacitors.lib | Empty in both decks |
| `cap_cmim` | PLUS MINUS | capacitors.lib | [capacitors](capacitors/report.md) |
| `cap_cmomf` | PLUS MINUS | capacitors.lib | [capacitors](capacitors/report.md) |
| `cap_cmomi` | PLUS MINUS | capacitors.lib | [capacitors](capacitors/report.md) |
| `cap_rfcmim` | PLUS MINUS bn | capacitors.lib | [capacitors](capacitors/report.md) |
| `cparasitic` | PLUS MINUS | capacitors.lib | [capacitors](capacitors/report.md) |
| `dantenna` | 1 2 | diodes.lib | [diodes](diodes/report.md) |
| `ddnwpsub` | NWell bn | diodes.lib | [diodes](diodes/report.md) |
| `diodevdd_2kv` | VDD PAD VSS | diodes.lib | [diodes](diodes/report.md) |
| `diodevdd_4kv` | VDD PAD VSS | diodes.lib | [diodes](diodes/report.md) |
| `diodevss_2kv` | VDD PAD VSS | diodes.lib | [diodes](diodes/report.md) |
| `diodevss_4kv` | VDD PAD VSS | diodes.lib | [diodes](diodes/report.md) |
| `dpantenna` | 1 2 | diodes.lib | [diodes](diodes/report.md) |
| `dpwdnw` | isosub NWell | diodes.lib | [diodes](diodes/report.md) |
| `isolbox` | isosub NWell bn | diodes.lib | [diodes](diodes/report.md) |
| `nmoscl_2` | VDD VSS | ihp_sg13g2_mos.lib | [mos/clamps](mos/clamps/report.md) |
| `nmoscl_4` | VDD VSS | ihp_sg13g2_mos.lib | [mos/clamps](mos/clamps/report.md) |
| `npn13G2` | c b e bn | hbt.lib | [hbt](hbt/report.md) |
| `npn13G2_5t` | c b e bn t | hbt.lib | [hbt](hbt/report.md) |
| `npn13G2l` | c b e bn | hbt.lib | [hbt](hbt/report.md) |
| `npn13G2l_5t` | c b e bn t | hbt.lib | [hbt](hbt/report.md) |
| `npn13G2v` | c b e bn | hbt.lib | [hbt](hbt/report.md) |
| `npn13G2v_5t` | c b e bn t | hbt.lib | [hbt](hbt/report.md) |
| `ntap1` | 1 2 | resistors.lib | [resistors](resistors/report.md) |
| `pnpMPA` | c b e | hbt.lib | [hbt](hbt/report.md) |
| `ptap1` | 1 2 | resistors.lib | [resistors](resistors/report.md) |
| `rhigh` | 1 2 bn | resistors.lib | [resistors](resistors/report.md) |
| `rppd` | 1 2 bn | resistors.lib | [resistors](resistors/report.md) |
| `rsil` | 1 2 bn | resistors.lib | [resistors](resistors/report.md) |
| `schottky_nbl1` | A C S | diodes.lib | [diodes](diodes/report.md) |
| `sg13_hv_nmos` | d g s b | ihp_sg13g2_mos.lib | [mos/direct](mos/direct/report.md) |
| `sg13_hv_pmos` | d g s b | ihp_sg13g2_mos.lib | [mos/direct](mos/direct/report.md) |
| `sg13_hv_svaricap` | G1 W G2 bn | varactor.lib | [varactor](varactor/report.md) |
| `sg13_lv_nmos` | d g s b | ihp_sg13g2_mos.lib | [mos/direct](mos/direct/report.md) |
| `sg13_lv_pmos` | d g s b | ihp_sg13g2_mos.lib | [mos/direct](mos/direct/report.md) |
| `sg13_moscap_n` | G SUB | ihp_sg13g2_moscaps.lib | [moscap](moscap/report.md) |
| `sg13_moscap_p` | G NW | ihp_sg13g2_moscaps.lib | [moscap](moscap/report.md) |
