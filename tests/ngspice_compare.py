"""Compare the converted LTspice libraries with the original PDK models, both in ngspice.

Each case runs the same circuit twice in ngspice: once on the installed PDK
(the reference) and once on this repo's generated library. The generated
libraries are LTspice syntax; the only rewrite needed for ngspice is turning
LTspice's if(c, a, b) into a ternary. Nothing else in the model cards changes.

Cases (sky130 nfet/pfet_01v8 and gf180 nfet/pfet_03v3):
  * Id-Vgs at |Vds| = VDD and Id-Vds at |Vgs| = VDD/2 and VDD, 10 mV steps;
  * six geometries at tt/27 C, including a bin edge, nf = 2 and nf = 4;
  * W/L at the default size in ff, ss, fs and sf, and at -40 and 125 C in tt;
  * a CMOS inverter in tt, ss and ff: switching threshold from a DC sweep and
    tpHL, tpLH and fall time from a transient with a 10 fF load;
  * the shipped inverter examples, run on the converted libraries, against the
    delays recorded in tests/example_reference.json.

Run inside an iic-osic-tools container (ngspice and the PDKs under /foss/pdks).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from multiprocessing import Pool
from pathlib import Path

import numpy as np

PDK_ROOT = Path(os.environ.get("PDK_ROOT", "/foss/pdks"))
SKY = PDK_ROOT / "sky130A" / "libs.tech" / "ngspice"
GF = PDK_ROOT / "gf180mcuD" / "libs.tech" / "ngspice"

# Pass/fail limits. A DC point passes when |I_conv - I_ref| <= REL_TOL * |I_ref| + ABS_TOL.
# REL_TOL: the converter writes model parameters with 17 significant digits, so the
# libraries agree with the PDK to rounding; 0.01 % leaves room for solver noise.
# ABS_TOL: splitting an nf-finger sky130 device into nf single-finger devices
# moves subthreshold leakage by about 10 pA (0.5 % of 2 nA), so leakage below
# 100 pA is compared in absolute terms.
REL_TOL = 1e-4
ABS_TOL = 1e-10
# Inverter: delays within 0.1 %, switching threshold within 1 mV.
DELAY_REL_TOL = 1e-3
VM_ABS_TOL = 1e-3


@dataclass
class Case:
    name: str
    passed: bool
    message: str
    metrics: dict = field(default_factory=dict)


def _split_args(text: str) -> list[str]:
    out, depth, cur = [], 0, ""
    for ch in text:
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
            continue
        depth += ch == "("
        depth -= ch == ")"
        cur += ch
    out.append(cur)
    return out


def ltspice_if_to_ternary(text: str) -> str:
    """Rewrite every if(c, a, b) as ((c) ? (a) : (b)), innermost last."""
    while True:
        m = re.search(r"\bif\(", text)
        if not m:
            return text
        i = j = m.end()
        depth = 1
        while depth:
            depth += text[j] == "("
            depth -= text[j] == ")"
            j += 1
        c, a, b = _split_args(text[i:j - 1])
        text = text[:m.start()] + f"(({c}) ? ({a}) : ({b}))" + text[j:]


def prepare_libraries(repo: Path, work: Path) -> dict[str, Path]:
    """Copy each project's generated out/ tree into work/ in ngspice syntax."""
    libs = {}
    for key, project, top in (("sky", "sky130", "sky130_ltspice.lib"), ("gf", "gf180", "gf180_ltspice.lib")):
        dst = work / f"lib_{project}"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(repo / project / "out", dst,
                        ignore=shutil.ignore_patterns("validation", "probe*", "symbols", "_src", "*.zip"))
        for lib in dst.rglob("*.lib"):
            lib.write_text(ltspice_if_to_ternary(lib.read_text(encoding="utf-8", errors="replace")))
        libs[key] = dst / top
    return libs


