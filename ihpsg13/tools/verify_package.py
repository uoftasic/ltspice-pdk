"""Repeat the packaged logic tests with both LTspice matrix solvers."""

from zipfile import ZipFile
import argparse
import re
import subprocess
import numpy as np
from common import OUT, ROOT, lt_test_deck, write
from sim import LTSPICE, read_log, read_raw
import validate_stdcells as logic

WORK = OUT / ".build/verify package"
EXAMPLES = WORK / "lib/sub/ihp-sg13g2/examples"
ZIP = ROOT.parent / "downloads/ihpsg13.zip"


def simulate(folder, tag, s, solver, cached):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (tag + ".net")
    text = lt_test_deck(s)
    if not cached:
        path.write_text(text, encoding="ascii", newline="\n")
        for suffix in (".log", ".raw", ".op.raw"):
            path.with_suffix(suffix).unlink(missing_ok=True)
        option = "-norm" if solver == "Normal" else "-alt"
        subprocess.run([str(LTSPICE), option, "-b", path.name], cwd=folder, timeout=1200, check=True)
    if path.read_text() != text:
        raise ValueError("Stale netlist " + str(path))
    log = read_log(path.with_suffix(".log"))
    if (
        f"solver = {solver}" not in log
        or "Total elapsed time:" not in log
        or re.search(
            r"fatal|error:|tolerance relaxed|timestep too small|aborted|unknown|undefined", log, re.I
        )
    ):
        raise ValueError(str(path) + "\n" + log[-750:])
    recovery = "succeeded in finding the operating point" in log
    if not recovery and re.search(r"failed|singular", log, re.I):
        raise ValueError(str(path))
    op = path.with_suffix(".op.raw")
    if op.exists():
        # Source stepping may report success with a NaN starting point.
        initial = read_raw(op.read_bytes())
        if not initial or any(not x.size or not np.isfinite(x).all() for x in initial.values()):
            raise ValueError(f"Invalid initial operating point in {op}")
    return read_raw(path.with_suffix(".raw").read_bytes()), recovery


def sweep(solver, cached):
    results = []
    for c in [*logic.TESTS, "default"]:
        basic = c == "default"
        corner = "tt" if basic else c
        folder = WORK / ("normal" if solver == "Normal" else "logic") / ("default" if basic else "native")
        recovered = []
        slots = 0
        for group, names in logic.groups():
            tag = group if basic else c + "_" + group
            deck = logic.deck(names, corner, False)
            if basic:
                deck = "\n".join(l for l in deck.splitlines() if not l.startswith(".options method")) + "\n"
            data, stepped = simulate(folder, tag, deck, solver, cached)
            rows = logic.score(data, names, corner)
            if any(r["worst_rail_error"] > 0.2 for r in rows.values()):
                raise ValueError(tag)
            slots += sum(r["vectors"] for r in rows.values())
            if stepped:
                recovered.append(group)
        print(solver, c, slots, recovered, flush=True)
        results.append(
            f"| {solver} | {c if not basic else 'tt, no overrides'} | {slots} | {', '.join(recovered) or 'None'} |"
        )
    return results


def prepare(cached):
    with ZipFile(ZIP) as z:
        if z.testzip() is not None:
            raise ValueError("Damaged ZIP")
        for name in z.namelist():
            if name.startswith("lib/sub/") and name.endswith((".lib", ".cir")):
                if cached:
                    if (WORK / name).read_bytes() != z.read(name):
                        raise ValueError("Stale copy of " + name)
                else:
                    z.extract(name, WORK)
    logic.LIB = EXAMPLES.parent / "stdcells" / "sg13g2_logic.lib"


