"""Solve the DC thermal balance from LTspice isothermal VBIC sweeps."""

import csv
import sys
import numpy as np
from check_hbt_selfheat import VD, DEVICES, CASES, card, deck, read_raw, run_ltspice, run_ngspice
from common import OUT, write

ROOT = VD / "balance"
RISES = np.arange(0, 82, 2)
BIAS = np.linspace(0.45, 1.2, 1501)


def capture(dev, nx, temp, vce, tag):
    spec = [
        "* DC heat balance",
        f'.lib "{(OUT/"ihp_sg13g2.lib").as_posix()}" tt',
        f".temp {temp}",
        ".options reltol=1e-6 abstol=1e-14",
        f"VC c 0 {vce}",
        "VB b 0 0",
        f"XQ c b 0 0 {dev} Nx={nx} dtemp={{rise}}",
        ".dc VB 0.45 1.2 0.0005",
        ".step param rise 0 80 2",
        ".save V(b) I(VC) I(VB)",
        ".end",
        "",
    ]
    if "--resume" not in sys.argv or not (ROOT / (tag + ".raw")).exists():
        run_ltspice("\n".join(spec), ROOT, tag)
    for mode in ("i", "v"):
        name = tag + "_" + mode
        ref = deck(dev, nx, temp, vce, candidate=False, current_drive=mode == "i")
        folder = VD / "ng"
        if mode == "i" and dev in ("npn13G2l", "npn13G2v"):
            # The original extended sweep aborts above the comparison range.
            folder = ROOT / "ng"
            ref = ref.replace(".dc IS 1e-06 3e-05 5e-07", ".dc IS 1e-06 1e-05 2.5e-07")
        if not (folder / (name + ".raw")).exists():
            run_ngspice(ref, folder, name)
        if (folder / (name + ".cir")).read_text() != ref:
            raise ValueError(f"Stale reference {name}")


def solve(dev, nx, temp, vce, tag):
    data = read_raw((ROOT / (tag + ".raw")).read_bytes())
    np.testing.assert_allclose(data["v(b)"], np.tile(BIAS, len(RISES)), atol=1e-6)
    rth = card(dev, nx, temp, 1)["rth"]
    ic, ib = [-data[key].reshape(len(RISES), -1) for key in ("i(vc)", "i(vb)")]
    # Hold collector current fixed and solve for temperature. This avoids
    # iterating an exponential positive feedback loop at fixed base voltage.
    current = nx * np.geomspace(1e-6, 3e-3, 801)
    voltages = []
    bases = []
    for c, b in zip(ic, ib):
        if not np.isfinite([c, b]).all() or np.any(np.diff(c) <= 0):
            raise ValueError(f"Check grid {tag} {c[0]} {c[-1]}")
        voltages.append(np.interp(current, c, BIAS))
        bases.append(np.interp(current, c, b))
    voltage, base = map(np.array, (voltages, bases))
    residual = RISES[:, None] - rth * (current * vce + voltage * base)
    if np.any(np.diff(residual, axis=0) <= 0) or residual[0].max() > 0 or residual[-1].min() < 0:
        raise ValueError("Thermal solution unbracketed")
    # Only the two temperature rows around a root participate in interpolation.
    # At high temperatures the lowest simulated bias can exceed 1 uA per finger.
    upper = np.argmax(residual >= 0, axis=0)
    for row in [upper - 1, upper]:
        if np.any(ic[row, 0] > current) or np.any(ic[row, -1] < current):
            raise ValueError(f"Current outside the thermal bracket for {tag}")

    def at_zero(matrix):
        return np.array([np.interp(0, r, x) for r, x in zip(residual.T, matrix.T)])

    v, b, rise = map(at_zero, (voltage, base, np.broadcast_to(RISES[:, None], voltage.shape)))
    if np.any(np.diff(v) <= 0):
        raise ValueError("Multiple operating points")
    with (ROOT / (tag + ".csv")).open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["Ic_A", "Vbe_V", "Ib_A", "rise_K"])
        writer.writerows(zip(current, v, b, rise))
    return current, v


def compare(tag, current, v):
    errors = []
    for mode in ("v", "i"):
        root = ROOT if mode == "i" and tag.startswith(("npn13G2l_", "npn13G2v_")) else VD
        raw = read_raw((root / "ng" / f"{tag}_{mode}.raw").read_bytes())
        ref = -raw["i(vc)"]
        bias = raw["v(b)"]
        if not np.isfinite([ref, bias]).all() or np.any(np.diff(ref) <= 0):
            raise ValueError(tag)
        sel = (ref >= current[0]) & (ref <= current[-1])
        if mode == "v":
            sel &= (bias >= v[0]) & (bias <= v[-1])
            err = abs(np.interp(bias[sel], v, current) / ref[sel] - 1)
        else:
            err = abs(np.interp(ref[sel], current, v) - bias[sel])
        errors.append((len(err), max(err)))
    return errors


if __name__ == "__main__":
    rows = []
    for dev, nx in DEVICES:
        for temp, vce in CASES:
            tag = f"{dev}_nx{nx}_T{temp}_V{vce:g}"
            if "--cached" not in sys.argv:
                capture(dev, nx, temp, vce, tag)
            if "--capture" in sys.argv:
                print(tag, flush=True)
                continue
            (nv, di), (ni, dv) = compare(tag, *solve(dev, nx, temp, vce, tag))
            print(tag, nv, di, ni, dv, flush=True)
            rows.append(f"| [{tag}]({tag}.csv) | {nv} | {100*di:.4g} | {ni} | {1e3*dv:.4g} |")
    if rows:
        write(
            ROOT / "report.md",
            [
                "# HBT DC thermal balance",
                "",
                "LTspice isothermal VBIC sweeps at 2 K intervals from 0 to 80 K rise. At each collector current",
                "the solver finds the rise equal to Rth times (Vce * Ic + Vbe * Ib). The substrate and emitter are grounded.",
                "G2l and G2v use 1 to 10 uA base drive because the longer G2l reference sweep aborted at 21 uA.",
                "CSV curves cover 1 uA to 3 mA per finger. Comparisons use ngspice selft=1 at TT in the overlapping range.",
                "Voltage drive checks Ic at fixed Vbe. Current drive checks Vbe at the reference Ic, not fixed Ib.",
                "Targets are 3% and 0.5 mV. This offline steady-state calculation excludes transient thermal response.",
                "",
                "| Case | Voltage points | Worst Ic error (%) | Current points | Worst Vbe error (mV) |",
                "| --- | ---: | ---: | ---: | ---: |",
                *rows,
            ],
        )
