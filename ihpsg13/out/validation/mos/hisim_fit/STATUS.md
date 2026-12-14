# HiSIM-HV (LTspice level 73) fit to the PDK PSP model: status

Paused 2026-12-08 at the user's request. Nothing is in the model library yet. Only LV nMOS has been worked on.

## Approach

- **Targets.** The compiled PSP model (`tools/psp_target.py`), which is exact to the PDK (3e-8 vs ngspice/OSDI). It provides:
  - drain current on bias grids, `PSP.grid`;
  - the low-frequency capacitance matrix, `PSP.cmatrix`, from charge finite differences. Charge is conserved: the columns sum to zero.
- **Model under fit.** LTspice level 73 is identical to ngspice HiSIM-HV `version=1.24` (DC agreement 4.7e-8) when every parameter is written explicitly (`tools/hisim_probe.py`). So fits run in a persistent libngspice worker (`tools/hisim_engine.py`), with DC sweeps and AC-derived C matrices, about 1 s per batch of 20 cards. Final cards must be rechecked in LTspice.
- **Optimiser.** `tools/fit_hisim.py`: least squares in normalised parameter space. The current point and all finite-difference variants go in one engine call. Residuals:
  - DC: log(Id);
  - gds: log, on a dense Vds sweep;
  - C: per-entry, weighted toward the conducting region.

  An optional prior keeps neighbouring geometries close.
- **Geometry.** `tools/fit_hisim_geo.py` (written, not yet run) fits one process per width column, long to short L, each fit starting from its neighbour. `tools/hisim_lib.py` emits the subckt:
  - It is a copy of the PDK wrapper (`as`/`ad`/`ps`/`pd` formulas).
  - The gate resistor is `rint/(W*L)`, which is exactly what PSP does here.
  - The `.model` parameters are `table()` interpolations in ln L and ln(W per finger). Per-instance `.model` expressions inside a subckt are verified to work in LTspice.
- **RF check.** `tools/rf_check.py`: common-source two-port Y-parameters, fT and fmax, PDK PSP in ngspice versus the subckt in LTspice.

## Findings about LTspice / HiSIM-HV

- LTspice ignores these parameters: codfm, nsubsub, pvover, coqovsm, shemax, vbsr_max and the v*_max limits. The accepted list is in `../hisim/lt_level73_params.json`. LTspice range-checks some parameters, e.g. pgd1 ≤ 0.05 (`../hisim/lt_level73_ranges.json`); the fit bounds now respect these.
- **`xqy` must be exactly 0.** Any nonzero value (even 1e-17) breaks LTspice's AC charge Jacobian, giving about 122 pF of Cdg on a 1 µm device. ngspice is unaffected, so this was found only by checking in LTspice.
- The HiSIM-HV defaults describe an LDMOS: `loverld` = 1 µm and drift lengths of 1 µm. These must be zeroed, along with `xldld`, otherwise Cgd is about 3× too large. `lover`/`lovers` have no visible effect; the constant `cgso`/`cgdo`/`cgbo` overlaps work.
- HiSIM `w` is total width, the same as PSP's, so `nf` passes straight through.
- The PDK has NQS off. The LV devices have no bulk resistor network. The HV devices have one (rbulk/rwell = 0.002·ng/w, rjun = 5000·l/w), plus an `rshg` gate term; neither is handled yet.
- Libngspice does not recover after a failed analysis, so the engine must be restarted. A non-converging trial point is now scored as NaN, i.e. a large residual. This last change has not been exercised yet, because the run was stopped.

## Results so far: LV nMOS, W = 1 µm

| | DC on-state worst (p95) | Cgg worst | C entries worst (/max Cgg) |
|---|---|---|---|
| L = 1 µm, DC-only fit | 1.7 % (1.4 %) | – | – |
| L = 1 µm, joint DC + C-V (`wip/card_l1w1_j.json`) | 8.4 % (5.5 %) | 12 % | 4.3 % |
| L = 0.13 µm, joint, from a 1 µm start (`wip/card_l013w1_j.json`) | 34 % (17 %) | 17 % | 11 % |

RF check of the joint 1 µm card in LTspice against PSP, up to 30 GHz:

| Quantity | Result |
|---|---|
| y11 | 0.6–5 % |
| y21 | 1.4–9 % |
| fT | within 1–2 % (12 % at Vgs = Vds = 1.5 V) |
| y12 | about 10 % low (Cgd) |
| y22 in saturation | 25–65 % off: HiSIM gds is about half of PSP's, and Cdd is about 10 % low |

These two weaknesses (gds and Cgd/Cdd) prompted the latest changes: the gds dataset and per-entry C weighting. They are not yet verified.

A DC-only refit with the gds data reached 2.2 % on-state at 1 µm in 6 s. The joint run with gds was stopped before finishing.

## Next steps when resumed

1. Finish the 1 µm joint fit with gds, then rerun the RF check and confirm y22 and y12 improve. The scratch scripts used so far (`wip/geo1.py`, `wip/rf1.py`, `wip/fit6.py`, `wip/ltbisect.py`) had machine-specific paths and were removed; they are in commit 0f6857a.
2. At L = 0.13 µm, do a DC-only pass first; the current start is poor. This is built into `fit_geometry`.
3. Launch the grid: `python tools/fit_hisim_geo.py sg13_lv_nmos <w_um> <start.json>` for each W in the grid, as parallel processes (22 cores). Each geometry takes roughly 10 minutes.
4. Emit with `hisim_lib.subckt_interp`, then validate off-grid geometries (DC, C, Y) in LTspice.
5. LV pMOS. Then the HV devices: add the bulk network and the rshg gate term.
