"""Run the emitted PSP subckts in LTspice and compare with the ngspice PSP references."""
from __future__ import annotations

import json
import re
import sys
import time

import numpy as np

from common import OUT, write
from convert_psp import subckt
from sim import read_log, run_ltspice

FOLDER = OUT / "validation" / "mos" / "psp_lt"
REF = OUT / "validation" / "mos" / "reference"


def sweep_deck(device, lib, geoms, vds, supply, polarity, temp=27):
    lines = [f"* {device} PSP LTspice check", f".include {lib.name}", f".temp {temp}",
             ".options reltol=1e-6 abstol=1e-15 vntol=1e-8 gmin=1e-12", "VG g 0 0"]
    for i, (l, w, ng) in enumerate(geoms):
        for j, vd in enumerate(vds):
            lines += [f"VD{i}_{j} d{i}_{j} 0 {polarity * vd:.9g}",
                      f"X{i}_{j} d{i}_{j} g 0 0 {device} l={l:.9g}u w={w:.9g}u ng={ng}"]
    lines += [f".dc VG 0 {polarity * supply:.9g} {polarity * 0.01:.9g}", ".end", ""]
    return "\n".join(lines)


def main(device="sg13_lv_nmos", count=None):
    polarity = 1 if device.endswith("nmos") else -1
    lib = write(FOLDER / f"{device}_tt.lib", subckt(device))
    name = "tt_T27" if (REF / device / "tt_T27.json").exists() else "tt_T27_ramp"
    ref = json.loads((REF / device / f"{name}.json").read_text())
    idx = list(range(len(ref["geometry_um"])))
    if count:
        idx = idx[::max(1, len(idx) // int(count))][:int(count)]
    vg = np.asarray(ref["vgs_v"])
    supply = vg[-1]
    worst, rows = 0.0, []
    elapsed = 0.0
    for start in range(0, len(idx), 16):
        batch = idx[start:start + 16]
        geoms = [ref["geometry_um"][i] for i in batch]
        deck = sweep_deck(device, lib, geoms, ref["vds_v"], supply, polarity)
        t0 = time.time()
        raw = run_ltspice(deck, FOLDER, f"{device}_sweep{start:03d}")
        elapsed += time.time() - t0
        x = polarity * raw["v(g)"]
        for k, i in enumerate(batch):
            for j in range(len(ref["vds_v"])):
                ours = np.interp(vg, x, -polarity * raw[f"i(vd{k}_{j})"])
                iref = np.asarray(ref["id_a"][i][j])
                on = iref > max(1e-10, 0.05 * iref.max())
                rel = np.abs(ours[on] / iref[on] - 1)
                worst = max(worst, rel.max())
                rows.append((*ref["geometry_um"][i], ref["vds_v"][j], rel.max()))
    log = read_log(FOLDER / f"{device}_sweep000.log")
    print(f"{device} vs {name}: {len(idx)} geometries, worst on-state |rel| {worst:.3e}; LTspice {elapsed:.1f} s")
    for r in sorted(rows, key=lambda r: -r[-1])[:5]:
        print("  L=%g W=%g ng=%d Vds=%g  %.2e" % r)
    print(re.findall(r"Total elapsed time:.*", log))


if __name__ == "__main__":
    main(*sys.argv[1:])
