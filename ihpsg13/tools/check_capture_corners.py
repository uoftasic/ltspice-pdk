"""Compare the same DFRBP capture test across five process conditions."""

import sys
from check_capture import FOLDER, TESTS, CASES, deck, sample, write, run_ngspice, run_ltspice, read_log
from sim import read_raw
from common import lt_test_deck

rows = []
for corner, (rail, temp) in TESTS.items():
    cases = CASES if corner == "tt" else [(old, t) for old in [0, 1] for t in range(-300, 101, 50)]
    runs = []
    for engine, runner in [("PSP", run_ngspice), ("LT", run_ltspice)]:
        tag = engine if corner == "tt" else engine + "_" + corner
        text = deck(engine == "PSP", corner, cases)
        source = FOLDER / (tag + (".cir" if engine == "PSP" else ".net"))
        if "--resume" in sys.argv and (FOLDER / f"{tag}.raw").exists():
            if source.read_text() != (text if engine == "PSP" else lt_test_deck(text)):
                raise ValueError("Stale deck " + tag)
            data = read_raw((FOLDER / f"{tag}.raw").read_bytes())
        else:
            data = runner(text, FOLDER, tag)
        if "tolerance relaxed" in read_log(FOLDER / f"{tag}.log").lower():
            raise ValueError(tag)
        runs.append(sample(data, corner, cases))
        print(tag, runs[-1], flush=True)
    for (old, offset), a, b in zip(cases, *runs):
        rows.append(f"| {corner} | {rail} | {temp} | {'fall' if old else 'rise'} | {offset} | {a} | {b} |")
write(
    FOLDER / "corners.md",
    [
        "# DFRBP_1 capture across corners",
        "",
        "Same [capture test](report.md) with 5 fF outputs and 50 ps edges. TT uses 25 ps spacing and the other",
        "corners use 50 ps spacing. Negative offset means data led the rising clock. A question mark indicates",
        "an unresolved sampled output. Boundary differences limit timing use of the logic approximation.",
        "",
        "| Corner | VDD | C | Data | Offset (ps) | PSP | LTspice |",
        "| --- | ---: | ---: | --- | ---: | --- | --- |",
        *rows,
    ],
)
