"""Compare GF180 resistor noise and the optional zero-bias thermal-noise library."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from inventory import MAIN, resolved
from port_common import subckt_header
from simulators import CONTAINER, LTSPICE
from spice_parse import NGSPICE, ROOT
from validation_io import Runner


OUT = ROOT / "out"
KBT4 = 4 * 1.380649e-23 * 300.15


def inst(name: str, pins: list[str], left: str, right: str, label: str) -> str:
    third = " 0" if len(pins) == 3 else ""
    size = "pblow=0.5" if name == "efuse" else "r_length=10u r_width=1u"
    return f"X{label} {left} {right}{third} {name} {size}"


def spectrum(plot):
    for key in ("onoise_spectrum", "v(onoise)", "onoise"):
        if key in plot:
            return np.asarray(plot[key])
    raise ValueError(f"Noise spectrum not found in {sorted(plot)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ltspice", type=Path, default=LTSPICE)
    parser.add_argument("--container", default=CONTAINER)
    parser.add_argument("--devices", nargs="+")
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    path = OUT / "validation" / "noise"
    default = Runner(args.ltspice, args.container, OUT / "gf180_ltspice.lib", path / "default", args.reuse)
    full = Runner(args.ltspice, args.container, OUT / "gf180_fullnoise.lib", path / "full", args.reuse)
    deck = resolved(NGSPICE, MAIN, "res_typical")
    names = args.devices or list(deck.subckts)
    devices = {name: subckt_header(deck.subckts[name][0].text)[1] for name in names}
    resistance, probes = [], []
    for i, (name, pins) in enumerate(devices.items()):
        resistance += [f"Iac{i} 0 out{i} 0 ac 1", inst(name, pins, f"out{i}", "0", str(i))]
        probes.append(f"v(out{i})")
    spectra = ".noise V(out) Vin dec 1 1k 10k"
    _, impedance = default.comparison("resistance", "Zero-bias small-signal R", "tt", 27, {"res"},
                                      resistance, resistance, probes, ".ac lin 1 1k 1k")
    _, full_z = full.comparison("resistance", "Zero-bias small-signal R", "tt", 27, {"res"},
                                resistance, resistance, probes, ".ac lin 1 1k 1k")
    result = []
    for i, (name, pins) in enumerate(devices.items()):
        print(name, flush=True)
        lines = ["Vin in 0 0 ac 1", inst(name, pins, "in", "out", "1")]
        ng, lt = default.comparison(name, "Resistor noise at zero bias", "tt", 27, {"res"}, lines, lines, [], spectra)
        _, loud = full.comparison(name, "Full thermal-noise resistor variant", "tt", 27, {"res"}, lines, lines, [], spectra)
        key = f"v(out{i})"
        row = {"device": name, "ngspice": float(spectrum(ng)[0]), "ltspice": float(spectrum(lt)[0]),
               "fullnoise": float(spectrum(loud)[0]), "thermal": float(np.sqrt(KBT4 * impedance[key][0].real)),
               "fullnoise_ac_difference": float(abs(full_z[key][0] - impedance[key][0]))}
        result.append(row)
    path.mkdir(parents=True, exist_ok=True)
    (path / "measurements.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    report = ["# GF180D resistor thermal noise", "", "Typical corner at 27 °C and zero DC bias. All densities at 1 kHz in V/√Hz.", "",
              "| Device | ngspice | LTspice default | LTspice full-noise | √(4kTR) | Full-noise AC change (Ω) |",
              "|---|---:|---:|---:|---:|---:|"]
    for row in result:
        report.append(f"| `{row['device']}` | " + " | ".join(f"{row[key]:.7g}" for key in
                      ("ngspice", "ltspice", "fullnoise", "thermal", "fullnoise_ac_difference")) + " |")
    (path / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
