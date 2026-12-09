"""Validate the resistors: LTspice (ihp_sg13g2_passives.lib) vs ngspice (PDK cornerRES.lib, R3-CMC via OSDI).

Per case, corner (typ/bcs/wcs) and temperature (-40/27/125 C):
  * DC I(V) of terminal 1 and of bn, V(1,2) = -VMAX..VMAX, bn at 0 V and at VBN (R1)
  * full terminal admittance matrix (1, 2, bn) at V(1,2) = VAC, 1 kHz - 100 GHz (R2)
  * at 27 C: noise voltage at terminal 1 driven by a DC current source, terminal 2 and bn grounded:
      noise_th: I = 0 (thermal noise only), relative error
      noise_db: I = IBIAS (thermal + 1/f), worst |dB|
Report: out/validation/resistors/report.md and summary.json.
"""
from __future__ import annotations

import json
import math
import sys

import numpy as np

from common import OUT, PDK_COMMIT
from sim import ng_lib, run_ltspice, run_ngspice

VD = OUT / "validation" / "resistors"
LIB = (OUT / "ihp_sg13g2_passives.lib").resolve().as_posix()
NGC = {"typ": "res_typ", "bcs": "res_bcs", "wcs": "res_wcs"}
OPTS = ".options reltol=1e-8 abstol=1e-16 vntol=1e-10"
VMAX, VBN, VAC = 2.0, 1.0, 1.0
I_FLOOR = 100e-12
TARGET = {"dc": 1e-5, "dc_abs": 1e-14, "y": 1e-5, "noise_th": 1e-5, "noise_db": 0.5}
EXCEPTIONS: dict[str, str] = {}

# name, subckt, params, pins, bias current for the 1/f noise run
CASES = [
    ("rsil", "rsil", "", 3, 10e-3),
    ("rsil_2x10", "rsil", "w=2u l=10u", 3, 10e-3),
    ("rsil_m2", "rsil", "w=1u l=3u m=2", 3, 10e-3),
    ("rsil_trise", "rsil", "w=1u l=3u trise=20", 3, 10e-3),
    ("rsil_et", "rsil", "w=0.5u l=2u sw_et=1", 3, 10e-3),
    ("rhigh", "rhigh", "", 3, 100e-6),
    ("rhigh_b2", "rhigh", "w=1u l=5u b=2", 3, 100e-6),
    ("rhigh_m3", "rhigh", "w=0.5u l=2u m=3", 3, 100e-6),
    ("rhigh_et", "rhigh", "w=1u l=2u sw_et=1", 3, 100e-6),
    ("rppd", "rppd", "", 3, 1e-3),
    ("rppd_b1", "rppd", "w=1u l=20u b=1", 3, 1e-3),
    ("rppd_et_trise", "rppd", "w=0.5u l=4u sw_et=1 trise=10", 3, 1e-3),
    ("ptap1", "ptap1", "R=150", 2, 0.0),
    ("ntap1", "ntap1", "", 2, 0.0),
    ("rparasitic", "Rparasitic", "R=100 TC1=3e-3 TC2=1e-6", 2, 0.0),
]


def deck(body, ng, corner, temp):
    inc = (ng_lib({"cornerRES.lib": NGC[corner]}) + [".param res_rpara=1"]) if ng else [f'.lib "{LIB}" {corner}']
    return "\n".join(["* resistor validation", *inc, f".temp {temp}", OPTS, *body, ".end", ""])


def inst(case, n1, n2, nb, tag):
    _, sub, par, pins, _ = case
    nodes = f"{n1} {n2} {nb}" if pins == 3 else f"{n1} {n2}"
    return f"X{tag} {nodes} {sub} {par}"


def dc_body(case):
    b = ["VA a 0 0", "VB nb0 0 0", inst(case, "a", "0", "nb0", "0"),
         "VA1 a1 0 0", "VB1 nb1 0 {}".format(VBN), inst(case, "a1", "0", "nb1", "1")]
    if case[3] == 2:
        b = ["VA a 0 0", inst(case, "a", "0", "x", "0"), "VA1 a1 0 0", inst(case, "a1", "0", "x", "1")]
    return b + [f".dc VA {-VMAX} {VMAX} 0.1"]


def ac_body(case):
    pins = case[3]
    b = []
    for k in range(pins):
        acv = ["ac 1" if j == k else "" for j in range(3)]
        b += [f"V1_{k} p1_{k} 0 {VAC} {acv[0]}", f"V2_{k} p2_{k} 0 0 {acv[1]}"]
        if pins == 3:
            b.append(f"V3_{k} p3_{k} 0 0 {acv[2]}")
        b.append(inst(case, f"p1_{k}", f"p2_{k}", f"p3_{k}", str(k)))
    return b + [".ac dec 5 1e3 1e11"]


def noise_body(case, ib):
    nb = "0"
    return [f"IS 0 a {ib} ac 1", inst(case, "a", "0", nb, "0"), ".noise v(a) IS dec 5 1 1e10"]


