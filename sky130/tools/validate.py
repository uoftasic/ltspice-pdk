"""Step 5: validate out/sky130_ltspice.lib (LTspice) against the original PDK in ngspice.

For every device x corner it sweeps a W/L/nf grid (min L, bin edges, long/wide, multi-finger):
  idvg  Id-Vgs at |Vds| = 0.05 V (lin) and vd (sat)  -> also gm/Id     (vg, vd per device, devices.py;
  idvd  Id-Vds at |Vgs| = vg/3, 5vg/9, 7vg/9, vg                       1.8 V for the 1.8 V devices)
  cgg   Cgg(Vgs) at Vds=0, small-signal AC (1 MHz) at CV_N bias points
  cdd   Cdd(Vds) at Vgs=0, likewise          (exercises the auto ad/as/pd/ps)
        AC, not a transient ramp: on the slow 10.5 V ramps the two simulators' integration error
        (LTspice trap ringing, or gear start-up) showed up as tens of % "capacitance" differences
        that the models do not have (same card: identical AC Cdd in both).
ngspice runs in the Docker container (PDK copied to /tmp/sky130A with its original layout and the
PDK spinit as .spiceinit). If Docker is unavailable, the ngspice decks + run script are still written
to out/validation/ngspice/ for manual use (run_ngspice.sh), and re-running with --ng-results-only parses them.

  python tools/validate.py [--corners tt ff ...] [--devices nfet_01v8 ...] [--jobs 6]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402
from devices import CORNERS, DEVICES  # noqa: E402

ROOT = sp.ROOT
VAL = ROOT / "out" / "validation"
LTSPICE = Path(os.environ.get("LTSPICE_EXE", r"C:\Program Files\ADI\LTspice\LTspice.exe"))
LIB = ROOT / "out" / "sky130_ltspice.lib"
# Optional: the earlier fixed-card LTspice port, compared in the report when SKY130_OLD_LIB names it.
OLD_LIB = Path(os.environ["SKY130_OLD_LIB"]) if os.environ.get("SKY130_OLD_LIB") else None
OLD_MODELS = {"nfet_01v8": "sky130_nmos_130", "pfet_01v8": "sky130_pmos_130"}
CONTAINER = os.environ.get("LTSPICE_PDK_CONTAINER", "chipalooza-sky130")
NG_PDK = "/tmp/sky130A"
NG_BIN = "/foss/tools/bin/ngspice"
NG_WORK = "/tmp/sky130_ltspice_val"
ANALYSES = ["idvg", "idvd", "cgg", "cdd"]
VMAX = 1.8
CV_N = 23            # C-V bias points, 0 .. vmax
CV_F = 1e6           # C-V AC frequency
EDGE_REL = 5e-3      # bin-edge probe offset (relative)
IFLOOR = 1e-9        # relative-error floor for currents [A]


# ------------------------------------------------------------------ geometry
@dataclass
class Geom:
    k: int
    L: float
    W: float
    nf: int = 1
    tag: str = "grid"
    edge: tuple | None = None     # (axis, edge_value, fixed_other, offset_index)
    bin: int = -1

    def per_finger_w(self):
        return self.W / self.nf

    def junction(self, ext=0.29):
        nf, w = self.nf, self.W
        return dict(ad=math.floor((nf + 1) / 2) * w / nf * ext, as_=math.floor((nf + 2) / 2) * w / nf * ext,
                    pd=2 * math.floor((nf + 1) / 2) * (w / nf + ext), ps=2 * math.floor((nf + 2) / 2) * (w / nf + ext),
                    nrd=ext / w, nrs=ext / w)


_TT_DECK = None


def load_bins(dev):
    """[(index, lmin, lmax, wmin, wmax)] in microns, from the tt cards (identical in all corners)."""
    global _TT_DECK
    if _TT_DECK is None:
        _TT_DECK = sp.load(sp.NGSPICE / "sky130.lib.spice", lib_section="tt")
    deck = _TT_DECK
    out = []
    for m in deck.models:
        if m.name.startswith(DEVICES[dev]["model"] + "."):
            out.append((int(m.name.rsplit(".", 1)[1]),) + tuple(float(m.get(k)) * 1e6 for k in ("lmin", "lmax", "wmin", "wmax")))
    return sorted(out)


def find_bin(bins, L, Wf):
    for b in bins:
        if b[1] <= L * (1 + 1e-9) and L < b[2] * (1 - 1e-9) and b[3] <= Wf * (1 + 1e-9) and Wf < b[4] * (1 - 1e-9):
            return b[0]
    return -1


def r(x):
    return float(f"{x:.6g}")


def geometries(dev, bins):
    Lmin = min(b[1] for b in bins)
    Wmin = min(b[3] for b in bins)
    gs: list[Geom] = []

    def add(L, W, nf=1, tag="grid", edge=None):
        L, W = r(L), r(W)
        if find_bin(bins, L, W / nf) < 0:
            return
        if any(g.L == L and g.W == W and g.nf == nf for g in gs):
            return
        gs.append(Geom(len(gs) + 1, L, W, nf, tag, edge, find_bin(bins, L, W / nf)))

    if len(bins) <= 20:
        # discrete-size devices (native, g5v0d16v0 cores): only the characterised W/L points, one finger
        # and two. Bin limits are +-5 nm around each size, so grid and edge points either miss every bin
        # or round out of it in ngspice ("could not find a valid modelname").
        for b in bins:
            Lc, Wc = (b[1] + b[2]) / 2, (b[3] + b[4]) / 2
            add(Lc, Wc, tag="exact")
            add(Lc, 2 * Wc, 2, "nf")
        return gs
    for L in sorted({Lmin, 0.18, 0.5, 1.0, 4.0, 20.0}):
        for W in sorted({Wmin, 1.0, 5.0, 50.0}):
            if L >= Lmin:
                add(L, W)
    add(Lmin, Wmin, tag="exact")     # exactly at the smallest L and W
    add(Lmin, 4.0, 2, "nf")          # multi-finger (per-finger 2 um)
    add(0.5, 10.0, 4, "nf")
    add(Lmin, 2 * max(Wmin, 0.42) * 1.25, 2, "nf")  # narrow fingers
    # bin edges in L along W=1 column and in W along L=Lmin row
    for axis, fixed in (("L", 1.0), ("W", Lmin)):
        edges = set()
        for b in bins:
            if axis == "L" and b[3] <= fixed < b[4]:
                edges.update({b[1], b[2]})
            if axis == "W" and b[1] <= fixed < b[2]:
                edges.update({b[3], b[4]})
        lo = min(edges)
        hi = max(edges)
        for e in sorted(edges):
            if e in (lo, hi):
                continue
            # exactly on the edge: ngspice picks the bin above; the LTspice wrapper must too
            if axis == "L":
                add(e, fixed, tag="exact")
            else:
                add(fixed, e, tag="exact")
            for i, f in enumerate((-2, -1, 1, 2)):
                v = e * (1 + f * EDGE_REL)
                if axis == "L":
                    add(v, fixed, tag="edge", edge=(axis, e, fixed, i))
                else:
                    add(fixed, v, tag="edge", edge=(axis, e, fixed, i))
    return gs


# ------------------------------------------------------------------ netlists
def vlim(dev):
    """(|Vgs| max, |Vds| max) of a device's sweeps."""
    d = DEVICES[dev]
    return d.get("vg", VMAX), d.get("vd", VMAX)


