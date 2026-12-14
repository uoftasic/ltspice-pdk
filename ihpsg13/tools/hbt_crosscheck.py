"""Phase 0: does LTspice's VBIC (level 9) reproduce ngspice's VBIC on the real SG13G2 cards?

For npn13G2 / npn13G2l / npn13G2v (typ corner, Nx given, mismatch off) the PDK card is
flattened to numbers, then simulated
  * in ngspice-47 (container chipalooza-sky130) with self-heating off (rth=0) and on (PDK rth),
  * in LTspice 24.1.9 (self-heating not implemented there: rth ignored, no thermal node).
LTspice-side translation: xrb->xrbx, xrc->xrcx (ngspice aliases, measured), SOA limits
vbe_max/vbc_max/vce_max dropped (no effect on currents in ngspice), td=0 (sw_nqs=0 in the PDK).

Writes out/phase0/hbt/*.  Deterministic.
"""
from __future__ import annotations

import os
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np

from common import lt_test_deck

ROOT = Path(__file__).resolve().parents[1]
PDK = ROOT / "pdk" / "ngspice" / "models"
OUT = ROOT / "out" / "phase0" / "hbt"
LTSPICE = Path(os.environ.get("LTSPICE_EXE", r"C:\Program Files\ADI\LTspice\LTspice.exe"))
CONTAINER = os.environ.get("LTSPICE_PDK_CONTAINER", "chipalooza-sky130")

DROP = {"vbe_max", "vbc_max", "vce_max", "level"}
RENAME = {"xrb": "xrbx", "xrc": "xrcx"}


def card(dev: str, nx: int, temp: float, selft: int) -> dict[str, float]:
    txt = (PDK / "sg13g2_hbt_mod.lib").read_text(encoding="latin-1")
    m = re.search(rf"\.model {dev}_NX_vbic npn\s*\n((?:\+.*\n)+)", txt)
    env = {"Nx": nx, "El": 0.96 if dev == "npn13G2" else 2.5, "temper": temp, "selft": selft, "sw_nqs": 0}
    for k in ("cje", "cjc", "cjcp", "is", "ibei", "re", "rcx", "rbx", "tf"):
        env[f"vbic_{k}"] = 1.0
        env[f"{k}_fac_mm"] = 1.0
    out = {}
    for line in m.group(1).splitlines():
        k, v = [s.strip() for s in line.lstrip("+").split("=", 1)]
        v = v.strip("'")
        out[k.lower()] = float(eval(v, {"__builtins__": {}}, env))  # noqa: S307 (PDK numbers)
    return out


def fmt(x: float) -> str:
    return f"{x:.10g}"


def card_text(p: dict[str, float], lt: bool, rth_on: bool) -> str:
    items = []
    for k, v in p.items():
        if k in DROP:
            continue
        if lt:
            if k in ("rth", "cth"):
                continue
            k = RENAME.get(k, k)
        elif k == "rth" and not rth_on:
            v = 0.0
        items.append(f"+ {k}={fmt(v)}")
    return ".model qn npn level=9\n" + "\n".join(items)


def decks(p, lt, rth_on, temp):
    c = card_text(p, lt, rth_on)
    # ngspice VBIC heats only with the 5th (thermal) node, as in the PDK subckt (Rt t 0 1e9)
    q = "Q1 c b 0 0 t qn\nRt t 0 1e9" if (rth_on and not lt) else "Q1 c b 0 0 qn"
    gummel = f"""* gummel Vcb=0
VB b 0 0.3
EC c 0 b 0 1
{q}
{c}
.temp {temp}
"""
    outc = f"""* output curves
VB b 0 0.85
VC c 0 0
{q}
{c}
.temp {temp}
"""
    return gummel, outc


def run_lt(name, body, sweep):
    OUT.mkdir(parents=True, exist_ok=True)
    net = OUT / f"lt_{name}.net"
    net.write_text(lt_test_deck(body + sweep + "\n.end\n"), encoding="ascii", newline="\n")
    subprocess.run([str(LTSPICE), "-b", "-ascii", net.name], cwd=OUT, timeout=300)
    return read_ascii_raw(OUT / f"lt_{name}.raw")


def read_ascii_raw(p: Path) -> dict[str, np.ndarray]:
    b = p.read_bytes()
    t = b.decode("utf-16-le") if b[1] == 0 else b.decode("latin-1")
    lines = t.splitlines()
    nv = int(next(l for l in lines if l.startswith("No. Variables")).split(":")[1])
    iv = lines.index("Variables:")
    names = [lines[iv + 1 + i].split("\t")[2] for i in range(nv)]
    vals = " ".join(lines[lines.index("Values:") + 1:]).split()
    data = []
    i = 0
    while i < len(vals):
        row = [float(vals[i + 1])] + [float(vals[i + 1 + j]) for j in range(1, nv)]
        data.append(row)
        i += nv + 1
    a = np.array(data)
    return {n.lower(): a[:, j] for j, n in enumerate(names)}


