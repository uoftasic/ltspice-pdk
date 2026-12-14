"""Bias-specific PSP small-signal circuits for LTspice .ac and .noise."""

import argparse
import math
import re
from pathlib import Path

import numpy as np

from common import CORNERS, MOS_SECTION, NOTICE, OUT, write
from convert_psp import linear_conductance
from psp_card import CARD, PSP_VA
from psp_target import PSP
from reference_mos import DEVICES
from va_compile import evaluate

LIB = OUT / "ihp_sg13g2_mos_ac.lib"


def linearize(psp, length, width, ng, temp, vd, vg, vb, *, affine=False, dc_only=False, mult=1):
    """Solve the internal DC KCL and differentiate branch currents and charges."""
    m, find = psp.model, psp.find
    leaves = psp.leaves(length * 1e-6, width * 1e-6, ng, temp, vd, vg, vb)
    leaves["p:mult"] = mult
    ext = list("DGB")
    internal = sorted({find(n) for n in psp.probes} - set("DGSB"))
    nodes = ext + internal
    x = np.array([float(leaves["v:" + n]) for n in nodes])
    branches = [
        (find(a), find(b), val, linear_conductance(val, a, b, find) if not dyn else None, dyn)
        for dyn, source in enumerate((m.currents, m.charges))
        for (a, b), val in source.items()
        if find(a) != find(b)
    ]
    incidence = np.array(
        [[int(a == n) - int(b == n) if not dyn else 0 for a, b, _, _, dyn in branches] for n in internal]
    )
    roots = [v for _, _, v, _, _ in branches]
    step = 2e-6
    delta = np.eye(len(x)) * step

    def inputs(values):
        lv = dict(leaves)
        for probe in psp.probes:
            n = find(probe)
            if n != "S":
                lv["v:" + probe] = values[nodes.index(n)]
        return lv

    for _ in range(12):
        pts = np.column_stack([x, x[:, None] + delta, x[:, None] - delta])
        vals = np.array([np.broadcast_to(v, pts.shape[1]) for v in evaluate(roots, inputs(pts))])
        jac = (vals[:, 1 : 1 + len(x)] - vals[:, 1 + len(x) :]) / (2 * step)
        residual = incidence @ vals[:, 0]
        if np.max(abs(residual)) < 1e-14:
            break
        x[3:] -= np.linalg.solve(incidence @ jac[:, 3:], residual)
    else:
        raise ValueError("PSP internal DC solve did not converge")
    if not np.isfinite(jac).all():
        raise ValueError("Non-finite PSP derivative")
    lv = inputs(x)
    for (label, _), ok in zip(m.assumptions, evaluate([v for _, v in m.assumptions], lv)):
        if not ok:
            raise ValueError(label)
    lines = []
    for k, (a, b, _, conductance, dyn) in enumerate(branches):
        if dc_only and dyn:
            continue
        if conductance is not None:
            g = float(evaluate([conductance], lv)[0])
            lines.append(f"R{k} {a} {b} {1/g:.15g}")
            continue
        terms = [f"({val:.15g}*V({n},S))" for n, val in zip(nodes, jac[k]) if val]
        if affine and not dyn:
            # Keep the original branch current at the expansion point so that
            # the surrounding circuit sees the same DC load on the second pass.
            offset = vals[k, 0] - jac[k] @ x
            lines.append(f"Ibias{k} {a} {b} {offset:.16g}")
        if terms:
            expr = "+".join(terms)
            lines.append(f"B{k} {a} {b} I=" + (f"ddt({expr})" if dyn else expr))
    if dc_only:
        return lines
    keys = (
        "MULT_i sigVds sqid sqidedge c_igid nt mig migid CGeff Sfl Sfledge EF_i EFEDGE_i "
        "shot_igs shot_igd jnoise_s jnoise_d"
    ).split()
    noise = dict(zip(keys, map(float, evaluate([m.noise_vars[k] for k in keys], lv))))
    return lines + sources(noise, find, temp)