def sweep_cmds(analysis, s, dev):
    vg, vd = vlim(dev)
    if analysis == "idvg":
        return f".dc VG 0 {vg * s:g} {0.01 * s:g} VD {0.05 * s:g} {vd * s:g} {(vd - 0.05) * s:g}"
    if analysis == "idvd":
        # outer step at full precision: LTspice rounds the step count up and spreads the levels evenly,
        # so 1.1 3.3 0.7333333333 (a hair under (3.3-1.1)/3) gave 5 levels 0.55 V apart, ngspice 4
        return f".dc VD 0 {vd * s:g} {0.02 * s:g} VG {vg / 3 * s:.16g} {vg * s:g} {2 * vg / 9 * s:.16g}"
    return ".ac list 1e6"     # LTspice only; bias points: cv_bias() via .step (ngspice: alter loop)


def cv_bias(analysis, s, dev):
    vg, vd = vlim(dev)
    return [float(f"{x * s:.12g}") for x in np.linspace(0, vg if analysis == "cgg" else vd, CV_N)]


def opts(analysis):
    return "reltol=1e-5 abstol=1e-15 vntol=1e-9"


def sources(analysis, s, dev, tool="lt"):
    b = "{vb}" if tool == "lt" else "0"
    if analysis == "cgg":
        return [f"VG g 0 {b} AC 1", "VD d 0 0"]
    if analysis == "cdd":
        return ["VG g 0 0", f"VD d 0 {b} AC 1"]
    return ["VG g 0 0", "VD d 0 0"]


def body(gs, analysis, inst):
    lines = []
    for g in gs:
        lines += [f"vsd{g.k} d d{g.k} 0", f"vsg{g.k} g g{g.k} 0", inst(g)]
    probe = "vsg" if analysis == "cgg" else "vsd"
    return lines, [f"{probe}{g.k}" for g in gs]


