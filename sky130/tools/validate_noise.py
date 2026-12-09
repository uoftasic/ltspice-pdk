"""Resistor thermal-noise check: LTspice (this library) vs ngspice (PDK), typical corner, 27 C.

  python tools/validate_noise.py [--ng-results-only] [--skip-lt]

Each resistor case of validate_passives.py sits alone between node o and ground (body grounded);
.noise gives the output voltage-noise density at o at 1 kHz (parasitic caps negligible there), which
is compared with ngspice and with sqrt(4kT*R) of the device's own DC resistance. The PDK-noise variant
(sky130_passives_pdknoise.lib) is run in LTspice only: res_high_po must be noiseless there.
Writes out/validation/noise/report.md.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import validate as v  # noqa: E402
import validate_passives as vp  # noqa: E402

OUT = v.VAL / "noise"
LIBS = {"default": v.ROOT / "out" / "sky130_passives.lib", "pdknoise": v.ROOT / "out" / "sky130_passives_pdknoise.lib",
        "fullnoise": v.ROOT / "out" / "sky130_passives_fullnoise.lib"}
FREQ = 1e3
KB = 1.380649e-23


def deck(tool, case, lib="default", rawname=None):
    cid, kind, dev, p = case
    lines = [f"* noise {tool} {cid} {lib}"]
    if tool == "lt":
        lines.append(f'.lib "{LIBS[lib]}" typical')
    else:
        lines.append(f".lib {v.NG_PDK}/libs.tech/ngspice/sky130.lib.spice tt")
    lines += [".temp 27", "VIN x 0 0 AC 1", "RX x 0 1k", vp.inst(0, case, tool, "o", "0", "0")]
    if tool == "lt":
        lines += [f".noise V(o) VIN dec 1 {FREQ:g} {10 * FREQ:g}", ".options plotwinsize=0 numdgt=15", ".end"]
    else:
        lines += [".option sparse", ".control", "set filetype=binary", f"noise v(o) vin dec 1 {FREQ:g} {10 * FREQ:g}",
                  "setplot noise1", f"write {rawname} onoise_spectrum", ".endc", ".end"]
    return "\n".join(lines) + "\n"


def onoise(vecs):
    for k in ("onoise_spectrum", "v(onoise)", "onoise"):
        if k in vecs:
            return float(np.abs(np.asarray(vecs[k]).ravel()[0]))
    raise KeyError(f"no onoise in {sorted(vecs)[:12]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-lt", action="store_true")
    ap.add_argument("--ng-results-only", action="store_true")
    args = ap.parse_args()
    ltdir, ngdir = OUT / "ltspice", OUT / "ngspice"
    ltdir.mkdir(parents=True, exist_ok=True)
    ngdir.mkdir(parents=True, exist_ok=True)
    cases = vp.CASES
    pdkn = [c for c in cases if c[2] == "res_high_po"]
    for i, c in enumerate(cases):
        (ngdir / f"n{i:02d}.spice").write_text(deck("ng", c, rawname=f"n{i:02d}.raw"), newline="\n")
        (ltdir / f"n{i:02d}.net").write_text(deck("lt", c))
    for c in pdkn:
        (ltdir / f"p{cases.index(c):02d}.net").write_text(deck("lt", c, "pdknoise"))
    for i, c in enumerate(cases):
        (ltdir / f"f{i:02d}.net").write_text(deck("lt", c, "fullnoise"))
    if not args.ng_results_only:
        v.NG_WORK = "/tmp/sky130_ltspice_noise"
        if not v.run_ng_batch(ngdir, 6):
            raise SystemExit("ngspice run failed")
    if not args.skip_lt:
        for f in sorted(ltdir.glob("*.net")):
            v.run_lt(f)
    vt = 4 * KB * 300.15
    rows = ["# Resistor thermal noise: LTspice vs ngspice", "",
            f"Typical corner, 27 °C, output voltage-noise density at {FREQ:g} Hz of the resistor alone "
            "(terminal b and body grounded). R = DC small-signal resistance at +50 mV from "
            "out/validation/passives/summary.json; ideal = sqrt(4kTR).", "",
            "| case | ngspice nV/√Hz | LTspice nV/√Hz | LT/ng | ideal sqrt(4kTR) | ng/ideal | PDK-noise variant | full-noise variant | full/ideal |",
            "|---|---|---|---|---|---|---|---|---|"]
    import json
    summ = json.loads((vp.OUT / "summary.json").read_text())["rows"]
    worst = 0.0
    fworst = 0.0
    for i, c in enumerate(cases):
        r = next((x["ng_R"] for x in summ if x["case"] == c[0] and x["corner"] == "typical" and x["temp"] == 27
                  and x["kind"] == "I(V)"), float("nan"))
        ng = onoise(v.parse_raw(ngdir / f"n{i:02d}.raw"))
        lt = onoise(v.parse_raw(ltdir / f"n{i:02d}.raw"))
        ideal = math.sqrt(vt * r)
        p = ltdir / f"p{i:02d}.raw"
        pv = f"{onoise(v.parse_raw(p)) * 1e9:.4g}" if p.exists() else "-"
        ratio = lt / ng if ng else float("nan")
        fn = onoise(v.parse_raw(ltdir / f"f{i:02d}.raw"))
        fworst = max(fworst, abs(fn / ideal - 1))
        if ng > 1e-12:
            worst = max(worst, abs(ratio - 1))
        rows.append(f"| {c[0]} | {ng * 1e9:.4g} | {lt * 1e9:.4g} | {ratio:.6f} | {ideal * 1e9:.4g} | "
                    f"{ng / ideal:.4f} | {pv} | {fn * 1e9:.4g} | {fn / ideal:.4f} |")
    rows += ["", f"Worst |LT/ng − 1| over cases with ngspice noise > 1 pV/√Hz: {worst:.2e}",
             f"Full-noise variant, worst |noise/sqrt(4kTR) − 1|: {fworst:.2e} (R at +50 mV vs the 0 V R used for noise)"]
    (OUT / "report.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
