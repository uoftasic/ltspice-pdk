"""Validate the LTspice bipolars (and the _nhv VPP capacitor's C-V) against ngspice + original PDK.

BJTs (sky130_ltspice.lib, corners tt ff ss fs sf; every device in every deck):
  gummel  Vbe swept 0.2..1.1 V with Vcb = 0: Ic, Ib (temps -40, 27, 125 C)
  output  Vce swept 0..5 V at Vbe = 0.65 0.70 0.75 0.80 V (one copy per level): Ic (same temps)
  cbe     AC 1 MHz on the base, Vbe from -1 to 0.7 V, Vcb = 0: C seen by the emitter (27 C)
  cbc     AC 1 MHz on the collector, Vbe = 0, Vcb 0..5 V: C seen by the base (27 C)
  pnp: all voltages negated (pnp collector = substrate in the PDK subckt).
Derived: Vbe at Ic = 1 uA and 10 uA per temperature (bandgap-relevant), beta at Ic = 1/10/100 uA.

_nhv VPP (sky130_passives.lib, corners typical ll hh hl lh vs ngspice tt ll hh hl lh):
  nhv     AC 1 MHz on c0, DC c0 from -5 to 5 V (c1, b, m5 at 0): C seen by c1, b+m5 (27 C; -40/125 at typical)

ngspice runs in the docker container (validate.run_ng_batch; OMP_NUM_THREADS=1, 4 jobs).
Outputs out/validation/bjts/report.md and summary.json.
Usage: python tools/validate_bjts.py [--skip-lt] [--ng-results-only]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as v  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

ROOT = v.ROOT
OUT = v.VAL / "bjts"
MOSLIB = ROOT / "out" / "sky130_ltspice.lib"
PASLIB = ROOT / "out" / "sky130_passives.lib"
CORNERS = ["tt", "ff", "ss", "fs", "sf"]
RC = {"typical": "tt", "ll": "ll", "hh": "hh", "hl": "hl", "lh": "lh"}
TEMPS = [-40, 27, 125]
F = 1e6
DEVS = [("npn_05v5_W1p00L1p00", "n"), ("npn_05v5_W1p00L2p00", "n"), ("npn_11v0_W1p00L1p00", "n"),
        ("pnp_05v5_W0p68L0p68", "p"), ("pnp_05v5_W3p40L3p40", "p")]
VBE_OUT = [0.65, 0.70, 0.75, 0.80]
GUM = (0.2, 1.1, 0.005)
OUTV = (0.0, 5.0, 0.02)
CBE_BIAS = [round(-1.0 + 0.1 * k, 2) for k in range(18)]     # -1.0 .. 0.7
CBC_BIAS = [0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0]
NHV = "sky130_fd_pr__cap_vpp_11p3x11p8_l1m1m2m3m4_shieldm5_nhv"
NHV_BIAS = [float(x) for x in range(-5, 6)]


def full(d):
    return f"sky130_fd_pr__{d}"


def dev_inst(k, d, pol, c, b, e):
    return f"X{k} {c} {b} {e} 0 {full(d)}" if pol == "n" else f"X{k} {c} {b} {e} {full(d)}"


def header(tool, lib_lt, sec_lt, sec_ng, title, temp):
    lines = [f"* {title}"]
    lines.append(f'.lib "{lib_lt}" {sec_lt}' if tool == "lt" else
                 f".lib {v.NG_PDK}/libs.tech/ngspice/sky130.lib.spice {sec_ng}")
    lines.append(f".temp {temp}")
    return lines


def ac_block(tool, src, bias, probes):
    """probes: [(label, source name)]. LTspice: .step + .meas (magnitude/phase in the log);
    ngspice: alter loop + print of let-variables."""
    if tool == "lt":
        out = [f".step param bias list {' '.join(f'{b:g}' for b in bias)}", f".ac lin 2 {F:g} {F * 1.0001:g}"]
        out += [f".meas ac {lab} find Im(I({s}))/(2*pi*{F:g}) at {F:g}" for lab, s in probes]
        out.append(".options plotwinsize=0 numdgt=15")
        return out
    out = [".control"]
    for b in bias:
        out += [f"alter {src} dc = {b:g}", f"ac lin 1 {F:g} {F:g}"]
        for lab, s in probes:
            out += [f"let {lab}_v = imag(i({s}))/(2*3.141592653589793*{F:g})", f"echo RES {lab} {b:g} $&{lab}_v"]
    return out + ["quit", ".endc"]


def dc_cmd(tool, src, sw):
    """LTspice spreads a .dc range evenly over a rounded-UP step count (0.2..1.1 by 5 mV -> 181 steps),
    so its points are given as an explicit list; ngspice gets the plain range (same points)."""
    if tool == "ng":
        return f".dc {src} {sw[0]:g} {sw[1]:g} {sw[2]:g}"
    n = int(round((sw[1] - sw[0]) / sw[2]))
    return f".dc {src} list " + " ".join(f"{sw[0] + i * sw[2]:.6g}" for i in range(n + 1))


def deck(tool, job):
    kind, sec, mode, temp, only = job
    if kind == "nhv":
        L = header(tool, PASLIB, sec, RC[sec], f"nhv C-V {tool} {sec} T={temp}", temp)
        bias = NHV_BIAS
        val = "{bias}" if tool == "lt" else "0"
        L += [f"VA a 0 {val} AC 1", "VS1 k1 0 0", "VSB kb 0 0", f"X1 a k1 kb kb {NHV}"]
        L += ac_block(tool, "VA", bias, [("c01", "VS1"), ("c0b", "VSB")])
        return "\n".join(L + [".end"]) + "\n"
    L = header(tool, MOSLIB, sec, sec, f"bjt {mode} {tool} {sec} T={temp}", temp)
    if mode == "gummel":
        L.append("VB bs 0 0")
        L.append("Ebp bsp 0 bs 0 -1")
        for k, (d, pol) in enumerate(DEVS):
            if k != only:
                continue
            n = "bs" if pol == "n" else "bsp"
            L += [f"vib{k} {n} b{k} 0", f"vic{k} {n} c{k} 0", dev_inst(k, d, pol, f"c{k}", f"b{k}", "0")]
        L.append(dc_cmd(tool, "VB", GUM))
        L.append(".options reltol=1e-6 abstol=1e-18 vntol=1e-9 gmin=1e-15")
    elif mode == "output":
        L.append("VC cs 0 0")
        L.append("Ecp csp 0 cs 0 -1")
        k = 0
        for i, (d, pol) in enumerate(DEVS):
            s = 1 if pol == "n" else -1
            for vb in VBE_OUT:
                if i != only:
                    k += 1
                    continue
                n = "cs" if pol == "n" else "csp"
                L += [f"VB{k} b{k} 0 {s * vb:g}", f"vic{k} {n} c{k} 0", dev_inst(k, d, pol, f"c{k}", f"b{k}", "0")]
                k += 1
        L.append(dc_cmd(tool, "VC", OUTV))
        L.append(".options reltol=1e-6 abstol=1e-15 vntol=1e-9")
    else:   # cbe / cbc: one deck per polarity group is not needed: pnp sources negated through E sources
        probes = []
        if mode == "cbe":
            L.append(f"VB bs 0 {'{bias}' if tool == 'lt' else '0'} AC 1")
            L.append("Ebp bsp 0 bs 0 -1")
            for k, (d, pol) in enumerate(DEVS):
                n = "bs" if pol == "n" else "bsp"
                # collector at the base DC potential (Vcb = 0) but AC ground: separate DC copy of VB
                dcv = ("{bias}" if pol == "n" else "{-bias}") if tool == "lt" else "0"
                L += [f"VCc{k} c{k} 0 {dcv}", f"vse{k} e{k} 0 0", dev_inst(k, d, pol, f"c{k}", n, f"e{k}")]
                probes.append((f"cbe{k}", f"vse{k}"))
            src = "VB"
            extra = [f"VCc{k}" for k, (d, pol) in enumerate(DEVS)]
            bias = CBE_BIAS
        else:
            L.append(f"VC cs 0 {'{bias}' if tool == 'lt' else '0'} AC 1")
            L.append("Ecp csp 0 cs 0 -1")
            for k, (d, pol) in enumerate(DEVS):
                n = "cs" if pol == "n" else "csp"
                L += [f"vsb{k} b{k} 0 0", dev_inst(k, d, pol, n, f"b{k}", "0")]
                probes.append((f"cbc{k}", f"vsb{k}"))
            src, extra, bias = "VC", [], CBC_BIAS
        if tool == "lt":
            L += ac_block(tool, src, bias, probes)
        else:
            out = [".control"]
            for b in bias:
                out += [f"alter {src} dc = {b:g}"]
                for k2, x in enumerate(extra):
                    pol = DEVS[k2][1]
                    out.append(f"alter {x} dc = {b if pol == 'n' else -b:g}")
                out.append(f"ac lin 1 {F:g} {F:g}")
                for lab, s in probes:
                    out += [f"let {lab}_v = imag(i({s}))/(2*3.141592653589793*{F:g})",
                            f"echo RES {lab} {b:g} $&{lab}_v"]
            L += out + ["quit", ".endc"]
        return "\n".join(L + [".end"]) + "\n"
    if tool == "lt":
        L.append(".options plotwinsize=0 numdgt=15")
    else:
        L += [".control", "set filetype=binary", "run", f"write {stem(job)}.raw", "quit", ".endc"]
    return "\n".join(L + [".end"]) + "\n"


def jobs():
    for c in CORNERS:
        for t in TEMPS:
            # DC: one device per deck. A device that needs gmin/source stepping (npn_11v0 in ngspice)
            # otherwise disturbs the pA-level solution of the others in the same matrix.
            for k in range(len(DEVS)):
                yield ("bjt", c, "gummel", t, k)
                yield ("bjt", c, "output", t, k)
        yield ("bjt", c, "cbe", 27, None)
        yield ("bjt", c, "cbc", 27, None)
    for c in RC:
        yield ("nhv", c, "cv", 27, None)
    for t in (-40, 125):
        yield ("nhv", "typical", "cv", t, None)


def stem(job):
    kind, sec, mode, temp, only = job
    return f"{kind}__{sec}__{mode}__T{temp}" + ("" if only is None else f"__{DEVS[only][0]}")


def ac_lt(log: str) -> dict:
    """{label: [values per step]} from LTspice .meas tables (magnitude dB, phase deg)."""
    out = {}
    for blk in log.split("Measurement: ")[1:]:
        lab = blk.split("\n", 1)[0].strip()
        vals = []
        for m in re.finditer(r"^\s*\d+\s+\(([-+0-9.eE]+)dB,([-+0-9.eE]+)[^)]*\)", blk, re.M):
            mag, ph = 10 ** (float(m.group(1)) / 20), float(m.group(2))
            vals.append(mag * math.cos(math.radians(ph)))
        out[lab] = vals
    return out


def ac_ng(log: str) -> dict:
    out = {}
    for m in re.finditer(r"^RES (\S+) (\S+) ([-+0-9.eE]+)", log, re.M):
        out.setdefault(m.group(1), []).append(float(m.group(3)))
    return out


def dc_curves(vecs, mode, xref=None):
    """Per device: currents vs the sweep voltage. LTspice may add one point at the sweep end
    (float rounding); with xref the curves are interpolated onto the reference (ngspice) sweep."""
    x = np.real(np.asarray(next(iter(vecs.values())), float))
    if xref is not None:
        order = np.argsort(x)
        vecs = {k: np.interp(xref, x[order], np.asarray(vv, float)[order]) for k, vv in vecs.items()}
    out = {"_x": x if xref is None else xref}
    if mode == "gummel":
        for k, (d, pol) in enumerate(DEVS):
            if f"i(vic{k})" not in vecs:
                continue
            s = 1 if pol == "n" else -1
            # I(vic), I(vib): current from the drive node into the collector / base (positive for npn)
            out[d] = {"ic": s * np.asarray(vecs[f"i(vic{k})"], float), "ib": s * np.asarray(vecs[f"i(vib{k})"], float)}
    else:
        k = 0
        for d, pol in DEVS:
            s = 1 if pol == "n" else -1
            if f"i(vic{k})" not in vecs:
                k += len(VBE_OUT)
                continue
            out[d] = {}
            for vb in VBE_OUT:
                out[d][f"ic@{vb:g}"] = s * np.asarray(vecs[f"i(vic{k})"], float)
                k += 1
    return out


def rel_err(a, b, floor):
    m = np.abs(a) > floor
    return float(np.max(np.abs(b[m] - a[m]) / np.abs(a[m]))) if m.any() else float("nan")


def vbe_at(ic, target):
    vb = np.arange(GUM[0], GUM[1] + GUM[2] / 2, GUM[2])
    lg = np.log(np.maximum(ic, 1e-30))
    i = np.searchsorted(lg, math.log(target))
    if i == 0 or i >= len(lg):
        return float("nan")
    return float(np.interp(math.log(target), lg[i - 1:i + 1], vb[i - 1:i + 1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-lt", action="store_true")
    ap.add_argument("--ng-results-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    ltdir, ngdir = OUT / "ltspice", OUT / "ngspice"
    for d in (ltdir, ngdir):
        d.mkdir(parents=True, exist_ok=True)
    js = list(jobs())
    for j in js:
        (ltdir / f"{stem(j)}.net").write_text(deck("lt", j))
        (ngdir / f"{stem(j)}.spice").write_text(deck("ng", j), newline="\n")
    warnings = []
    if not args.ng_results_only:
        for f in ngdir.glob("*.raw"):
            f.unlink()
        print(f"running {len(js)} ngspice decks ...", flush=True)
        v.NG_WORK = "/tmp/sky130_ltspice_bjts"
        if not v.run_ng_batch(ngdir, args.jobs):
            warnings.append("ngspice run failed")
    if not args.skip_lt:
        print(f"running {len(js)} LTspice decks ...", flush=True)
        for j in js:
            v.run_lt(ltdir / f"{stem(j)}.net")

    rows, vbe, beta = [], [], []
    for j in js:
        kind, sec, mode, temp, _ = j
        s = stem(j)
        try:
            if mode in ("gummel", "output"):
                ng = dc_curves(v.parse_raw(ngdir / f"{s}.raw"), mode)
                lt = dc_curves(v.parse_raw(ltdir / f"{s}.raw"), mode, xref=ng["_x"])
            else:
                ng = ac_ng((ngdir / f"{s}.spice.log").read_text(errors="replace"))
                lt = ac_lt(v.read_log(ltdir / f"{s}.log"))
        except Exception as e:  # noqa: BLE001
            warnings.append(f"{s}: unreadable ({e})")
            continue
        lwarn = sorted({ln.strip() for ln in v.read_log(ltdir / f"{s}.log").splitlines()
                        if re.search(r"warning|error|unknown|ignor", ln, re.I)})
        if lwarn:
            warnings.append(f"{s}: LTspice: {'; '.join(lwarn)[:300]}")
        if mode == "gummel":
            for d in [d for d, _ in DEVS if d in ng]:
                for q in ("ic", "ib"):
                    a, b = ng[d][q], lt[d][q]
                    rows.append(dict(corner=sec, temp=temp, dev=d, metric=f"gummel {q}",
                                     rel=rel_err(a, b, 1e-12), rel_1n_1m=rel_err(np.where(np.abs(a) < 1e-3, a, 0), b, 1e-9)))
                for tgt in (1e-6, 1e-5):
                    vbe.append(dict(corner=sec, temp=temp, dev=d, ic=tgt, ng=vbe_at(ng[d]["ic"], tgt),
                                    lt=vbe_at(lt[d]["ic"], tgt)))
                for tgt in (1e-6, 1e-5, 1e-4):
                    bb = []
                    for cur in (ng[d], lt[d]):
                        vb_ = vbe_at(cur["ic"], tgt)
                        x = np.arange(GUM[0], GUM[1] + GUM[2] / 2, GUM[2])
                        ib = float(np.exp(np.interp(vb_, x, np.log(np.maximum(cur["ib"], 1e-30))))) if vb_ == vb_ else float("nan")
                        bb.append(tgt / ib if ib else float("nan"))
                    beta.append(dict(corner=sec, temp=temp, dev=d, ic=tgt, ng=bb[0], lt=bb[1]))
        elif mode == "output":
            for d in [d for d, _ in DEVS if d in ng]:
                for q in ng[d]:
                    a, b = ng[d][q], lt[d][q]
                    rows.append(dict(corner=sec, temp=temp, dev=d, metric=f"output {q}",
                                     rel=float(np.max(np.abs(b - a)) / np.max(np.abs(a)))))
        else:
            for lab in ng:
                a, b = np.asarray(ng[lab]), np.asarray(lt.get(lab, []))
                if len(a) != len(b):
                    warnings.append(f"{s} {lab}: {len(a)} ngspice vs {len(b)} LTspice points")
                    continue
                name = NHV[14:] + (" c0-c1" if lab == "c01" else " c0-(b,m5)") if kind == "nhv" else \
                    DEVS[int(lab[3:])][0]
                rows.append(dict(corner=sec, temp=temp, dev=name, metric=mode if kind == "bjt" else "C-V",
                                 rel=float(np.max(np.abs(b - a)) / np.max(np.abs(a))),
                                 ng=a.tolist(), lt=b.tolist()))
    (OUT / "summary.json").write_text(json.dumps(dict(rows=rows, vbe=vbe, beta=beta, warnings=warnings), indent=1))

    def pct(x):
        return "n/a" if x != x else f"{100 * x:.3g} %"
    rep = ["# Bipolar + _nhv VPP validation: LTspice vs ngspice (original sky130A PDK)", "",
           "gummel: Vcb = 0, Vbe 0.2..1.1 V; rel = max relative error where |I| > 1 pA "
           "(rel 1n-1m: only 1 nA..1 mA). output: Vce 0..5 V at Vbe 0.65..0.8 V, % of full scale. "
           "cbe/cbc/C-V: AC 1 MHz capacitance vs bias, worst |dC| / max C. "
           f"Temps {TEMPS} °C (C at 27 °C); BJT corners {' '.join(CORNERS)}, _nhv R/C corners {' '.join(RC)}.", ""]
    if warnings:
        rep += ["## Warnings", ""] + [f"- `{w}`" for w in warnings] + [""]
    rep += ["## Worst error per device and metric (all corners and temperatures)", "",
            "| device | metric | worst | at | worst 1 nA..1 mA |", "|---|---|---|---|---|"]
    keys = list(dict.fromkeys((r["dev"], r["metric"].split(" ")[0] + (" " + r["metric"].split(" ")[1] if r["metric"].startswith("gummel") else "")) for r in rows))
    for dev, met in keys:
        rs = [r for r in rows if r["dev"] == dev and (r["metric"] == met or (met == "output" and r["metric"].startswith("output")))]
        if not rs:
            continue
        w = max(rs, key=lambda r: -1 if r["rel"] != r["rel"] else r["rel"])
        w2 = max((r.get("rel_1n_1m", float("nan")) for r in rs), default=float("nan"))
        rep.append(f"| {dev} | {met} | {pct(w['rel'])} | {w['corner']} {w['temp']} °C | {pct(w2) if 'rel_1n_1m' in w else ''} |")
    rep += ["", "## Vbe at fixed Ic (worst |LTspice - ngspice| over corners)", "",
            "| device | Ic | " + " | ".join(f"{t} °C: ngspice Vbe (tt) / worst dVbe" for t in TEMPS) + " |",
            "|---|---|" + "---|" * len(TEMPS)]
    for d, _ in DEVS:
        for ic in (1e-6, 1e-5):
            cells = []
            for t in TEMPS:
                rs = [r for r in vbe if r["dev"] == d and r["ic"] == ic and r["temp"] == t]
                tt = next(r for r in rs if r["corner"] == "tt")
                dv = max(abs(r["lt"] - r["ng"]) for r in rs)
                cells.append(f"{tt['ng'] * 1e3:.2f} mV / {dv * 1e6:.3g} µV")
            rep.append(f"| {d} | {ic * 1e6:g} µA | " + " | ".join(cells) + " |")
    rep += ["", "## Beta (worst relative difference over corners and temperatures)", "",
            "| device | Ic | ngspice beta (tt 27 °C) | worst rel |", "|---|---|---|---|"]
    for d, _ in DEVS:
        for ic in (1e-6, 1e-5, 1e-4):
            rs = [r for r in beta if r["dev"] == d and r["ic"] == ic]
            tt = next(r for r in rs if r["corner"] == "tt" and r["temp"] == 27)
            w = max(abs(r["lt"] / r["ng"] - 1) for r in rs)
            rep.append(f"| {d} | {ic * 1e6:g} µA | {tt['ng']:.4g} | {pct(w)} |")
    (OUT / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
