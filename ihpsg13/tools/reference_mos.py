"""Capture nominal PSP Id–Vgs reference sweeps for all four MOSFETs.

The sweep includes both a linear and a high-drain-bias curve for each geometry.
Voltages and currents are stored in device-polarity coordinates, in V and A.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from common import CORNERS, MOS_SECTION, OUT, PDK_COMMIT
from sim import ng_lib, run_ngspice

DEVICES = {
    "sg13_lv_nmos": (1, 1.5, 0.13, 0.15),
    "sg13_lv_pmos": (-1, 1.5, 0.13, 0.15),
    "sg13_hv_nmos": (1, 3.3, 0.45, 0.30),
    "sg13_hv_pmos": (-1, 3.3, 0.40, 0.30),
}
TEMPERATURES = (-40, 27, 125)
REFERENCE = OUT / "validation" / "mos" / "reference"


def geometry_grid(lmin: float, wmin: float) -> list[tuple[float, float, int]]:
    lengths = sorted(set(np.geomspace(lmin, 10, 7).tolist()) | {2 * lmin, 1.0})
    widths = sorted(set(np.geomspace(wmin, 10, 6).tolist()) | {1.0})
    return [(l, w, ng) for l in lengths for w in widths for ng in (1, 2, 8) if w / ng >= wmin]


def capture(device: str, corner: str, temperature: int, ramp: bool = False) -> dict:
    polarity, supply, lmin, wmin = DEVICES[device]
    geometry = geometry_grid(lmin, wmin)
    voltage = (0.05, supply)
    model_file = "cornerMOSlv.lib" if "_lv_" in device else "cornerMOShv.lib"
    begin = [f"* {device} reference", *ng_lib({model_file: MOS_SECTION[corner]}), f".temp {temperature}",
             ".options reltol=1e-6 abstol=1e-15 vntol=1e-8 itl1=300 itl2=150", ".save v(g)"]
    if ramp:
        # Start with all terminals at zero. Settle drain bias before sweeping the
        # gate in both directions to cancel the first-order displacement current.
        peak = polarity * (supply + 0.03)
        edge = -0.03 * polarity
        begin.append(f"Vgate g 0 PWL(0 0 0.4u 0 0.5u {edge:.8g} 10.5u {peak:.8g} 20.5u {edge:.8g})")
        end = [".tran 10n 20.5u 0 10n", ".end", ""]
    else:
        begin.append("Vgate g 0 0")
        end = [f".dc Vgate 0 {polarity * supply:.8g} {polarity * 0.01:.8g}", ".end", ""]
    current = []
    gate = np.linspace(0, supply, round(supply / 0.01) + 1)
    for start in range(0, len(geometry), 16):
        batch = geometry[start:start + 16]
        lines = begin.copy()
        for index, (length, width, fingers) in enumerate(batch):
            for bias, drain in enumerate(voltage):
                suffix = f"{index}_{bias}"
                bias_source = f"PWL(0 0 0.3u {polarity * drain:.8g})" if ramp else f"{polarity * drain:.8g}"
                lines.extend((f"VD{suffix} d{suffix} 0 {bias_source}",
                              f"X{suffix} d{suffix} g 0 0 {device} l={length:.9g}u w={width:.9g}u ng={fingers} mm_ok=0",
                              f".save i(vd{suffix})"))
        method = "ramp" if ramp else "dc"
        raw = run_ngspice("\n".join(lines + end), REFERENCE / device, f"{corner}_T{temperature}_{method}_{start:03d}",
                          timeout=120)
        def branch(src):
            if not ramp:
                return raw[src]
            time = raw["time"]
            phases = ((time >= 0.5e-6) & (time < 10.5e-6), time >= 10.5e-6)
            out = []
            for phase, direction in zip(phases, (1, -1), strict=True):
                sweep = polarity * raw["v(g)"][phase][::direction]
                if not len(sweep) or sweep[0] >= gate[0] or sweep[-1] <= gate[-1]:
                    raise ValueError(f"{device} {corner} at {temperature} C returned an incomplete gate ramp")
                out.append(np.interp(gate, sweep, raw[src][phase][::direction]))
            return (out[0] + out[1]) / 2

        if not ramp and (len(raw["v(g)"]) != len(gate) or not np.allclose(polarity * raw["v(g)"], gate, rtol=0, atol=1e-8)):
            raise ValueError(f"{device} {corner} at {temperature} C returned an incomplete DC sweep")
        current.extend([[-polarity * branch(f"i(vd{i}_{bias})") for bias in range(len(voltage))] for i in range(len(batch))])
    current = np.array(current)
    return {"geometry_um": geometry, "vgs_v": gate.tolist(), "vds_v": voltage, "id_a": current.tolist(), "method": method}


def main(devices: list[str], quick: bool, ramp: bool) -> None:
    for device in devices:
        for corner in (("tt",) if quick else CORNERS):
            for temperature in ((27,) if quick else TEMPERATURES):
                reference = capture(device, corner, temperature, ramp)
                reference.update(pdk_commit=PDK_COMMIT, device=device, corner=corner, temperature_c=temperature)
                suffix = "_ramp" if ramp else ""
                path = REFERENCE / device / f"{corner}_T{temperature}{suffix}.json"
                path.write_text(json.dumps(reference, separators=(",", ":"), allow_nan=False) + "\n", encoding="ascii")
                print(f"{device} {corner} {temperature} C: {len(reference['geometry_um'])} geometries", flush=True)


if __name__ == "__main__":
    requested = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    main(requested or list(DEVICES), "--quick" in sys.argv[1:], "--ramp" in sys.argv[1:])
