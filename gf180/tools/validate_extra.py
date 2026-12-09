"""Check transient MOS-cap charge and the asymmetric MOS end-point capacitance."""
from __future__ import annotations

import argparse
import json
from itertools import product
from pathlib import Path

import numpy as np

from inventory import MAIN, resolved
from simulators import CONTAINER, LTSPICE
from spice_parse import NGSPICE, ROOT
from validate import AC, cap
from validation_io import Runner
from verify_nf_bins import CORNERS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ltspice", type=Path, default=LTSPICE)
    parser.add_argument("--container", default=CONTAINER)
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    output = ROOT / "out" / "validation" / "charge"
    run = Runner(args.ltspice, args.container, ROOT / "out" / "gf180_ltspice.lib", output, args.reuse)
    models = resolved(NGSPICE, MAIN, "moscap_typical").subckts
    cap_errors = []
    for temp in (-40, 27, 125):
        lines, saves = [], []
        for index, name in enumerate(models):
            rail = 3.3 if "03v3" in name else 6
            lines += [f"V{index} a{index} 0 PWL(0 {-rail} 10u {-rail} 1.01m {rail} 1.02m {rail})",
                      f"X{index} a{index} 0 {name} c_length=10u c_width=4u"]
            saves.append(f"i(v{index})")
        ng, lt = run.comparison(f"ramp_{temp}", "GF180 MOS-cap transient ramp", "tt", temp, {"moscap"}, lines,
                                lines, saves, ".tran 1u 1.02m 0 1u", require_equal_samples=False)
        sample_times = np.linspace(20e-6, 1e-3, 4001)
        for index, name in enumerate(models):
            key = saves[index]
            a = np.interp(sample_times, ng["time"], ng[key])
            b = np.interp(sample_times, lt["time"], lt[key])
            cap_errors.append({"device": name, "temperature": temp,
                               "ramp_error_fs": float(np.max(abs(a-b))/np.max(abs(a)))})
    ld_errors = []
    for corner in CORNERS:
        lines, saves, labels = [], [], []
        for i, (name, l, w, nf) in enumerate(product(("nfet_10v0_asym", "pfet_10v0_asym"), (0.6, 2), (12, 25), (1, 4))):
            polarity = -1 if name.startswith("p") else 1
            lines += [f"Vd{i} d{i} 0 {polarity*10} ac 1", f"Vg{i} g{i} 0 {polarity}",
                      f"X{i} d{i} g{i} 0 0 {name} l={l}u w={w}u nf={nf}"]
            saves.append(f"i(vd{i})")
            labels.append({"name": name, "l_um": l, "w_um": w, "nf": nf, "corner": corner})
        ng, lt = run.comparison(f"ldmos_{corner}_10v", "Asymmetric MOS Cdd at full 10 V drain bias", corner, 27,
                                {"ldmos"}, lines, lines, saves, AC)
        for label, key in zip(labels, saves, strict=True):
            probe = key[2:-1]
            a, b = cap(ng, probe), cap(lt, probe)
            ld_errors.append({**label, "ngspice_f": a, "ltspice_f": b, "relative": abs(b-a)/abs(a)})
    multiplicity = []
    names = ("nfet_03v3_dss", "pfet_03v3_dss", "nfet_06v0_dss", "pfet_06v0_dss",
             "nfet_10v0_asym", "pfet_10v0_asym")
    lines, saves, details = [], [], []
    for i, (name, m) in enumerate(product(names, (1, 3))):
        polarity = -1 if name.startswith("p") else 1
        length, width = ((0.32, 8) if "03v3" in name else (0.8, 8) if "06v0" in name else (0.6, 25))
        lines += [f"Vd{i} d{i} 0 {polarity*.1:g}", f"Vg{i} g{i} 0 {polarity*1.5:g}",
                  f"X{i} d{i} g{i} 0 0 {name} l={length:g}u w={width:g}u nf=2 m={m}"]
        saves.append(f"i(vd{i})")
        details.append((name, m))
    ng, lt = run.comparison("access_multiplicity", "DSS and 10 V access network multiplicity", "tt", 27,
                            {"mos", "ldmos"}, lines, lines, saves, ".op")
    for (name, m), key in zip(details, saves, strict=True):
        a, b = float(ng[key][0]), float(lt[key][0])
        multiplicity.append({"name": name, "m": m, "ngspice_a": a, "ltspice_a": b, "relative": abs(b-a)/abs(a)})
    output.mkdir(parents=True, exist_ok=True)
    (output / "measurements.json").write_text(json.dumps({"moscap": cap_errors, "ldmos": ld_errors,
                                                         "multiplicity": multiplicity}, indent=2) + "\n", encoding="utf-8")
    cap_worst = max(cap_errors, key=lambda item: item["ramp_error_fs"])
    ld_worst = max(ld_errors, key=lambda item: item["relative"])
    report = ("# GF180D charge checks\n\n"
              "All eight MOS-cap models were driven by a 1 ms linear ramp across their nominal voltage "
              "range at −40, 27 and 125 °C. Currents were interpolated onto a common time grid away from ramp endpoints.\n\n"
              f"Worst full-scale ramp-current difference was {cap_worst['ramp_error_fs']:.5%} "
              f"on `{cap_worst['device']}` at {cap_worst['temperature']} °C.\n\n"
              "Both asymmetric 10 V models were tested at |Vds|=10 V and |Vgs|=1 V at 27 °C on all five corners.\n\n"
              f"Worst 1 MHz Cdd relative difference was {ld_worst['relative']:.5g} "
              f"on `{ld_worst['name']}` at {ld_worst['corner']}, L={ld_worst['l_um']:g} µm, W={ld_worst['w_um']:g} µm, nf={ld_worst['nf']}.\n\n"
              f"DSS and 10 V source-network multiplicity agreed to {max(row['relative'] for row in multiplicity):.5%} "
              "in Id for m=1 and m=3 at fixed geometry and bias.\n")
    (output / "report.md").write_text(report, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