def _instance(pdk, kind, pol, geo, libs):
    """Library lines and an XM1 d g 0 b instance for the reference or converted model."""
    w, l, nf = geo
    if pdk == "sky":
        dev = f"sky130_fd_pr__{pol}fet_01v8"
        if kind == "ref":
            head = f'.lib "{SKY}/sky130.lib.spice" {{corner}}'
            # xschem's default junction geometry, which the converted wrapper also uses
            junctions = (f"ad={{int(({nf}+1)/2)*{w}/{nf}*0.29}} as={{int(({nf}+2)/2)*{w}/{nf}*0.29}} "
                         f"pd={{2*int(({nf}+1)/2)*({w}/{nf}+0.29)}} ps={{2*int(({nf}+2)/2)*({w}/{nf}+0.29)}} "
                         f"nrd={{0.29/{w}}} nrs={{0.29/{w}}}")
            inst = f"XM1 d g 0 b {dev} L={l} W={w} nf={nf} {junctions} sa=0 sb=0 sd=0 mult=1 m=1"
        else:
            head = f'.lib "{libs["sky"]}" {{corner}}'
            inst = f"XM1 d g 0 b {dev} l={l} w={w} nf={nf} m=1"
    else:
        dev = f"{pol}fet_03v3"
        if kind == "ref":
            head = f'.include "{GF}/design.ngspice"\n.lib "{GF}/sm141064.ngspice" {{gfcorner}}'
        else:
            head = f'.lib "{libs["gf"]}" {{corner}}'
        inst = f"XM1 d g 0 b {dev} l={l}u w={w}u nf={nf} ad=0 as=0 pd=0 ps=0"
    return head, inst


def _corner_fmt(head: str, corner: str) -> str:
    return head.format(corner=corner, gfcorner="typical" if corner == "tt" else corner)


def _run(deck: str, name: str, cwd: Path) -> subprocess.CompletedProcess:
    (cwd / f"{name}.cir").write_text(deck)
    return subprocess.run(["ngspice", "-b", f"{name}.cir"], cwd=cwd, capture_output=True, text=True, timeout=1800)


def _dc_case(args) -> Case:
    pdk, pol, geo, corner, temp, vdd, libs, work = args
    name = f"{pdk}_{pol}fet_W{geo[0]}_L{geo[1]}_nf{geo[2]}_{corner}_{temp}C"
    cwd = work / name
    cwd.mkdir(parents=True, exist_ok=True)
    shutil.copy(SKY / "spinit", cwd / ".spiceinit")
    s = 1 if pol == "n" else -1
    data = {}
    for kind in ("ref", "conv"):
        head, inst = _instance(pdk, kind, pol, geo, libs)
        deck = f"""* {name} {kind}
{_corner_fmt(head, corner)}
.temp {temp}
{inst}
VD d 0 {s * vdd}
VG g 0 0
VB b 0 0
.options gmin=1e-12
.control
dc VG 0 {s * vdd} {s * 0.01}
wrdata {kind}_idvg.txt -i(VD)
dc VD 0 {s * vdd} {s * 0.01} VG {s * vdd / 2} {s * vdd} {s * vdd / 2}
wrdata {kind}_idvd.txt -i(VD)
.endc
.end
"""
        r = _run(deck, kind, cwd)
        try:
            data[kind] = (np.loadtxt(cwd / f"{kind}_idvg.txt")[:, 1], np.loadtxt(cwd / f"{kind}_idvd.txt")[:, 1])
        except (OSError, ValueError, IndexError):
            tail = (r.stdout + r.stderr).strip().splitlines()[-5:]
            return Case(name, False, f"ngspice {kind} run failed: {' | '.join(tail)}")
    metrics = {}
    passed = True
    for i, sweep in enumerate(("idvg", "idvd")):
        ref, conv = np.abs(data["ref"][i]), np.abs(data["conv"][i])
        if ref.shape != conv.shape:
            return Case(name, False, f"{sweep}: {ref.size} reference points, {conv.size} converted")
        err = np.abs(conv - ref)
        ok = err <= REL_TOL * ref + ABS_TOL
        big = ref > 1e-9
        metrics[f"{sweep}_max_rel_pct"] = float(np.max(err[big] / ref[big]) * 100) if big.any() else 0.0
        metrics[f"{sweep}_max_abs_A"] = float(err.max())
        metrics[f"{sweep}_points_failed"] = int((~ok).sum())
        passed &= bool(ok.all())
    metrics["id_at_vdd_A"] = [float(abs(data["ref"][0][-1])), float(abs(data["conv"][0][-1]))]
    msg = (f"Id-Vgs worst {metrics['idvg_max_rel_pct']:.3g}% ({metrics['idvg_max_abs_A']:.1e} A), "
           f"Id-Vds worst {metrics['idvd_max_rel_pct']:.3g}%; Id(VDD) ref {metrics['id_at_vdd_A'][0]:.6g} A, "
           f"conv {metrics['id_at_vdd_A'][1]:.6g} A")
    shutil.rmtree(cwd, ignore_errors=True)
    return Case(name, passed, msg, metrics)


