"""High-voltage composite MOSFETs (g5v0d16v0, 20v0 family): LTspice (this library) vs ngspice (PDK).

SHELVED with the HV devices (needs `convert.py --hv`). Never completed a run: expect ~136 decks per
corner; keep ngspice parallelism modest, the PDK decks are heavy.

  python tools/validate_hv.py [--ng-results-only] [--skip-lt] [--corners tt ...]

Per corner and temperature (-40/27/125 C): Id-Vgs at |Vds| = 0.1 V and the rated drain voltage,
Id-Vds at four |Vgs|; at 27 C also Cgg / Cdd from slow ramps (charge-based, like validate.py).
Cases cover every core bin of g5v0d16v0, explicit drain/source junction areas, m=2 and every
20v0 variant (fixed geometry in the PDK). Report: out/validation/hv/report.md
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import validate as v  # noqa: E402
from devices import CORNERS  # noqa: E402

OUT = v.VAL / "hv"
LIB = v.ROOT / "out" / "sky130_ltspice.lib"
TEMPS = [-40, 27, 125]
TRAMP = 1e-6

def j16(w, m=""):
    """g5v0d16v0 drain/source junctions as xschem's symbol computes them (0.29 um diffusion). The PDK
    default ad=pd=0 makes ngspice's junction diode zero-area with rs/area series R: its operating
    point fails ("trouble with ...diode_ps2nw"), so every case gives explicit areas."""
    d = 0.29
    return f"w={w} " + f"ad={w * d:g} as={w * d:g} pd={2 * (w + d):g} ps={2 * (w + d):g}" + (f" m={m}" if m else "")


# (case id, subckt, polarity, extra pins after d g s b, params, |Vg| max, |Vd| max)
CASES = [
    ("n16_w5_l0.7", "nfet_g5v0d16v0", "n", "", j16(5) + " l=0.7", 5.0, 16.0),
    ("n16_w20_l0.7", "nfet_g5v0d16v0", "n", "", j16(20) + " l=0.7", 5.0, 16.0),
    ("n16_w50_l0.7", "nfet_g5v0d16v0", "n", "", j16(50) + " l=0.7", 5.0, 16.0),
    ("n16_w20_l2.2", "nfet_g5v0d16v0", "n", "", j16(20) + " l=2.2", 5.0, 16.0),
    ("n16_w5_l2.2", "nfet_g5v0d16v0", "n", "", j16(5) + " l=2.2", 5.0, 16.0),
    ("n16_w20_l0.7_m2", "nfet_g5v0d16v0", "n", "", j16(20, 2) + " l=0.7", 5.0, 16.0),
    ("p16_w5_l0.66", "pfet_g5v0d16v0", "p", "", j16(5) + " l=0.66", 5.0, 16.0),
    ("p16_w20_l0.66", "pfet_g5v0d16v0", "p", "", j16(20) + " l=0.66", 5.0, 16.0),
    ("p16_w20_l2.16", "pfet_g5v0d16v0", "p", "", j16(20) + " l=2.16", 5.0, 16.0),
    ("p16_w10_l0.66_m2", "pfet_g5v0d16v0", "p", "", j16(10, 2) + " l=0.66", 5.0, 16.0),
    ("n20", "nfet_20v0", "n", "", "", 5.0, 20.0),
    ("n20_m2", "nfet_20v0", "n", "", "m=2", 5.0, 20.0),
    ("n20_nvt", "nfet_20v0_nvt", "n", "", "", 5.0, 20.0),
    ("n20_zvt", "nfet_20v0_zvt", "n", "", "", 5.0, 20.0),
    ("n20_iso", "nfet_20v0_iso", "n", " 0", "", 5.0, 20.0),
    ("n20_reverse_iso", "nfet_20v0_reverse_iso", "n", " 0", "", 5.0, 20.0),
    ("p20", "pfet_20v0", "p", "", "", 5.0, 20.0),
]
ANALYSES = ["idvg", "idvd", "cgg", "cdd"]
VG0 = -1.0        # Id-Vgs starts below 0 V (native / zero-Vt devices conduct at 0 V)


def build(tool, corner, analysis, temp, i, rawname=None):
    """One deck per case (a hard-to-converge device then only slows its own deck). DC sweeps drive the
    case from two normalised control sources (x: gate, y: drain, 0..1) through VCVS."""
    L = [f"* hv validation {tool} {corner} {analysis} T={temp}",
         f'.lib "{LIB}" {corner}' if tool == "lt" else f".lib {v.NG_PDK}/libs.tech/ngspice/sky130.lib.spice {corner}",
         f".temp {temp}"]
    for i, c in [(i, CASES[i])]:
        cid, sub, pol, extra, params, vg, vd = c
        s = 1 if pol == "n" else -1
        if analysis == "cgg":
            L += [f"VG{i} g{i} 0 PWL(0 0 20n 0 {TRAMP + 20e-9:.4g} {s * vg:g})", f"VD{i} d{i} 0 0"]
        elif analysis == "cdd":
            L += [f"VG{i} g{i} 0 0", f"VD{i} d{i} 0 PWL(0 0 20n 0 {TRAMP + 20e-9:.4g} {s * vd:g})"]
        else:   # controls: vx (gate fraction), vy (drain fraction), both 0..1
            L += [f"EG{i} gi{i} 0 x 0 {s * vg:g}" if analysis == "idvd" else f"EG{i} gi{i} 0 x 0 {s * (vg - VG0):g}",
                  f"VG{i} g{i} gi{i} {0 if analysis == 'idvd' else s * VG0:g}",
                  f"ED{i} di{i} 0 y 0 {s * vd:g}", f"VD{i} d{i} di{i} 0"]
        L.append(f"X{i} d{i} g{i} 0 0{extra} sky130_fd_pr__{sub} {params}".rstrip())
    if analysis == "idvg":
        L += ["VX x 0 0", "VY y 0 0", ".dc VX 0 1 0.004 VY 0.1 1 0.9"]   # |Vds| = 10 % and 100 % of vd
    elif analysis == "idvd":
        L += ["VX x 0 0", "VY y 0 0", ".dc VY 0 1 0.004 VX 0.25 1 0.25"]
    else:
        L.append(f".tran 2n {TRAMP + 20e-9:.4g} 0 2n")
    opt = "reltol=1e-5 abstol=1e-15 vntol=1e-9" if analysis in ("idvg", "idvd") else "reltol=1e-4 abstol=1e-15 vntol=1e-7"
    if tool == "lt":
        L += [f".options plotwinsize=0 numdgt=15 {opt}", f".save I(VD{i}) I(VG{i})", ".end"]
    else:
        L += [f".options {opt}", f".save i(vd{i}) i(vg{i})",
              ".control", "set filetype=binary", "run", f"write {rawname}", "quit", ".endc", ".end"]
    return "\n".join(L) + "\n"


def jobs(corners):
    for c in corners:
        for i in range(len(CASES)):
            for t in TEMPS:
                for a in ("idvg", "idvd"):
                    yield c, a, t, i
            for a in ("cgg", "cdd"):
                yield c, a, 27, i


def stem(c, a, t, i):
    return f"{CASES[i][0]}__{c}__{a}__T{t}"


def curves(vecs, analysis, i):
    """{case: [(x, y), ...]} sign-normalised drain current (DC) or C (ramps)."""
    out = {}
    for i, c in [(i, CASES[i])]:
        s = 1 if c[2] == "n" else -1
        idr = -s * np.asarray(vecs[f"i(vd{i})"], float)   # current into the drain terminal
        if analysis == "idvg":
            n = len(idr) // 2
            x = np.linspace(VG0, c[5], n)
            out[c[0]] = [(x, idr[:n]), (x, idr[n:2 * n])]
        elif analysis == "idvd":
            n = len(idr) // 4
            x = np.linspace(0, c[6], n)
            out[c[0]] = [(x, idr[k * n:(k + 1) * n]) for k in range(4)]
        else:
            t = np.abs(np.asarray(vecs["time"], float))
            vmax = c[5] if analysis == "cgg" else c[6]
            rate = vmax / TRAMP
            xs = np.linspace(0.05 * vmax, 0.95 * vmax, 60)
            tq = 20e-9 + xs / rate
            probe = f"i(vg{i})" if analysis == "cgg" else f"i(vd{i})"
            q = -s * np.asarray(vecs[probe], float)
            out[c[0]] = [(xs, np.interp(tq, t, q) / rate)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corners", nargs="*", default=CORNERS)
    ap.add_argument("--skip-lt", action="store_true")
    ap.add_argument("--ng-results-only", action="store_true")
    args = ap.parse_args()
    ltdir, ngdir = OUT / "ltspice", OUT / "ngspice"
    ltdir.mkdir(parents=True, exist_ok=True)
    ngdir.mkdir(parents=True, exist_ok=True)
    js = list(jobs(args.corners))
    for c, a, t, i in js:
        s = stem(c, a, t, i)
        (ltdir / f"{s}.net").write_text(build("lt", c, a, t, i), encoding="ascii")
        (ngdir / f"{s}.spice").write_text(build("ng", c, a, t, i, f"{s}.raw"), encoding="ascii", newline="\n")
    warnings = []
    if not args.ng_results_only:
        v.NG_WORK = "/tmp/sky130_ltspice_hv"
        print(f"running {len(js)} ngspice decks ...", flush=True)
        if not v.run_ng_batch(ngdir, 12):
            raise SystemExit("ngspice run failed")
    if not args.skip_lt:
        print(f"running {len(js)} LTspice decks ...", flush=True)
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda j: v.run_lt(ltdir / f"{stem(*j)}.net"), js))
    rows = []
    for c, a, t, i in js:
        s = stem(c, a, t, i)
        try:
            ng = curves(v.parse_raw(ngdir / f"{s}.raw"), a, i)
            lt = curves(v.parse_raw(ltdir / f"{s}.raw"), a, i)
        except Exception as e:  # noqa: BLE001
            warnings.append(f"{s}: {e}")
            continue
        log = v.read_log(ltdir / f"{s}.log")
        for ln in log.splitlines():
            if any(k in ln.lower() for k in ("error", "unknown", "singular", "failed")):
                warnings.append(f"{s}: LTspice: {ln.strip()}")
        for cid in ng:
            m = v.compare(ng[cid], lt[cid], None if a in ("idvg", "idvd") else 1e-3)
            rows.append(dict(corner=c, temp=t, analysis=a, case=cid, **m))
    (OUT / "summary.json").write_text(json.dumps(dict(rows=rows, warnings=warnings), indent=1))
    rep = ["# High-voltage composite MOSFETs: LTspice vs ngspice", "",
           f"Corners {' '.join(args.corners)}; DC at {TEMPS} °C (Id–Vgs from {VG0} V to |Vg|max at |Vds| = 10 % "
           "and 100 % of the rated drain voltage; Id–Vds at 25/50/75/100 % of |Vg|max), Cgg/Cdd ramps at 27 °C. "
           "`fs` = max error / curve maximum, `rel` = max relative error where |I| > 1 nA.", ""]
    if warnings:
        rep += ["## Warnings", ""] + [f"- `{w}`" for w in warnings[:40]] + [""]
    rep += ["| case | Id–Vgs fs | Id–Vgs rel | Id–Vds fs | Id–Vds rel | Cgg fs | Cdd fs | worst at |", "|---|---|---|---|---|---|---|---|"]
    for c in CASES:
        rs = [r for r in rows if r["case"] == c[0]]
        cell = []
        for a, k in (("idvg", "fs"), ("idvg", "rel"), ("idvd", "fs"), ("idvd", "rel"), ("cgg", "fs"), ("cdd", "fs")):
            x = [r[k] for r in rs if r["analysis"] == a]
            cell.append(f"{max(x):.2e}" if x else "-")
        w = max(rs, key=lambda r: r["fs"]) if rs else None
        where = f"{w['analysis']} {w['corner']} {w['temp']} °C" if w else "-"
        rep.append(f"| {c[0]} | " + " | ".join(cell) + f" | {where} |")
    (OUT / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
