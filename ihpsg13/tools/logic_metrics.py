"""Measure propagation delay and supply power on validated cell vectors."""

import csv
import numpy as np
from validate_stdcells import PINS, OUTPUTS, TESTS, VD, groups, read_raw, score, vectors, write


def metrics(plot, name, i, rail):
    t = plot["time"]
    rows = vectors(name)
    end = len(rows) * 1e-9
    # Batches can contain shorter sequences. Stop at the last slot for this cell.
    times = np.r_[t[t < end], end]
    current = np.interp(times, t, plot[f"i(vp{i})"])
    power = -rail * np.sum(np.diff(times) * (current[1:] + current[:-1]) / 2) / end * 1e6
    delays = {}
    for pin in PINS[name][:-2]:
        if pin not in OUTPUTS or pin == "SH":
            continue
        y = plot[f"v(n{i}_{pin.lower()})"]
        edges = np.flatnonzero(np.diff(y > rail / 2))
        crossings = t[edges] + (rail / 2 - y[edges]) * np.diff(t)[edges] / np.diff(y)[edges]
        for k, (a, b) in enumerate(zip(rows, rows[1:]), 1):
            changed = [p for p in PINS[name][:-2] if p in a and a[p] != b[p]]
            if len(changed) != 1 or a["OUT"] == b["OUT"] or a.get("TE_B") or b.get("TE_B"):
                continue
            idx = np.flatnonzero((crossings >= k * 1e-9) & (crossings < (k + 0.9) * 1e-9))
            if len(idx) != 1:
                raise ValueError((name, pin, k, "ambiguous edge", len(idx)))
            # The PWL stimulus has a 50 ps linear edge beginning at k ns.
            delays[pin, k] = (crossings[idx[0]] - k * 1e-9 - 25e-12) * 1e12
    return power, delays


def main():
    rows = []
    lines = [
        "# Standard-cell delay and supply power",
        "",
        "The [per-cell CSV](metrics.csv) compares LTspice with ngspice PSP using the [logic vectors](report.md).",
        "Delay is measured from the midpoint of a single changing input to the half-supply output crossing.",
        "Only driven transitions with a single crossing are included. Both complementary outputs count.",
        "Power is the signed mean drawn from the cell supply over its vector sequence including initialization.",
        "Sequences can end in a different state. Stored charge and input coupling can return net energy to VDD.",
        "Negative entries indicate net energy returned during that window. Input driver energy is excluded.",
        "Physical cells are excluded. Delays and powers depend on the vectors, 50 ps edges and 5 fF loads.",
        "These samples do not characterize setup, hold, leakage or all timing arcs.",
        "",
        "| Corner | Output edges | Median absolute delay error (ps) | Worst absolute delay error (ps) | Median absolute power difference (uW) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for c, (rail, temp) in TESTS.items():
        errors = []
        powers = []
        for group, names in groups():
            if group.startswith("physical"):
                continue
            plots = [read_raw((VD / engine / f"{c}_{group}.raw").read_bytes()) for engine in ("ng", "native")]
            for plot in plots:
                if any(m["worst_rail_error"] > 0.2 for m in score(plot, names, c).values()):
                    raise ValueError(group)
            for i, name in enumerate(names):
                (ref, a), (lt, b) = [metrics(plot, name, i, rail) for plot in plots]
                if a.keys() != b.keys() or not np.isfinite([ref, lt]).all():
                    raise ValueError(name)
                diff = [abs(b[e] - a[e]) for e in a]
                powers.append(abs(lt - ref))
                errors.extend(diff)
                rows.append(
                    [
                        c,
                        name,
                        len(a),
                        np.mean(list(a.values())) if a else "",
                        np.mean(list(b.values())) if b else "",
                        max(diff, default=""),
                        ref,
                        lt,
                    ]
                )
        lines.append(
            f"| {c} | {len(errors)} | {np.median(errors):.2f} | {max(errors):.2f} | {np.median(powers):.2f} |"
        )
    with (VD / "metrics.csv").open("w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(
            [
                [
                    "corner",
                    "cell",
                    "edges",
                    "PSP_mean_ps",
                    "LT_mean_ps",
                    "max_abs_error_ps",
                    "PSP_uW",
                    "LT_uW",
                ],
                *rows,
            ]
        )
    write(VD / "metrics.md", lines)
    print(*lines[-5:], sep="\n")


if __name__ == "__main__":
    main()