def sources(v, find, temp):
    """Independent Johnson sources, one shared channel/gate source and RC flicker poles."""
    lines = []
    kt4 = 4 * 1.380649e-23 * (temp + 273.15)
    mult = v["MULT_i"]

    def source(tag, a, b, psd, pole=None):
        if psd == 0:
            return
        lines.append(f"R{tag} {tag} 0 1k")
        if pole:
            lines.append(f"C{tag} {tag} 0 {1/(2*math.pi*1000*pole):.15g}")
        lines.append(f"G{tag} {find(a)} {find(b)} {tag} 0 {math.sqrt(psd/(kt4*1000)):.15g}")

    source("nth", "DI", "SI", mult * (v["sqid"] ** 2 * (1 - v["c_igid"] ** 2) + v["sqidedge"] ** 2))
    for key, a, b in [
        ("shot_igs", "GP", "SI"),
        ("shot_igd", "GP", "DI"),
        ("jnoise_s", "BS", "SI"),
        ("jnoise_d", "BD", "DI"),
    ]:
        source(key, a, b, mult * v[key])
    # The same random current drives the channel directly and the induced
    # gate current via the PSP internal parallel RC network.
    if v["mig"] > 1e-30 and v["nt"] > 0:
        amp = math.sqrt(v["nt"] / v["mig"] / (kt4 * 1000))
        gain = amp * v["sigVds"] * math.sqrt(mult) * v["migid"]
        lines += [
            "Rnig nig 0 1k",
            f"Gcorr D S nig 0 {gain:.15g}",
            f"Gnoi noi 0 nig 0 {amp:.15g}",
            f"Rnoi noi 0 {v['mig']:.15g} noiseless",
            f"Cnoi noi 0 {v['CGeff']:.15g}",
        ]
        for n in ("D", "S"):
            lines.append(f"Bnoi{n} GP {n} I=ddt({-0.5*math.sqrt(mult)*v['CGeff']:.15g}*V(noi))")
    # Integrate Lorentzians over log pole frequency. For 0 < e < 2,
    # integral p^-e / (1+(f/p)^2) d ln(p) = pi f^-e / (2 sin(pi e/2)).
    for tag, level, exponent in [("nf", "Sfl", "EF_i"), ("ne", "Sfledge", "EFEDGE_i")]:
        if not v[level]:
            continue
        e = v[exponent]
        if not 0 < e < 2:
            raise ValueError(f"Unsupported flicker exponent {e}")
        scale = mult * abs(v[level]) * math.log(10) / 3 * 2 * math.sin(math.pi * e / 2) / math.pi
        for i, pole in enumerate(np.logspace(-4, 14, 55)):
            source(tag + str(i), "DI", "SI", scale * pole ** (-e), pole)
    return lines


def build(
    length=1.0,
    width=1.0,
    ng=1,
    temp=27.0,
    corner="tt",
    gate=0.75,
    drain=1.0,
    body=0.0,
    path=LIB,
    device=None,
    name=None,
):
    if name and (not device or not re.fullmatch(r"[A-Za-z_]\w*", name, re.ASCII)):
        raise ValueError("A custom subcircuit name requires one device and a SPICE identifier")
    if not (0 <= gate <= 1 and 0 < drain <= 1 and ng >= 1 and -40 <= temp <= 125):
        raise ValueError("Use gate and drain fractions in [0,1], nonzero drain, ng >= 1 and -40 to 125 C")
    lines = [
        "* IHP SG13G2 linearized PSP. AC and noise ONLY. No DC or transient prediction.",
        f"* L={length:g}u W={width:g}u ng={ng} T={temp:g} C corner={corner}",
        *NOTICE,
    ]
    lines += [
        ("* " + s.removeprefix("//")).rstrip()
        for s in PSP_VA.read_text().split("`include", 1)[0].splitlines()
    ]
    for d in ([device] if device else CARD):
        _, vdd, lmin, wmin = DEVICES[d]
        max_body = 1.2 if "_lv_" in d else 3.3
        if not (lmin <= length <= 10 and wmin <= width / ng <= 10 and 0 <= body <= max_body):
            raise ValueError(f"Outside {d} geometry or body bias range")
        sub = name or d + "_ac"
        p = PSP(d, MOS_SECTION[corner], spectra=True)
        lines += [
            f"* {d} |Vds|={drain*vdd:g} |Vgs|={gate*vdd:g} reverse body bias={body:g} V",
            f".subckt {sub} D G S B",
        ]
        lines += linearize(p, length, width, ng, temp, drain * vdd, gate * vdd, -float(body))
        lines.append(f".ends {sub}")
    return write(path, lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key, default in dict(length=1.0, width=1.0, ng=1, temp=27.0, gate=0.75, drain=1.0, body=0.0).items():
        parser.add_argument("--" + key, type=type(default), default=default)
    parser.add_argument("--corner", choices=CORNERS, default="tt")
    parser.add_argument("--device", choices=CARD)
    parser.add_argument("--name", help="unique subcircuit identifier for a single device")
    parser.add_argument("--path", type=Path, help="output .lib file")
    args = parser.parse_args()
    if args.path is None:
        args.path = LIB if args == parser.parse_args([]) else OUT / ((args.name or "custom_ac") + ".lib")
    print(build(**vars(args)))