def run_ng(name, body, ctrl):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"ng_{name}.cir").write_text(body + ctrl + "\n.end\n", encoding="ascii", newline="\n")
    subprocess.run(["docker", "exec", CONTAINER, "mkdir", "-p", "/tmp/ihp_p0"], check=True)
    subprocess.run(["docker", "cp", str(OUT / f"ng_{name}.cir"), f"{CONTAINER}:/tmp/ihp_p0/"], check=True)
    r = subprocess.run(["docker", "exec", "-e", "OMP_NUM_THREADS=1", CONTAINER, "bash", "-lc",
                        f"cd /tmp/ihp_p0 && ngspice -b ng_{name}.cir"], capture_output=True, text=True)
    (OUT / f"ng_{name}.out.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    subprocess.run(["docker", "cp", f"{CONTAINER}:/tmp/ihp_p0/ng_{name}.txt", str(OUT)], check=True)
    a = np.loadtxt(OUT / f"ng_{name}.txt")
    return a


def main():
    results = {}
    for dev, nx in [("npn13G2", 1), ("npn13G2", 10), ("npn13G2l", 1), ("npn13G2v", 1)]:
        for temp in (27.0, 125.0):
            tag = f"{dev}_nx{nx}_T{int(temp)}"
            p = card(dev, nx, temp, 1)
            r = {}
            for sim in ("lt", "ng0", "ng1"):
                g, o = decks(p, sim == "lt", sim == "ng1", temp)
                if sim == "lt":
                    gd = run_lt(f"g_{tag}", g, ".dc VB 0.3 1.05 0.005\n")
                    od = run_lt(f"o_{tag}", o, ".dc VC 0 2.0 0.02\n")
                    r[sim] = {"vbe": gd["v(b)"], "ic": -gd["i(ec)"], "ib": -gd["i(vb)"],
                              "vce": od["v(c)"], "ico": -od["i(vc)"]}
                else:
                    gc = (".control\nset wr_singlescale\ndc VB 0.3 1.05 0.005\n"
                          f"wrdata ng_g_{tag}_{sim}.txt i(EC) i(VB)\n.endc\n")
                    oc = (".control\nset wr_singlescale\ndc VC 0 2.0 0.02\n"
                          f"wrdata ng_o_{tag}_{sim}.txt i(VC)\n.endc\n")
                    ga = run_ng(f"g_{tag}_{sim}", g, gc)
                    oa = run_ng(f"o_{tag}_{sim}", o, oc)
                    r[sim] = {"vbe": ga[:, 0], "ic": -ga[:, 1], "ib": -ga[:, 2],
                              "vce": oa[:, 0], "ico": -oa[:, 1]}
            results[tag] = r
    # metrics
    rows = []
    for tag, r in results.items():
        lt, n0, n1 = r["lt"], r["ng0"], r["ng1"]
        ic_max_valid = {"npn13G2": 3e-3, "npn13G2l": 3e-3, "npn13G2v": 3e-3}  # A per Nx (PDK header)
        nx = int(re.search(r"_nx(\d+)_", tag).group(1))
        sel = (n0["ic"] > 1e-9) & (n0["ic"] < 0.003 * nx)
        e_ic = np.max(np.abs(lt["ic"][sel] / n0["ic"][sel] - 1))
        e_ib = np.max(np.abs(lt["ib"][sel] / n0["ib"][sel] - 1))
        e_o = np.max(np.abs(lt["ico"] - n0["ico"])) / np.max(np.abs(n0["ico"]))
        sh_ic = np.max(np.abs(n1["ic"][sel] / n0["ic"][sel] - 1))
        sh_o = np.max(np.abs(n1["ico"] - n0["ico"])) / np.max(np.abs(n0["ico"]))
        # Vbe at bandgap-ish currents (1 uA, 10 uA per Nx) from LT vs ng0, ng1
        def vbe_at(d, i):
            return float(np.interp(math.log(i), np.log(np.maximum(d["ic"], 1e-30)), d["vbe"]))
        dv = max(abs(vbe_at(lt, i * nx) - vbe_at(n0, i * nx)) for i in (1e-6, 1e-5))
        dv_sh = max(abs(vbe_at(n1, i * nx) - vbe_at(n0, i * nx)) for i in (1e-6, 1e-5))
        rows.append({"case": tag, "lt_vs_ng_noSH_ic": e_ic, "lt_vs_ng_noSH_ib": e_ib,
                     "lt_vs_ng_noSH_out_fs": e_o, "lt_vs_ng_noSH_dvbe_V": dv,
                     "SH_effect_ic": sh_ic, "SH_effect_out_fs": sh_o, "SH_effect_dvbe_V": dv_sh,
                     "ic_range": [float(n0["ic"][sel].min()), float(n0["ic"][sel].max())]})
    (OUT / "summary.json").write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    for r in rows:
        print(f"{r['case']:24s} LT~NG(noSH): Ic {r['lt_vs_ng_noSH_ic']:.2e} Ib {r['lt_vs_ng_noSH_ib']:.2e} "
              f"out {r['lt_vs_ng_noSH_out_fs']:.2e}FS dVbe {r['lt_vs_ng_noSH_dvbe_V']*1e6:.2f}uV | "
              f"self-heat: Ic {r['SH_effect_ic']:.2e} out {r['SH_effect_out_fs']:.2e}FS "
              f"dVbe {r['SH_effect_dvbe_V']*1e6:.1f}uV")


if __name__ == "__main__":
    main()
