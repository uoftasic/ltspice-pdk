"""Geometry-grid HiSIM-HV fits: one process per width column, lengths fitted long to short.

Each geometry starts from (and is regularized toward) its longer neighbour's card, so parameters
vary smoothly and can be interpolated in log(L), log(W) inside the LTspice subckt.

    python fit_hisim_geo.py <device> <w_um> <start_card.json>
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np

from fit_hisim import FITS, SPACE, Dataset, Fitter
from reference_mos import DEVICES

GRID_L = {"lv": [10.0, 5.0, 2.0, 1.0, 0.7, 0.5, 0.35, 0.25, 0.18, 0.13],
          "hv": [10.0, 5.0, 2.0, 1.0, 0.8, 0.6, 0.45, 0.4]}
GRID_W = {"lv": [10.0, 3.0, 1.0, 0.3, 0.15], "hv": [10.0, 3.0, 1.0, 0.3]}

DC_NAMES = ["tox", "qme1", "qme2", "qme3", "pgd1", "pgd2", "pgd3", "vfbc", "nsubc", "nsubp", "muecb0", "muecb1",
            "mueph0", "mueph1", "muesr0", "muesr1", "ndep", "ninv", "vmax", "vover", "voverp", "clm1", "clm2",
            "clm3", "xld", "xwd", "bb", "scp1", "sc1", "parl2", "rs", "rd"]
CV_NAMES = ["cgso", "cgdo", "cgbo", "cj", "mj", "pb", "cjsw", "mjsw", "pbsw", "cjswg", "mjswg", "pbswg",
            "clm5", "clm6", "qdftvd"]
T_NAMES = ["muetmp", "vmaxt1", "vmaxt2", "bgtmp1", "bgtmp2"]
SPACE.setdefault("vmaxt2", (-0.5, 0.5, False))
SPACE.setdefault("bgtmp1", (5e-5, 1e-4, False))
SPACE.setdefault("bgtmp2", (-1e-6, 1e-6, False))


def datasets(device: str, l_um: float, w_um: float):
    _, sup, _, _ = DEVICES[device]
    L, W = l_um * 1e-6, w_um * 1e-6
    vg = np.round(np.linspace(0, sup, 31), 6)
    vd = np.round(np.array([0.05, 0.2 * sup, 0.53 * sup, sup]), 6)
    vb = np.round(np.array([0.0, -0.27 * sup, -0.53 * sup]), 6)
    dc = [Dataset("dc", L, W, 1, 27, vg, vd, vb),
          Dataset("dc", L, W, 1, -40, vg[::2], vd[[0, 3]], vb[:1]),
          Dataset("dc", L, W, 1, 125, vg[::2], vd[[0, 3]], vb[:1]),
          Dataset("gds", L, W, 1, 27, np.round(np.linspace(sup / 3, sup, 5), 6),
                  np.round(np.linspace(0.05, sup, 20), 6), vb[:1])]
    cv = [Dataset("cv", L, W, 1, 27, np.round(np.linspace(-0.33 * sup, sup, 17), 6),
                  np.round(np.array([0.0, 0.27 * sup, sup]), 6), vb[[0, 2]])]
    return dc, cv


def fit_geometry(f: Fitter, card: dict, prior: dict, l_um: float, w_um: float, log):
    dc, cv = datasets(f.device, l_um, w_um)
    t = time.time()
    card = f.fit(card, DC_NAMES, dc[:1], max_nfev=60, prior=prior, prior_weight=0.05)
    log(f"  dc      {f.score(card, dc[:1])} {time.time() - t:.0f}s")
    names = DC_NAMES + CV_NAMES + T_NAMES
    for rnd in range(2):
        card = f.fit(card, names, dc + cv, max_nfev=40, prior=prior, prior_weight=0.05)
        log(f"  joint{rnd}  {f.score(card, dc + cv)} {time.time() - t:.0f}s")
    return card, {"dc27": f.score(card, dc[:1]), "dc_cold": f.score(card, dc[1:2]),
                  "dc_hot": f.score(card, dc[2:3]), "gds": f.score(card, dc[3:]), "cv": f.score(card, cv)}


def main(device: str, w_um: float, start: str):
    kind = "lv" if "_lv_" in device else "hv"
    out = FITS / device
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / f"w{w_um:g}.log", "a", buffering=1)

    def log(msg):
        logf.write(msg + "\n")

    f = Fitter(device)
    card = json.loads(open(start).read())
    card["xqy"] = 0.0
    lmin = DEVICES[device][2]
    for l_um in [x for x in GRID_L[kind] if x >= lmin - 1e-9]:
        path = out / f"l{l_um:g}_w{w_um:g}.json"
        if path.exists():
            card = json.loads(path.read_text())["card"]
            continue
        log(f"L={l_um} W={w_um}")
        prior = dict(card)
        card, score = fit_geometry(f, card, prior, l_um, w_um, log)
        path.write_text(json.dumps({"l_um": l_um, "w_um": w_um, "score": score, "card": card}, indent=1))
        log(f"  done {score}")
    f.engine.close()


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]), sys.argv[3])