def compare(case, corner, temp):
    name, pins = case[0], case[3]
    out = VD / name
    tag = f"{corner}_T{temp}"
    m = {}
    dl = run_ltspice(deck(dc_body(case), False, corner, temp), out / "lt", f"dc_{tag}")
    dn = run_ngspice(deck(dc_body(case), True, corner, temp), out / "ng", f"dc_{tag}")
    rel, ab = 0.0, 0.0
    for src in (("va", "va1", "vb", "vb1") if pins == 3 else ("va", "va1")):
        a, b = dl[f"i({src})"], dn[f"i({src})"]
        big = np.abs(b) > I_FLOOR
        if big.any():
            rel = max(rel, float(np.max(np.abs(a[big] / b[big] - 1))))
        if (~big).any():
            ab = max(ab, float(np.max(np.abs(a[~big] - b[~big]))))
    m["dc"], m["dc_abs"] = rel, ab
    al = run_ltspice(deck(ac_body(case), False, corner, temp), out / "lt", f"ac_{tag}")
    an = run_ngspice(deck(ac_body(case), True, corner, temp), out / "ng", f"ac_{tag}")
    y = 0.0
    for k in range(pins):
        col = {j: an[f"i(v{j + 1}_{k})"] for j in range(pins)}
        scale = np.max(np.abs(np.array(list(col.values()))), axis=0)  # per frequency: largest entry in column k
        for j in range(pins):
            a, b = al[f"i(v{j + 1}_{k})"], col[j]
            y = max(y, float(np.max(np.abs(a - b) / scale)))
    m["y"] = y
    if temp == 27:
        nl = run_ltspice(deck(noise_body(case, 0.0), False, corner, temp), out / "lt", f"nth_{tag}")
        nn = run_ngspice(deck(noise_body(case, 0.0), True, corner, temp), out / "ng", f"nth_{tag}")
        m["noise_th"] = float(np.max(np.abs(np.abs(nl["v(onoise)"]) / np.abs(nn["v(onoise_spectrum)"]) - 1)))
        if case[4] > 0:
            nl = run_ltspice(deck(noise_body(case, case[4]), False, corner, temp), out / "lt", f"nf_{tag}")
            nn = run_ngspice(deck(noise_body(case, case[4]), True, corner, temp), out / "ng", f"nf_{tag}")
            r = np.abs(nl["v(onoise)"]) / np.abs(nn["v(onoise_spectrum)"])
            m["noise_db"] = float(np.max(np.abs(20 * np.log10(r))))
    return m


def report(rows):
    keys = list(TARGET)
    worst = {k: max((r[k] for r in rows if k in r), default=0.0) for k in keys}
    lines = ["# Resistor validation: LTspice library vs ngspice PDK", "",
             f"PDK commit `{PDK_COMMIT}`. Reference: ngspice-47, PDK `cornerRES.lib` (rsil/rhigh/rppd: PDK R3-CMC "
             "OSDI; ngspice deck defines `.param res_rpara=1`, which the PDK leaves undefined).", "",
             "## Worst case against targets", "", "| metric | worst | target | pass |", "|---|---|---|---|"]
    for k in keys:
        ok = worst[k] <= TARGET[k]
        lines.append(f"| {k} | {worst[k]:.2e} | {TARGET[k]:.0e} | "
                     f"{'yes' if ok else ('named exception' if k in EXCEPTIONS else '**no**')} |")
    lines += ["",
              f"- `dc`: I(V) of terminal 1 and of bn, V(1,2) = -{VMAX:g}..{VMAX:g} V in 0.1 V steps, bn at 0 V and "
              f"{VBN:g} V; relative where the reference exceeds {I_FLOOR:.0e} A, else absolute (`dc_abs`).",
              f"- `y`: full terminal admittance matrix at V(1,2) = {VAC:g} V, 1 kHz - 100 GHz; error of each entry "
              "relative to the largest entry of its column.",
              "- `noise_th`: noise voltage at terminal 1 (current-source drive, 0 A), 1 Hz - 10 GHz, relative.",
              "- `noise_db`: the same with a DC bias current (rsil 10 mA, rppd 1 mA, rhigh 100 uA): thermal + 1/f, "
              "worst |dB|.", "", "## Named exceptions", ""]
    lines += [f"- `{k}`: {v}" for k, v in EXCEPTIONS.items()] or ["None."]
    lines += ["", "## All runs", "", "| case | corner | T | " + " | ".join(keys) + " |",
              "|---|---|---|" + "---|" * len(keys)]
    for r in rows:
        lines.append(f"| {r['case']} | {r['corner']} | {r['temp']} | " +
                     " | ".join(f"{r[k]:.1e}" if k in r else "" for k in keys) + " |")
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
        for c in (("typ",) if quick else ("typ", "bcs", "wcs")):
            for t in ((27,) if quick else (-40, 27, 125)):
                m = compare(case, c, t)
                rows.append({"case": case[0], "corner": c, "temp": t, **m})
                print(case[0], c, t, " ".join(f"{k}={v:.1e}" for k, v in m.items()), flush=True)
    VD.mkdir(parents=True, exist_ok=True)
    if not only:
        (VD / "summary.json").write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    print("worst:", {k: f"{v:.2e}" for k, v in report(rows).items()})


if __name__ == "__main__":
    main(sys.argv[1:])
