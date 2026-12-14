"""Validate the HV varactor: LTspice (ihp_sg13g2.lib, sg13_hv_svaricap) vs ngspice (PDK cornerMOShv.lib, mosvar OSDI).

Per case, corner (tt ss ff sf fs) and temperature (-40/27/125 C):
  * DC: I(W), I(bn) for V(W) = -0.8..5 V (gates tied to W, bn at 0): the well-substrate diode (V1)
  * full terminal admittance matrix (G1, W, G2, bn) at V(G) - V(W) in VGW, V(W) = 1 V, bn = 0,
    1 mHz - 100 GHz (covers the tau = 0.1 s inversion-charge relaxation); error of each entry relative to
    the largest entry of its column (V2)
  * at 27 C: noise voltage at G1 fed through 1 kOhm, G2/W at bias, 1 Hz - 100 GHz (V3)
Report: out/validation/varactor/report.md and summary.json.
"""

from __future__ import annotations

import json
import sys

import numpy as np

from common import MOS_SECTION, OUT, PDK_COMMIT, lt_test_deck
from sim import ng_lib, run_ltspice, run_ngspice, read_raw

VD = OUT / "validation" / "varactor"
LIB = (OUT / "ihp_sg13g2.lib").resolve().as_posix()
CORNERS = ("tt", "ss", "ff", "sf", "fs")
OPTS = ".options reltol=1e-8 abstol=1e-16 vntol=1e-10"
VW = 1.0
VGW = (-3.0, -1.0, -0.3, 0.0, 0.3, 1.0, 3.0)
I_FLOOR = 100e-12
TARGET = {"dc": 1e-4, "dc_abs": 1e-14, "c": 1e-4, "q": 1e-3, "y": 1e-4, "noise": 1e-4}
EXCEPTIONS: dict[str, str] = {}

CASES = [
    ("default", ""),
    ("l300_w3u74", "l=0.3u w=3.74u"),
    ("l800_w9u74_nx10", "l=0.8u w=9.74u Nx=10"),
    ("nx4_m2", "l=0.6u w=5u Nx=4 m=2"),
    ("trise", "l=0.5u w=4u Nx=2 trise=15"),
]


def deck(body, ng, corner, temp):
    inc = ng_lib({"cornerMOShv.lib": MOS_SECTION[corner]}) if ng else [f'.lib "{LIB}" {corner}']
    options = OPTS
    return "\n".join(["* varactor validation", *inc, f".temp {temp}", options, *body, ".end", ""])


def dc_body(par):
    return ["VW w 0 0", "VB b 0 0", f"X0 w w w b sg13_hv_svaricap {par}", ".dc VW -0.8 5 0.1"]


def ac_body(par):
    b = []
    for i, v in enumerate(VGW):
        for k in range(4):
            dc = (VW + v, VW, VW + v, 0.0)
            for j, nm in enumerate(("g", "w", "h", "b")):
                b.append(f"V{nm}_{i}_{k} {nm}_{i}_{k} 0 {dc[j]}" + (" ac 1" if j == k else ""))
            b.append(f"X{i}_{k} g_{i}_{k} w_{i}_{k} h_{i}_{k} b_{i}_{k} sg13_hv_svaricap {par}")
    return b + [".ac dec 5 1e-3 1e11"]


def noise_body(par, v):
    return [
        f"VS s 0 {VW + v} ac 1",
        "RS s g 1k",
        f"VH h 0 {VW + v}",
        f"VW w 0 {VW}",
        f"X0 g w h 0 sg13_hv_svaricap {par}",
        ".noise v(g) VS dec 5 1 1e11",
    ]


def score_ac(al, an):
    f = np.real(an["frequency"])
    if not np.allclose(np.real(al["frequency"]), f, rtol=1e-9, atol=0):
        raise ValueError("Varactor AC frequency grids differ")
    rf = f >= 1e9 * (1 - 1e-9)
    c_error, q_error, y_error = 0.0, 0.0, 0.0
    for i in range(len(VGW)):
        lt, ng = al[f"i(vg_{i}_0)"], an[f"i(vg_{i}_0)"]
        if np.any(ng.imag == 0) or np.any(lt[rf].real == 0) or np.any(ng[rf].real == 0):
            raise ValueError(f"Cannot measure relative capacitance or Q at V(G)-V(W)={VGW[i]:g} V")
        c_error = max(c_error, float(np.max(np.abs(lt.imag / ng.imag - 1))))
        q_error = max(
            q_error, float(np.max(np.abs((lt[rf].imag / lt[rf].real) / (ng[rf].imag / ng[rf].real) - 1)))
        )
        for k in range(4):
            keys = [f"i(v{pin}_{i}_{k})" for pin in "gwhb"]
            col = np.array([an[key] for key in keys])
            lt_col = np.array([al[key] for key in keys])
            scale = np.max(np.abs(col), axis=0)
            if not np.isfinite(col).all() or not np.isfinite(lt_col).all() or np.any(scale == 0):
                raise ValueError(f"Invalid admittance column {k + 1} at V(G)-V(W)={VGW[i]:g} V")
            y_error = max(y_error, float(np.max(np.abs(lt_col - col) / scale)))
    return {"c": c_error, "q": q_error, "y": y_error}


