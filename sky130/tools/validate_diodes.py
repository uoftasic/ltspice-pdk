"""Validate the LTspice diode subcircuits (in out/sky130_ltspice.lib) against ngspice + original PDK.

Per MOSFET corner and temperature: one DC deck sweeps all diodes (anode swept, cathode on a 0 V sense
source) from VLO to VHI; one transient deck per corner ramps the anode from -5 V to 0 V to get the
junction capacitance. ngspice uses the PDK models directly as D elements (area, pj).
Report: out/validation/diodes/report.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as v  # noqa: E402
from devices import CORNERS  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
OUT = v.VAL / "diodes"
TEMPS = [-40, 27, 125]
VLO, VHI, VSTEP = -16.0, 1.0, 0.01
TRAMP, VR = 1e-6, -6.0          # C-V sampled at -5 .. -0.25 V (away from the ramp start)
GEOMS = [(100.0, 40.0, 1), (4.0, 8.0, 2)]     # area um^2, pj um, m


def diode_names():
    txt = (v.ROOT / "out" / "models" / "tt" / "sky130_fd_pr__diodes.lib").read_text()
    return re.findall(r"^\.subckt (\S+)", txt, re.M)


NAMES = diode_names()
VARS = ["sky130_fd_pr__cap_var_lvt", "sky130_fd_pr__cap_var_hvt"]
VGEOMS = [(5.0, 0.5, 1), (10.0, 2.0, 2)]            # w um, l um, vm
VBIAS = [-1.5, -0.75, -0.25, 0.0, 0.25, 0.5, 0.75, 1.5]
VCASES = [(f"{n}|w{w:g}_l{l:g}_vm{vm}|{vb:+g}V", n, w, l, vm, vb) for n in VARS for (w, l, vm) in VGEOMS for vb in VBIAS]
CASES = [(f"{n}|a{a:g}_p{p:g}_m{m}", n, a, p, m) for n in NAMES for (a, p, m) in GEOMS]


def deck(tool, corner, mode, temp, rawname=None):
    L = [f"* diode validation {tool} {corner} {mode} T={temp}"]
    L.append(f'.lib "{v.LIB}" {corner}' if tool == "lt" else
             f".lib {v.NG_PDK}/libs.tech/ngspice/sky130.lib.spice {corner}")
    L.append(f".temp {temp}")
    if mode == "ac":
        for i, (cid, n, w, l, vm, vb) in enumerate(VCASES):
            L.append(f"X{i} g{i} 0 0 {n} w={w:g} l={l:g} vm={vm}")
            L.append(f"VG{i} g{i} 0 DC {vb:g} AC 1")
        L += [".ac dec 1 1e8 1e11"]
        L += [".options plotwinsize=0 numdgt=15"] if tool == "lt" else \
            [".control", "set filetype=binary", "run", f"write {rawname}", ".endc"]
        return "\n".join(L + [".end"]) + "\n"
    src = f"VP p 0 0" if mode == "dc" else f"VP p 0 PWL(0 {VR} {TRAMP} 0)"
    L.append(src)
    for i, (cid, n, a, p, m) in enumerate(CASES):
        if tool == "lt":
            L.append(f"X{i} p k{i} {n} area={a:g} pj={p:g} m={m}")
        else:
            L.append(f"D{i} p k{i} {n} area={a:g} pj={p:g} m={m}")
        L.append(f"VS{i} k{i} 0 0")
    if mode == "dc":
        L += [f".dc VP {VLO} {VHI} {VSTEP}", ".options reltol=1e-6 abstol=1e-18 vntol=1e-9 gmin=1e-18"]
    else:
        L += [f".tran {TRAMP / 1000} {TRAMP} 0 {TRAMP / 1000}", ".options reltol=1e-7 abstol=1e-18 chgtol=1e-20"]
    L += [".options plotwinsize=0 numdgt=15"] if tool == "lt" else \
        [".control", "set filetype=binary", "run", f"write {rawname}", ".endc"]
    return "\n".join(L + [".end"]) + "\n"


def jobs(corners):
    for c in corners:
        for t in TEMPS:
            yield c, "dc", t
        for t in TEMPS:
            yield c, "cv", t
        for t in TEMPS:
            yield c, "ac", t


def stem(c, mode, t):
    return f"{c}__{mode}__T{t}"


def extract(vecs, mode):
    out = {}
    if mode == "ac":                       # Y = -I(VG)/1V at 1e8..1e11 Hz -> C = Im(Y)/w, R = Re(1/Y)
        f = np.real(vecs["frequency"])
        for i, case in enumerate(VCASES):
            y = -np.asarray(vecs[f"i(vg{i})"])
            out[case[0] + "|C"] = np.imag(y) / (2 * np.pi * f)
            out[case[0] + "|R"] = np.real(1 / y)
        return out
    if mode == "dc":
        for i, case in enumerate(CASES):
            out[case[0]] = np.asarray(vecs[f"i(vs{i})"], float)
    else:
        t = np.abs(vecs["time"])
        rate = -VR / TRAMP
        vq = np.linspace(-5.0, -0.25, 20)          # segment edges; C = dQ/dV per 0.25 V segment
        tq = (vq - VR) / (-VR) * TRAMP
        for i, case in enumerate(CASES):
            cur = np.asarray(vecs[f"i(vs{i})"], float)
            q = np.concatenate([[0.0], np.cumsum(0.5 * (cur[1:] + cur[:-1]) * np.diff(t))])
            out[case[0]] = np.diff(np.interp(tq, t, q)) / np.diff(vq)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corners", nargs="*", default=list(CORNERS))
    ap.add_argument("--skip-lt", action="store_true")
    ap.add_argument("--ng-results-only", action="store_true")
    a = ap.parse_args()
    ltd, ngd = OUT / "ltspice", OUT / "ngspice"
    ltd.mkdir(parents=True, exist_ok=True)
    ngd.mkdir(parents=True, exist_ok=True)
    js = list(jobs(a.corners))
    for c, mode, t in js:
        s = stem(c, mode, t)
        (ltd / f"{s}.net").write_text(deck("lt", c, mode, t))
        (ngd / f"{s}.spice").write_text(deck("ng", c, mode, t, f"{s}.raw"), newline="\n")
    if not a.ng_results_only:
        print(f"running {len(js)} ngspice decks ...", flush=True)
        v.NG_WORK = "/tmp/sky130_ltspice_diodes"
        v.run_ng_batch(ngd, 6)
    if not a.skip_lt:
        for c, mode, t in js:
            t0 = time.time()
            v.run_lt(ltd / f"{stem(c, mode, t)}.net")
            print(f"  {stem(c, mode, t)} {time.time() - t0:.1f}s", flush=True)

    vs = np.arange(VLO, VHI + VSTEP / 2, VSTEP)
    rows, warnings = [], []
    for c, mode, t in js:
        s = stem(c, mode, t)
        try:
            ng = extract(v.parse_raw(ngd / f"{s}.raw"), mode)
            lt = extract(v.parse_raw(ltd / f"{s}.raw"), mode)
        except Exception as e:  # noqa: BLE001
            log = ltd / f"{s}.log"
            warnings.append(f"{s}: {e}; LT log: {v.read_log(log)[-400:] if log.exists() else '-'}")
            continue
        for cid in ng:
            x, y = ng[cid], lt[cid]
            if mode == "dc":
                n = min(len(x), len(vs))
                x, y, vv = x[:n], y[:n], vs[:n]
                for region, sel in (("forward", (vv > 0) & (np.abs(x) > 1e-12)),
                                    ("reverse", (vv < 0) & (vv > -5) & (np.abs(x) > 1e-15)),
                                    ("breakdown", (vv <= -5) & (np.abs(x) > 1e-6)),
                                    ("bd onset", (vv <= -5) & (np.abs(x) > 1e-9) & (np.abs(x) <= 1e-6))):
                    if sel.any():
                        rel = np.abs(y[sel] - x[sel]) / np.abs(x[sel])
                        k = int(np.argmax(rel))
                        rows.append(dict(corner=c, temp=t, case=cid, region=region, rel=float(rel[k]),
                                         at_v=float(vv[sel][k]), i_ng=float(x[sel][k]), i_lt=float(y[sel][k])))
            elif mode == "ac":
                rel = np.abs(y - x) / np.abs(x)
                rows.append(dict(corner=c, temp=t, case=cid, region="var " + cid.split("|")[-1], rel=float(np.max(rel)),
                                 at_v=float(cid.split("|")[2][:-1]), i_ng=float(x[1]), i_lt=float(y[1])))
            else:
                rel = np.abs(y - x) / np.abs(x)
                rows.append(dict(corner=c, temp=t, case=cid, region="C(V)", rel=float(np.max(rel)),
                                 at_v=0.0, i_ng=float(np.median(x)), i_lt=float(np.median(y))))
    (OUT / "summary.json").write_text(json.dumps(dict(rows=rows, warnings=warnings), indent=1))
    rep = ["# Diode validation: LTspice vs ngspice", "",
           f"I–V {VLO}..{VHI} V at {TEMPS} °C (forward: V>0, |I|>1 pA; reverse: −5<V<0, |I|>1 fA; "
           f"breakdown: V≤−5 V, |I|>1 µA; bd onset: breakdown knee 1 nA–1 µA, where ngspice switches abruptly "
           f"between its reverse and breakdown formulas while LTspice blends them); C–V at −5…−0.25 V from a "
           f"{VR}→0 V ramp (C = ΔQ/ΔV per 0.25 V) at the same temperatures. Geometries (area µm², pj µm, m): {GEOMS}.", ""]
    if warnings:
        rep += ["## Warnings", ""] + [f"- `{w}`" for w in warnings] + [""]
    rep += ["| diode | forward | reverse | breakdown | bd onset | C(V) | worst at (excl. onset) |", "|---|---|---|---|---|---|---|"]
    for n in NAMES:
        cells, worst = [], None
        for region in ("forward", "reverse", "breakdown", "bd onset", "C(V)"):
            rs = [r for r in rows if r["case"].split("|")[0] == n and r["region"] == region]
            if not rs:
                cells.append("-")
                continue
            w = max(rs, key=lambda r: r["rel"])
            cells.append(f"{w['rel']:.2e}")
            if region != "bd onset" and (worst is None or w["rel"] > worst["rel"]):
                worst = w
        where = (f"{worst['region']} {worst['corner']} {worst['temp']}°C {worst['case'].split('|')[1]} "
                 f"V={worst['at_v']:.2f} ng={worst['i_ng']:.3e} lt={worst['i_lt']:.3e}") if worst else "-"
        rep.append(f"| {n.replace('sky130_fd_pr__', '')} | " + " | ".join(cells) + f" | {where} |")
    rep += ["", "## Varactors (AC admittance at 0.1/1/10/100 GHz, DC bias " + str(VBIAS) + " V)", "",
            "| varactor | C worst rel | R worst rel | worst at | C @1 GHz, 0 V, tt 27 °C (ng / lt) |", "|---|---|---|---|---|"]
    for n in VARS:
        rc = [r for r in rows if r["case"].startswith(n + "|") and r["region"] == "var C"]
        rr = [r for r in rows if r["case"].startswith(n + "|") and r["region"] == "var R"]
        if not rc:
            continue
        wc, wr = max(rc, key=lambda r: r["rel"]), max(rr, key=lambda r: r["rel"])
        w = max((wc, wr), key=lambda r: r["rel"])
        ref = next((r for r in rc if r["corner"] == "tt" and r["temp"] == 27 and r["at_v"] == 0.0), rc[0])
        rep.append(f"| {n.replace('sky130_fd_pr__', '')} | {wc['rel']:.2e} | {wr['rel']:.2e} | "
                   f"{w['corner']} {w['temp']}°C {w['case'].split('|')[1]} {w['case'].split('|')[2]} {w['region']} | "
                   f"{ref['i_ng'] * 1e15:.4g} / {ref['i_lt'] * 1e15:.4g} fF |")
    (OUT / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
