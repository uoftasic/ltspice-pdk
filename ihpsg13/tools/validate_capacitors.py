"""Validate the capacitors: LTspice (ihp_sg13g2_passives.lib) vs ngspice (PDK cornerCAP.lib, MOM via OSDI).

Per case, corner (typ/bcs/wcs) and temperature (-40/27/125 C):
  * admittance seen from each terminal (others grounded), 1 MHz - 100 GHz, complex rel. error (C1)
  * DC current at 1 V (MOM leakage anchors), absolute error (C2)
  * at 27 C: output noise at the driven terminal fed through 1 kOhm, 1 Hz - 100 GHz (C3)
Report: out/validation/capacitors/report.md and summary.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from common import OUT, PDK_COMMIT
from sim import ng_lib, run_ltspice, run_ngspice

VD = OUT / "validation" / "capacitors"
LIB = (OUT / "ihp_sg13g2_passives.lib").resolve().as_posix()
NGC = {"typ": "cap_typ", "bcs": "cap_bcs", "wcs": "cap_wcs"}
# DC at 1 V: the only DC paths are the MOM models' GLEAK = 1e-12 S anchors.
#   dc_model: LTspice against the analytic current (GLEAK*m*V for cap_cmomi/cap_cmomf, 0 otherwise)
#   dc_abs:   LTspice against ngspice; for cap_cmomi ngspice/OSDI adds 8.89e-17 S per instance (E-C1), so
#             the cmomi figure is reported as dc_e_c1
GLEAK = 1e-12
TARGET = {"y": 1e-6, "dc_abs": 1e-18, "dc_model": 1e-18, "noise": 1e-6, "dc_e_c1": 1e-18}
EXCEPTIONS = {
    "dc_e_c1": "E-C1: ngspice-47 with the PDK's cap_cmomi OSDI object conducts GLEAK*V + 8.89e-17 S*V at DC "
               "(linear in V, scales with m, independent of gmin: measured at gmin 1e-12/1e-15/1e-18 and 1/2 V). The "
               "Verilog-A source's only DC path is GLEAK = 1e-12 S (PLUS-SUB, MINUS-SUB); the LTspice port follows the "
               "source (`dc_model`). 8.9e-17 A is 8.9e-5 of the 1 pA anchor current.",
}
OPTS = ".options reltol=1e-7 abstol=1e-18 vntol=1e-10"

# name, subckt, params, pins
CASES = [
    ("cmim", "cap_cmim", "", 2),
    ("cmim_20x10", "cap_cmim", "l=20u w=10u", 2),
    ("cmim_m3", "cap_cmim", "l=5u w=5u m=3", 2),
    ("rfcmim", "cap_rfcmim", "", 3),
    ("rfcmim_20x15", "cap_rfcmim", "l=20u w=15u wfeed=4u", 3),
    ("cparasitic", "cparasitic", "c=1p tc1=1e-3 tc2=1e-6", 2),
    ("cmomi", "cap_cmomi", "", 2),
    ("cmomi_same_m2", "cap_cmomi", "w=20u l=10u mmin=2 mmax=5 feed=1", 2),
    ("cmomi_none_m3m4", "cap_cmomi", "w=7u l=7u mmin=3 mmax=4 feed=0", 2),
    ("cmomi_dbl_long", "cap_cmomi", "w=2u l=60u", 2),
    ("cmomi_m2x", "cap_cmomi", "w=10u l=10u m=2", 2),
    ("cmomf", "cap_cmomf", "", 2),
    ("cmomf_m2m4", "cap_cmomf", "w=10u l=10u mmin=2 mmax=4", 2),
]


def deck(body, ng, corner, temp):
    inc = ng_lib({"cornerCAP.lib": NGC[corner]}) if ng else [f'.lib "{LIB}" {corner}']
    return "\n".join(["* capacitor validation", *inc, f".temp {temp}", OPTS, *body, ".end", ""])


def nodes(drive, pins, tag):
    return " ".join(f"d{tag}" if i == drive else "0" for i in range(pins))


def ac(case):
    _, sub, par, pins = case
    b = []
    for k in range(pins):
        b += [f"V{k} d{k} 0 1 ac 1", f"X{k} {nodes(k, pins, k)} {sub} {par}"]
    return b + [".ac dec 5 1e6 1e11"]


def dc(case):
    _, sub, par, pins = case
    b = []
    for k in range(pins):
        b += [f"V{k} d{k} 0 0", f"X{k} {nodes(k, pins, k)} {sub} {par}"]
    return b + [".dc V0 0 1 0.5"] if pins == 1 else b + [".dc V0 0 1 0.5 V1 1 1 1"]


def noise(case):
    _, sub, par, pins = case
    return ["VS s 0 0 ac 1", "RS s d0 1k", f"X0 {nodes(0, pins, 0)} {sub} {par}", ".noise v(d0) VS dec 5 1 1e11"]


def compare(case, corner, temp):
    name = case[0]
    out = VD / name
    tag = f"{corner}_T{temp}"
    m = {}
    al = run_ltspice(deck(ac(case), False, corner, temp), out / "lt", f"ac_{tag}")
    an = run_ngspice(deck(ac(case), True, corner, temp), out / "ng", f"ac_{tag}")
    m["y"] = max(float(np.max(np.abs(al[f"i(v{k})"] - an[f"i(v{k})"]) / np.abs(an[f"i(v{k})"])))
                 for k in range(case[3]))
    body = [l for l in dc(case) if not l.startswith(".dc")] + [".op"]
    ol = run_ltspice(deck(body, False, corner, temp).replace("V0 d0 0 0", "V0 d0 0 1"), out / "lt", f"op_{tag}")
    on = run_ngspice(deck(body, True, corner, temp).replace("V0 d0 0 0", "V0 d0 0 1"), out / "ng", f"op_{tag}")
    import re as _re
    mm = _re.search(r"(?:^|\s)m=(\d+)", case[2])
    mult = float(mm.group(1)) if mm else 1.0
    i_exp = GLEAK * mult * 1.0 if case[1] in ("cap_cmomi", "cap_cmomf") else 0.0
    m["dc_model"] = float(abs(abs(ol["i(v0)"][0]) - i_exp))
    m["dc_e_c1" if case[1] == "cap_cmomi" else "dc_abs"] = float(abs(ol["i(v0)"][0] - on["i(v0)"][0]))
    if temp == 27:
        nl = run_ltspice(deck(noise(case), False, corner, temp), out / "lt", f"n_{tag}")
        nn = run_ngspice(deck(noise(case), True, corner, temp), out / "ng", f"n_{tag}")
        m["noise"] = float(np.max(np.abs(np.abs(nl["v(onoise)"]) / np.abs(nn["v(onoise_spectrum)"]) - 1)))
    return m


def report(rows):
    keys = list(TARGET)
    worst = {k: max((r[k] for r in rows if k in r), default=0.0) for k in keys}
    lines = ["# Capacitor validation: LTspice library vs ngspice PDK", "",
             f"PDK commit `{PDK_COMMIT}`. Reference: ngspice-47, PDK `cornerCAP.lib` (MOM: PDK OSDI).", "",
             "## Worst case against targets", "", "| metric | worst | target | pass |", "|---|---|---|---|"]
    for k in keys:
        ok = worst[k] <= TARGET[k]
        lines.append(f"| {k} | {worst[k]:.2e} | {TARGET[k]:.0e} | "
                     f"{'yes' if ok else ('named exception' if k in EXCEPTIONS else '**no**')} |")
    lines += ["", "DC: current at 1 V. `dc_model` is LTspice against the analytic value (GLEAK*m*V for MOM, else 0); "
              "`dc_abs` is LTspice against ngspice.", "", "## Named exceptions", ""]
    lines += [f"- `{k}`: {v}" for k, v in EXCEPTIONS.items()]
    lines += ["", "## All runs", "", "| case | corner | T | " + " | ".join(keys) + " |",
              "|---|---|---|" + "---|" * len(keys)]
    for r in rows:
        lines.append(f"| {r['case']} | {r['corner']} | {r['temp']} | " +
                     " | ".join(f"{r[k]:.1e}" if k in r else "" for k in keys) + " |")
    VD.mkdir(parents=True, exist_ok=True)
    (VD / "report.md").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    return worst


def main(argv):
    if "--rescore" in argv:
        global run_ltspice, run_ngspice
        from sim import read_raw
        def cached(deck_text, out, name):
            return read_raw((out / f"{name}.raw").read_bytes())
        run_ltspice = run_ngspice = cached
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
    (VD / "summary.json").write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    print("worst:", {k: f"{v:.2e}" for k, v in report(rows).items()})


if __name__ == "__main__":
    main(sys.argv[1:])