def lt_netlist(dev, corner, analysis, gs, old=False):
    s = 1 if DEVICES[dev]["polarity"] == "n" else -1
    sub = DEVICES[dev]["subckt"]
    if old:
        head = [f'.include "{OLD_LIB.as_posix()}"',
                f".subckt oldwrap d g s b l=1 w=1 nf=1 ad=0 as=0 pd=0 ps=0 nrd=0 nrs=0",
                f"M0 d g s b {OLD_MODELS[dev]} l={{l*1u}} w={{w/nf*1u}} m={{nf}} ad={{ad/nf*1p}} as={{as/nf*1p}}"
                f" pd={{pd/nf*1u}} ps={{ps/nf*1u}} nrd={{nrd*nf}} nrs={{nrs*nf}}", ".ends oldwrap"]

        def inst(g):
            j = g.junction()
            return (f"X{g.k} d{g.k} g{g.k} 0 0 oldwrap l={g.L} w={g.W} nf={g.nf} ad={j['ad']:.6g} as={j['as_']:.6g}"
                    f" pd={j['pd']:.6g} ps={j['ps']:.6g} nrd={j['nrd']:.6g} nrs={j['nrs']:.6g}")
    else:
        head = [f'.lib "{LIB.as_posix()}" {corner}']

        def inst(g):   # rely on the wrapper's auto ad/as/pd/ps/nrd/nrs
            return f"X{g.k} d{g.k} g{g.k} 0 0 {sub} l={g.L} w={g.W} nf={g.nf}"
    lines, probes = body(gs, analysis, inst)
    return "\n".join([f"* {dev} {corner} {analysis} {'OLD fixed card' if old else 'binned'}", *head,
                      ".options plotwinsize=0 numdgt=15 " + opts(analysis),
                      *sources(analysis, s, dev), *lines, sweep_cmds(analysis, s, dev),
                      *([f".step param vb list {' '.join(f'{b:g}' for b in cv_bias(analysis, s, dev))}"]
                        if analysis in ("cgg", "cdd") else []),
                      ".save " + " ".join(f"I({p})" for p in probes), ".end", ""])


def ng_netlist(dev, corner, analysis, gs, rawname):
    s = 1 if DEVICES[dev]["polarity"] == "n" else -1
    sub = DEVICES[dev]["subckt"]

    def inst(g):
        j = g.junction()
        return (f"X{g.k} d{g.k} g{g.k} 0 0 {sub} L={g.L} W={g.W} nf={g.nf} ad={j['ad']:.6g} as={j['as_']:.6g}"
                f" pd={j['pd']:.6g} ps={j['ps']:.6g} nrd={j['nrd']:.6g} nrs={j['nrs']:.6g} sa=0 sb=0 sd=0 mult=1")
    lines, probes = body(gs, analysis, inst)
    return "\n".join([f"* {dev} {corner} {analysis} ngspice reference (original PDK)",
                      f".lib {NG_PDK}/libs.tech/ngspice/sky130.lib.spice {corner}",
                      ".options " + opts(analysis),
                      *sources(analysis, s, dev, "ng"), *lines,
                      *([sweep_cmds(analysis, s, dev)] if analysis in ("idvg", "idvd") else []),
                      ".save " + " ".join(f"i({p})" for p in probes),
                      ".control", "set filetype=binary", *ng_control(analysis, s, dev, rawname),
                      "quit", ".endc", ".end", ""])


def ng_control(analysis, s, dev, rawname):
    if analysis in ("idvg", "idvd"):
        return ["run", f"write {rawname}"]
    src = "VG" if analysis == "cgg" else "VD"
    out = ["set appendwrite"]     # one AC plot per bias point, appended to the same raw file
    for b in cv_bias(analysis, s, dev):
        out += [f"alter {src} dc = {b:g}", f"ac lin 1 {CV_F:g} {CV_F:g}", f"write {rawname}"]
    return out


# ------------------------------------------------------------------ raw files
def parse_raw(path: Path) -> dict[str, np.ndarray]:
    data = path.read_bytes()
    utf16 = len(data) > 1 and data[1] == 0
    enc, nl = ("utf-16-le", "\n".encode("utf-16-le")) if utf16 else ("latin-1", b"\n")
    # header until "Values:" (ascii) or "Binary:"
    for marker in ("Binary:\n", "Values:\n"):
        mb = marker.encode(enc)
        pos = data.find(mb)
        if pos >= 0:
            header = data[:pos].decode(enc)
            rest = data[pos + len(mb):]
            kind = marker[:-2]
            break
    else:
        raise ValueError(f"cannot parse raw {path}")
    nvar = int(re.search(r"No\. Variables:\s*(\d+)", header).group(1))
    npts = int(re.search(r"No\. Points:\s*(\d+)", header).group(1))
    flags = re.search(r"Flags:(.*)", header).group(1)
    names = []
    vsec = header.split("Variables:")[-1].strip().splitlines()
    for ln in vsec[:nvar]:
        parts = ln.split()
        names.append(norm_name(parts[1]))
    if kind == "Binary":
        if "complex" in flags:                  # AC: every vector complex double (both simulators)
            arr = np.frombuffer(rest[:16 * nvar * npts], dtype="<c16").reshape(npts, nvar)
            more = rest[16 * nvar * npts:]
            if more.lstrip().startswith(b"Title:"):   # ngspice appendwrite: further plots follow
                tail = path.with_name(path.name + ".part")
                tail.write_bytes(more.lstrip())
                try:
                    nxt = parse_raw(tail)
                finally:
                    tail.unlink()
                arr = np.vstack([arr, np.column_stack([nxt[n] for n in names])])
        elif len(rest) >= 8 * nvar * npts:        # all doubles (ngspice, LTspice with numdgt>6)
            arr = np.frombuffer(rest[:8 * nvar * npts], dtype="<f8").reshape(npts, nvar)
        else:                                   # LTspice: axis double, other vectors float32
            dt = np.dtype([("x", "<f8")] + [(f"v{i}", "<f4") for i in range(1, nvar)])
            rec = np.frombuffer(rest[:dt.itemsize * npts], dtype=dt)
            arr = np.column_stack([rec[n].astype(float) for n in dt.names])
    else:
        txt = rest.decode(enc).split()
        vals = []
        i = 0
        for _ in range(npts):
            i += 1  # point index
            vals.append([float(x) for x in txt[i:i + nvar]])
            i += nvar
        arr = np.array(vals)
    return {n: arr[:, i] for i, n in enumerate(names)}


