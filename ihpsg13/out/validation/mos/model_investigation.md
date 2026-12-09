# SG13G2 MOSFET model investigation

The first priority is to improve the extraction data and run a controlled comparison between BSIM4 and HiSIM-HV. The results so far show that geometry scaling accounts for part of the BSIM4 error. A separate fit at each size still misses the 3% current target. ACM3 is a viable research candidate for a behavioral implementation, with mixed results on the smallest devices.

## Fixed-geometry comparison

I fitted each equation set separately at four LV nMOS sizes, using the pinned SG13G2 PSP reference at `tt`, 27 °C, with source and bulk at zero. Both fits used every third gate-bias point at each of the two drain biases, 50 mV and 1.5 V. The table reports the largest on-current error at the remaining gate-bias points. It tests interpolation within a device, without testing transfer to an unseen geometry or drain bias.

| L × W (µm) | BSIM4 | ACM3 |
| --- | ---: | ---: |
| 0.13 × 0.15 | 7.70% | 13.58% |
| 0.13 × 10 | 11.16% | 12.59% |
| 1 × 1 | 10.92% | 5.88% |
| 10 × 10 | 10.45% | 4.82% |

The geometry-scaled BSIM4 fit reached 58.9% worst-case on-current error across held-out LV nMOS sizes. Separate per-size fits brought the error down to 7.7–11.2% on the four tested sizes, using a different holdout split. This makes geometry extraction a priority and leaves a substantial residual at fixed geometry. ACM3 improved the two longer devices and had larger errors at minimum length. The ACM3 experiment evaluated published channel-current equations in Python. It did not test a SPICE implementation, terminal charges, gate leakage, or noise.

[Reproduction script](../../../tools/compare_mos_point_models.py) · [Fit results](point_model_comparison.json) · [ACM3 equations](https://acmmodel.github.io/ACM-MOSFET-models/acm3.html)

## HiSIM-HV in LTspice

HiSIM-HV level 73 completed a four-terminal gate sweep down to `L=0.13 µm` after setting `xldld=0`. The earlier default-card probe failed the model's effective-length check. This establishes that the native engine can run at the device dimensions. Accuracy still needs extraction and validation.

The minimal card at `L=0.45 µm`, `W=1 µm`, `VGS=1.5 V`, and `VDS=1.2 V` produced 185.2 µA in LTspice and 96.1 µA in ngspice 1.24. The cards used the minimal parameter set and each simulator's remaining defaults. The comparison cannot isolate defaults from implementation-version effects. A common card with explicit parameters needs to agree across the simulators before ngspice can serve as the HiSIM-HV fitting engine for LTspice. The LTspice logs confirmed a six-thread limit.

[LTspice probe](lt/hisimhv_xldld_l0.45.log) · [ngspice probe](hisim_ng/1.24.log) · [HiSIM Research Center](https://www.hisim.hiroshima-u.ac.jp/)

## Extraction priorities

1. Expand the nominal PSP DC reference to include output families at multiple gate biases, intermediate drain biases, and reverse body bias. Keep some entire bias curves and geometries out of training. The current two-drain-bias reference constrains drive current but provides little direct information about output conductance or body effect.
2. Fit long and wide devices first for mobility, threshold, and body effect. Use short and narrow devices to extract geometry corrections. Fit high-field transport and output conductance from output sweeps. Score current, threshold, gm/Id, and gds independently before introducing capacitance, leakage, temperature, and corners. [BSIM4.6.1 extraction manual](https://wrcad.com/xictools/docs/model_docs/bsim4.6.1/BSIM461_Manual.pdf#page=127)
3. Run HiSIM-HV on the same nominal reference with explicit parameter defaults and validate in LTspice. Keep ACM3 as a comparator if the native models miss the targets. The public ACM repository has useful low-voltage SG13G2 cards and a charge formulation. The cards cover measured geometries at 27 °C and zero body bias, with temperature, mismatch, and flicker-noise coefficients at defaults. [ACM SG13G2 cards](https://github.com/ACMmodel/ACM-MOSFET-models#ihp-sg13g2-cards)

The local LTspice 24.1.9 PSP and OSDI probes still rule out direct loading of the existing PSP cards in that build. The distributed libraries contain no MOSFET candidates. [LTspice capability probes](../../feasibility.md#23-mosfet-m-levels)