def example(name, plot):
    if not all(np.isfinite(a).all() for a in plot.values()):
        raise ValueError("Nonfinite data in " + name)

    def require(ok):
        if not ok:
            raise ValueError("Unexpected waveform in " + name)

    def grid(key, expected):
        np.testing.assert_allclose(plot[key].real, expected, rtol=1e-6, atol=1e-10)

    if name == "hbt_bias":
        grid("v(base)", np.linspace(0.6, 0.85, 251))
        ic = -plot["i(vc)"]
        require(np.all(np.diff(ic) > 0))
        return f"Final supply current {1e6*ic[-1]:.2f} uA"
    if name == "mos_sweep":
        grid("v(g)", np.tile(np.linspace(0, 1.5, 151), 3))
        ids = -plot["i(vd)"].reshape(3, 151)[:, -1]
        require(np.all(np.diff(ids) > 0) and min(ids) > 0)
        return "Final drain currents " + ", ".join(f"{i*1e3:.3f}" for i in ids) + " mA"
    if name == "mos_inverter":
        grid("v(in)", np.linspace(0, 1.5, 3001))
        y = plot["v(out)"]
        require(y[0] > 1.4 and y[-1] < 0.1 and np.max(np.diff(y)) < 1e-5)
        return f"Half-supply crossing near {plot['v(in)'][np.argmin(abs(y-.75))]:.4f} V input"
    if name == "mos_capacitance":
        grid("frequency", np.tile(np.logspace(6, 11, 51), 3))
        c = -plot["i(vg)"].imag / (2 * np.pi * plot["frequency"].real) * 1e15
        require(c.min() > 0)
        return f"Cgg {c.min():.3f} to {c.max():.3f} fF"
    if name == "mos_noise":
        grid("frequency", np.tile(np.logspace(1, 9, 41), 3))
        y = abs(plot["v(onoise)"]).reshape(3, 41)
        require(np.all(y[:, 0] > y[:, -1]) and y.min() > 0)
        return f"Drain noise {y.min():.3g} to {y.max():.3g} A/sqrt(Hz)"
    t = plot["time"]
    require(np.all(np.diff(t) > 0))

    def transitions(node):
        return int(np.count_nonzero(np.diff(plot[f"v({node})"] > 0.75)))

    if name == "logic_divider":
        counts = [transitions(n) for n in ("clk", "half", "quarter")]
        require(t[-1] >= 33.999e-9 and counts == [32, 16, 8])
        return "32, 16 and 8 transitions on clk, half and quarter"
    if name in ("mos_qs_switching","mos_switching"):
        y = plot["v(out)"]
        require(
            t[-1] >= 8.999e-9 and transitions("out") == 2 and y[0] > 1.4 and y[-1] > 1.4 and y.min() < 0.1
        )
        return "One falling and one rising output edge in 9 ns"
    raise ValueError("No test for " + name)


def examples(cached):
    results = []
    for p in sorted(EXAMPLES.glob("*.cir")):
        plot, stepped = simulate(EXAMPLES, p.stem, p.read_text(), "Alternate", cached)
        check = example(p.stem, plot)
        print(p.name, check, flush=True)
        results.append(
            f"| {p.name} | {len(next(iter(plot.values())))} | {'Yes' if stepped else 'No'} | {check} |"
        )
    if len(results) != 8:
        raise ValueError("Unexpected example count")
    return results


def report(sweeps, tests):
    write(
        OUT / "validation/package.md",
        [
            "# Extracted IHP package verification",
            "",
            "LTspice 24.1.9 on Windows. Files were extracted to a path containing a space. All example waveforms were finite.",
            "The harness limits each batch to six threads. The example checks use the Alternate matrix solver.",
            "",
            "| Example | Samples | Startup recovery | Waveform check |",
            "| --- | ---: | --- | --- |",
            *tests,
            "",
            "## Logic convergence",
            "",
            "Each row covers all 84 cells. See [standard-cell tests](stdcells/report.md) for voltages, temperatures and vectors.",
            "The first five runs per solver use Gear integration. The extra TT run omits method and tolerance overrides.",
            "The last column lists batches that recovered automatically before transient analysis. No tolerance relaxation, unfinished runs or bad logic levels were accepted.",
            "",
            "| Matrix solver | Corner | Slots | Recovered batches |",
            "| --- | --- | ---: | --- |",
            *sweeps,
            "",
            "## Schematic symbols",
            "",
            "The LTspice schematic netlister checked the 38 device symbols and 84 standard cells at four rotations, with and without mirroring.",
            "All 976 placements produced the expected X instance, terminal sequence, model name and default instance parameters.",
            "This checks electrical connectivity. Label readability and placement in a larger schematic still depend on zoom and layout.",
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached", action="store_true")
    parser.add_argument("--solver", choices=["Normal", "Alternate"])
    args = parser.parse_args()
    prepare(args.cached)
    sweeps = []
    for solver in ([args.solver] if args.solver else ["Normal", "Alternate"]):
        sweeps.extend(sweep(solver, args.cached))
    if not args.solver:
        import verify_symbols

        verify_symbols.main()
        report(sweeps, examples(args.cached))