def _inverter_case(args) -> Case:
    pdk, corner, libs, work = args
    name = f"{pdk}_inverter_{corner}"
    cwd = work / name
    cwd.mkdir(parents=True, exist_ok=True)
    shutil.copy(SKY / "spinit", cwd / ".spiceinit")
    vdd, l = (1.8, 0.15) if pdk == "sky" else (3.3, 0.28)
    res = {}
    for kind in ("ref", "conv"):
        hn, inn = _instance(pdk, kind, "n", (1, l, 1), libs)
        _, inp = _instance(pdk, kind, "p", (2, l, 1), libs)
        inn = inn.replace("XM1 d g 0 b", "XMN out in 0 0")
        inp = inp.replace("XM1 d g 0 b", "XMP out in vdd vdd")
        deck = f"""* {name} {kind}
{_corner_fmt(hn, corner)}
{inn}
{inp}
CL out 0 10f
VDD vdd 0 {vdd}
VIN in 0 PULSE(0 {vdd} 1n 50p 50p 2n 4n)
.control
dc VIN 0 {vdd} 0.001
meas dc vm find v(in) when v(out)=v(in)
echo $&vm > {kind}_vm.txt
tran 1p 6n
meas tran tphl trig v(in) val={vdd / 2} rise=1 targ v(out) val={vdd / 2} fall=1
meas tran tplh trig v(in) val={vdd / 2} fall=1 targ v(out) val={vdd / 2} rise=1
meas tran tf trig v(out) val={0.9 * vdd} fall=1 targ v(out) val={0.1 * vdd} fall=1
echo $&tphl > {kind}_tphl.txt
echo $&tplh > {kind}_tplh.txt
echo $&tf > {kind}_tf.txt
.endc
.end
"""
        r = _run(deck, f"inv_{kind}", cwd)
        try:
            vals = [float((cwd / f"{kind}_{m}.txt").read_text().split()[0]) for m in ("vm", "tphl", "tplh", "tf")]
        except (OSError, ValueError, IndexError):
            tail = (r.stdout + r.stderr).strip().splitlines()[-5:]
            return Case(name, False, f"ngspice {kind} run or .meas failed: {' | '.join(tail)}")
        res[kind] = dict(zip(("vm_V", "tphl_s", "tplh_s", "tfall_s"), vals))
    ref, conv = res["ref"], res["conv"]
    passed = abs(conv["vm_V"] - ref["vm_V"]) <= VM_ABS_TOL
    for key in ("tphl_s", "tplh_s", "tfall_s"):
        passed &= abs(conv[key] - ref[key]) <= DELAY_REL_TOL * abs(ref[key])
    msg = ("VM ref {:.4f} V conv {:.4f} V; tpHL {:.2f}/{:.2f} ps; tpLH {:.2f}/{:.2f} ps; tfall {:.2f}/{:.2f} ps (ref/conv)"
           .format(ref["vm_V"], conv["vm_V"], ref["tphl_s"] * 1e12, conv["tphl_s"] * 1e12,
                   ref["tplh_s"] * 1e12, conv["tplh_s"] * 1e12, ref["tfall_s"] * 1e12, conv["tfall_s"] * 1e12))
    shutil.rmtree(cwd, ignore_errors=True)
    return Case(name, bool(passed), msg, {"ref": ref, "conv": conv})