def norm_name(n: str) -> str:
    n = n.lower()
    m = re.fullmatch(r"(\w+)#branch", n)
    if m:
        return f"i({m.group(1)})"
    return n


# ------------------------------------------------------------------ running
def read_log(p: Path) -> str:
    if not p.exists():
        return ""
    b = p.read_bytes()
    return b.decode("utf-16-le", "replace") if len(b) > 1 and b[1] == 0 else b.decode("latin-1")


def run_lt(net: Path):
    for ext in (".raw", ".log"):
        p = net.with_suffix(ext)
        if p.exists():
            p.unlink()
    subprocess.run([str(LTSPICE), "-b", net.name], cwd=net.parent, timeout=900)
    return net.with_suffix(".raw"), read_log(net.with_suffix(".log"))


def run_ng_batch(ngdir: Path, jobs: int) -> bool:
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    # stale raws must not reach the container: the AC C-V decks use 'set appendwrite' and would append
    # their plots to an old raw of the same name
    for f in ngdir.glob("*.raw"):
        f.unlink()
    try:
        subprocess.run(["docker", "exec", CONTAINER, "sh", "-c", f"rm -rf {NG_WORK} && mkdir -p {NG_WORK}"],
                       check=True, env=env, capture_output=True)
        subprocess.run(["docker", "cp", f"{ngdir}{os.sep}.", f"{CONTAINER}:{NG_WORK}"], check=True, env=env,
                       capture_output=True)
        # OMP_NUM_THREADS=1: ngspice's BSIM4 is OpenMP-threaded; with several runs in parallel the threads
        # oversubscribe the cores (load average > 100 on 22 cores) and decks take an hour instead of minutes
        cmd = (f"export OMP_NUM_THREADS=1 && cd {NG_WORK} && cp {NG_PDK}/libs.tech/ngspice/spinit .spiceinit && "
               f"ls *.spice | xargs -P {jobs} -I{{}} sh -c '{NG_BIN} -b {{}} > {{}}.log 2>&1'")
        subprocess.run(["docker", "exec", CONTAINER, "sh", "-c", cmd], check=True, env=env, timeout=7200)
        tmp = ngdir.parent / "ng_results"
        if tmp.exists():
            shutil.rmtree(tmp)
        subprocess.run(["docker", "cp", f"{CONTAINER}:{NG_WORK}", str(tmp)], check=True, env=env, capture_output=True)
        for f in tmp.iterdir():
            if f.suffix in (".raw", ".log"):
                shutil.move(str(f), ngdir / f.name)
        shutil.rmtree(tmp)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print("ngspice via docker failed:", e)
        return False


# ------------------------------------------------------------------ metrics
def curves(analysis, vecs, gs, s, dev):
    """Return {geom_k: list of (x, y) curves} with y = device current or capacitance, sign-normalised."""
    out = {}
    vg, vd = vlim(dev)
    if analysis in ("idvg", "idvd"):
        vmax = vg if analysis == "idvg" else vd
        n_in = int(round(vmax / (0.01 if analysis == "idvg" else 0.02))) + 1
        for g in gs:
            y = s * vecs[f"i(vsd{g.k})"]
            n_out = len(y) // n_in
            x = np.linspace(0, vmax, n_in)
            out[g.k] = [(x, y[i * n_in:(i + 1) * n_in]) for i in range(n_out)]
    else:
        vmax = vg if analysis == "cgg" else vd
        xs = np.linspace(0, vmax, CV_N)
        probe = "vsg" if analysis == "cgg" else "vsd"
        for g in gs:   # AC 1 V on the driven node: I = j*w*C*1 into the device -> C = Im(I)/w
            c = np.imag(vecs[f"i({probe}{g.k})"]) / (2 * np.pi * CV_F)
            if len(c) != CV_N:
                raise ValueError(f"{len(c)} C-V points, expected {CV_N}")
            # Cdd at exactly Vds = 0 is BSIM4's drain/source swap point; LTspice and ngspice take
            # different sides there (README pitfall), so the comparison starts at the next bias
            out[g.k] = [(xs, c)] if analysis == "cgg" else [(xs[1:], c[1:])]
    return out


