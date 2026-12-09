"""Validate the LTspice passives library (out/sky130_passives.lib) against ngspice + original PDK.

For every R/C corner (typical ll hh hl lh) and temperature (-40, 27, 125 C) one DC deck sweeps a
common terminal from -VSW to +VSW with every resistor case connected between that node and its own
0 V sense source (substrate/body pin at 0). One transient deck per corner ramps the body pin of all
resistors (both ends grounded through sense sources) to measure the parasitic capacitance.

Outputs out/validation/passives/report.md and summary.json.
Usage: python tools/validate_passives.py [--corners ...] [--skip-lt] [--ng-results-only]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as v  # noqa: E402  (parse_raw, run_lt, run_ng_batch, read_log, paths)

sys.stdout.reconfigure(encoding="utf-8")

ROOT = v.ROOT
OUT = v.VAL / "passives"
LIB = ROOT / "out" / "sky130_passives.lib"
CORNERS = {"typical": "tt", "ll": "ll", "hh": "hh", "hl": "hl", "lh": "lh"}  # LT section -> ngspice section
TEMPS = [-40, 27, 125]
VSW = 2.0
VSTEP = 0.05
TRAMP = 1e-6
VRAMP = 1.0

# (case id, element kind, device, pin order note, params)
#  kind "x3": subckt with 3 pins (a, b, body); "r": generic resistor (.model R in ngspice, subckt in LT)
CASES = [
    ("xhigh_w0.35_l5", "x3", "res_xhigh_po", {"w": 0.35, "l": 5}),
    ("xhigh_w1.41_l20", "x3", "res_xhigh_po", {"w": 1.41, "l": 20}),
    ("xhigh_base_w0.69_l10", "x3", "res_xhigh_po__base", {"w": 0.69, "l": 10, "mult": 1}),
    ("xhigh_base_w2.85_l3_m2", "x3", "res_xhigh_po__base", {"w": 2.85, "l": 3, "mult": 2}),
    ("xhigh_0p35", "x3", "res_xhigh_po_0p35", {}),
    ("xhigh_0p69", "x3", "res_xhigh_po_0p69", {}),
    ("xhigh_1p41", "x3", "res_xhigh_po_1p41", {}),
    ("xhigh_2p85", "x3", "res_xhigh_po_2p85", {}),
    ("xhigh_5p73", "x3", "res_xhigh_po_5p73", {}),
    ("xhigh_0p69_l20", "x3", "res_xhigh_po_0p69", {"l": 20}),
    ("high_w0.35_l5", "x3", "res_high_po", {"w": 0.35, "l": 5}),
    ("high_w2.85_l20", "x3", "res_high_po", {"w": 2.85, "l": 20}),
    ("high_0p35", "x3", "res_high_po_0p35", {}),
    ("high_0p69", "x3", "res_high_po_0p69", {}),
    ("high_1p41", "x3", "res_high_po_1p41", {}),
    ("high_2p85", "x3", "res_high_po_2p85", {}),
    ("high_5p73", "x3", "res_high_po_5p73", {}),
    ("high_1p41_l10", "x3", "res_high_po_1p41", {"l": 10}),
    ("iso_pw_l20", "x3", "res_iso_pw", {"l": 20}),
    ("gen_po_w1_l10", "r", "res_generic_po", {"w": 1, "l": 10}),
    ("gen_nw_w2_l20", "r", "res_generic_nw", {"w": 2, "l": 20}),
    ("gen_l1_w0.5_l10", "r", "res_generic_l1", {"w": 0.5, "l": 10}),
    ("gen_m1_w0.5_l100", "r", "res_generic_m1", {"w": 0.5, "l": 100}),
    ("gen_m2_w1_l100", "r", "res_generic_m2", {"w": 1, "l": 100}),
    ("gen_m3_w1_l100", "r", "res_generic_m3", {"w": 1, "l": 100}),
    ("gen_m4_w2_l200", "r", "res_generic_m4", {"w": 2, "l": 200}),
    ("gen_m5_w2_l200", "r", "res_generic_m5", {"w": 2, "l": 200}),
    ("gen_r1_w10_l100", "r", "res_generic_r1", {"w": 10, "l": 100}),
    ("gen_nd_w1_l10", "x3d", "res_generic_nd", {"w": 1, "l": 10}),
    ("gen_nd_hv_w2_l20", "x3d", "res_generic_nd__hv", {"w": 2, "l": 20}),
    ("gen_pd_w1_l10", "x3d", "res_generic_pd", {"w": 1, "l": 10}),
    ("gen_pd_hv_w2_l20", "x3d", "res_generic_pd__hv", {"w": 2, "l": 20}),
]
CAP_CASES = [c for c in CASES if c[1] == "x3" and not c[2].startswith("res_iso_pw")]


def cap_devices():
    """MIM / VPP capacitor subckts of the LTspice library: [(case id, subckt, pins, params)]."""
    out = []
    import re
    for line in (ROOT / "out" / "passives" / "sky130_passives_subckts.lib").read_text().splitlines():
        m = re.match(r"\.subckt (sky130_fd_pr__cap_(mim|vpp)\w*) (.*)", line)
        if not m:
            continue
        toks = m.group(3).split()
        pins = [t for t in toks if "=" not in t]
        name = m.group(1)
        if m.group(2) == "mim":
            out.append((name[14:] + "_w10_l10", name, pins, {"w": 10, "l": 10}))
            out.append((name[14:] + "_w30_l5", name, pins, {"w": 30, "l": 5}))
        else:
            out.append((name[14:], name, pins, {}))
    return out


CCAPS = cap_devices()


def pstr(p):
    return " ".join(f"{k}={val}" for k, val in p.items())


def inst(i, case, tool, a, b, body):
    cid, kind, dev, p = case
    name = f"sky130_fd_pr__{dev}"
    if kind == "r":
        if tool == "ng":
            return f"R{i} {a} {b} {name} {pstr(p)}"
        return f"X{i} {a} {b} {name} {pstr(p)}"
    return f"X{i} {a} {b} {body} {name} {pstr(p)}"


def deck(tool, corner, mode, temp, rawname=None):
    lines = [f"* passives validation {tool} {corner} {mode} T={temp}"]
    if tool == "lt":
        lines.append(f'.lib "{LIB}" {corner}')
    else:
        lines.append(f".lib {v.NG_PDK}/libs.tech/ngspice/sky130.lib.spice {CORNERS[corner]}")
    lines.append(f".temp {temp}")
    if mode == "dc":
        lines.append(f"VP p 0 0")
        for i, c in enumerate(CASES):
            body = f"bd{i}" if c[1] == "x3d" else "0"
            lines.append(inst(i, c, tool, "p", f"n{i}", body))
            if c[1] == "x3d":                 # resistor with junction diodes: sense the body current too
                lines.append(f"VB{i} bd{i} 0 0")
            lines.append(f"VS{i} n{i} 0 0")
        lines.append(f".dc VP {-VSW} {VSW} {VSTEP}")
        lines.append(".options reltol=1e-6 abstol=1e-15 vntol=1e-9")
    elif mode == "ccap":
        for i, (cid, name, pins, p) in enumerate(CCAPS):
            nodes = [f"k{i}_{j}" for j in range(len(pins))]
            lines.append(f"X{i} {' '.join(nodes)} {name} {pstr(p)}")
            lines.append(f"VP{i} {nodes[0]} 0 PWL(0 0 {TRAMP} {VRAMP})")
            for j in range(1, len(pins)):
                lines.append(f"VS{i}_{j} {nodes[j]} 0 0")
        lines.append(f".tran {TRAMP / 1000} {TRAMP} 0 {TRAMP / 1000}")
        lines.append(".options reltol=1e-7 abstol=1e-18 chgtol=1e-20")
    else:
        lines.append(f"VB bb 0 PWL(0 0 {TRAMP} {VRAMP})")
        for i, c in enumerate(CAP_CASES):
            lines.append(inst(i, c, tool, f"a{i}", f"b{i}", "bb"))
            lines.append(f"VA{i} a{i} 0 0")
            lines.append(f"VC{i} b{i} 0 0")
        lines.append(f".tran {TRAMP / 200} {TRAMP}")
        lines.append(".options reltol=1e-5")
    if tool == "lt":
        lines.append(".options plotwinsize=0 numdgt=15")
    else:
        lines += [".control", "set filetype=binary", "run", f"write {rawname}", ".endc"]
    lines.append(".end")
    return "\n".join(lines) + "\n"


def jobs(corners):
    for corner in corners:
        for t in TEMPS:
            yield corner, "dc", t
        yield corner, "cap", 27
        yield corner, "ccap", 27


def stem(corner, mode, t):
    return f"{corner}__{mode}__T{t}"


def currents(vecs, mode):
    """dc: {case: I(V)} current into the 'a' terminal; cap: {case: C} from the ramp."""
    out = {}
    if mode == "dc":
        for i, c in enumerate(CASES):
            out[c[0]] = np.asarray(vecs[f"i(vs{i})"], float)
            if c[1] == "x3d":
                out[c[0] + " body"] = np.asarray(vecs[f"i(vb{i})"], float)
    elif mode == "ccap":
        t = np.abs(vecs["time"])
        rate = VRAMP / TRAMP
        tq = np.linspace(0.2, 0.8, 7) * TRAMP
        for i, (cid, name, pins, p) in enumerate(CCAPS):
            tot = -np.asarray(vecs[f"i(vp{i})"], float)
            cpl = np.asarray(vecs[f"i(vs{i}_1)"], float)
            out[cid] = float(np.median(np.interp(tq, t, tot) / rate))
            out[cid + " (c0-c1)"] = float(np.median(np.interp(tq, t, cpl) / rate))
    else:
        t = np.abs(vecs["time"])
        rate = VRAMP / TRAMP
        tq = np.linspace(0.2, 0.8, 7) * TRAMP
        for i, c in enumerate(CAP_CASES):
            itot = (np.asarray(vecs[f"i(va{i})"], float) + np.asarray(vecs[f"i(vc{i})"], float))
            out[c[0]] = float(np.median(np.interp(tq, t, itot) / rate))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corners", nargs="*", default=list(CORNERS))
    ap.add_argument("--skip-lt", action="store_true")
    ap.add_argument("--ng-results-only", action="store_true")
    args = ap.parse_args()

    ltdir, ngdir = OUT / "ltspice", OUT / "ngspice"
    ltdir.mkdir(parents=True, exist_ok=True)
    ngdir.mkdir(parents=True, exist_ok=True)
    js = list(jobs(args.corners))
    for corner, mode, t in js:
        s = stem(corner, mode, t)
        (ltdir / f"{s}.net").write_text(deck("lt", corner, mode, t))
        (ngdir / f"{s}.spice").write_text(deck("ng", corner, mode, t, rawname=f"{s}.raw"), newline="\n")

    warnings = []
    if not args.ng_results_only:
        print(f"running {len(js)} ngspice decks ...", flush=True)
        v.NG_WORK = "/tmp/sky130_ltspice_passives"
        if not v.run_ng_batch(ngdir, 6):
            warnings.append("ngspice run failed")
    if not args.skip_lt:
        print(f"running {len(js)} LTspice decks ...", flush=True)
        for corner, mode, t in js:
            t0 = time.time()
            v.run_lt(ltdir / f"{stem(corner, mode, t)}.net")
            print(f"  {stem(corner, mode, t)}: {time.time() - t0:.1f}s", flush=True)

    rows = []   # (corner, temp, case, metric, value)
    for corner, mode, t in js:
        s = stem(corner, mode, t)
        try:
            ng = currents(v.parse_raw(ngdir / f"{s}.raw"), mode)
        except Exception as e:  # noqa: BLE001
            warnings.append(f"{s}: ngspice result unreadable ({e}); log: {(ngdir / f'{s}.spice.log').read_text(errors='replace')[-600:] if (ngdir / f'{s}.spice.log').exists() else '-'}")
            continue
        try:
            lt = currents(v.parse_raw(ltdir / f"{s}.raw"), mode)
        except Exception as e:  # noqa: BLE001
            log = ltdir / f"{s}.log"
            warnings.append(f"{s}: LTspice result unreadable ({e}); log: {v.read_log(log)[-600:] if log.exists() else '-'}")
            continue
        for cid in ng:
            if mode == "dc":
                a, b = ng[cid], lt[cid]
                mask = np.abs(a) > 1e-3 * np.max(np.abs(a))
                rel = float(np.max(np.abs(b[mask] - a[mask]) / np.abs(a[mask]))) if mask.any() else float("nan")
                i0 = len(a) // 2 + 1   # first point above 0 V -> small-signal R at +VSTEP
                rows.append(dict(corner=corner, temp=t, case=cid, kind="I(V)", rel=rel,
                                 ng_R=float(VSTEP / a[i0]) if a[i0] else float("nan"),
                                 lt_R=float(VSTEP / b[i0]) if b[i0] else float("nan")))
            else:
                a, b = ng[cid], lt[cid]
                rows.append(dict(corner=corner, temp=t, case=cid, kind="C", rel=abs(b - a) / abs(a) if a else float("nan"),
                                 ng_C=a, lt_C=b))

    (OUT / "summary.json").write_text(json.dumps(dict(rows=rows, warnings=warnings), indent=1))
    rep = ["# Passives validation: LTspice vs ngspice", "",
           f"DC: terminal swept {-VSW}..{VSW} V (body 0 V), temps {TEMPS} °C; max relative error of the "
           "current over points above 0.1 % of the curve maximum. C: body ramp, total parasitic C.", ""]
    if warnings:
        rep += ["## Warnings", ""] + [f"- `{w}`" for w in warnings] + [""]
    rep += ["## Worst error per case (all corners/temps)", "", "| case | metric | worst rel | where | R or C (ngspice, typical 27 °C) |",
            "|---|---|---|---|---|"]
    for kind in ("I(V)", "C"):
        for cid in dict.fromkeys(r["case"] for r in rows if r["kind"] == kind):
            rs = [r for r in rows if r["case"] == cid and r["kind"] == kind]
            w = max(rs, key=lambda r: (-1 if np.isnan(r["rel"]) else r["rel"]))
            ref = next((r for r in rs if r["corner"] == "typical" and r["temp"] == 27), rs[0])
            val = f"{ref['ng_R']:.6g} Ω" if kind == "I(V)" else f"{ref['ng_C'] * 1e15:.4g} fF"
            rep.append(f"| {cid} | {kind} | {w['rel']:.2e} | {w['corner']} {w['temp']} °C | {val} |")
    rep += ["", "## Corner spread (small-signal R at +50 mV, 27 °C, ngspice / LTspice)", "",
            "| case | " + " | ".join(args.corners) + " |", "|---|" + "---|" * len(args.corners)]
    for c in CASES:
        cells = []
        for corner in args.corners:
            r = next((r for r in rows if r["case"] == c[0] and r["corner"] == corner and r["temp"] == 27 and r["kind"] == "I(V)"), None)
            cells.append("-" if r is None else f"{r['ng_R']:.5g} / {r['lt_R']:.5g}")
        rep.append(f"| {c[0]} | " + " | ".join(cells) + " |")
    (OUT / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
