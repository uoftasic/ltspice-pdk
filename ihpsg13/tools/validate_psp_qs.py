"""Check the actual sectioned QS library against saved PSP transfer sweeps."""
import json

import numpy as np

from build_psp import LIB
from common import OUT, write
from reference_mos import DEVICES, REFERENCE
from sim import run_ltspice

FOLDER = OUT / "validation" / "mos" / "qs"


def check(device, geometry):
    sign, supply, _, _ = DEVICES[device]
    path = REFERENCE / device / "tt_T27_ramp.json"
    ref = json.loads(path.read_text())
    idx = ref["geometry_um"].index(list(geometry))
    length, width, fingers = geometry
    name = f"{device}_{length:g}_{width:g}_{fingers}"
    deck = f"""* PSP QS reference check
.lib "{LIB}" tt
.temp 27
.options reltol=1e-6 abstol=1e-15 vntol=1e-8
VG g 0 0
VD d 0 0
X1 d g 0 0 {device} l={length}u w={width}u ng={fingers}
.dc VG 0 {sign*supply} {sign*0.01} VD {sign*0.05} {sign*supply} {sign*(supply-0.05):g}
.end
"""
    raw = run_ltspice(deck, FOLDER, name)
    gate = np.asarray(ref["vgs_v"])
    rows = []
    for vd in (0.05, supply):
        sel = np.isclose(sign * raw["v(d)"], vd)
        x = sign * raw["v(g)"][sel]
        y = -sign * raw["i(vd)"][sel]
        if len(x) != round(supply / 0.01) + 1 or not np.allclose(x, np.arange(len(x)) * 0.01):
            raise ValueError(f"Incomplete sweep for {name} at {vd} V")
        target = np.asarray(ref["id_a"][idx][ref["vds_v"].index(vd)])
        if not np.isfinite(y).all() or not np.isfinite(target).all() or target.max() <= 0:
            raise ValueError(f"Invalid current for {name}")
        on = target > max(1e-10, 0.05 * target.max())
        error = np.abs(np.interp(gate, x, y) - target)
        rows.append((device, length, width, fingers, vd, on.sum(),
                     100 * (error[on] / target[on]).max(), 100 * error.max() / target.max()))
    print(name, rows, flush=True)
    return rows


def check_inverter():
    # A completed LTspice sweep can still contain NaNs near the transition.
    deck = (OUT / "examples" / "mos_qs_inverter.cir").read_text()
    deck = deck.replace(r"..\ihp_sg13g2_mos_qs.lib", f'"{LIB}"')
    raw = run_ltspice(deck, FOLDER, "inverter_fine")
    x, y = raw["v(in)"], raw["v(out)"]
    if (len(x) != 3001 or not np.allclose(x, np.linspace(0, 1.5, 3001))
            or not np.isfinite(y).all() or y[0] < 1.49 or y[-1] > 0.01
            or np.any(np.diff(y) > 1e-6)):
        raise ValueError("Invalid inverter transfer curve")
    return np.interp(0, (y - x)[::-1], x[::-1])


if __name__ == "__main__":
    results = []
    for device, (_, _, lmin, wmin) in DEVICES.items():
        for geometry in [(1, 1, 1), (lmin, wmin, 1)]:
            results.extend(check(device, geometry))
    crossing = check_inverter()
    write(FOLDER / "report.md", [
        "# Experimental PSP library in LTspice",
        "",
        "TT, 27 C, bulk tied to source. Absolute voltages. Reference is the saved",
        "ngspice PSP up/down gate ramp. LTspice DC step is 10 mV. On-state means",
        "Id above 5% of the reference peak per curve (floor 100 pA). FS uses that",
        "peak and includes all gate points. This is a DC screen only.",
        "",
        "| Device | L (um) | W (um) | ng | Vds (V) | On points | Max on (%) | Max FS (%) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        *["| %s | %g | %g | %d | %g | %d | %.6g | %.6g |" % row for row in results],
        "",
        f"The LV inverter passed the 3,001-point finite and monotonic sweep check. Vin = Vout at {crossing:.6f} V.",
    ])
    if any(row[-2] > 3 for row in results):
        raise SystemExit("On-current screen failed")
