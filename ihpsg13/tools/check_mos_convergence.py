"""Replay the three problem gate sweeps and check the packaged direct inverter."""

import argparse
import re

import numpy as np
from common import OUT, write, lt_test_deck
from sim import run_ltspice, read_raw, read_log
from validate_mos_direct import deck, FOLDER, LIB, DEVICES
from verify_package import EXAMPLES, prepare, simulate, example

ROOT = FOLDER / "convergence"
CASES = (("sg13_hv_nmos", 2), ("sg13_hv_pmos", 5), ("sg13_hv_pmos", 6))


def curve(device, index, cached):
    name = f"{device}_{index}"
    text = deck(device, "dc", "tt", 27).replace(str(LIB), str(EXAMPLES.parent / LIB.name))
    text = text.replace(".step param idx list 1 2 3 4 5 6", f".param idx={index}")
    if cached:
        if (ROOT / f"{name}.net").read_text() != lt_test_deck(text):
            raise ValueError(f"Stale sweep {name}")
        plot = read_raw((ROOT / f"{name}.raw").read_bytes())
    else:
        plot = run_ltspice(text, ROOT, name, timeout=300)
    log = read_log(ROOT / f"{name}.log")
    elapsed = float(re.search(r"Total elapsed time: ([\d.]+) seconds", log)[1])
    if re.search("aborted|tolerance relaxed|timestep too small", log, re.I):
        raise ValueError(f"Check {name} log")
    ref = read_raw((FOLDER / "ng" / f"{device}_dc_tt_27_{(index+1)//2}.raw").read_bytes())
    offset = 101 * ((index - 1) % 2)
    for key in ("v(g)", "v(d)", "v(b)", "i(vd)"):
        expected = ref[key][offset : offset + 101]
        actual = plot[key]
        if actual.shape != (101,) or not np.isfinite([actual, expected]).all():
            raise ValueError(f"{name} invalid {key}")
        if key != "i(vd)":
            np.testing.assert_allclose(actual, expected, rtol=1e-6, atol=1e-9)
    current = ref["i(vd)"][offset : offset + 101]
    err = 100 * np.max(abs(plot["i(vd)"] - current)) / np.max(abs(current))
    if not np.isfinite(err) or err > 0.01:
        raise ValueError(f"{name} full-scale error {err}%")
    return f"| {device} | {index} | {elapsed:.2f} | {err:.5g} |"


def small_signal(device, cached):
    errors = []
    for mode in ("ac", "noise"):
        text = deck(device, mode, "tt", 27).replace(str(LIB), str(EXAMPLES.parent / LIB.name))
        text = text.replace(".step param k list 1 2 3", ".param k=2")
        name = f"{device}_{mode}"
        if cached:
            if (ROOT / f"{name}.net").read_text() != lt_test_deck(text):
                raise ValueError(f"Stale deck {name}")
            data = read_raw((ROOT / f"{name}.raw").read_bytes())
        else:
            data = run_ltspice(text, ROOT, name, timeout=240)
        ref = read_raw((FOLDER / "ng" / f"{device}_{mode}_tt_27_2.raw").read_bytes())
        grid = np.logspace(6, 11, 51) if mode == "ac" else np.logspace(1, 9, 41)
        np.testing.assert_allclose(data["frequency"].real, grid, rtol=1e-6)
        np.testing.assert_allclose(data["frequency"], ref["frequency"], rtol=1e-6)

        def cgg(plot):
            return -plot["i(vg)"].imag / (2 * np.pi * plot["frequency"].real)

        if mode == "ac":
            errors.extend(
                [
                    100 * np.max(abs(data["i(vd)"] / ref["i(vd)"] - 1)),
                    100 * np.max(abs(cgg(data) / cgg(ref) - 1)),
                ]
            )
        else:
            errors.append(100 * np.max(abs(abs(data["v(onoise)"] / ref["v(onoise_spectrum)"]) - 1)))
    if not np.isfinite(errors).all() or max(errors[:2]) > 0.01 or errors[2] > 2.2:
        raise ValueError((device, errors))
    return f"| {device} | " + " | ".join(f"{e:.5g}" for e in errors) + " |"


def check_switch():
    name = "mos_switching"
    lt, recovered = simulate(EXAMPLES, name, (EXAMPLES / f"{name}.cir").read_text(), "Alternate", True)
    example(name, lt)
    ng = read_raw((OUT / "validation/mos/dynamic/ng/switch.raw").read_bytes())
    grid = np.linspace(0, 9e-9, 901)
    waves = []
    delays = []
    for plot in (ng, lt):
        t, y = plot["time"], plot["v(out)"]
        if not np.isfinite([t, y]).all() or t[-1] < 8.999e-9 or not np.all(np.diff(t) > 0):
            raise ValueError("Incomplete inverter")
        i = np.flatnonzero(np.diff(y > 0.75))
        if len(i) != 2:
            raise ValueError("Expected one falling and one rising transition")
        crossings = t[i] + (0.75 - y[i]) * np.diff(t)[i] / np.diff(y)[i]
        delays.append((crossings - [2e-9, 6e-9]) * 1e12)
        waves.append(np.interp(grid, t, y))
    delta = np.max(abs(waves[0] - waves[1])) * 1e3
    if delta > 10 or np.max(abs(delays[1] - delays[0])) > 5:
        raise ValueError(f"Inverter mismatch {delta} mV")
    return [
        "## Loaded LV inverter",
        "",
        "The [direct example](../../../../examples/mos_switching.cir) uses the original 1 Gohm and 50 fF load,",
        "2 ns input edges, Gear integration, 10 ps maximum step and the initial high output.",
        (
            "The operating point required automatic recovery."
            if recovered
            else "The initial Newton solve succeeded directly."
        ),
        f"The maximum difference over 901 samples was {delta:.4g} mV.",
        "",
        "| Edge | PSP delay (ps) | LTspice delay (ps) |",
        "| --- | ---: | ---: |",
        *[f"| {edge} | {a:.3f} | {b:.3f} |" for edge, a, b in zip(("Fall", "Rise"), *delays)],
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached", action="store_true")
    parser.add_argument("--signals-only", action="store_true")
    args = parser.parse_args()
    prepare(True)
    rows = []
    for case in CASES:
        rows.append(curve(*case, args.cached or args.signals_only))
        print(rows[-1], flush=True)
    signals = []
    for device in DEVICES:
        signals.append(small_signal(device, args.cached))
        print(signals[-1], flush=True)
    write(
        ROOT / "report.md",
        [
            "# Direct MOS convergence checks",
            "",
            "TT, 27 C. Each previously problematic HV curve ran separately, with 101 points at 33 mV increments.",
            "The [earlier grouped sweep](../report.md) needed 1001-point retries. Each new run checks actual gate,",
            "drain and body biases and compares all currents to the corresponding ngspice PSP sweep.",
            "Time is the elapsed time from each LTspice log on this machine. Other workloads can affect it.",
            "",
            "| Device | Curve | Seconds | Worst current error (% full scale) |",
            "| --- | ---: | ---: | ---: |",
            *rows,
            "",
            *check_switch(),
            "",
            "## Small-signal regression",
            "",
            "TT, 27 C, L = W = 1 um, full drain bias, 70% gate bias. Worst errors in percent against ngspice.",
            "51 AC points from 1 MHz to 100 GHz and 41 noise points from 10 Hz to 1 GHz per device.",
            "",
            "| Device | Ydg | Cgg | Drain noise amplitude |",
            "| --- | ---: | ---: | ---: |",
            *signals,
        ],
    )
