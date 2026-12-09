"""Validate the LTspice standard cells against ngspice running the original PDK cell netlists.

LTspice: out/stdcells/sky130_fd_sc_{hd,hvl}.lib (+ one deck through the global-supply wrapper).
ngspice: the PDK netlists from the snapshot (out/stdcells/_src) with the original sky130A models.

Per cell (corners tt ff ss fs sf at 27 C, tt at -40 and 125 C):
  comb    every input combination in Gray-code order (one input toggles per step), each state held T,
          edges 50 ps (hd) / 100 ps (hvl); outputs loaded with 10 / 20 fF
  seq     flip-flop: clock period 2T, D pattern 0 1 1 0 1 0 changing while the clock is low
  dc      diode_2: DIODE swept, current compared
Metrics: 50 % propagation delay per output edge (|dt| in ps and relative), 20-80 % output slew
(relative), output level at the end of each state (|dV|), supply charge over the run (dynamic
energy, relative; flip-flops from the first clock edge, as Q is arbitrary before it).
Leakage: separate DC decks, supply current in every input state (LTspice .step + .op, ngspice
alter + op); the transient supply current is still settling at the nA level 2 ns after an edge.
Outputs out/validation/stdcells/report.md and summary.json.
Usage: python tools/validate_stdcells.py [--skip-lt] [--ng-results-only] [--jobs 4]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as v  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

ROOT = v.ROOT
OUT = v.VAL / "stdcells"
STD = ROOT / "out" / "stdcells"
SRC = STD / "_src" / "libs.ref"
MOSLIB = ROOT / "out" / "sky130_ltspice.lib"
PASLIB = ROOT / "out" / "sky130_passives.lib"
CONDS = [("tt", 27), ("ff", 27), ("ss", 27), ("fs", 27), ("sf", 27), ("tt", -40), ("tt", 125)]
LIBV = {"hd": dict(vdd=1.8, T=2e-9, edge=50e-12, cload=10e-15),
        "hvl": dict(vdd=5.0, T=4e-9, edge=100e-12, cload=20e-15)}

# (lib, cell, kind, inputs, outputs, extra): extra = input swing / extra supplies / loads / flavour
CELLS = [
    ("hd", "inv_1", "comb", ["A"], ["Y"], {}),
    ("hd", "inv_1", "comb", ["A"], ["Y"], {"global": True}),
    ("hd", "inv_4", "comb", ["A"], ["Y"], {}),
    ("hd", "buf_2", "comb", ["A"], ["X"], {}),
    ("hd", "nand2_1", "comb", ["A", "B"], ["Y"], {}),
    ("hd", "nor2_1", "comb", ["A", "B"], ["Y"], {}),
    ("hd", "xor2_1", "comb", ["A", "B"], ["X"], {}),
    ("hd", "mux2_1", "comb", ["A0", "A1", "S"], ["X"], {}),
    ("hd", "a21oi_1", "comb", ["A1", "A2", "B1"], ["Y"], {}),
    ("hd", "o21ai_1", "comb", ["A1", "A2", "B1"], ["Y"], {}),
    ("hd", "dlygate4sd3_1", "comb", ["A"], ["X"], {"T": 4e-9}),
    ("hd", "dfxtp_1", "seq", ["CLK", "D"], ["Q"], {}),
    ("hd", "conb_1", "comb", [], ["HI", "LO"], {"rload": {"HI": "0", "LO": "vdd"}}),
    ("hd", "diode_2", "dc", ["DIODE"], [], {}),
    ("hvl", "inv_1", "comb", ["A"], ["Y"], {}),
    ("hvl", "nand2_1", "comb", ["A", "B"], ["Y"], {}),
    ("hvl", "xor2_1", "comb", ["A", "B"], ["X"], {}),
    ("hvl", "schmittbuf_1", "comb", ["A"], ["X"], {}),
    ("hvl", "dfxtp_1", "seq", ["CLK", "D"], ["Q"], {}),
    ("hvl", "lsbuflv2hv_1", "comb", ["A"], ["X"], {"vin": 1.8, "lvpwr": 1.8}),
    ("hvl", "lsbufhv2lv_1", "comb", ["A"], ["X"], {"vout": 1.8, "lvpwr": 1.8}),
    ("hvl", "conb_1", "comb", [], ["HI", "LO"], {"rload": {"HI": "0", "LO": "vdd"}}),
]
SEQ_D = [0, 1, 1, 0, 1, 0]


def full(lib, cell):
    return f"sky130_fd_sc_{lib}__{cell}"


def name(c):
    lib, cell, _, _, _, ex = c
    return f"{lib}__{cell}" + ("__g" if ex.get("global") else "")


def stem(c, corner, temp, mode="tran"):
    s = f"{name(c)}__{corner}__{temp:+d}".replace("+", "p").replace("-", "m")
    return s + ("__leak" if mode == "leak" else "")


def ports(lib, cell):
    f = SRC / f"sky130_fd_sc_{lib}" / "spice" / f"sky130_fd_sc_{lib}.spice"
    lines = f.read_text().splitlines()
    head = f".subckt {full(lib, cell)} "
    i = next(k for k, ln in enumerate(lines) if ln.startswith(head))
    toks = lines[i].split()[2:]
    while lines[i + 1].startswith("+"):
        i += 1
        toks += lines[i][1:].split()
    return toks


def gray(n):
    return [i ^ (i >> 1) for i in range(2 ** n)]


def timing(c):
    lib, _, kind, ins, _, ex = c
    p = dict(LIBV[lib])
    p.update({k: ex[k] for k in ("T",) if k in ex})
    vin = ex.get("vin", p["vdd"])
    if kind == "seq":
        n = len(SEQ_D)
        T = p["T"]
        clk = [(0.0, 0.0)]
        dpl = [(0.0, 0.0)]
        for k in range(n):
            t0 = (2 * k + 1) * T              # clock rises at odd T
            clk += [(t0, 0.0), (t0 + p["edge"], vin), (t0 + T, vin), (t0 + T + p["edge"], 0.0)]
            td = (2 * k + 0.5) * T            # D changes while the clock is low
            prev = SEQ_D[k - 1] if k else 0
            dpl += [(td, prev * vin), (td + p["edge"], SEQ_D[k] * vin)]
        return {"CLK": clk, "D": dpl}, (2 * n + 1) * T, [(2 * k + 1) * T for k in range(n)] + [(2 * n + 1) * T]
    seq = gray(len(ins)) + [0] if ins else [0]
    T = p["T"]
    pwl = {i: [(0.0, 0.0)] for i in ins}
    for k in range(1, len(seq)):
        for b, i in enumerate(ins):
            old, new = (seq[k - 1] >> b) & 1, (seq[k] >> b) & 1
            if old != new:
                t0 = k * T
                pwl[i] += [(t0, old * vin), (t0 + p["edge"], new * vin)]
    ends = [(k + 1) * T for k in range(len(seq))]
    return pwl, len(seq) * T, ends


def deck(sim, c, corner, temp, mode="tran"):
    lib, cell, kind, ins, outs, ex = c
    p = LIBV[lib]
    vdd = p["vdd"]
    pr = ports(lib, cell)
    conn = {"VGND": "0", "VNB": "0", "VPB": "vdd", "VPWR": "vdd", "LVPWR": "lvpwr"}
    L = [f"* {name(c)} {corner} {temp} C ({sim})"]
    if sim == "lt":
        L += [f'.lib "{MOSLIB.as_posix()}" {corner}', f'.lib "{PASLIB.as_posix()}" typical',
              f'.include "{(STD / f"sky130_fd_sc_{lib}" ).as_posix()}{"_global" if ex.get("global") else ""}.lib"',
              ".options plotwinsize=0 numdgt=15"]
    else:
        L += [f".lib {v.NG_PDK}/libs.tech/ngspice/sky130.lib.spice {corner}",
              f".include sky130_fd_sc_{lib}.cells"]
    L += [f".temp {temp}", ".options reltol=1e-4 abstol=1e-15 vntol=1e-7"]
    if ex.get("global") and sim == "lt":
        L.append(f"Vdd $G_VPWR 0 {vdd}")
        L.append(f"X1 {' '.join(conn.get(q, q.lower()) for q in pr if q not in ('VGND', 'VNB', 'VPB', 'VPWR'))} "
                 f"{full(lib, cell)}_g")
    else:
        L.append(f"Vdd vdd 0 {vdd}")
        L.append(f"X1 {' '.join(conn.get(q, q.lower()) for q in pr)} {full(lib, cell)}")
    if "LVPWR" in pr:
        L.append(f"Vlv lvpwr 0 {ex['lvpwr']}")
    save = [f"v({o.lower()})" for o in outs] + ["i(vdd)"]
    vin = ex.get("vin", vdd)
    if kind == "dc":
        L += ["Vd diode 0 0", ".dc Vd -0.8 1.8 0.01"]
        save = ["i(vd)"]
    elif mode == "leak":                 # DC operating point in every input state
        st = gray(len(ins))
        if sim == "lt":
            for b, i in enumerate(ins):
                tab = ",".join(f"{k},{((g >> b) & 1) * vin:g}" for k, g in enumerate(st))
                L.append(f"V{i.lower()} {i.lower()} 0 {{table(st,{tab})}}")
            L += [f".step param st 0 {len(st) - 1} 1", ".op"]
        else:
            L += [f"V{i.lower()} {i.lower()} 0 0" for i in ins]
            ctl = [".control"]
            for k, g in enumerate(st):
                ctl += [f"alter v{i.lower()} dc={((g >> b) & 1) * vin:g}" for b, i in enumerate(ins)]
                ctl += ["op", "let lk = i(vdd)", f"echo LEAK {k} $&lk"]
            ctl += ["quit", ".endc"]
        save = ["i(vdd)"]
    else:
        pwl, tstop, _ = timing(c)
        for i in ins:
            pts = " ".join(f"{t:.6g} {y:.6g}" for t, y in pwl[i])
            L.append(f"V{i.lower()} {i.lower()} 0 PWL({pts})")
            save.append(f"v({i.lower()})")
        for o in outs:
            if "rload" in ex:
                L.append(f"Rl{o.lower()} {o.lower()} {ex['rload'][o]} 10k")
            else:
                L.append(f"Cl{o.lower()} {o.lower()} 0 {p['cload']:g}")
        ms = p["edge"] / 25           # max step 2 ps (hd) / 4 ps (hvl): 20-80 % slews are ~15 ps
        L.append(f".tran 0 {tstop:.6g} 0 {ms:.3g}" if sim == "lt" else f".tran {ms / 20:.3g} {tstop:.6g} 0 {ms:.3g}")
    L.append(".save " + " ".join(save))
    if sim == "ng" and mode == "leak":
        L += ctl
    elif sim == "ng":
        L += [".control", "set filetype=binary", "run", f"write {stem(c, corner, temp)}.raw", "quit", ".endc"]
    L.append(".end")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ metrics
def crossings(t, y, lev):
    """Times where y crosses lev, with direction (+1 rising, -1 falling), linear interpolation."""
    s = np.sign(y - lev)
    idx = np.where(s[:-1] * s[1:] < 0)[0]
    out = []
    for i in idx:
        tc = t[i] + (lev - y[i]) * (t[i + 1] - t[i]) / (y[i + 1] - y[i])
        out.append((tc, 1 if y[i + 1] > y[i] else -1))
    return out


def edges(t, y, lo, hi):
    """Output edges: (t50, direction, 20-80 % slew) per 50 % crossing."""
    res = []
    c50 = crossings(t, y, lo + 0.5 * (hi - lo))
    c20 = crossings(t, y, lo + 0.2 * (hi - lo))
    c80 = crossings(t, y, lo + 0.8 * (hi - lo))
    for tc, d in c50:
        a = [x for x, dd in c20 if dd == d and abs(x - tc) < 2e-9]
        b = [x for x, dd in c80 if dd == d and abs(x - tc) < 2e-9]
        sl = abs(min(b, key=lambda x: abs(x - tc)) - min(a, key=lambda x: abs(x - tc))) if a and b else np.nan
        res.append((tc, d, sl))
    return res


def at(t, y, tq):
    return float(np.interp(tq, t, y))


def compare(c, ng, lt):
    lib, cell, kind, ins, outs, ex = c
    p = dict(LIBV[lib])
    p.update({k: ex[k] for k in ("T",) if k in ex})
    m = {}
    if kind == "dc":
        a = ng["i(vd)"]
        b = lt["i(vd)"]
        x = np.arange(-0.8, 1.8 + 1e-9, 0.01)[:len(a)]
        mask = (np.abs(a) > 1e-9) & (np.abs(x) >= 0.05)      # away from the zero crossing
        m["I rel"] = float(np.max(np.abs(b[mask] / a[mask] - 1))) if mask.any() else 0.0
        return m
    _, tstop, ends = timing(c)
    tn, tl = ng["time"], lt["time"]
    vout = ex.get("vout", p["vdd"])
    # input edges (for delays)
    in_ev = []
    vin = ex.get("vin", p["vdd"])
    for i in ins:
        in_ev += [tc for tc, _ in crossings(tn, ng[f"v({i.lower()})"], vin / 2)]
    in_ev.sort()
    dts, drel, srel, dv = [], [], [], []
    for o in outs:
        t0 = 1.5 * p["T"] if kind == "seq" else 0.0
        en = [e for e in edges(tn, ng[f"v({o.lower()})"], 0, vout) if e[0] > t0]
        el = [e for e in edges(tl, lt[f"v({o.lower()})"], 0, vout) if e[0] > t0]
        if len(en) != len(el) or any(a[1] != b[1] for a, b in zip(en, el)):
            m["edge mismatch"] = f"{o}: {len(en)} ngspice vs {len(el)} LTspice edges"
            continue
        for (ta, _, sa), (tb, _, sb) in zip(en, el):
            dts.append(abs(tb - ta))
            prev = [x for x in in_ev if x < ta]
            if prev:
                d = ta - prev[-1]
                drel.append(abs(tb - ta) / d if d > 0 else 0.0)
            if sa == sa and sb == sb and sa > 0:
                srel.append(abs(sb / sa - 1))
        for te in ends:
            tq = min(te, tstop) - 0.02 * p["T"]
            if tq < t0:
                continue
            dv.append(abs(at(tl, lt[f"v({o.lower()})"], tq) - at(tn, ng[f"v({o.lower()})"], tq)))
    m["edges"] = len(dts)
    m["delay |dt| ps"] = max(dts) * 1e12 if dts else 0.0
    m["delay rel"] = max(drel) if drel else 0.0
    m["slew rel"] = max(srel) if srel else 0.0
    m["level |dV| mV"] = max(dv) * 1e3 if dv else 0.0
    t0 = 1.5 * p["T"] if kind == "seq" else 0.0   # flip-flop: Q is arbitrary until the first clock edge has acted
    qa = np.trapezoid(ng["i(vdd)"][tn >= t0], tn[tn >= t0])
    qb = np.trapezoid(lt["i(vdd)"][tl >= t0], tl[tl >= t0])
    m["charge rel"] = abs(qb / qa - 1) if qa != 0 else 0.0
    return m


def run_lt(net: Path, warnings: list) -> None:
    """LTspice batch run with a time limit and one retry: a deck that normally takes seconds once
    hung for > 15 min in batch mode and ran in 5 s when repeated."""
    for attempt in (1, 2):
        try:
            for ext in (".raw", ".log"):
                net.with_suffix(ext).unlink(missing_ok=True)
            subprocess.run([str(v.LTSPICE), "-b", net.name], cwd=net.parent, timeout=300)
            return
        except subprocess.TimeoutExpired:
            warnings.append(f"{net.stem}: LTspice timed out (attempt {attempt})")


def leak_compare(ngl: Path, ltraw: Path) -> float:
    a = [float(x) for x in re.findall(r"^LEAK \d+ (\S+)", ngl.read_text(errors="replace"), re.M)]
    b = list(v.parse_raw(ltraw)["i(vdd)"])
    if not a or len(a) != len(b):
        raise ValueError(f"{len(a)} ngspice vs {len(b)} LTspice leakage points")
    return max(abs(y / x - 1) for x, y in zip(a, b) if abs(x) > 1e-13)


def pct(x):
    return "n/a" if x is None else f"{100 * x:.3g} %"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-lt", action="store_true")
    ap.add_argument("--ng-results-only", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", nargs="*", help="cell names (e.g. hd__inv_1) to run")
    args = ap.parse_args()
    ltdir, ngdir = OUT / "ltspice", OUT / "ngspice"
    for d in (ltdir, ngdir):
        d.mkdir(parents=True, exist_ok=True)
    for lib in LIBV:
        src = SRC / f"sky130_fd_sc_{lib}" / "spice" / f"sky130_fd_sc_{lib}.spice"
        # not *.spice: run_ng_batch runs every *.spice file in the folder as a deck
        (ngdir / f"sky130_fd_sc_{lib}.cells").write_bytes(src.read_bytes())
    js = [(c, co, t) for c in CELLS for co, t in CONDS if not args.only or name(c) in args.only]
    lk = [(c, co, t) for c, co, t in js if c[2] == "comb" and c[3] and not c[5].get("global")]
    for c, co, t in js:
        (ltdir / f"{stem(c, co, t)}.net").write_text(deck("lt", c, co, t))
        (ngdir / f"{stem(c, co, t)}.spice").write_text(deck("ng", c, co, t), newline="\n")
    for c, co, t in lk:
        (ltdir / f"{stem(c, co, t, 'leak')}.net").write_text(deck("lt", c, co, t, "leak"))
        (ngdir / f"{stem(c, co, t, 'leak')}.spice").write_text(deck("ng", c, co, t, "leak"), newline="\n")
    warnings = []
    if not args.ng_results_only:
        print(f"running {len(js) + len(lk)} ngspice decks ...", flush=True)
        v.NG_WORK = "/tmp/sky130_ltspice_stdcells"
        if not v.run_ng_batch(ngdir, args.jobs):
            warnings.append("ngspice run failed")
    if not args.skip_lt:
        print(f"running {len(js) + len(lk)} LTspice decks ...", flush=True)
        for c, co, t in js:
            run_lt(ltdir / f"{stem(c, co, t)}.net", warnings)
        for c, co, t in lk:
            run_lt(ltdir / f"{stem(c, co, t, 'leak')}.net", warnings)

    rows = []
    for c, co, t in js:
        s = stem(c, co, t)
        try:
            ng = v.parse_raw(ngdir / f"{s}.raw")
            lt = v.parse_raw(ltdir / f"{s}.raw")
            m = compare(c, ng, lt)
        except Exception as e:  # noqa: BLE001
            warnings.append(f"{s}: unreadable ({e})")
            continue
        lwarn = sorted({ln.strip() for ln in v.read_log(ltdir / f"{s}.log").splitlines()
                        if re.search(r"warning|error|unknown|ignor", ln, re.I)
                        and "conductance reset" not in ln})
        if lwarn:
            warnings.append(f"{s}: LTspice: {'; '.join(lwarn)[:300]}")
        if "edge mismatch" in m:
            warnings.append(f"{s}: {m['edge mismatch']}")
        if (c, co, t) in lk:
            sl = stem(c, co, t, "leak")
            try:
                m["leakage rel"] = leak_compare(ngdir / f"{sl}.spice.log", ltdir / f"{sl}.raw")
            except Exception as e:  # noqa: BLE001
                warnings.append(f"{sl}: unreadable ({e})")
        rows.append(dict(cell=name(c), kind=c[2], corner=co, temp=t, **m))

    keys = ["delay |dt| ps", "delay rel", "slew rel", "level |dV| mV", "leakage rel", "charge rel"]
    rep = ["# Standard-cell validation: LTspice vs ngspice (original sky130A PDK cell netlists)", "",
           "Transient per cell, corners tt ff ss fs sf at 27 C and tt at -40 / 125 C. hd at 1.8 V "
           "(edges 50 ps, 10 fF load), hvl at 5 V (100 ps, 20 fF; level shifters with LVPWR = 1.8 V).",
           "`inv_1__g` runs LTspice through the global-supply wrapper. diode_2: DC current, DIODE "
           "-0.8..1.8 V (|V| < 50 mV excluded). Delay = output 50 % crossing minus the last input 50 % crossing. "
           "Leakage: DC supply current in every input state. Max time step 2 ps (hd) / 4 ps (hvl).", "",
           "## Worst case per cell over all conditions", "",
           "| cell | edges | delay Δt | delay rel | slew rel | level ΔV | leakage rel | charge rel |",
           "|---|---|---|---|---|---|---|---|"]
    summ = {}
    for c in CELLS:
        rs = [r for r in rows if r["cell"] == name(c)]
        if not rs:
            continue
        if c[2] == "dc":
            w = max(r["I rel"] for r in rs)
            summ[name(c)] = {"I rel": w}
            rep.append(f"| {name(c)} | DC | | | | | I: {pct(w)} | |")
            continue
        w = {k: max(r.get(k, 0.0) for r in rs) for k in keys}
        w["leakage rel"] = max((r["leakage rel"] for r in rs if "leakage rel" in r), default=None)
        w["edges"] = rs[0]["edges"]
        summ[name(c)] = w
        rep.append(f"| {name(c)} | {w['edges']} | {w['delay |dt| ps']:.3g} ps | {pct(w['delay rel'])} | "
                   f"{pct(w['slew rel'])} | {w['level |dV| mV']:.3g} mV | {pct(w['leakage rel'])} | "
                   f"{pct(w['charge rel'])} |")
    rep += ["", "## Per condition", "", "| cell | corner | temp | delay Δt | delay rel | leakage rel | charge rel |",
            "|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["kind"] == "dc":
            rep.append(f"| {r['cell']} | {r['corner']} | {r['temp']} | | | I: {pct(r['I rel'])} | |")
        else:
            rep.append(f"| {r['cell']} | {r['corner']} | {r['temp']} | {r['delay |dt| ps']:.3g} ps | "
                       f"{pct(r['delay rel'])} | {pct(r.get('leakage rel'))} | {pct(r['charge rel'])} |")
    rep += ["", "## Warnings", ""] + ([f"* {w}" for w in warnings] or ["none"])
    (OUT / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1, sort_keys=True))
    print("\n".join(rep[:40]))


if __name__ == "__main__":
    main()
