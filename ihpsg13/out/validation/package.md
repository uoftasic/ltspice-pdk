# Extracted IHP package verification

LTspice 24.1.9 on Windows. Files were extracted to a path containing a space. All example waveforms were finite.
The harness limits each batch to six threads. The example checks use the Alternate matrix solver.

| Example | Samples | Startup recovery | Waveform check |
| --- | ---: | --- | --- |
| hbt_bias.cir | 251 | No | Final supply current 514.37 uA |
| logic_divider.cir | 3692 | Yes | 32, 16 and 8 transitions on clk, half and quarter |
| mos_capacitance.cir | 153 | No | Cgg 9.211 to 9.972 fF |
| mos_inverter.cir | 3001 | No | Half-supply crossing near 0.7660 V input |
| mos_noise.cir | 123 | No | Drain noise 1.63e-12 to 1.8e-09 A/sqrt(Hz) |
| mos_qs_switching.cir | 948 | No | One falling and one rising output edge in 9 ns |
| mos_sweep.cir | 453 | No | Final drain currents 0.331, 0.688, 1.438 mA |
| mos_switching.cir | 942 | No | One falling and one rising output edge in 9 ns |

## Logic convergence

Each row covers all 84 cells. See [standard-cell tests](stdcells/report.md) for voltages, temperatures and vectors.
The first five runs per solver use Gear integration. The extra TT run omits method and tolerance overrides.
The last column lists batches that recovered automatically before transient analysis. No tolerance relaxation, unfinished runs or bad logic levels were accepted.

| Matrix solver | Corner | Slots | Recovered batches |
| --- | --- | ---: | --- |
| Normal | tt | 711 | None |
| Normal | ss | 711 | storage_0, storage_1, comb64_0 |
| Normal | ff | 711 | None |
| Normal | sf | 711 | storage_0 |
| Normal | fs | 711 | storage_0, storage_1 |
| Normal | tt, no overrides | 711 | None |
| Alternate | tt | 711 | None |
| Alternate | ss | 711 | storage_0, storage_1, comb64_0 |
| Alternate | ff | 711 | None |
| Alternate | sf | 711 | storage_0 |
| Alternate | fs | 711 | storage_0, storage_1 |
| Alternate | tt, no overrides | 711 | None |

## Schematic symbols

The LTspice schematic netlister checked the 38 device symbols and 84 standard cells at four rotations, with and without mirroring.
All 976 placements produced the expected X instance, terminal sequence, model name and default instance parameters.
This checks electrical connectivity. Label readability and placement in a larger schematic still depend on zoom and layout.