def compare(ref, test, floor_abs=None):
    """Errors of test vs ref for one geometry: dict of metrics (fractions).
    floor_abs: relative errors only where |ref| > floor (default IFLOOR for currents; for C-V 1e-3*max)."""
    fs, rel, rms = 0.0, 0.0, []
    for (x, a), (_, b) in zip(ref, test):
        scale = np.max(np.abs(a))
        if scale <= 0 or (floor_abs is None and scale < IFLOOR):
            continue   # current curve that never exceeds 1 nA (device off): gmin/abstol-level, not compared
        d = np.abs(b - a)
        fs = max(fs, float(np.max(d) / scale))
        mask = np.abs(a) > (IFLOOR if floor_abs is None else floor_abs * scale)
        if mask.any():
            e = d[mask] / np.abs(a[mask])
            rel = max(rel, float(np.max(e)))
            rms.extend((e ** 2).tolist())
    return {"fs": fs, "rel": rel, "rms": float(np.sqrt(np.mean(rms))) if rms else 0.0}


def gm_id(cs):
    x, i = cs[-1]                 # saturation curve
    gm = np.gradient(i, x)
    with np.errstate(divide="ignore", invalid="ignore"):
        return x, np.where(np.abs(i) > IFLOOR, gm / i, np.nan)


def compare_gmid(ref, test):
    x, a = gm_id(ref)
    _, b = gm_id(test)
    m = ~np.isnan(a) & ~np.isnan(b) & (x > 0.05)
    if not m.any():
        return {"abs": 0.0, "rel": 0.0}
    d = np.abs(a[m] - b[m])
    return {"abs": float(np.max(d)), "rel": float(np.max(d / np.abs(a[m])))}


def edge_jumps(gs, cdict):
    """For each bin edge: Id discontinuity from linear extrapolation of both sides to the edge."""
    res = {}
    groups = {}
    for g in gs:
        if g.edge:
            groups.setdefault(g.edge[:3], {})[g.edge[3]] = g
    for key, pts in groups.items():
        if len(pts) < 4:
            continue
        worst = 0.0
        for ci in range(len(cdict[pts[0].k])):
            y = [cdict[pts[i].k][ci][1] for i in range(4)]
            left = 2 * y[1] - y[0]
            right = 2 * y[2] - y[3]
            avg = (np.abs(left) + np.abs(right)) / 2
            m = avg > IFLOOR
            if m.any():
                worst = max(worst, float(np.max(np.abs(right - left)[m] / avg[m])))
        res[key] = (worst, pts[1].bin, pts[2].bin)
    return res


