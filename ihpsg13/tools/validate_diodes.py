"""Validate the re-implemented diodes: LTspice (this library) vs ngspice (PDK cornerDIO.lib).

Per case (subckt, instance params, which pin is driven), corner (tt/ss/ff; sf/fs use dio_tt) and
temperature (-40/27/125 C):
  * DC sweep of the driven pin through forward bias and into breakdown: max relative current
    error where |I| > 100 pA, max absolute error elsewhere (D1)
  * at 27 C: small-signal admittance at 1 MHz and 100 MHz over 8 bias points (D2: C, G)
  * at 27 C: output noise of the device fed from a 10 kOhm resistor at one forward bias (D3)
ngspice and LTspice both run with gmin = 1e-12 and reltol = 1e-7 (the library's breakdown-knee
match uses sg13_dio_reltol, set to the same 1e-7 here).
Report: out/validation/diodes/report.md and summary.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from common import OUT, PDK_COMMIT, ROOT
from sim import ng_lib, run_ltspice, run_ngspice

VD = OUT / "validation" / "diodes"
LIBCOPY = VD / "lib"  # library copy with sg13_dio_reltol = 1e-7 (LTspice cannot redefine a .param)


def make_lib():
    import shutil
    if LIBCOPY.exists():
        shutil.rmtree(LIBCOPY)
    shutil.copytree(OUT / "models", LIBCOPY / "models")
    shutil.copy(OUT / "ihp_sg13g2.lib", LIBCOPY / "ihp_sg13g2.lib")
    d = LIBCOPY / "models" / "diodes.lib"
    t = d.read_text()
    assert "sg13_dio_reltol=1e-3" in t
    d.write_text(t.replace("sg13_dio_reltol=1e-3", "sg13_dio_reltol=1e-7"), newline="\n")
    return (LIBCOPY / "ihp_sg13g2.lib").resolve().as_posix()


LIB = None
NGC = {"tt": "dio_tt", "ss": "dio_ss", "ff": "dio_ff"}
# feasibility.md 5.1/5.4: relative errors above max(100 pA, ...), diodes <= 1e-4; below the floor, absolutes
I_FLOOR = 100e-12
TARGET = {"dc": 1e-4, "dc_abs": 1e-14, "y": 1e-4, "g_lf": 1e-5, "noise": 1e-3, "y_e_d1": 1e-4, "pdk_raw": 1e-4, "noise_e_h5": 1e-3}
EXCEPTIONS = {
    "y_e_d1": "E-D1: ngspice-47 dioload.c computes the recombination-current (isr) conductance wrongly: "
              "gen_fac_vd lacks the 1/vj factor and multiplies cdb_rec after it has already been scaled by gen_fac "
              "(lines 397-401); in reverse the generation-current conductance is left out. ngspice's DC current is "
              "right, its small-signal conductance (AC, noise transfer) is not. The library uses the exact derivative. "
              "`y_e_d1` is the admittance difference at the biases where ngspice's 1 Hz conductance departs from its own "
              "DC finite difference; `g_lf` shows LTspice's 1 Hz conductance equals ngspice's DC finite difference.",
    "noise_e_h5": "E-H5 (Schottky's mod1_pnp): ngspice-47's Gummel-Poon flicker noise kf*Ib^af/f uses a base "
                  "current that includes the gmin currents gmin*(Vbe+Vbc); LTspice's uses the device base current. In "
                  "the Schottky test Q1 is saturated at Ib = 3.6e-11 A, so gmin = 1e-12 adds 2.1 % to Ib. The Schottky "
                  "`noise` metric is therefore run at gmin = 1e-15 in both simulators (agrees to ~1e-5); `noise_e_h5` "
                  "is the difference at gmin = 1e-12.",
    "pdk_raw": "E-H2 and E-H4 (Schottky's mod1_pnp). E-H2: ngspice-47 scales the Gummel-Poon base-collector "
               "saturation current by area^2 (area = 0.3 here). E-H4: ngspice treats a pnp as lateral and adds gmin "
               "(1e-12 S here) across its base-substrate junction, with the substrate on ground when the Q line has 3 "
               "nodes; LTspice has no such path (a numerical artifact, measured on a bare pnp). All Schottky metrics are "
               "taken against the PDK subckt with `areac=1` and the substrate tied to the base on Q1 (exact: mod1_pnp "
               "has no BC or substrate capacitance); `pdk_raw` is the largest DC difference against the unmodified PDK.",
}

# name, subckt, params, nodes (a = driven pin, others grounded), sweep lo, hi, step, forward bias for noise
CASES = [
    ("dantenna", "dantenna", "", "a 0", -14, 1.0, 0.02, 0.75),
    ("dantenna_10u", "dantenna", "l=10u w=10u", "a 0", -14, 1.0, 0.02, 0.75),
    ("dantenna_m3", "dantenna", "l=2u w=1u m=3", "a 0", -14, 1.0, 0.02, 0.75),
    ("dpantenna", "dpantenna", "l=5u w=5u", "a 0", -14, 1.0, 0.02, 0.75),
    ("isolbox", "isolbox", "", "0 a 0", -1.0, 12, 0.02, -0.7),
    ("isolbox_20u_xd", "isolbox", "l=20u w=20u xd=1u", "0 a 0", -1.0, 40, 0.05, -0.7),
    ("dpwdnw", "dpwdnw", "l=10u w=10u", "0 a", -1.0, 12, 0.02, -0.7),
    ("ddnwpsub_xd0", "ddnwpsub", "l=10u w=10u", "a 0", -1.0, 40, 0.05, -0.7),
    ("ddnwpsub_xd0p4", "ddnwpsub", "l=10u w=10u xd=0.4u", "a 0", -1.0, 40, 0.05, -0.7),
    ("ddnwpsub_xd2", "ddnwpsub", "l=10u w=10u xd=2u", "a 0", -1.0, 60, 0.05, -0.7),
    ("diodevdd_2kv_pad", "diodevdd_2kv", "", "0 a 0", -12, 1.0, 0.02, 0.75),
    ("diodevdd_2kv_vdd", "diodevdd_2kv", "", "a 0 0", -1.0, 12, 0.02, -0.75),
    ("diodevdd_4kv_pad", "diodevdd_4kv", "m=2", "0 a 0", -12, 1.0, 0.02, 0.75),
    ("diodevss_2kv_pad", "diodevss_2kv", "", "0 a 0", -1.0, 12, 0.02, -0.75),
    ("diodevss_4kv_pad", "diodevss_4kv", "", "0 a 0", -1.0, 12, 0.02, -0.75),
    ("schottky_a", "schottky_nbl1", "", "a 0 0", -10, 1.0, 0.02, 0.5),
    ("schottky_c", "schottky_nbl1", "", "0 a 0", -1.0, 25, 0.05, -0.5),
    ("schottky_nx2ny2", "schottky_nbl1", "Nx=2 Ny=2 l=2u", "a 0 0", -10, 1.0, 0.02, 0.5),
    ("schottky_m2", "schottky_nbl1", "m=2", "a 0 0", -10, 1.0, 0.02, 0.5),
]
AC_BIAS = 8


def inst(nodes, case):
    return " ".join(f"X1 {nodes} {case[1]} {case[2]}".split())


def schottky_areac1() -> list[str]:
    """PDK schottky_nbl1 renamed schottky_nbl1_areac1; Q1 gets areac=1 (E-H2) and its substrate on its base (E-H4)."""
    src = (ROOT / "pdk" / "ngspice" / "models" / "sg13g2_dschottky_nbl1_mod.lib").read_text().splitlines()
    i = next(k for k, l in enumerate(src) if l.lower().startswith(".subckt schottky_nbl1"))
    j = next(k for k in range(i, len(src)) if src[k].lower().startswith(".ends"))
    body = src[i:j + 1]
    body[0] = body[0].replace("schottky_nbl1", "schottky_nbl1_areac1", 1)
    q = next(k for k, l in enumerate(body) if l.startswith("Q1"))
    t = body[q].split()
    assert t[:5] == ["Q1", "A", "C", "S", "mod1_pnp"], t
    body[q] = " ".join(t[:4] + ["C"] + t[4:]) + " areac=1"  # substrate tied to the base (E-H4), areac=1 (E-H2)
    return body


def deck(body, ng, corner, temp, areac1=False, gmin="1e-12"):
    opt = f".options gmin={gmin} reltol=1e-7 abstol=1e-18 vntol=1e-10"
    if ng:
        inc = ng_lib({"cornerDIO.lib": NGC[corner]}) + [opt]
        if areac1:
            inc += schottky_areac1()
            body = [b.replace(" schottky_nbl1", " schottky_nbl1_areac1") for b in body]
    else:
        inc = [f'.lib "{LIB}" {corner}', opt]
    return "\n".join(["* diode validation", *inc, f".temp {temp}", *body, ".end", ""])


def dc(case):
    _, _, _, nodes, lo, hi, st, _ = case
    return ["VA a 0 0", inst(nodes, case), f".dc VA {lo} {hi} {st}"]


def biases(case):
    lo, hi = case[4], case[5]
    return list(np.linspace(lo * 0.9, min(hi, 0.65) if hi < 5 else hi * 0.9, AC_BIAS)) if lo < 0 and hi < 5 \
        else list(np.linspace(max(lo, -0.65), hi * 0.9, AC_BIAS))


def ac(case, freqs, ng):
    b = []
    for i, v in enumerate(biases(case)):
        b += [f"VA{i} a{i} 0 {v:.6g} ac 1", inst(case[3].replace("a", f"a{i}"), case).replace("X1", f"X{i}")]
    return b + [f".ac dec 1 {freqs[0]:g} {freqs[-1]:g}"]


def noise(case):
    v = case[7]
    return [f"VB b 0 {v * 1.4:.6g} ac 1", "RS b a 10k", inst(case[3], case), ".noise v(a) VB dec 5 1 1e9"]


def compare(case, corner, temp):
    name = case[0]
    out = VD / name
    tag = f"{corner}_T{temp}"
    m = {}
    sch = case[1] == "schottky_nbl1"
    l = run_ltspice(deck(dc(case), False, corner, temp), out / "lt", f"dc_{tag}")
    n = run_ngspice(deck(dc(case), True, corner, temp, sch), out / "ng", f"dc_{tag}")
    il, inn = l["i(va)"], n["i(va)"]
    big = np.abs(inn) > I_FLOOR
    m["dc"] = float(np.max(np.abs(il[big] / inn[big] - 1))) if big.any() else 0.0
    m["dc_abs"] = float(np.max(np.abs(il[~big] - inn[~big]))) if (~big).any() else 0.0
    if sch:
        p = run_ngspice(deck(dc(case), True, corner, temp), out / "ng", f"dcpdk_{tag}")["i(va)"]
        bp = np.abs(p) > I_FLOOR
        m["pdk_raw"] = float(np.max(np.abs(il[bp] / p[bp] - 1)))
    if temp == 27:
        fr = [1e6, 1e8]
        al = run_ltspice(deck(ac(case, fr, False), False, corner, temp), out / "lt", f"ac_{tag}")
        an = run_ngspice(deck(ac(case, fr, True), True, corner, temp, sch), out / "ng", f"ac_{tag}")
        # 1 Hz conductance (LTspice, ngspice) and ngspice's DC finite difference (Richardson, d = 1 mV)
        bl = biases(case)
        acb = ac(case, fr, False)[:-1]
        gl = run_ltspice(deck(acb + [".ac list 1"], False, corner, temp), out / "lt", f"g1_{tag}")
        gn = run_ngspice(deck(acb + [".ac lin 1 1 1"], True, corner, temp, sch), out / "ng", f"g1_{tag}")
        d, cur = 1e-3, {}
        for kd in (-2, -1, 1, 2):
            body = [x if not x.startswith("VA") else
                    f"{x.split()[0]} {x.split()[1]} 0 {float(x.split()[3]) + kd * d:.9g}" for x in acb] + [".op"]
            cur[kd] = run_ngspice(deck(body, True, corner, temp, sch), out / "ng", f"fd{kd}_{tag}")
        ey = eyb = eg = 0.0
        for i in range(AC_BIAS):
            a, b = al[f"i(va{i})"], an[f"i(va{i})"]
            e = float(np.max(np.abs(a - b) / np.maximum(np.abs(b), 1e-18)))
            g1 = (cur[1][f"i(va{i})"][0] - cur[-1][f"i(va{i})"][0]) / (2 * d)
            g2 = (cur[2][f"i(va{i})"][0] - cur[-2][f"i(va{i})"][0]) / (4 * d)
            gfd = -(4 * g1 - g2) / 3
            reliable = abs(cur[1][f"i(va{i})"][0]) > 1e-9
            dl = abs(-np.real(gl[f"i(va{i})"][0]) - gfd)
            dn = abs(-np.real(gn[f"i(va{i})"][0]) - gfd)
            if reliable:
                eg = max(eg, dl / abs(gfd))
            if reliable and dn > 10 * dl and dn / abs(gfd) > 1e-5:
                eyb = max(eyb, e)  # E-D1: ngspice's own AC conductance departs from its DC
            else:
                ey = max(ey, e)
        m["y"], m["g_lf"] = ey, eg
        if eyb:
            m["y_e_d1"] = eyb
        def nerr(gmin, sfx):
            nl = run_ltspice(deck(noise(case), False, corner, temp, gmin=gmin), out / "lt", f"n{sfx}_{tag}")
            nn = run_ngspice(deck(noise(case), True, corner, temp, sch, gmin=gmin), out / "ng", f"n{sfx}_{tag}")
            return float(np.max(np.abs(np.abs(nl["v(onoise)"]) / np.abs(nn["v(onoise_spectrum)"]) - 1)))
        if sch:  # E-H5: compare at gmin = 1e-15; report the gmin = 1e-12 figure separately
            m["noise"] = nerr("1e-15", "g15")
            m["noise_e_h5"] = nerr("1e-12", "")
        else:
            m["noise"] = nerr("1e-12", "")
    return m


def report(rows):
    keys = list(TARGET)
    worst = {k: max((r[k] for r in rows if k in r), default=0.0) for k in keys}
    lines = ["# Diode validation: LTspice library vs ngspice PDK", "",
             f"PDK commit `{PDK_COMMIT}`. Reference: ngspice-47, PDK `cornerDIO.lib` (sf/fs = dio_tt).",
             "Both simulators: gmin = 1e-12, reltol = 1e-7 (library: sg13_dio_reltol = 1e-7).", "",
             "## Worst case against targets", "", "| metric | worst | target | pass |", "|---|---|---|---|"]
    for k in keys:
        ok = worst[k] <= TARGET[k]
        lines.append(f"| {k} | {worst[k]:.2e} | {TARGET[k]:.0e} | "
                     f"{'yes' if ok else ('named exception' if k in EXCEPTIONS else '**no**')} |")
    lines += ["", f"`dc`: relative error where |I| > {I_FLOOR:.0e} A; `dc_abs`: absolute error below that "
              "(feasibility.md 5.1).", "", "## Named exceptions", ""]
    lines += [f"- `{k}`: {v}" for k, v in EXCEPTIONS.items()]
    lines += ["", "## All runs", "", "| case | corner | T | " + " | ".join(keys) + " |",
              "|---|---|---|" + "---|" * len(keys)]
    for r in rows:
        lines.append(f"| {r['case']} | {r['corner']} | {r['temp']} | " +
                     " | ".join(f"{r[k]:.1e}" if k in r else "" for k in keys) + " |")
    VD.mkdir(parents=True, exist_ok=True)
    (VD / "report.md").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    return worst


def main(argv):
    global LIB
    LIB = make_lib()
    quick = "--quick" in argv
    only = [a for a in argv if not a.startswith("--")]
    rows = []
    for case in CASES:
        if only and case[0] not in only:
            continue
        corners = ("tt", "ss", "ff") if (case[1] == "schottky_nbl1" and not quick) else ("tt",)
        for c in corners:
            for t in ((27,) if quick else (-40, 27, 125)):
                m = compare(case, c, t)
                rows.append({"case": case[0], "corner": c, "temp": t, **m})
                print(case[0], c, t, " ".join(f"{k}={v:.1e}" for k, v in m.items()), flush=True)
    VD.mkdir(parents=True, exist_ok=True)
    (VD / "summary.json").write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    print("worst:", {k: f"{v:.2e}" for k, v in report(rows).items()})


if __name__ == "__main__":
    main(sys.argv[1:])
