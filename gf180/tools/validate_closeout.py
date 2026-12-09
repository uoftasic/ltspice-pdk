"""Complete the saved sweep and compare BJT fitting and cold 10 V leakage controls."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from itertools import product
from pathlib import Path

from convert import convert
from simulators import CONTAINER, LTSPICE
from spice_parse import ROOT
from validate import Error, add, mos, render
from validation_io import Runner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ltspice", type=Path, default=LTSPICE)
    parser.add_argument("--container", default=CONTAINER)
    args = parser.parse_args()
    out = ROOT / "out"
    folder = out / "validation/library"
    saved = folder / "measurements.json"
    rows = [Error(**row) for row in json.loads(saved.read_text(encoding="utf-8"))]
    library = out / "gf180_ltspice.lib"
    for corner, temp in (("tt", 27), ("ss", 27), ("ff", 27), ("sf", 27), ("fs", 27), ("tt", -40), ("tt", 125)):
        if not any((row.family, row.corner, row.temperature) == ("ldmos", corner, temp) for row in rows):
            print(f"Completing 10 V sweep at {corner}, {temp} C", flush=True)
            mos(Runner(args.ltspice, args.container, library, folder, True,
                       abstol="1e-12" if temp == 125 else "1e-16"),
                rows, corner, temp, "ldmos", spot=temp != 27)
    saved.write_text(json.dumps([asdict(row) for row in rows], indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (folder / "report.md").write_text(render(rows, False), encoding="utf-8", newline="\n")

    output = out / "validation/model_diagnostics"
    build = out / ".build/bjt-baseline"
    convert(build, ("bjts",), bjt_refit=False)
    baseline, fitted, low_gmin = [], [], []
    print("Cold 10 V leakage control", flush=True)
    mos(Runner(args.ltspice, args.container, library, output / "low_gmin", True, "1e-15"),
        low_gmin, "tt", -40, "ldmos", spot=True, modes=("idvg_high",))
    devices = ("pnp_05p00x00p42", "pnp_10p00x10p00", "npn_10p00x10p00")
    for corner, temp in (("tt", 27), ("ff", 125), ("ss", 125)):
        print(f"BJT operating-point fit control at {corner}, {temp} C", flush=True)
        lines, probes = [], []
        points = list(product(devices, (0.62, 0.82)))
        for i, (device, bias) in enumerate(points):
            pnp = device.startswith("pnp")
            volts = -bias if pnp else bias
            pins = f"c{i} b{i} 0" + ("" if pnp else " 0")
            lines.extend([f"Vb{i} b{i} 0 {volts:g}", f"Vc{i} c{i} 0 {volts:g}", f"X{i} {pins} {device}"])
            probes.extend([f"i(vc{i})", f"i(vb{i})"])
        for label, path, data in (("baseline", build / library.name, baseline), ("fitted", library, fitted)):
            runner = Runner(args.ltspice, args.container, path, output / label, True, abstol="1e-12")
            ng, lt = runner.comparison(f"fit_{corner}_{temp}", "BJT Gummel operating-point control", corner,
                                       temp, {"bjt"}, lines, lines, probes, ".op")
            for i, (device, bias) in enumerate(points):
                for metric, probe in (("Ic", f"i(vc{i})"), ("Ib", f"i(vb{i})")):
                    add(data, "bjts", metric, device, f"|Vbe|={bias:g}", corner, temp, ng[probe], lt[probe])
    (output / "measurements.json").write_text(json.dumps({"baseline": [asdict(row) for row in baseline],
                                                        "fitted": [asdict(row) for row in fitted],
                                                        "low_gmin": [asdict(row) for row in low_gmin]}, indent=2) + "\n",
                                             encoding="utf-8")
    lines = ["# BJT fit and 10 V leakage controls", "",
             "The no-refit LTspice control uses the original `ikf` and `ikr` and LTspice's fixed exponent of 0.5.",
             "Both builds use the same reference at |Vbe| of 0.62 and 0.82 V with Vbc=0, at `tt` 27 °C and `ss` and `ff` 125 °C.", "",
             "| BJT metric | Worst no-refit relative | Worst fitted relative |", "|---|---:|---:|"]
    for metric in dict.fromkeys(row.metric for row in baseline):
        values = [max(row.relative for row in data if row.metric == metric) for data in (baseline, fitted)]
        lines.append(f"| {metric} | " + " | ".join(f"{value:.5%}" for value in values) + " |")
    normal = [row for row in rows if row.family == "ldmos" and row.corner == "tt" and row.temperature == -40]
    lines += ["", "The leakage control repeats the cold 10 V gate sweep with `gmin=1e-15` in both simulators.", "",
              "| Metric | Worst at 1 pS | Worst at 1 fS |", "|---|---:|---:|"]
    for metric in ("idvg_high", "gm/Id idvg_high"):
        a, b = (max(row.relative for row in data if row.metric == metric) for data in (normal, low_gmin))
        lines.append(f"| {metric} | {a:.5%} | {b:.5%} |")
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
