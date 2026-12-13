"""Capture expanded PSP Id–Vgs and Id–Vds reference sweeps for all four MOSFETs.

Includes:
- Multiple drain biases for transfer curves
- Body bias variations
- Output sweeps (Id–Vds at multiple Vgs)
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

# Expanded bias conditions
VGS_SWEEP_LV = np.linspace(0, 1.5, 151)   # 0 to 1.5V in 10mV steps
VGS_SWEEP_HV = np.linspace(0, 3.3, 166)   # 0 to 3.3V in 20mV steps
VDS_TRANSFER = {
    "sg13_lv_nmos": [0.05, 0.1, 0.2, 0.5, 1.0, 1.5],
    "sg13_lv_pmos": [0.05, 0.1, 0.2, 0.5, 1.0, 1.5],
    "sg13_hv_nmos": [0.05, 0.1, 0.3, 0.5, 1.0, 2.0, 3.3],
    "sg13_hv_pmos": [0.05, 0.1, 0.3, 0.5, 1.0, 2.0, 3.3],
}
VBS_VALUES = {
    "sg13_lv_nmos": [0.0, 0.3, 0.6, 1.2],
    "sg13_lv_pmos": [0.0, 0.3, 0.6, 1.2],
    "sg13_hv_nmos": [0.0, 0.5, 1.0, 2.0, 3.3],
    "sg13_hv_pmos": [0.0, 0.5, 1.0, 2.0, 3.3],
}
VGS_OUTPUT = {
    "sg13_lv_nmos": [0.3, 0.5, 0.7, 0.9, 1.1, 1.3, 1.5],
    "sg13_lv_pmos": [0.3, 0.5, 0.7, 0.9, 1.1, 1.3, 1.5],
    "sg13_hv_nmos": [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.3],
    "sg13_hv_pmos": [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.3],
}
VDS_OUTPUT = {
    "sg13_lv_nmos": np.linspace(0, 1.5, 31),
    "sg13_lv_pmos": np.linspace(0, 1.5, 31),
    "sg13_hv_nmos": np.linspace(0, 3.3, 34),
    "sg13_hv_pmos": np.linspace(0, 3.3, 34),
}


def geometry_grid(lmin: float, wmin: float) -> list[tuple[float, float, int]]:
    lengths = sorted(set(np.geomspace(lmin, 10, 7).tolist()) | {2 * lmin, 1.0})
    widths = sorted(set(np.geomspace(wmin, 10, 6).tolist()) | {1.0})
    return [(l, w, ng) for l in lengths for w in widths for ng in (1, 2, 8) if w / ng >= wmin]


def capture_transfer(device: str, corner: str, temperature: int, ramp: bool = True) -> dict:
    """Transfer curves (Id–Vgs) at multiple Vds and Vbs."""
    polarity, supply, lmin, wmin = DEVICES[device]
    geometry = geometry_grid(lmin, wmin)
    vds_list = VDS_TRANSFER[device]
    vbs_list = VBS_VALUES[device]
    model_file = "cornerMOSlv.lib" if "_lv_" in device else "cornerMOShv.lib"
    gate = VGS_SWEEP_LV if "_lv_" in device else VGS_SWEEP_HV

    begin = [
        f"* {device} transfer reference",
        *ng_lib({model_file: MOS_SECTION[corner]}),
        f".temp {temperature}",
        ".options reltol=1e-6 abstol=1e-15 vntol=1e-8 itl1=300 itl2=150",
        ".save v(g)"
    ]

    if ramp:
        peak = polarity * (supply + 0.03)
        edge = -0.03 * polarity
        begin.append(f"Vgate g 0 PWL(0 0 0.4u 0 0.5u {edge:.8g} 10.5u {peak:.8g} 20.5u {edge:.8g})")
        end = [".tran 10n 20.5u 0 10n", ".end", ""]
        method = "ramp"
    else:
        begin.append("Vgate g 0 0")
        end = [f".dc Vgate 0 {polarity * supply:.8g} {polarity * 0.01:.8g}", ".end", ""]
        method = "dc"

    current = {vbs: {vds: [] for vds in vds_list} for vbs in vbs_list}

    for start in range(0, len(geometry), 16):
        batch = geometry[start:start + 16]
        lines = begin.copy()
        for index, (length, width, fingers) in enumerate(batch):
            for vbs in vbs_list:
                for vds in vds_list:
                    suffix = f"{index}_{vbs}_{vds}"
                    bias_source = f"PWL(0 0 0.3u {polarity * vds:.8g})" if ramp else f"{polarity * vds:.8g}"
                    lines.extend((
                        f"VD{suffix} d{suffix} 0 {bias_source}",
                        f"VB{suffix} b{suffix} 0 {polarity * vbs:.8g}",
                        f"X{suffix} d{suffix} g b{suffix} 0 {device} l={length:.9g}u w={width:.9g}u ng={fingers} mm_ok=0",
                        f".save i(vd{suffix})"
                    ))
        raw = run_ngspice("\n".join(lines + end), REFERENCE / device,
                          f"{corner}_T{temperature}_transfer_{start:03d}", timeout=180)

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

        for index in range(len(batch)):
            for vbs in vbs_list:
                for vds in vds_list:
                    suffix = f"{index}_{vbs}_{vds}"
                    current[vbs][vds].append(-polarity * branch(f"i(vd{suffix})"))

    for vbs in vbs_list:
        for vds in vds_list:
            current[vbs][vds] = np.array(current[vbs][vds]).tolist()

    return {
        "geometry_um": geometry,
        "vgs_v": gate.tolist(),
        "vds_v": vds_list,
        "vbs_v": vbs_list,
        "id_a": current,
        "method": method,
        "type": "transfer"
    }


def capture_output(device: str, corner: str, temperature: int) -> dict:
    """Output curves (Id–Vds) at multiple Vgs and Vbs."""
    polarity, supply, lmin, wmin = DEVICES[device]
    geometry = geometry_grid(lmin, wmin)
    vgs_list = VGS_OUTPUT[device]
    vbs_list = VBS_VALUES[device]
    vds_sweep = VDS_OUTPUT[device]
    model_file = "cornerMOSlv.lib" if "_lv_" in device else "cornerMOShv.lib"

    begin = [
        f"* {device} output reference",
        *ng_lib({model_file: MOS_SECTION[corner]}),
        f".temp {temperature}",
        ".options reltol=1e-6 abstol=1e-15 vntol=1e-8 itl1=300 itl2=150",
    ]

    current = {vbs: {vgs: [] for vgs in vgs_list} for vbs in vbs_list}

    for start in range(0, len(geometry), 16):
        batch = geometry[start:start + 16]
        lines = begin.copy()
        sweep_suffix = None
        for index, (length, width, fingers) in enumerate(batch):
            for vbs in vbs_list:
                for vgs in vgs_list:
                    suffix = f"{index}_{vbs}_{vgs}"
                    if sweep_suffix is None:
                        sweep_suffix = suffix
                    lines.extend((
                        f"VG{suffix} g{suffix} 0 {polarity * vgs:.8g}",
                        f"VB{suffix} b{suffix} 0 {polarity * vbs:.8g}",
                        f"VD{suffix} d{suffix} 0 0",
                        f"X{suffix} d{suffix} g{suffix} b{suffix} 0 {device} l={length:.9g}u w={width:.9g}u ng={fingers} mm_ok=0",
                        f".save i(vd{suffix})"
                    ))
        end = [f".dc VD{sweep_suffix} 0 {polarity * supply:.8g} {polarity * (vds_sweep[1] - vds_sweep[0]):.8g}", ".end", ""]
        raw = run_ngspice("\n".join(lines + end), REFERENCE / device,
                          f"{corner}_T{temperature}_output_{start:03d}", timeout=180)

        for index in range(len(batch)):
            for vbs in vbs_list:
                for vgs in vgs_list:
                    suffix = f"{index}_{vbs}_{vgs}"
                    key = f"i(vd{suffix})"
                    if key in raw:
                        current[vbs][vgs].append([-polarity * x for x in raw[key]])
                    else:
                        current[vbs][vgs].append([0.0] * len(vds_sweep))

    for vbs in vbs_list:
        for vgs in vgs_list:
            current[vbs][vgs] = np.array(current[vbs][vgs]).tolist()

    return {
        "geometry_um": geometry,
        "vgs_v": vgs_list,
        "vds_v": vds_sweep.tolist(),
        "vbs_v": vbs_list,
        "id_a": current,
        "method": "dc",
        "type": "output"
    }


def main(devices: list[str], quick: bool, ramp: bool, include_output: bool) -> None:
    for device in devices:
        for corner in (("tt",) if quick else CORNERS):
            for temperature in ((27,) if quick else TEMPERATURES):
                # Transfer curves
                transfer = capture_transfer(device, corner, temperature, ramp)
                transfer.update(pdk_commit=PDK_COMMIT, device=device, corner=corner, temperature_c=temperature)
                suffix = "_ramp" if ramp else ""
                path = REFERENCE / device / f"{corner}_T{temperature}{suffix}_transfer.json"
                path.write_text(json.dumps(transfer, separators=(",", ":"), allow_nan=False) + "\n", encoding="ascii")
                print(f"{device} {corner} {temperature} C transfer: {len(transfer['geometry_um'])} geometries", flush=True)

                if include_output:
                    output = capture_output(device, corner, temperature)
                    output.update(pdk_commit=PDK_COMMIT, device=device, corner=corner, temperature_c=temperature)
                    path = REFERENCE / device / f"{corner}_T{temperature}_output.json"
                    path.write_text(json.dumps(output, separators=(",", ":"), allow_nan=False) + "\n", encoding="ascii")
                    print(f"{device} {corner} {temperature} C output: {len(output['geometry_um'])} geometries", flush=True)


if __name__ == "__main__":
    requested = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    main(
        requested or list(DEVICES),
        "--quick" in sys.argv[1:],
        "--ramp" in sys.argv[1:],
        "--output" in sys.argv[1:]
    )