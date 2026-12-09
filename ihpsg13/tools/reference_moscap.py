"""Capture PSP gate capacitance and leakage for the two SG13G2 MOS capacitors."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import sys

import numpy as np

from common import OUT, PDK_COMMIT
from sim import ng_lib, read_raw, run_ngspice

REFERENCE = OUT / "validation" / "moscap" / "reference"
DEVICES = ("sg13_moscap_n", "sg13_moscap_p")
LIMITS = ((1.0, 30.0), (1.0, 30.0))  # Length and width in micrometers, SG13G2 PCells.
VOLTAGE = np.linspace(-1.5, 1.5, 241)
SLEW = 2e6  # V/s. Gate series resistance has negligible effect at this slew rate.


def sample(temp: float, layout: int, lengths: np.ndarray, widths: np.ndarray, tag: str, resume=False) -> tuple:
    lines = ["* MOSCAP PSP reference", *ng_lib({"cornerMOSCAP.lib": "moscap_tt"}),
             f".temp {temp:g}", ".options reltol=1e-6 abstol=1e-16 vntol=1e-8 itl1=200 itl2=100", ".save v(in)"]
    current, leakage = [], []
    for device_index, device in enumerate(DEVICES):
        for li, length in enumerate(lengths):
            for wi, width in enumerate(widths):
                name = f"{device_index}_{li}_{wi}"
                branch = f"i(eg{name})"
                gate_current = f"@n.x{name}.n{device}[ige]"
                lines += [f"EG{name} g{name} 0 in 0 1", f"X{name} g{name} 0 {device} l={length:.10g}u w={width:.10g}u "
                          f"pre_layout={layout} mm_ok=0", f".save {branch} {gate_current}"]
                current.append(branch)
                leakage.append((f"i({gate_current})", 1 if device_index == 0 else -1))
    name = f"{tag}_p{layout}_T{temp:g}"
    # Two opposite ramps separate dQ/dV and DC current. Start at zero bias to
    # avoid imposing the voltage excursion on the initial operating-point solve.
    duration = 3.3 / SLEW
    tran = lines + [".options method=gear", f"Vin in 0 PWL(0 0 {duration / 2:.9g} -1.65 "
                    f"{duration * 1.5:.9g} 1.65 {duration * 2.5:.9g} -1.65)",
                    f".tran {0.003 / SLEW:.9g} {duration * 2.5:.9g} 0 {0.003 / SLEW:.9g}", ".end", ""]
    text = "\n".join(tran)
    raw_path = REFERENCE / f"{name}_ramps.raw"
    deck_path = raw_path.with_suffix(".cir")
    ramp = None
    if resume and raw_path.exists() and deck_path.exists() and deck_path.read_text() == text:
        try:
            ramp = read_raw(raw_path.read_bytes())
        except ValueError:
            pass  # A truncated transfer is replaced by a fresh simulation.
    if ramp is None:
        ramp = run_ngspice(text, REFERENCE, f"{name}_ramps")
    t = ramp["time"]
    up = (t >= duration / 2) & (t <= duration * 1.5)
    down = t >= duration * 1.5
    ramps, gate_currents = [], []
    for sel, step in ((up, 1), (down, -1)):
        r_v = ramp["v(in)"][sel][::step]
        if not len(r_v) or r_v[0] > VOLTAGE[0] or r_v[-1] < VOLTAGE[-1]:
            raise ValueError(f"Incomplete MOSCAP transient sweep at {temp:g} C, pre_layout={layout}")
        ramps.append(np.array([-np.interp(VOLTAGE, r_v, ramp[key][sel][::step]) for key in current]))
        gate_currents.append(np.array([sign * np.interp(VOLTAGE, r_v, ramp[key][sel][::step])
                                       for key, sign in leakage]))
    shape = (len(DEVICES), len(lengths), len(widths), len(VOLTAGE))
    cgg = ((ramps[0] - ramps[1]) / (2 * SLEW)).reshape(shape)
    # PSP exposes electrical tunnelling current in device-polarity coordinates.
    # This avoids subtracting large displacement currents to recover tiny leakage.
    ig = ((gate_currents[0] + gate_currents[1]) / 2).reshape(shape)
    ig[..., len(VOLTAGE) // 2] = 0  # With gate and body tied, DC tunnelling current is zero.
    if not np.isfinite(ig).all() or not np.all(cgg > 0):
        raise ValueError(f"Incomplete or invalid MOSCAP reference at {temp:g} C, pre_layout={layout}")
    return cgg, ig


def main(resume=False) -> None:
    for tag, axis, temps in (("train", np.cos(np.linspace(np.pi, 0, 9)), (-40, 0, 40, 85, 125)),
                            ("holdout", np.cos(np.linspace(np.pi * 0.95, np.pi * 0.05, 8)), (-25, 27, 65, 105))):
        lengths, widths = (np.exp(np.interp(axis, (-1, 1), np.log(bounds))) for bounds in LIMITS)
        cgg = np.empty((2, len(temps), len(DEVICES), len(axis), len(axis), len(VOLTAGE)))
        ig = np.empty_like(cgg)
        with ThreadPoolExecutor(max_workers=3) as executor:
            batches = []
            for layout in (0, 1):
                for index, temp in enumerate(temps):
                    for lo in range(0, len(lengths), 3):
                        hi = min(len(lengths), lo + 3)
                        job = executor.submit(sample, temp, layout, lengths[lo:hi], widths, f"{tag}_l{lo}", resume)
                        batches.append((layout, index, lo, hi, job))
            for layout, index, lo, hi, job in batches:
                cgg[layout, index, :, lo:hi], ig[layout, index, :, lo:hi] = job.result()
                if hi == len(lengths):
                    print(f"{tag} pre_layout={layout} {temps[index]:g} C", flush=True)
        np.savez_compressed(REFERENCE / f"{tag}.npz", pdk_commit=PDK_COMMIT, cgg=cgg, ig=ig,
                            lengths=lengths, widths=widths, temperatures=temps, voltage=VOLTAGE)


if __name__ == "__main__":
    main(resume="--resume" in sys.argv[1:])
