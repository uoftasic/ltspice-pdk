"""Verify GF180 standard-cell pin orders and compare representative cells in both simulators."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from convert_stdcells import LIBRARIES
from simulators import CONTAINER, LTSPICE
from spice_parse import PDK, ROOT
from validation_io import Runner


def verify_files(out: Path) -> tuple[int, int]:
    manifest = json.loads((out / "stdcells/MANIFEST.json").read_text(encoding="ascii"))
    for relative, digest in manifest["outputs"].items():
        if hashlib.sha256((out / relative).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Generated file differs from manifest: {relative}")

    count = 0
    for library in LIBRARIES:
        original = (PDK / f"libs.ref/{library}/spice/{library}.spice").read_text(encoding="ascii").splitlines()
        port = (out / f"stdcells/{library}.lib").read_text(encoding="ascii").splitlines()
        changes = [(old, new) for old, new in zip(original, port, strict=True) if old != new]
        if len(changes) != 2 or any(not old.startswith(("D0 ", "D1 ")) or new != "X" + old for old, new in changes):
            raise ValueError(f"Unexpected SPICE changes in {library}")

        for line in original:
            fields = line.split()
            if not fields or fields[0].lower() != ".subckt":
                continue
            name, *pins = fields[1:]
            symbol = (out / f"symbols/{library}/{name}.asy").read_text(encoding="ascii").splitlines()
            actual_pins = [line.split()[-1] for line in symbol if line.startswith("PINATTR PinName ")]
            orders = [int(line.split()[-1]) for line in symbol if line.startswith("PINATTR SpiceOrder ")]
            locations = [tuple(line.split()[1:3]) for line in symbol if line.startswith("PIN ")]
            if (actual_pins != pins or manifest["cells"][name]["pins"] != pins or
                    orders != list(range(1, len(pins) + 1)) or len(set(locations)) != len(pins) or
                    f"SYMATTR Value {name}" not in symbol or "SYMATTR Prefix X" not in symbol):
                raise ValueError(f"Invalid symbol for {name}")
            count += 1
    if count != len(manifest["cells"]):
        raise ValueError("Cell count differs from manifest")
    return count, sum(bool(cell["drawing"]) for cell in manifest["cells"].values())


def compare(runner: Runner, out: Path, library: str):
    name = library.split("_")[-1]
    body = [
        ".options reltol=1e-4 abstol=1e-12 vntol=1e-6 method=gear",
        "VDD vdd 0 5",
        "VA a 0 PWL(0 0 4n 0 4.1n 5 12n 5 12.1n 0)",
        "VB b 0 PWL(0 0 8n 0 8.1n 5)",
        "VRN rn 0 PWL(0 0 2n 0 2.1n 5 12.5n 5 12.6n 0 14.5n 0 14.6n 5)",
        "VCLK clk 0 PULSE(0 5 6n 100p 100p 2n 10n)",
        "VHI hi 0 5.8",
        "VLO lo 0 -0.8",
        f"XI a inv vdd vdd 0 0 {library}__inv_1",
        f"XN a b nand vdd vdd 0 0 {library}__nand2_1",
        f"XF a rn clk q vdd vdd 0 0 {library}__dffrnq_1",
        f"XHI hi vdd vdd 0 0 {library}__antenna",
        f"XLO lo vdd vdd 0 0 {library}__antenna",
        "CI inv 0 10f", "CN nand 0 10f", "CQ q 0 10f",
    ]
    expected = {
        "v(inv)": ([1, 7, 15], [5, 0, 5]),
        "v(nand)": ([1, 7, 11, 15], [5, 5, 0, 5]),
        "v(q)": ([1, 5, 11, 15, 19, 24], [0, 0, 5, 0, 0, 0]),
    }
    probes = [*expected, "i(vhi)", "i(vlo)"]
    linux = f"/foss/pdks/gf180mcuD/libs.ref/{library}/spice/{library}.spice"
    local = (out / f"stdcells/{library}.lib").as_posix()
    data = runner.comparison(name, f"GF180 {name} standard cells", "tt", 27, {"mos", "diode"},
                             [f".include {linux}", *body], [f'.include "{local}"', *body],
                             probes, ".tran 10p 26n 0 10p", require_equal_samples=False)
    worst = 0.0
    for simulator, values in zip(("ngspice", "LTspice"), data, strict=True):
        for probe, (times, levels) in expected.items():
            samples = np.interp(np.asarray(times) * 1e-9, values["time"], values[probe])
            error = float(np.max(np.abs(samples - levels)))
            if error > 0.2:
                raise ValueError(f"{library} {simulator} {probe} expected {levels}, measured {samples}")
            worst = max(worst, error)
    clamp = [[float(np.interp(24e-9, values["time"], values[probe])) for probe in probes[-2:]]
             for values in data]
    if any(not (high < -1e-10 and low > 1e-10) for high, low in clamp):
        raise ValueError(f"{library} unexpected antenna clamp currents {clamp}")
    if not np.allclose(*clamp, rtol=0.03, atol=1e-12):
        raise ValueError(f"{library} antenna clamp currents disagree {clamp}")
    return name, worst, clamp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ltspice", type=Path, default=LTSPICE)
    parser.add_argument("--container", default=CONTAINER)
    args = parser.parse_args()
    out = ROOT / "out"
    report = out / "validation/stdcells"
    count, drawings = verify_files(out)
    runner = Runner(args.ltspice, args.container, out / "gf180_ltspice.lib", report)
    lines = [
        "# GF180D standard-cell validation", "",
        f"Verified all {count} symbols against the foundry subcircuit pin orders.",
        f"The symbols use {drawings} adapted Sky130 drawings and {count - drawings} boxes.",
        "Each SPICE deck differs from its reference by two antenna diode instance prefixes.", "",
        "Transient fixtures run at TT, 5 V and 27 °C. They check settled inverter, NAND2 and",
        "active-low-reset D flip-flop levels, plus the current through both forward-biased antenna clamps.",
        "The inverter, NAND2 and flip-flop use 10 fF output loads.", "",
        "| Library | Max settled logic error | High clamp ngspice / LTspice | Low clamp ngspice / LTspice |",
        "|---|---:|---:|---:|",
    ]
    for library in LIBRARIES:
        name, error, (ng, lt) = compare(runner, out, library)
        lines.append(f"| {name} | {error * 1e3:.3g} mV | {ng[0] * 1e6:.4g} / {lt[0] * 1e6:.4g} µA | "
                     f"{ng[1] * 1e6:.4g} / {lt[1] * 1e6:.4g} µA |")
    (report / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines[-2:]))


if __name__ == "__main__":
    main()