# ------------------------------------------------------------------ main
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--corners", nargs="*", default=CORNERS)
    ap.add_argument("--devices", nargs="*", default=[d for d, v in DEVICES.items() if not v.get("internal")])
    ap.add_argument("--jobs", type=int, default=6, help="parallel ngspice runs")
    ap.add_argument("--lt-jobs", type=int, default=1,
                    help="parallel LTspice runs; keep 1: each run is multi-threaded and parallel runs stall badly")
    ap.add_argument("--ng-results-only", action="store_true", help="skip docker; use raws already in ngspice/")
    ap.add_argument("--skip-lt", action="store_true", help="reuse existing LTspice raws")
    ap.add_argument("--name", default="", help="write decks/report to out/validation/<name>/ (default: out/validation/)")
    args = ap.parse_args()
    global VAL
    if args.name:
        VAL = VAL / args.name

    ltdir, ngdir = VAL / "ltspice", VAL / "ngspice"
    for d in (ltdir, ngdir):
        d.mkdir(parents=True, exist_ok=True)

    jobs = []   # (dev, corner, analysis, kind)
    geo = {}
    for dev in args.devices:
        bins = load_bins(dev)
        geo[dev] = geometries(dev, bins)
        for c in args.corners:
            for a in ANALYSES:
                tag = f"{dev}__{c}__{a}"
                (ltdir / f"{tag}.net").write_text(lt_netlist(dev, c, a, geo[dev]), encoding="ascii")
                (ngdir / f"{tag}.spice").write_text(ng_netlist(dev, c, a, geo[dev], f"{tag}.raw"), encoding="ascii")
                jobs.append((dev, c, a, "new"))
                if c == "tt" and dev in OLD_MODELS and OLD_LIB and OLD_LIB.exists():
                    (ltdir / f"{tag}__old.net").write_text(lt_netlist(dev, c, a, geo[dev], old=True), encoding="ascii")
                    jobs.append((dev, c, a, "old"))
    (ngdir / "run_ngspice.sh").write_text(
        "#!/bin/sh\n# Run inside a container with the sky130A PDK at " + NG_PDK + " (see tools/validate.py)\n"
        f"cp {NG_PDK}/libs.tech/ngspice/spinit .spiceinit\n"
        "for f in *.spice; do ngspice -b \"$f\" > \"$f.log\" 2>&1; done\n", newline="\n")
    (VAL / "geometries.json").write_text(json.dumps({d: [g.__dict__ for g in gs] for d, gs in geo.items()}, indent=0))

    ng_ok = True
    if not args.ng_results_only:
        print(f"running {len([j for j in jobs if j[3]=='new'])} ngspice decks in docker ...", flush=True)
        ng_ok = run_ng_batch(ngdir, args.jobs)
    lt_logs = {}
    if not args.skip_lt:
        print(f"running {len(jobs)} LTspice decks ...", flush=True)
        nets = [ltdir / (f"{d}__{c}__{a}" + ("__old" if k == "old" else "") + ".net") for d, c, a, k in jobs]
        with ThreadPoolExecutor(args.lt_jobs) as ex:
            for net, (raw, log) in zip(nets, ex.map(run_lt, nets)):
                lt_logs[net.stem] = log
    if not ng_ok:
        print("ngspice results unavailable: run out/validation/ngspice/run_ngspice.sh, copy the .raw files back, "
              "then: python tools/validate.py --ng-results-only --skip-lt")
        return

    # ------------------ compare
    results = {}
    warnings = {}
    for dev, c, a, kind in jobs:
        tag = f"{dev}__{c}__{a}"
        s = 1 if DEVICES[dev]["polarity"] == "n" else -1
        ltraw = ltdir / (tag + ("__old" if kind == "old" else "") + ".raw")
        ngraw = ngdir / f"{tag}.raw"
        try:
            ref = curves(a, parse_raw(ngraw), geo[dev], s, dev)
            tst = curves(a, parse_raw(ltraw), geo[dev], s, dev)
        except Exception as e:  # noqa: BLE001
            results[(dev, c, a, kind)] = {"error": str(e)}
            print(f"!! {tag} {kind}: {e}")
            continue
        per = {}
        for g in geo[dev]:
            m = compare(ref[g.k], tst[g.k], None if a in ("idvg", "idvd") else 1e-3)
            if a == "idvg":
                m["gmid"] = compare_gmid(ref[g.k], tst[g.k])
            per[g.k] = m
        entry = {"per_geom": per}
        if a == "idvg" and kind == "new":
            entry["edges_lt"] = edge_jumps(geo[dev], tst)
            entry["edges_ng"] = edge_jumps(geo[dev], ref)
        results[(dev, c, a, kind)] = entry
        log = read_log(ltdir / (tag + ("__old" if kind == "old" else "") + ".log"))
        warnings[(dev, c, a, kind)] = sorted({ln.strip() for ln in log.splitlines()
                                             if re.search(r"warning|error|unknown|ignor", ln, re.I)})
    report(args, geo, results, warnings)


def pct(x):
    return f"{100 * x:.3g}%"