def score_dc(dl, dn):
    for data in (dl, dn):
        np.testing.assert_allclose(data["v(w)"], np.linspace(-0.8, 5, 59), atol=1e-7, rtol=1e-6)
    rel, ab = 0.0, 0.0
    for src in ("vw", "vb"):
        a, b = dl[f"i({src})"], dn[f"i({src})"]
        if not np.isfinite([a, b]).all():
            raise ValueError("Invalid well current")
        big = np.abs(b) > I_FLOOR
        if big.any():
            rel = max(rel, float(np.max(np.abs(a[big] / b[big] - 1))))
        if (~big).any():
            ab = max(ab, float(np.max(np.abs(a[~big] - b[~big]))))
    return {"dc": rel, "dc_abs": ab}


def compare(case, corner, temp, cached=False):
    name, par = case
    out = VD / name
    tag = f"{corner}_T{temp}"

    def run(body, ng, mode):
        path = out / ("ng" if ng else "lt")
        stem = f"{mode}_{tag}"
        text = deck(body, ng, corner, temp)
        if cached:
            actual = (path / (stem + (".cir" if ng else ".net"))).read_text()
            if actual != (text if ng else lt_test_deck(text)):
                raise ValueError("Stale raw deck " + stem)
            return read_raw((path / f"{stem}.raw").read_bytes())
        return (run_ngspice if ng else run_ltspice)(text, path, stem)

    dl, dn = [run(dc_body(par), ng, "dc") for ng in (False, True)]
    m = score_dc(dl, dn)
    al, an = [run(ac_body(par), ng, "ac") for ng in (False, True)]
    m.update(score_ac(al, an))
    if temp == 27:
        nz = 0.0
        for v in (-1.0, 0.3):
            nl, nn = [run(noise_body(par, v), ng, f"n{v:+g}") for ng in (False, True)]
            for data in (nl, nn):
                np.testing.assert_allclose(data["frequency"].real, np.logspace(0, 11, 56), rtol=1e-6)
            if not np.isfinite([nl["v(onoise)"], nn["v(onoise_spectrum)"]]).all() or not np.all(
                nn["v(onoise_spectrum)"] > 0
            ):
                raise ValueError("Invalid noise comparison")
            nz = max(
                nz, float(np.max(np.abs(np.abs(nl["v(onoise)"]) / np.abs(nn["v(onoise_spectrum)"]) - 1)))
            )
        m["noise"] = nz
    return m


def report(rows):
    keys = list(TARGET)
    worst = {k: max(r[k] for r in rows if k in r) for k in keys if any(k in r for r in rows)}
    lines = [
        "# Varactor validation: LTspice library vs ngspice PDK",
        "",
        f"PDK commit `{PDK_COMMIT}`. Reference: ngspice-47, PDK `cornerMOShv.lib` (mosvar: PDK OSDI).",
        "",
        "## Worst case against targets",
        "",
        "| metric | worst | target | pass |",
        "|---|---|---|---|",
    ]
    for k in keys:
        if k not in worst:
            lines.append(f"| {k} | -- | {TARGET[k]:.0e} | not measured |")
            continue
        ok = worst[k] <= TARGET[k]
        lines.append(
            f"| {k} | {worst[k]:.2e} | {TARGET[k]:.0e} | "
            f"{'yes' if ok else ('named exception' if k in EXCEPTIONS else '**no**')} |"
        )
    lines += [
        "",
        f"- `dc`: I(W), I(bn) for V(W) = -0.8..5 V with both gates tied to W; relative above {I_FLOOR:.0e} A, absolute below (`dc_abs`).",
        "- `c`: gate-1 capacitance from the imaginary part of Y11, 1 mHz - 100 GHz.",
        "- `q`: gate-1 quality factor from the ratio of imaginary and real parts of Y11, 1 - 100 GHz.",
        f"- `y`: 4x4 admittance (G1, W, G2, bn) at V(G)-V(W) = {', '.join(f'{v:g}' for v in VGW)} V, "
        f"V(W) = {VW:g} V, 1 mHz - 100 GHz; each entry relative to the largest of its column.",
        "- `noise`: noise voltage at G1 through 1 kOhm at V(G)-V(W) = -1 and 0.3 V, 1 Hz - 100 GHz.",
        "",
        "## Named exceptions",
        "",
    ]
    lines += [f"- `{k}`: {v}" for k, v in EXCEPTIONS.items()] or ["None."]
    lines += [
        "",
        "## All runs",
        "",
        "| case | corner | T | " + " | ".join(keys) + " |",
        "|---|---|---|" + "---|" * len(keys),
    ]
    for r in rows:
        lines.append(
            f"| {r['case']} | {r['corner']} | {r['temp']} | "
            + " | ".join(f"{r[k]:.1e}" if k in r else "" for k in keys)
            + " |"
        )
    VD.mkdir(parents=True, exist_ok=True)
    (VD / "report.md").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    return worst


def main(argv):
    quick = "--quick" in argv
    only = [a for a in argv if not a.startswith("--")]
    rows = []
    for case in CASES:
        if only and case[0] not in only:
            continue
        for c in (("tt",) if quick else CORNERS):
            for t in ((27,) if quick else (-40, 27, 125)):
                m = compare(case, c, t, "--cached" in argv)
                rows.append({"case": case[0], "corner": c, "temp": t, **m})
                print(case[0], c, t, " ".join(f"{k}={v:.1e}" for k, v in m.items()), flush=True)
    VD.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError("No varactor cases matched the requested names")
    (VD / "summary.json").write_text(json.dumps(rows, indent=1, sort_keys=True, allow_nan=False) + "\n")
    print("worst:", {k: f"{v:.2e}" for k, v in report(rows).items()})


if __name__ == "__main__":
    main(sys.argv[1:])
