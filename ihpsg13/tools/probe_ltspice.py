"""Probe LTspice 24.1.9 for the device models an SG13G2 port could use.

Phase 0 feasibility only. Each probe is a tiny netlist run with `LTspice.exe -b`; the
result is read from the .log (.meas values and diagnostics). Nothing here relies on
documentation: a model level counts as "implemented" only if it changes the answer in a
way only that model can, compared with a control card that LTspice must treat as plain
Gummel-Poon / level 1.

Writes out/probe/*.net, *.log and out/probe/summary.json (deterministic, sorted keys).
"""
from __future__ import annotations

import os
import json
import re
import subprocess
from pathlib import Path

from common import lt_test_deck

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "probe"
LTSPICE = Path(os.environ.get("LTSPICE_EXE", r"C:\Program Files\ADI\LTspice\LTspice.exe"))


def read_log(log: Path) -> str:
    if not log.exists():
        return "<no log>"
    b = log.read_bytes()
    return b.decode("utf-16-le", "replace") if len(b) > 1 and b[1] == 0 else b.decode("latin-1")


def run(name: str, body: str) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    net = OUT / f"{name}.net"
    net.write_text(lt_test_deck(f"* probe {name}\n{body.strip()}\n.end\n"), encoding="ascii", newline="\n")
    log = OUT / f"{name}.log"
    if log.exists():
        log.unlink()
    subprocess.run([str(LTSPICE), "-b", net.name], cwd=OUT, timeout=120)
    txt = read_log(log)
    # LTspice prints ".meas" results as "name: FIND(...)=value" or "name=value"
    meas = {}
    for line in txt.splitlines():
        m = re.match(r"^(\w+):\s.*=([-+0-9.eE]+)(\s|$)", line) or re.match(r"^(\w+)=([-+0-9.eE]+)", line)
        if m:
            meas[m.group(1).lower()] = float(m.group(2))
    # drop the netlist directory from LTspice messages so the summary has no machine-specific paths
    diag = [re.sub(r"^\S*[\\/](?=[^\\/\s]+\.net\()", "", ln.strip()) for ln in txt.splitlines()
            if re.search(r"unknown|ignor|error|expected|syntax|not |invalid|fatal|can't|cannot|singular|unrecogn|warning",
                         ln, re.I)]
    return {"meas": meas, "diag": diag, "completed": "Total elapsed time" in txt or "run time" in txt.lower()}


# --------------------------------------------------------------------------- Q levels
# The card carries GP params plus VBIC-only (ibei, nei) and Mextram-only (bf/ibf style
# differ) params. Under GP: bf default 100 -> beta = 100. Under VBIC: Ib = ibei*exp(..),
# ibei = is/1000 -> beta = 1000. Any other value means a different model is running.
Q_LEVELS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 23, 500, 502, 503, 504, 505, 600, 701, 77]


def q_body(level: int, extra: str = "") -> str:
    return f"""
VC c 0 1.0
VB b 0 0.75
Q1 c b 0 qmod
.model qmod npn level={level} is=1e-16 ibei=1e-19 nei=1 {extra}
.dc VC 1.0 2.0 0.5
.meas DC ic FIND I(VC) AT 1.0
.meas DC ib FIND I(VB) AT 1.0
"""


def probe_q() -> dict:
    res = {}
    for lv in Q_LEVELS:
        r = run(f"q_level{lv}", q_body(lv))
        ic, ib = -r["meas"].get("ic", float("nan")), -r["meas"].get("ib", float("nan"))
        r["beta"] = round(ic / ib, 3) if ib else None
        r["ic"] = ic
        res[str(lv)] = r
    return res


