"""Check direct MOS DC operating points and frequency response against IHP PSP."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from common import MOS_SECTION, OUT, sha256, write, lt_test_deck
from build_mos import LIB
from reference_mos import DEVICES
from sim import ng_lib, read_log, read_raw, run_ltspice, run_ngspice

ROOT = OUT / "validation/mos/corners"
# Temperature, added length (um), width per finger in minimum widths, fingers, reverse body bias.
CASES = {
    "ss": (125, 0, 2, 2, 0),
    "ff": (-40, 0, 1, 1, 0),
    "sf": (27, 0.5, 3, 2, 0.1),
    "fs": (27, 0.5, 3, 2, 0.1),
}


def decks(device, corner):
    sign, supply, lmin, wmin = DEVICES[device]
    temp, dl, width, nf, vb = CASES[corner]
    card = "cornerMOSlv.lib" if supply == 1.5 else "cornerMOShv.lib"
    for mode in ("lt", "ac", "op"):
        lib = [f'.lib "{LIB}" {corner}'] if mode == "lt" else ng_lib({card: MOS_SECTION[corner]})
        yield mode, "\n".join(
            [
                f"* {device} {corner}",
                *lib,
                f".temp {temp}",
                ".options reltol=1e-6 abstol=1e-15 vntol=1e-8",
                f"VG g 0 DC {sign*supply*.7:g} AC 1",
                f"VD d 0 {sign*supply:g}",
                f"VB b 0 {-sign*vb:g}",
                f"X1 d g 0 b {device} l={lmin+dl:g}u w={width*wmin*nf:g}u ng={nf}",
                ".op" if mode == "op" else ".ac dec 10 1Meg 100G",
                ".end",
                "",
            ]
        )


def simulate(case):
    device, corner = case
    folder = ROOT / device / corner
    for mode, deck in decks(*case):
        (run_ltspice if mode == "lt" else run_ngspice)(deck, folder, mode, timeout=360)
    print(device, corner, compare(folder), flush=True)


def compare(folder):
    device, corner = folder.parent.name, folder.name
    for mode, deck in decks(device, corner):
        path = folder / ("lt.net" if mode == "lt" else mode + ".cir")
        if path.read_text() != (lt_test_deck(deck) if mode == "lt" else deck):
            raise ValueError(f"Stale deck {path}")
    log = read_log(folder / "lt.log")
    if "Total elapsed time:" not in log or "tolerance relaxed" in log.lower():
        raise ValueError(f"Check {folder}/lt.log")
    if (folder / "lt.raw").stat().st_mtime_ns < LIB.stat().st_mtime_ns:
        # A reproducible rebuild can touch the file without changing any cards.
        previous = ROOT / "summary.json"
        if not previous.exists() or json.loads(previous.read_text())["library"] != sha256(LIB):
            raise ValueError(f"Older than the library: {folder}")

    def raw(name):
        return read_raw((folder / f"{name}.raw").read_bytes())

    op, dc, ac, lt = map(raw, ("op", "lt.op", "ac", "lt"))
    sign, vdd, _, _ = DEVICES[device]
    expected = [0.7 * sign * vdd, sign * vdd, -sign * CASES[corner][-1]]
    np.testing.assert_allclose([dc[k][0] for k in ("v(g)", "v(d)", "v(b)")], expected, rtol=1e-6, atol=1e-8)
    for key in ("v(g)", "v(d)", "v(b)"):
        np.testing.assert_allclose(dc[key], op[key], atol=1e-8, rtol=1e-6, equal_nan=False)
    for data in (ac, lt):
        np.testing.assert_allclose(data["frequency"].real, np.logspace(6, 11, 51), rtol=1e-6)

    def error(a, b, n):
        if a.shape != (n,) or b.shape != (n,) or not np.isfinite([a, b]).all() or np.any(a == 0):
            raise ValueError(f"Bad sweep in {folder}")
        return float(100 * np.max(abs(b / a - 1)))

    def cgg(data):
        return -data["i(vg)"].imag / (2 * np.pi * data["frequency"].real)

    return dict(
        id_A=float(-dc["i(vd)"][0]),
        cgg_F=float(cgg(lt)[0]),
        id_pct=error(op["i(vd)"], dc["i(vd)"], 1),
        ydg_pct=error(ac["i(vd)"], lt["i(vd)"], 51),
        cgg_pct=error(cgg(ac), cgg(lt), 51),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    cases = [(d, c) for c in CASES for d in DEVICES]
    if not args.report:
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(simulate, cases))
    rows = {f"{d}/{c}": compare(ROOT / d / c) for d, c in cases}
    write(
        ROOT / "summary.json", [json.dumps(dict(library=sha256(LIB), cases=rows), indent=2, allow_nan=False)]
    )
    lines = [
        "# Direct MOS corner checks against IHP PSP",
        "",
        "Each row is one operating point and a 51-point AC sweep from 1 MHz to 100 GHz.",
        "Drain bias is full supply and gate bias is 70% of supply, with polarity reversed for PMOS.",
        "LV uses 1.5 V and HV uses 3.3 V. Width is total across fingers. Body bias is reverse bias.",
        "Id is signed. Cgg is shown at 1 MHz. Errors are relative to ngspice, maximized across frequency",
        "for complex drain response Ydg and Cgg from the imaginary gate admittance.",
        "These are selected conditions. See the [TT sweeps](../direct/report.md) for noise and DC curves.",
        "",
        "| Corner | Device | C | L/W (um) | Fingers | Body (V) | Id (uA) | Cgg (fF) | Id error (%) | Ydg error (%) | Cgg error (%) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for d, c in cases:
        temp, dl, w, nf, vb = CASES[c]
        _, _, lmin, wmin = DEVICES[d]
        r = rows[f"{d}/{c}"]
        lines.append(
            f"| {c} | {d} | {temp} | {lmin+dl:g}/{wmin*w*nf:g} | {nf} | {vb} | "
            f"{r['id_A']*1e6:.5g} | {r['cgg_F']*1e15:.5g} | {r['id_pct']:.3g} | {r['ydg_pct']:.3g} | {r['cgg_pct']:.3g} |"
        )
    worst = {key: max(r[key] for r in rows.values()) for key in ("id_pct", "ydg_pct", "cgg_pct")}
    print(worst)
    if max(worst.values()) > 0.1:
        raise ValueError("Corner discrepancy over 0.1%")
    write(ROOT / "report.md", lines)