EXAMPLE_REL_TOL = 1e-3
REFERENCE = Path(__file__).with_name("example_reference.json")
MEAS = re.compile(r"^(\w+)\s*=\s*([-+0-9.eE]+)", re.MULTILINE)


def _example_case(args) -> Case:
    """Run a shipped LTspice example in ngspice and compare its .meas results with the reference."""
    rel, libs, work = args
    project = rel.split("/")[0]
    name = f"example {rel}"
    lib_dir = Path(libs["sky" if project == "sky130" else "gf"]).parent
    deck = lib_dir / "examples" / f"ng_{Path(rel).name}"
    src = lib_dir / "examples" / Path(rel).name
    # ngspice needs a nonzero print step where LTspice accepts .tran 0 <tstop>.
    deck.write_text(re.sub(r"^\.tran\s+0\s", ".tran 1p ", src.read_text(), flags=re.MULTILINE | re.IGNORECASE))
    shutil.copy(SKY / "spinit", deck.parent / ".spiceinit")
    r = subprocess.run(["ngspice", "-b", deck.name], cwd=deck.parent, capture_output=True, text=True, timeout=1800)
    got = {k.lower(): float(v) for k, v in MEAS.findall(r.stdout)}
    want = json.loads(REFERENCE.read_text())[rel]
    bad = [k for k, v in want.items() if k not in got or abs(got[k] - v) > EXAMPLE_REL_TOL * abs(v)]
    msg = "; ".join(f"{k} {got.get(k, float('nan')) * 1e12:.2f} ps (reference {v * 1e12:.2f} ps)" for k, v in want.items())
    return Case(name, not bad and r.returncode == 0, msg, {"measured": got})


def dc_cases():
    cases = []
    for pdk, vdd, lmin, geos in (
        ("sky", 1.8, 0.15, [(1, 0.15, 1), (0.42, 0.15, 1), (5, 0.5, 1), (10, 0.15, 4), (3, 1, 2), (7, 0.18, 1)]),
        ("gf", 3.3, 0.28, [(1, 0.28, 1), (0.22, 0.28, 1), (5, 1, 1), (10, 0.28, 4), (3, 2, 2), (50, 0.5, 1)]),
    ):
        for pol in "np":
            cases += [(pdk, pol, g, "tt", 27, vdd) for g in geos]
            cases += [(pdk, pol, (1, lmin, 1), c, 27, vdd) for c in ("ff", "ss", "fs", "sf")]
            cases += [(pdk, pol, (1, lmin, 1), "tt", t, vdd) for t in (-40, 125)]
    return cases


def run(repo: Path, work: Path, jobs: int, quick: bool = False) -> list[Case]:
    work.mkdir(parents=True, exist_ok=True)
    libs = prepare_libraries(repo, work)
    dc = dc_cases()
    inv = [(p, c) for p in ("sky", "gf") for c in ("tt", "ss", "ff")]
    if quick:
        dc = [c for c in dc if c[3] == "tt" and c[4] == 27][:4] + [c for c in dc if c[0] == "gf"][:2]
        inv = [("sky", "tt"), ("gf", "tt")]
    with Pool(max(1, jobs)) as pool:
        results = pool.map(_dc_case, [(*c, libs, work) for c in dc], chunksize=1)
        results += pool.map(_inverter_case, [(*c, libs, work) for c in inv], chunksize=1)
    examples = [k for k in json.loads(REFERENCE.read_text()) if not k.startswith("_")]
    results += [_example_case((rel, libs, work)) for rel in examples]
    return results