def probe_vbic_details() -> dict:
    """What LTspice's VBIC (level 9) does with the SG13G2 card's extras."""
    out = {}
    # 1. self-heating: rth/cth accepted? a 5th (thermal) node accepted? Ic must drop/rise
    #    with rth at high power if self-heating is implemented.
    base = ("level=9 is=4.8e-17 nf=1.018 ibei=1.9e-19 nei=1.066 ikf=9e-3 re=7 rcx=13 rci=13 "
            "rbx=7 rbi=22 vef=189 ver=5.3 xis=2.3 xii=3.3 ea=1.056 eaie=1.056 tnom=27")
    for tag, extra in [("rth0", ""), ("rth1e4", "rth=1e4 cth=1.6e-12")]:
        body = f"""
VC c 0 1.5
VB b 0 0.95
Q1 c b 0 qmod
.model qmod npn {base} {extra}
.dc VC 1.5 2.0 0.5
.meas DC ic FIND I(VC) AT 1.5
"""
        out[f"selfheat_{tag}"] = run(f"vbic_selfheat_{tag}", body)
    body5 = f"""
VC c 0 1.5
VB b 0 0.95
Q1 c b 0 0 t qmod
Rt t 0 1e9
.model qmod npn {base} rth=1e4
.dc VC 1.5 2.0 0.5
.meas DC ic FIND I(VC) AT 1.5
.meas DC vt FIND V(t) AT 1.5
"""
    out["five_node"] = run("vbic_five_node", body5)
    # 2. dtemp instance parameter, and model temperature via .temp
    for tag, inst in [("dtemp0", ""), ("dtemp50", "dtemp=50")]:
        body = f"""
VC c 0 1.0
VB b 0 0.75
Q1 c b 0 qmod {inst}
.model qmod npn {base}
.dc VC 1.0 2.0 0.5
.meas DC ic FIND I(VC) AT 1.0
"""
        out[f"inst_{tag}"] = run(f"vbic_{tag}", body)
    # 3. ngspice VBIC 1.2/1.3 extras the PDK card uses: vbe_max etc. (SOA), td (excess phase),
    #    and the parasitic substrate pnp params. Probe for "unknown parameter" messages.
    params = ("vbe_max=1.6 vbc_max=5.1 vce_max=1.6 cbeo=8e-16 cje=8.4e-15 pe=0.92 me=0.12 aje=-0.5 "
              "wbe=1 cbco=2.36e-15 cjc=1.53e-15 pc=0.558 mc=0.12 ajc=-0.5 cjep=3.56e-15 cjcp=4.56e-15 "
              "ps=0.46 ms=0.23 ajs=-0.5 fc=0.8 vef=189 ver=5.3 is=4.81e-17 nf=1.018 ibei=1.9e-19 "
              "nei=1.066 iben=4e-16 nen=2 ikf=0.009 nr=1.01 ibci=1.5e-20 nci=1.103 ibcn=1e-15 ncn=1.96 "
              "ikr=0.01 wsp=1 isp=4e-20 nfp=1.04 ibcip=2e-15 ncip=1 ibcnp=5e-15 ncnp=1.5 ikp=1e-4 "
              "ibeip=4e-19 ibenp=2e-14 re=7.13 rcx=13 rci=12.9 qco=1e-18 vo=0.8 gamm=2.25e-14 hrcf=1000 "
              "rbx=6.93 rbi=22 rbp=5.5 rs=1 avc1=2.4 avc2=10.81 tf=2.08e-13 qtf=1e-18 xtf=10 vtf=20 "
              "itf=0.585 tr=3.5e-13 td=2.8e-13 cth=1.6e-12 rth=3260 ea=1.056 eaie=1.056 eaic=1.12 "
              "eais=1.12 eane=1.12 eanc=1.12 eans=1.12 xre=-0.42 xrb=0.9 xrc=0.245 xrs=1.5 xvo=1.5 "
              "xis=2.3 xii=3.3 xin=3.3 tnf=0.00015 tavc=-0.00188 kfn=6e-9 afn=1.8 bfn=1 tnom=27 "
              "zz_sentinel=1")
    names = [p.split("=")[0] for p in params.split()]
    lines = "\n".join(f"+ {p}" for p in params.split())
    body = f"""
VC c 0 1.0
VB b 0 0.85
Q1 c b 0 0 qmod
.model qmod npn level=9
{lines}
.dc VC 1.0 2.0 0.5
.meas DC ic FIND I(VC) AT 1.0
"""
    r = run("vbic_param_probe", body)
    txt = read_log(OUT / "vbic_param_probe.log")
    first = 6  # line number of the first "+ param" line in the netlist (1-based)
    unknown = []
    for m in re.finditer(r"vbic_param_probe\.net\((\d+)\).*?[Uu]nknown", txt):
        idx = int(m.group(1)) - first
        if 0 <= idx < len(names):
            unknown.append(names[idx])
    for m in re.finditer(r"[Uu]nknown (?:model )?parameter[^\n]*?\"?(\w+)\"?\s*$", txt, re.M):
        unknown.append(m.group(1).lower())
    r["unknown_params"] = sorted(set(unknown))
    r["n_params"] = len(names)
    out["param_probe"] = r
    return out