def report(args, geo, results, warnings):
    md = ["# Validation: LTspice binned library vs ngspice (original sky130A PDK)", "",
          "Errors are LTspice vs ngspice-47 on the same bias points. `%FS` = max |ΔI| / max |I| of each curve;",
          f"`rel` = max relative error where |I| > {IFLOOR:g} A (subthreshold included); gm/Id from the saturation (|Vds| = vd) Id–Vgs curve; "
          "sweep limits (|Vgs|, |Vds|) per device: " + ", ".join(f"{d} {vlim(d)[0]:g}/{vlim(d)[1]:g} V" for d in args.devices) + ".",
          "C–V: small-signal AC at 1 MHz, 23 bias points (Cgg vs Vgs at Vds=0, Cdd vs Vds at Vgs=0; the Vds = 0 point of Cdd is excluded, see the README pitfall).",
          "Current curves that never exceed 1 nA (device off) are left out of %FS: they sit at the gmin/abstol level",
          "(LTspice adds gmin per finger device, i.e. (nf−1)·1e-12 S more leakage than ngspice for multi-finger devices).", ""]
    # per device x corner
    md += ["## Summary per device and corner (worst case over all geometries)", "",
           "| device | corner | Id-Vgs %FS | Id-Vgs rel | Id-Vds %FS | Id-Vds rel | gm/Id rel | Cgg %FS | Cdd %FS |",
           "|---|---|---|---|---|---|---|---|---|"]
    summary = {}
    for dev in args.devices:
        for c in args.corners:
            row = {}
            for a in ANALYSES:
                e = results.get((dev, c, a, "new"), {})
                if "per_geom" not in e:
                    row[a] = None
                    continue
                pg = e["per_geom"].values()
                row[a] = {"fs": max(v["fs"] for v in pg), "rel": max(v["rel"] for v in pg),
                          "rms": max(v["rms"] for v in pg)}
                if a == "idvg":
                    row["gmid"] = max(v["gmid"]["rel"] for v in pg)
            summary[(dev, c)] = row
            f = lambda a, k: pct(row[a][k]) if row.get(a) else "n/a"  # noqa: E731
            md.append(f"| {dev} | {c} | {f('idvg','fs')} | {f('idvg','rel')} | {f('idvd','fs')} | {f('idvd','rel')} | "
                      f"{pct(row['gmid']) if 'gmid' in row else 'n/a'} | {f('cgg','fs')} | {f('cdd','fs')} |")
    # per bin (tt)
    md += ["", "## Per bin (tt corner): worst Id %FS / rel and C %FS over the geometries that land in the bin", ""]
    for dev in args.devices:
        rows = {}
        for g in geo[dev]:
            for a in ANALYSES:
                e = results.get((dev, "tt", a, "new"), {})
                if "per_geom" not in e:
                    continue
                m = e["per_geom"][g.k]
                d = rows.setdefault(g.bin, {"n": set(), "id_fs": 0, "id_rel": 0, "c_fs": 0, "max_rms": 0})
                d["n"].add(g.k)
                if a in ("idvg", "idvd"):
                    d["id_fs"] = max(d["id_fs"], m["fs"])
                    d["id_rel"] = max(d["id_rel"], m["rel"])
                    d["max_rms"] = max(d["max_rms"], m["rms"])
                else:
                    d["c_fs"] = max(d["c_fs"], m["fs"])
        md += [f"### {dev}", "", "| bin | geometries | Id %FS | Id rel | Id rel RMS | C %FS |", "|---|---|---|---|---|---|"]
        for b in sorted(rows):
            d = rows[b]
            md.append(f"| {b} | {len(d['n'])} | {pct(d['id_fs'])} | {pct(d['id_rel'])} | {pct(d['max_rms'])} | {pct(d['c_fs'])} |")
        md.append("")
    # worst geometries
    md += ["## Worst 10 geometries overall (Id rel)", "", "| device | corner | analysis | L | W | nf | bin | %FS | rel |",
           "|---|---|---|---|---|---|---|---|---|"]
    allr = []
    for (dev, c, a, kind), e in results.items():
        if kind != "new" or "per_geom" not in e:
            continue
        for g in geo[dev]:
            m = e["per_geom"][g.k]
            allr.append((m["rel"], dev, c, a, g, m))
    for rel, dev, c, a, g, m in sorted(allr, key=lambda t: -t[0])[:10]:
        md.append(f"| {dev} | {c} | {a} | {g.L} | {g.W} | {g.nf} | {g.bin} | {pct(m['fs'])} | {pct(rel)} |")
    # exact-edge geometries
    md += ["", "## Devices sized exactly on a bin edge (all corners)",
           "Instance L or W equal to a bin boundary (and the minimum L/W). ngspice selects the bin above the edge;",
           "the wrapper nudges l/w by 1e-9 so LTspice does the same. A wrong bin shows up here as a large error.", "",
           "| device | geometries | worst Id rel | worst Id %FS | worst C %FS |", "|---|---|---|---|---|"]
    for dev in args.devices:
        ex = [g for g in geo[dev] if g.tag == "exact"]
        wr = wf = wc = 0.0
        for c in args.corners:
            for a in ANALYSES:
                e = results.get((dev, c, a, "new"), {}).get("per_geom")
                if not e:
                    continue
                for g in ex:
                    m = e[g.k]
                    if a in ("idvg", "idvd"):
                        wr, wf = max(wr, m["rel"]), max(wf, m["fs"])
                    else:
                        wc = max(wc, m["fs"])
        md.append(f"| {dev} | {len(ex)} | {pct(wr)} | {pct(wf)} | {pct(wc)} |")
    # bin edges
    md += ["", "## Bin-edge discontinuities (tt, Id–Vgs, both Vds)",
           f"Jump = |I(edge+) − I(edge−)| / I from linear extrapolation of points at ±{EDGE_REL:g}·edge and ±{2*EDGE_REL:g}·edge.",
           "A jump present in both simulators is inherent to the PDK bins; LTspice-only jumps would be a port problem.", "",
           "| device | axis | edge (um) | at | bins | LTspice jump | ngspice jump | flag |", "|---|---|---|---|---|---|---|---|"]
    for dev in args.devices:
        e = results.get((dev, "tt", "idvg", "new"), {})
        for key in sorted(e.get("edges_lt", {})):
            jl, b1, b2 = e["edges_lt"][key]
            jn = e["edges_ng"].get(key, (float("nan"),))[0]
            flag = []
            if jl > 0.01:
                flag.append("jump>1%")
            if abs(jl - jn) > 0.002:
                flag.append("LT≠NG")
            axis, edge, fixed = key
            md.append(f"| {dev} | {axis} | {edge:g} | {'W' if axis=='L' else 'L'}={fixed:g} | {b1}→{b2} | {pct(jl)} | "
                      f"{pct(jn)} | {' '.join(flag) or 'ok'} |")
    # old library
    if any(k == "old" for (_, _, _, k) in results):
        md += ["", "## Improvement over the existing fixed-card library (tt)",
               f"Old library: `{OLD_LIB.name}` (single card per polarity, extracted at L=0.15 W=1).", "",
               "| device | analysis | new %FS (worst) | old %FS (worst) | new rel (worst) | old rel (worst) | old: geometries with >10% FS error |",
               "|---|---|---|---|---|---|---|"]
        for dev in OLD_MODELS:
            if dev not in args.devices:
                continue
            for a in ANALYSES:
                n = results.get((dev, "tt", a, "new"), {}).get("per_geom")
                o = results.get((dev, "tt", a, "old"), {}).get("per_geom")
                if not n or not o:
                    continue
                bad = sum(1 for v in o.values() if v["fs"] > 0.10)
                md.append(f"| {dev} | {a} | {pct(max(v['fs'] for v in n.values()))} | {pct(max(v['fs'] for v in o.values()))} | "
                          f"{pct(max(v['rel'] for v in n.values()))} | {pct(max(v['rel'] for v in o.values()))} | {bad}/{len(o)} |")
        md += ["", "### Old library at selected geometries (Id–Vgs %FS)", "", "| device | L | W | nf | new | old |",
               "|---|---|---|---|---|---|"]
        for dev in OLD_MODELS:
            n = results.get((dev, "tt", "idvg", "new"), {}).get("per_geom")
            o = results.get((dev, "tt", "idvg", "old"), {}).get("per_geom")
            if not n or not o:
                continue
            for g in geo[dev]:
                if g.tag != "edge":
                    md.append(f"| {dev} | {g.L} | {g.W} | {g.nf} | {pct(n[g.k]['fs'])} | {pct(o[g.k]['fs'])} |")
    # warnings
    md += ["", "## LTspice log warnings (distinct)", ""]
    allw = {}
    for k, ws in warnings.items():
        for w in ws:
            allw.setdefault(re.sub(r"[-+0-9.e]+", "#", w), set()).add(f"{k[0]}/{k[1]}" + ("/old" if k[3] == "old" else ""))
    md += [f"- `{w}` — {len(v)} runs (e.g. {sorted(v)[:3]})" for w, v in sorted(allw.items())] or ["- none"]
    md += ["", f"Geometries per device: " + ", ".join(f"{d}={len(g)}" for d, g in geo.items()),
           "Full geometry list: out/validation/geometries.json"]
    (VAL / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    js = {f"{d}|{c}": v for (d, c), v in summary.items()}
    (VAL / "summary.json").write_text(json.dumps(js, indent=1))
    print("\n".join(md[:60]))
    make_plots(args, geo)


def make_plots(args, geo):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    pdir = VAL / "plots"
    pdir.mkdir(exist_ok=True)
    for dev in args.devices:
        s = 1 if DEVICES[dev]["polarity"] == "n" else -1
        tag = f"{dev}__tt__idvg"
        try:
            ng = curves("idvg", parse_raw(VAL / "ngspice" / f"{tag}.raw"), geo[dev], s, dev)
            lt = curves("idvg", parse_raw(VAL / "ltspice" / f"{tag}.raw"), geo[dev], s, dev)
            oldp = VAL / "ltspice" / f"{tag}__old.raw"
            old = curves("idvg", parse_raw(oldp), geo[dev], s, dev) if oldp.exists() else None
        except Exception:  # noqa: BLE001
            continue
        sel = [g for g in geo[dev] if g.tag == "grid" and g.W in (1.0, 5.0)][:8]
        fig, axs = plt.subplots(1, 2, figsize=(12, 5))
        for g in sel:
            x, yn = ng[g.k][-1]
            line, = axs[0].semilogy(x, np.abs(yn), "-", label=f"L={g.L} W={g.W}")
            axs[0].semilogy(x, np.abs(lt[g.k][-1][1]), "o", ms=2.5, color=line.get_color())
            if old:
                axs[0].semilogy(x, np.abs(old[g.k][-1][1]), ":", color=line.get_color())
            gx, gn = gm_id(ng[g.k])
            axs[1].plot(gx, gn, "-", color=line.get_color())
            axs[1].plot(gx, gm_id(lt[g.k])[1], "o", ms=2.5, color=line.get_color())
        axs[0].set_title(f"{dev} tt |Vds|={vlim(dev)[1]:g} V: ngspice (line), LTspice new (dots), old fixed card (dotted)")
        axs[0].set_xlabel("|Vgs| [V]")
        axs[0].set_ylabel("|Id| [A]")
        axs[0].legend(fontsize=7)
        axs[1].set_title("gm/Id [1/V]")
        axs[1].set_xlabel("|Vgs| [V]")
        for ax in axs:
            ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(pdir / f"{dev}_tt_idvg.png", dpi=110)
        plt.close(fig)


if __name__ == "__main__":
    main()
