"""Map the TT capture boundary of the divide-by-four example flip-flop."""

from validate_stdcells import (
    VD,
    SOURCE,
    LIB,
    ng_lib,
    run_ngspice,
    run_ltspice,
    write,
    TESTS,
    MOS_SECTION,
    DIO_SECTION,
)
from sim import read_log
from convergence import LOGIC_STARTUP
import numpy as np

FOLDER = VD / "capture"
OFFSETS = range(-250, 151, 25)
CASES = [(old, dt) for old in [0, 1] for dt in OFFSETS]


def deck(ng, corner="tt", cases=CASES):
    rail, temp = TESTS[corner]
    lib = (
        ng_lib({"cornerMOSlv.lib": MOS_SECTION[corner], "cornerDIO.lib": DIO_SECTION[corner]})
        + [SOURCE.read_text()]
        if ng
        else [f'.lib "{LIB.as_posix()}" {corner}', f".options {LOGIC_STARTUP} plotwinsize=0"]
    )
    points = ["0 0"]
    for k, (old, dt) in enumerate(cases):
        t = 5000 * k
        for mid, value in [(t + 800, old), (t + 3500 + dt, 1 - old)]:
            prev = points[-1].split()[-1]
            points.extend([f"{mid-25}p {prev}", f"{mid+25}p {rail*value:g}"])
    return "\n".join(
        [
            "* SG13G2 D capture sweep",
            *lib,
            f".temp {temp}",
            ".options method=gear reltol=1e-4 abstol=1e-13 vntol=1e-6",
            f"Vdd p 0 {rail}",
            f"Vr rst 0 PULSE(0 {rail} 400p 50p 50p 4500p 5n)",
            "Vc clk 0 PWL("
            + " ".join(
                f"{5000*k+t}p {v}"
                for k in range(len(cases))
                for t, v in [
                    (0, 0),
                    (1475, 0),
                    (1525, rail),
                    (2275, rail),
                    (2325, 0),
                    (3475, 0),
                    (3525, rail),
                    (4275, rail),
                    (4325, 0),
                ]
            )
            + ")",
            "Vd d 0 PWL(" + " ".join(points) + ")",
            "X1 q qb clk d rst p 0 sg13g2_dfrbp_1",
            "Cq q 0 5f",
            "Cb qb 0 5f",
            ".save v(q) v(qb) v(d) v(clk)",
            f".tran 2p {5*len(cases)}n 0 5p",
            ".end",
            "",
        ]
    )


def sample(plot, corner="tt", cases=CASES):
    t = plot["time"]
    if (
        not np.all(np.diff(t) > 0)
        or t[-1] < len(cases) * 5e-9 - 1e-15
        or not all(np.isfinite(v).all() for v in plot.values())
    ):
        raise ValueError("Incomplete transient")
    states = []
    for k, (old, dt) in enumerate(cases):

        def state(ps):
            q, b = [
                np.interp((5000 * k + ps) * 1e-12, t, plot[node]) / TESTS[corner][0]
                for node in ("v(q)", "v(qb)")
            ]
            return 1 if q > 0.8 and b < 0.2 else 0 if q < 0.2 and b > 0.8 else None

        if state(3000) != old:
            raise ValueError(f"Preload failed at {k}")
        result = state(4400)
        states.append("?" if result is None else "old" if result == old else "new")
    return states


if __name__ == "__main__":
    runs = []
    for name, runner in [("PSP", run_ngspice), ("LT", run_ltspice)]:
        runs.append(sample(runner(deck(name == "PSP"), FOLDER, name)))
        if "tolerance relaxed" in read_log(FOLDER / f"{name}.log").lower():
            raise ValueError("Relaxed tolerance")
        print(name, runs[-1], flush=True)
    write(
        FOLDER / "report.md",
        [
            "# DFRBP_1 data capture at TT",
            "",
            "Each trial resets and preloads the cell. Data changes once near the next rising clock.",
            "Offset is data midpoint minus clock midpoint. Negative means data changed first.",
            "Q and Q_N are checked 900 ps later against the 20% and 80% thresholds. A question mark means unresolved.",
            "Conditions are 27 C, 1.5 V, 50 ps edges, 5 fF per output and a 5 ps maximum step.",
            "The transition between new and old is a capture boundary. It does not establish setup or hold specifications.",
            "",
            "| Data edge | Offset (ps) | PSP | LTspice |",
            "| --- | ---: | --- | --- |",
            *[f"| {'fall' if old else 'rise'} | {dt} | {a} | {b} |" for (old, dt), a, b in zip(CASES, *runs)],
        ],
    )