# --------------------------------------------------------------------------- M levels
# A level-1 nmos with vto=0.5 kp=1e-4, W/L=10 at Vgs=Vds=1.5: Id = kp/2*10*(1.0)^2*(1+lambda..)
# = 0.5 mA. A level that runs a different model returns a different current (or errors).
M_LEVELS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 14, 44, 49, 54, 55, 60, 61, 64, 68, 69, 70, 73,
            102, 103, 1031, 77]


def probe_m() -> dict:
    res = {}
    for lv in M_LEVELS:
        body = f"""
VD d 0 1.5
VG g 0 1.5
M1 d g 0 0 nm l=1u w=10u
.model nm nmos level={lv} vto=0.5 kp=1e-4 tox=5e-9
.dc VD 1.5 2.0 0.5
.meas DC id FIND I(VD) AT 1.5
"""
        r = run(f"m_level{lv}", body)
        r["id"] = -r["meas"].get("id", float("nan"))
        res[str(lv)] = r
    # PSP-style model names / types
    for tag, card in [("psp103va", ".model nm psp103va type=1"),
                      ("nmos_psp_name", ".model nm nmos psp=1 level=103"),
                      ("hisimhv_l73", ".model nm nmos level=73")]:
        body = f"""
VD d 0 1.5
VG g 0 1.5
M1 d g 0 0 nm l=1u w=10u
{card}
.dc VD 1.5 2.0 0.5
.meas DC id FIND I(VD) AT 1.5
"""
        res[tag] = run(f"m_{tag}", body)
    return res


# --------------------------------------------------------------------------- Verilog-A
def probe_va() -> dict:
    res = {}
    va = OUT / "probe_res.va"
    va.write_text("`include \"disciplines.vams\"\nmodule probe_res(p,n);\n inout p,n;\n"
                  " electrical p,n;\n parameter real r=1k;\n analog I(p,n) <+ V(p,n)/r;\nendmodule\n",
                  encoding="ascii", newline="\n")
    cases = {
        "hdl": ".hdl \"probe_res.va\"\nV1 a 0 1\nX1 a 0 probe_res r=1k",
        "verilog_include": ".include \"probe_res.va\"\nV1 a 0 1\nX1 a 0 probe_res r=1k",
        "osdi_control": ".control\npre_osdi probe_res.osdi\n.endc\nV1 a 0 1\nN1 a 0 pm\n.model pm probe_res",
        "n_element_r3": "V1 a 0 1\nN1 a 0 0 dt rm L=10u W=1u\n.model rm r3_cmc rsh=100",
        "model_type_r3": "V1 a 0 1\nR1 a 0 rm 1k\n.model rm r3_cmc rsh=100",
    }
    for tag, b in cases.items():
        body = b + "\n.op\n.meas OP i1 FIND I(V1)\n"
        res[tag] = run(f"va_{tag}", body)
    return res


def main():
    summary = {"ltspice": str(LTSPICE), "q_levels": probe_q(), "vbic": probe_vbic_details(),
               "m_levels": probe_m(), "verilog_a": probe_va()}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True, default=str) + "\n")
    print("Q levels (beta: 100 = GP, 1000 = VBIC ibei honoured):")
    for lv, r in summary["q_levels"].items():
        print(f"  level={lv:>5}: beta={r['beta']}  ic={r['ic']:.4g}  diag={r['diag'][:2]}")
    print("VBIC details:")
    for k, r in summary["vbic"].items():
        print(f"  {k}: meas={r['meas']} diag={r['diag'][:3]} unknown={r.get('unknown_params')}")
    print("M levels (level-1 reference Id = 0.5 mA):")
    for lv, r in summary["m_levels"].items():
        print(f"  {lv}: id={r.get('id', r['meas'])}  diag={r['diag'][:2]}")
    print("Verilog-A:")
    for k, r in summary["verilog_a"].items():
        print(f"  {k}: meas={r['meas']} completed={r['completed']} diag={r['diag'][:3]}")


if __name__ == "__main__":
    main()
