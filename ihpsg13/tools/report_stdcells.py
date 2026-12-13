"""Check packaged logic connectivity, simulation evidence and feedback behavior."""

from zipfile import ZipFile
import re

from build_stdcells import DIR, SYMS, SOURCE, GEOS
from common import ROOT, write
from sim import read_log
from validate_stdcells import PINS, VD, TESTS, groups, score, read_raw, divider, defaults


def check_package():
    with ZipFile(ROOT.parent / "downloads/ihpsg13.zip") as archive:
        base = "lib/sub/ihp-sg13g2/stdcells/"
        for path in DIR.glob("*.lib"):
            if archive.read(base + path.name) != path.read_bytes():
                raise ValueError("Stale " + path.name)
        deck = archive.read(base + "sg13g2_logic_cells.lib").decode("ascii")
        original = archive.read(base + "sg13g2_stdcell.lib").decode("ascii")
        if [l.rstrip() for l in SOURCE.read_text().splitlines()] != original.splitlines()[1:]:
            raise ValueError("PSP deck changed")
        instances = 0
        for name, pins in PINS.items():
            data = archive.read("lib/sym/ihp-sg13g2/sg13g2_stdcell/" + name + ".asy")
            sym = data.decode("ascii").splitlines()
            if (
                data != (SYMS / (name + ".asy")).read_bytes()
                or f"SYMATTR Value {name}" not in sym
                or "SYMATTR Prefix X" not in sym
            ):
                raise ValueError(name)
            pos = [i for i, l in enumerate(sym) if l.startswith("PIN ")]
            if len(pos) != len(pins) or len({tuple(sym[i].split()[1:3]) for i in pos}) != len(pos):
                raise ValueError(name)
            for order, (i, p) in enumerate(zip(pos, pins), 1):
                if sym[i + 1] != f"PINATTR PinName {p}" or sym[i + 2] != f"PINATTR SpiceOrder {order}":
                    raise ValueError((name, p))

            def body(text):
                section = text.split(".subckt " + name + " ")
                if len(section) != 2:
                    raise ValueError(name)
                lines = section[1].split(".ends")[0].splitlines()
                if lines[0].split() != pins:
                    raise ValueError(name)
                return [l.split() for l in lines[1:] if l.strip()]

            src = body(original)
            native = body(deck)
            if len(src) != len(native):
                raise ValueError(name)
            for a, b in zip(src, native):
                if a[0].startswith("XD"):
                    if b[:3] != a[:3] or b[3] != "ihpsc_" + a[3] or b[4:] != a[4:-1]:
                        raise ValueError(name)
                else:
                    if b[:5] != a[:5] or GEOS[int(b[5].removeprefix("ihplogic"))] != " ".join(a[5:]):
                        raise ValueError(name)
                    instances += 1
        print(len(PINS), "symbols and", instances, "MOS connections verified")


def report():
    check_package()
    summary = []
    checks = {n: [] for n in PINS}
    for c, (vdd, temp) in TESTS.items():
        recovery = 0
        for group, names in groups():
            tag = c + "_" + group
            log = read_log(VD / "native" / (tag + ".log"))
            if (
                re.search("tolerance relaxed|timestep too small|aborted|fatal", log, re.I)
                or "Total elapsed time" not in log
            ):
                raise ValueError(tag)
            if "succeeded in finding the operating point" in log:
                recovery += 1
            for engine in ("native", "ng"):
                plot = read_raw((VD / engine / (tag + ".raw")).read_bytes())
                for name, row in score(plot, names, c).items():
                    if row["worst_rail_error"] > 0.2:
                        raise ValueError(name)
                    if engine == "native":
                        checks[name].append(row)
        summary.append(
            f"| {c} | {vdd} | {temp} | {len(PINS)} | {sum(rows[-1]['vectors'] for rows in checks.values())} | {recovery} |"
        )
    defaults(True)
    ref, lt = divider(True)
    lines = [
        "# IHP SG13G2 standard-cell validation",
        "",
        "The ZIP passed the source, pin-order and transistor connectivity audit. Each simulated cell used explicit supply pins.",
        "LTspice used the native logic deck. ngspice used the original IHP cell deck and PSP cards.",
        "Each simulator was checked independently against the expected sequence. Outputs must be within 20% of the intended rail at 0.9 ns in each 1 ns slot.",
        "Inputs change over 50 ps. Loads are 5 fF. Tests use Gear integration and a 20 ps maximum step.",
        "Recovery counts are LTspice batches that used automatic operating-point stepping. All completed with finite data and no tolerance-relaxation warnings.",
        "",
        "| Corner | VDD (V) | Temperature (C) | Cells | Test slots | Recovered batches |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        *summary,
        "",
        "At TT, a second run of every batch omitted the integration method and tolerance overrides. All cells met the same output limits.",
        "",
        "## Feedback example",
        "",
        "The two-stage divider completed 34 ns at TT and 1.5 V with normal solver settings. Both simulators produced 32 input transitions, 16 half-rate transitions and 8 quarter-rate transitions.",
        "Clock-to-Q delays use the first stage and half-supply crossings. Average power uses the entire supply trace including reset. These are example comparisons, not timing or power guarantees.",
        "",
        "| Simulator | Q rise (ps) | Q fall (ps) | Power (uW) |",
        "| --- | ---: | ---: | ---: |",
        *[
            f"| {mode} | {rise:.3f} | {fall:.3f} | {power:.3f} |"
            for mode, (rise, fall, power) in zip(("ngspice PSP", "LTspice logic"), (ref, lt))
        ],
        "",
        "## Cell coverage",
        "",
        "Combinational cells cover every input word. Tri-state outputs have a 20 kohm pull in each direction. Storage tests cover transparency, hold, capture, reset, scan and set where present. Clock enables change during both clock phases.",
        "Physical checks use a supply ramp for decaps and fillers, antenna charging current and forced then released keeper states. A dash indicates no digital output.",
        "",
        "| Cell | Slots per corner | Worst sampled rail error (%) |",
        "| --- | ---: | ---: |",
    ]
    for name, rows in sorted(checks.items()):
        if len(rows) != len(TESTS):
            raise ValueError(name)
        err = (
            "-"
            if name.startswith(("sg13g2_fill", "sg13g2_decap", "sg13g2_antennanp"))
            else f"{100*max(r['worst_rail_error'] for r in rows):.5g}"
        )
        lines.append(f"| {name} | {rows[0]['vectors']} | {err} |")
    write(VD / "report.md", lines)


if __name__ == "__main__":
    report()
