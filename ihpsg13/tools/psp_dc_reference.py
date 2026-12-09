"""Small direct-DC PSP references for checking the compiled model (all four MOSFETs).

Each case is a nested DC sweep (gate inner, drain outer) at a fixed source-bulk
bias and temperature. Stored in device-polarity coordinates under
validation/mos/reference/<device>/dc_check.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from common import MOS_SECTION, OUT, PDK_COMMIT
from reference_mos import DEVICES
from sim import ng_lib, read_raw, run_ngspice

REF = OUT / "validation" / "mos" / "reference"


def cases(device):
    _, supply, lmin, wmin = DEVICES[device]
    geoms = [(lmin, wmin, 1), (lmin, 10.0, 4), (1.0, 1.0, 1), (10.0, 10.0, 2)]
    return [dict(l=l, w=w, ng=ng, vsb=vsb, temp=t) for (l, w, ng) in geoms
            for vsb, t in ((0.0, 27), (0.6, 27), (0.0, -40), (0.0, 125))]


def capture(device):
    polarity, supply, _, _ = DEVICES[device]
    model_file = "cornerMOSlv.lib" if "_lv_" in device else "cornerMOShv.lib"
    vg = np.round(np.arange(0, supply + 1e-9, supply / 30), 9)
    vd = np.round(np.arange(-0.2, supply + 1e-9, supply / 10), 9)
    results = []
    for k, c in enumerate(cases(device)):
        p = polarity
        deck = "\n".join([
            f"* {device} DC check {k}", *ng_lib({model_file: MOS_SECTION["tt"]}), f".temp {c['temp']}",
            ".options reltol=1e-7 abstol=1e-16 vntol=1e-9 itl1=500 itl2=200",
            "VG g 0 0", "VD d 0 0", f"VB b 0 {-p * c['vsb']:.9g}",
            f"X1 d g 0 b {device} l={c['l']:.9g}u w={c['w']:.9g}u ng={c['ng']} mm_ok=0",
            f".dc VG 0 {p * supply:.9g} {p * supply / 30:.9g} VD {p * -0.2:.9g} {p * supply:.9g} {p * supply / 10:.9g}",
            ".save i(vd)", ".end", ""])
        folder, name = REF / device / "dc_check", f"case{k:02d}"
        if (folder / f"{name}.raw").exists() and (folder / f"{name}.cir").read_text() == deck:
            raw = read_raw((folder / f"{name}.raw").read_bytes())
        else:
            raw = run_ngspice(deck, folder, name, timeout=1500)
        i = -p * raw["i(vd)"].reshape(len(vd), len(vg))
        results.append({**c, "id_a": i.tolist()})
        print(device, k, c, flush=True)
    return {"device": device, "pdk_commit": PDK_COMMIT, "corner": "tt", "vgs_v": vg.tolist(), "vds_v": vd.tolist(),
            "cases": results}


if __name__ == "__main__":
    for device in sys.argv[1:] or list(DEVICES):
        data = capture(device)
        (REF / device / "dc_check.json").write_text(json.dumps(data) + "\n", encoding="ascii")
