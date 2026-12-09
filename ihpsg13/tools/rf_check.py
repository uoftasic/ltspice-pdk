"""Common-source two-port Y-parameters: PDK PSP in ngspice versus the HiSIM-HV subckt in LTspice.

Each bias point gets two device copies, one with the AC source on the gate and one on the drain;
bulk and source are AC ground. Y[i, j] = current into terminal i (D, G) per volt on terminal j.
"""
from __future__ import annotations

import numpy as np

from common import MOS_SECTION, OUT
from sim import ng_lib, run_ltspice, run_ngspice

FOLDER = OUT / "validation" / "mos" / "rf"


def deck_body(device, l_um, w_um, ng, biases, polarity, fstart=1e8, fstop=1e11, per_decade=10, extra=""):
    lines, tags = [], []
    for n, (vg, vd, vb) in enumerate(biases):
        for k in range(2):           # 0: AC on drain, 1: AC on gate
            t = f"{n}_{k}"
            lines += [f"VD{t} d{t} 0 dc {polarity * vd:.9g}{' ac 1' if k == 0 else ''}",
                      f"VG{t} g{t} 0 dc {polarity * vg:.9g}{' ac 1' if k == 1 else ''}",
                      f"VB{t} b{t} 0 dc {polarity * vb:.9g}", f"VS{t} s{t} 0 dc 0",
                      f"X{t} d{t} g{t} s{t} b{t} {device} l={l_um:.9g}u w={w_um:.9g}u ng={ng}{extra}"]
            tags.append(t)
    lines.append(f".ac dec {per_decade} {fstart:.6g} {fstop:.6g}")
    return lines, tags


def y_from(res, biases):
    freq = np.real(res["frequency"])
    Y = np.zeros((len(biases), len(freq), 2, 2), complex)
    for n in range(len(biases)):
        for j, k in ((0, 0), (1, 1)):        # column j driven by copy k
            t = f"{n}_{k}"
            Y[n, :, 0, j] = -res[f"i(vd{t})"]
            Y[n, :, 1, j] = -res[f"i(vg{t})"]
    return freq, Y


def psp_y(device, l_um, w_um, ng, biases, polarity, temp=27, **kw):
    model_file = "cornerMOSlv.lib" if "_lv_" in device else "cornerMOShv.lib"
    body, tags = deck_body(device, l_um, w_um, ng, biases, polarity, **kw)
    deck = [f"* {device} Y reference", *ng_lib({model_file: MOS_SECTION["tt"]}), f".temp {temp}",
            ".options reltol=1e-7 abstol=1e-16", *body, *[f".save i(vd{t}) i(vg{t})" for t in tags], ".end", ""]
    res = run_ngspice("\n".join(deck), FOLDER, f"psp_{device}_{l_um}_{w_um}_{ng}")
    return y_from(res, biases)


def lt_y(device, include, l_um, w_um, ng, biases, polarity, temp=27, **kw):
    body, tags = deck_body(device, l_um, w_um, ng, biases, polarity, **kw)
    deck = [f"* {device} Y LTspice", f".include {include}", f".temp {temp}", *body,
            *[f".save i(vd{t}) i(vg{t})" for t in tags], ".end", ""]
    res = run_ltspice("\n".join(deck), FOLDER, f"lt_{device}_{l_um}_{w_um}_{ng}")
    return y_from(res, biases)


def metrics(freq, Y):
    """fT (|h21| = 1) and fmax (U = 1) per bias, by log interpolation over the sweep."""
    h21 = Y[..., 0, 1] / Y[..., 1, 1]
    y11, y12, y21, y22 = Y[..., 1, 1], Y[..., 1, 0], Y[..., 0, 1], Y[..., 0, 0]
    # Mason's unilateral gain
    U = np.abs(y21 - y12) ** 2 / (4 * (y11.real * y22.real - y12.real * y21.real))

    def crossing(g):
        out = []
        for row in np.log(np.abs(g)):
            idx = np.nonzero(row < 0)[0]
            if not len(idx) or idx[0] == 0:
                out.append(np.nan)
                continue
            i = idx[0]
            lf = np.log(freq)
            out.append(float(np.exp(lf[i - 1] + (lf[i] - lf[i - 1]) * row[i - 1] / (row[i - 1] - row[i]))))
        return np.array(out)
    return {"ft": crossing(h21), "fmax": crossing(U)}


def compare(ref, test, fmax_check=30e9):
    """Per bias: worst relative error of y11, y12, y21, y22 for f <= fmax_check, and fT/fmax ratios."""
    freq, Yr = ref
    _, Yt = test
    sel = freq <= fmax_check * 1.0001
    err = np.abs(Yt[:, sel] - Yr[:, sel]) / np.abs(Yr[:, sel])
    mr, mt = metrics(freq, Yr), metrics(freq, Yt)
    return {"y_err": err.max(axis=1),          # [bias, i, j]
            "ft_ratio": mt["ft"] / mr["ft"], "fmax_ratio": mt["fmax"] / mr["fmax"],
            "ft_ref": mr["ft"], "fmax_ref": mr["fmax"]}
