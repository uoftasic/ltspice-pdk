"""Step 2: does LTspice auto-select BSIM4 bins (name.1, name.2 ...) by L/W?

Takes two adjacent real nfet_01v8 tt bins (same W window, L 0.15-0.18u and 0.18-0.25u),
writes them as `nch.1` / `nch.2` (shared base name) plus unbounded reference copies
`nchA` / `nchB`, and compares drain currents: if the auto-binned instance equals the
reference of the bin whose window contains L, LTspice auto-binned correctly.

  python tools/bintest.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402
from spice_expr import Evaluator  # noqa: E402

LTSPICE = Path(os.environ.get("LTSPICE_EXE", r"C:\Program Files\ADI\LTspice\LTspice.exe"))
OUT = sp.ROOT / "out" / "bintest"
DEV = "nfet_01v8"
W_UM = 1.0
GEOMS = {"1": 0.15, "2": 0.20, "3": 0.18, "4": 0.17999, "5": 0.24, "6": 0.18001}


def baked_card(m: sp.ModelCard, env: Evaluator, newname: str, level: str, bounds=True) -> str:
    lines = [f".model {newname} nmos"]
    for k, v in m.params:
        if not bounds and k in ("lmin", "lmax", "wmin", "wmax"):
            continue
        if k == "level":
            v = level
        elif not sp.is_number(v):
            v = f"{env.eval(v):.10g}"
        lines.append(f"+ {k}={v}")
    return "\n".join(lines)


def pick_bins(deck):
    pref = f"sky130_fd_pr__{DEV}__model."
    ms = [m for m in deck.models if m.name.startswith(pref)]
    w = W_UM * 1e-6
    cand = [m for m in ms if float(m.get("wmin")) <= w < float(m.get("wmax"))]
    cand.sort(key=lambda m: float(m.get("lmin")))
    return cand[0], cand[1]   # L 0.15-0.18 and 0.18-0.25 (um)


def read_log(log: Path) -> str:
    b = log.read_bytes()
    return b.decode("utf-16-le", "replace") if len(b) > 1 and b[1] == 0 else b.decode("latin-1")


def run(net: Path) -> str:
    log = net.with_suffix(".log")
    if log.exists():
        log.unlink()
    subprocess.run([str(LTSPICE), "-b", str(net)], cwd=net.parent, timeout=120)
    return read_log(log)


def measures(log: str) -> dict[str, float]:
    return {m.group(1).lower(): float(m.group(2)) for m in
            re.finditer(r"^i_(\w+):\s*I\(\w+\)=([-+0-9.eE]+)", log, re.M | re.I)}


CONTAINER = os.environ.get("LTSPICE_PDK_CONTAINER", "chipalooza-sky130")


def ngspice_check(lt_net: Path) -> dict[str, float] | None:
    """Run the same deck in ngspice (docker) and return the sense-source currents."""
    txt = lt_net.read_text()
    txt = re.sub(r"^\.meas.*\n", "", txt, flags=re.M)
    txt = txt.replace(".op\n.end", ".control\nop\nprint all\n.endc\n.end")
    ngnet = lt_net.with_name(lt_net.stem + "_ngspice.spice")
    ngnet.write_text(txt, encoding="ascii")
    try:
        subprocess.run(["docker", "cp", str(ngnet), f"{CONTAINER}:/tmp/{ngnet.name}"], check=True,
                       capture_output=True)
        r = subprocess.run(["docker", "exec", CONTAINER, "/foss/tools/bin/ngspice", "-b", f"/tmp/{ngnet.name}"],
                           capture_output=True, text=True, timeout=120)
    except Exception as e:  # docker not available
        print("ngspice check skipped:", e)
        return None
    (OUT / (ngnet.stem + ".out.txt")).write_text(r.stdout + r.stderr, encoding="utf-8")
    return {m.group(1).lower(): float(m.group(2)) for m in
            re.finditer(r"^\s*v(\w+)#branch\s*=\s*([-+0-9.eE]+)", r.stdout, re.M | re.I)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    deck = sp.load(sp.NGSPICE / "sky130.lib.spice", lib_section="tt")
    b1, b2 = pick_bins(deck)
    env = Evaluator(deck.params, overrides={"mc_mm_switch": 0, "mc_pr_switch": 0, "l": 1, "w": 1, "mult": 1})
    print(f"bin A = {b1.name}  L[{b1.get('lmin')},{b1.get('lmax')}) W[{b1.get('wmin')},{b1.get('wmax')})")
    print(f"bin B = {b2.name}  L[{b2.get('lmin')},{b2.get('lmax')}) W[{b2.get('wmin')},{b2.get('wmax')})")

    results = {}
    for level in ("54", "14"):
        cards = "\n".join([baked_card(b1, env, "nch.1", level), baked_card(b2, env, "nch.2", level),
                           baked_card(b1, env, "nchA", level, False), baked_card(b2, env, "nchB", level, False)])
        body = ["VD d 0 1.8", "VG g 0 1.2"]
        meas = []

        def inst(name, model, L, sub=False):
            body.append(f"V{name} d d{name} 0")
            if sub:
                body.append(f"X{name} d{name} g 0 0 wrap L={L} W={W_UM}")
            else:
                body.append(f"M{name} d{name} g 0 0 {model} l={L}u w={W_UM}u")
            meas.append(f".meas op I_{name} find I(V{name})")

        for k, L in GEOMS.items():
            inst(f"auto{k}", "nch", L)
            inst(f"refA{k}", "nchA", L)
            inst(f"refB{k}", "nchB", L)
        # instance inside a subckt with L/W given in microns (the wrapper use case)
        inst("sub16", None, 0.16, sub=True)
        inst("sub22", None, 0.22, sub=True)
        inst("refA16", "nchA", 0.16)
        inst("refB16", "nchB", 0.16)
        inst("refA22", "nchA", 0.22)
        inst("refB22", "nchB", 0.22)
        sub = ".subckt wrap d g s b L=1 W=1\nM0 d g s b nch l={L*1u} w={W*1u}\n.ends wrap"
        net = OUT / f"bin_auto_L{level}.net"
        net.write_text(f"* binning feasibility test, level={level}\n" + "\n".join(body) + "\n" + sub + "\n"
                       + cards + "\n" + "\n".join(meas) + "\n.op\n.end\n", encoding="ascii")
        log = run(net)
        (OUT / f"bin_auto_L{level}.log.txt").write_text(log, encoding="utf-8")
        results[level] = (log, measures(log))

        net2 = OUT / f"bin_outside_L{level}.net"
        net2.write_text("* out-of-range bin test\nVD d 0 1.8\nVG g 0 1.2\nM9 d g 0 0 nch l=0.3u w=1u\n"
                        + baked_card(b1, env, "nch.1", level) + "\n" + baked_card(b2, env, "nch.2", level)
                        + "\n.op\n.end\n", encoding="ascii")
        results[level + "_out"] = run(net2)

    def pick(v, a, b):
        ea = abs(v - a) <= 1e-9 * abs(a)
        eb = abs(v - b) <= 1e-9 * abs(b)
        return {(True, False): "bin A (L 0.15-0.18)", (False, True): "bin B (L 0.18-0.25)",
                (True, True): "A==B?!"}.get((ea, eb), "NEITHER")

    for level in ("54", "14"):
        log, v = results[level]
        print(f"\n===== level={level} =====")
        notes = sorted({l.strip() for l in log.splitlines()
                        if re.search(r"error|unknown|ignored|not found|can't|negative|reset", l, re.I)})
        print("distinct log notes:", *notes, sep="\n  ")
        print(f"  {'L(um)':>8} {'auto Id':>13} {'ref A Id':>13} {'ref B Id':>13}  -> picked")
        for k, L in GEOMS.items():
            a, ra, rb = v[f"auto{k}"], v[f"refa{k}"], v[f"refb{k}"]
            print(f"  {L:>8} {a:13.6e} {ra:13.6e} {rb:13.6e}  -> {pick(a, ra, rb)}")
        for L in ("16", "22"):
            print(f"  subckt-wrapped L=0.{L}u (microns passed): {v['sub'+L]:.6e} -> "
                  f"{pick(v['sub'+L], v['refa'+L], v['refb'+L])}")
        print("--- out-of-range L=0.3u:")
        print("  " + "\n  ".join(l for l in results[level + '_out'].splitlines()[3:7]))
    ng = ngspice_check(OUT / "bin_auto_L54.net")
    if ng:
        lt = results["54"][1]
        print("\n===== ngspice-47 (docker) on the identical baked cards =====")
        worst = 0.0
        for k in sorted(lt):
            if k in ng:
                e = abs(ng[k] - lt[k]) / abs(ng[k])
                worst = max(worst, e)
                print(f"  {k:>8}: LTspice {lt[k]:.6e}  ngspice {ng[k]:.6e}  rel.err {e:.2e}")
        print(f"  worst relative difference: {worst:.2e}")
    a54, a14 = results["54"][1], results["14"][1]
    same = all(abs(a54[k] - a14[k]) <= 1e-12 * abs(a54[k]) + 1e-18 for k in a54)
    print(f"\nlevel=54 and level=14 give identical currents: {same}")


if __name__ == "__main__":
    main()
