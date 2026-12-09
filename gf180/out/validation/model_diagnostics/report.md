# BJT fit and 10 V leakage controls

The no-refit LTspice control uses the original `ikf` and `ikr` and LTspice's fixed exponent of 0.5.
Both builds use the same reference at |Vbe| of 0.62 and 0.82 V with Vbc=0, at `tt` 27 °C and `ss` and `ff` 125 °C.

| BJT metric | Worst no-refit relative | Worst fitted relative |
|---|---:|---:|
| Ic | 28.57329% | 11.03541% |
| Ib | 8.17479% | 4.62411% |

The leakage control repeats the cold 10 V gate sweep with `gmin=1e-15` in both simulators.

| Metric | Worst at 1 pS | Worst at 1 fS |
|---|---:|---:|
| idvg_high | 1.69540% | 0.00003% |
| gm/Id idvg_high | 1.72464% | 0.00002% |
