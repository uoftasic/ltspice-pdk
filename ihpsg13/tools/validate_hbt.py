"""Validate the translated HBTs / pnpMPA: LTspice (this library) vs ngspice (PDK, selft=0).

For each case, corner (tt/ss/ff; sf/fs map to the tt HBT section, so they are the same model)
and temperature (-40/27/125 C):
  * Gummel at Vcb = 0 and 0.5 V: max rel. error of Ic and Ib over Ic in [1e-10, 3 mA*scale];
    Vbe error at Ic = 1/10/100 uA*scale (targets H1-H3)
  * output curves Vce 0-2 V at Vbe = 0.80/0.85/0.90 V, error in % of full scale (H4)
  * at 27 C only: two-port Y parameters (AC on base / on collector), 1 MHz - 100 GHz,
    Vbe 0.6 ... 0.95 V, Vce = 1.2 V: max rel. error of each Y element, fT and fmax at 10 GHz (H5-H6)
Report: out/validation/hbt/report.md and summary.json.
"""
from __future__ import annotations

import json
import math
import sys

import numpy as np

from common import OUT, PDK_COMMIT, ROOT
from sim import ng_lib, run_ltspice, run_ngspice

VD = OUT / "validation" / "hbt"
LIB = (OUT / "ihp_sg13g2.lib").resolve().as_posix()
# abstol 1e-16: with 1e-18 ngspice-47 failed to converge at isolated sweep points (and returned them anyway)
OPTS = ".options reltol=1e-7 abstol=1e-16 vntol=1e-10 gmin=1e-15"
NGC = {"tt": "hbt_typ", "ss": "hbt_wcs", "ff": "hbt_bcs"}
VBE_AC = [0.6, 0.7, 0.75, 0.8, 0.85, 0.875, 0.9, 0.925, 0.95]
I_FLOOR = 100e-12  # feasibility.md 5.1: relative errors only above 100 pA, absolute below
TARGET = {"ic": 5e-4, "ib": 5e-4, "ib_abs": 1e-14, "vbe_uV": 10.0, "out_fs": 5e-4, "out_fs_sat": 5e-4, "y": 1e-3, "ft": 1e-2,
          "fmax": 1e-2, "noise": 1e-2, "noise_x_iccp": 1e-4, "e_h1b_lf": 1e-4, "noise_hf": 5e-2, "pdk_e_h2": 5e-4,
          "e_h3": 5e-4}
EXCEPTIONS = {
    "noise": "E-H1: LTspice's VBIC includes the shot noise of the parasitic transfer current Iccp (VBIC 1.2); "
             "ngspice-47's VBIC omits it (fit coefficient 1.000 on LTspice's iccp contributor). "
             "`noise_x_iccp` removes it (evaluated at f <= 1 kHz, see E-H1b for the band above).",
    "e_h1b_lf": "E-H1b, low-frequency end: with Iccp removed the difference is ~1e-8 at 1 Hz and grows in proportion "
                "to f (slope 1 on log-log), continuing smoothly into the E-H1b high-frequency difference. The "
                "coefficient grows with device size: 1e-4 is reached at ~1.5 kHz (npn13G2 Nx=10, ff) to ~70 kHz "
                "(Nx=1). `e_h1b_lf` is the worst Iccp-removed difference for 1 kHz < f <= 100 kHz.",
    "noise_hf": "E-H1b: a further VBIC noise-implementation difference grows (in proportion to f at low frequency, see `e_h1b_lf`; above ~1 MHz (fits 0.48x LTspice's "
                "Ic shot-noise contributor), up to the value shown at 10 GHz. Not changeable in LTspice's native VBIC.",
    "e_h3": "E-H3 (pnpMPA only): LTspice's native Gummel-Poon replaces a junction's reverse current for "
            "V < -3*N*Vt by SPICE2's approximation -IS*(1+(3*N*Vt/(e*|V|))^3); ngspice-47 uses the exponential. "
            "With BC reversed by 0.5 V this adds (3*Vt/(e*0.5))^3 = 1.9e-4 (27 C) .. 4.3e-4 (125 C) of the BC "
            "leakage IS*area/BR, which shows where that leakage cancels the base current (125 C, |Vbe| < 0.35 V; "
            "Ib changes sign). `e_h3` is the raw Ib/Ic difference of the reverse-BC Gummel copy; `ic`/`ib` are taken "
            "after removing the predicted term (leakage measured in LTspice at Vbe = 0, Vbc = -0.5 V).",
    "pdk_e_h2": "E-H2 (pnpMPA only): ngspice-47 bjttemp.c scales the Gummel-Poon base-collector saturation current "
                "by area^2 when IBE/IBC are not given (IS*area, then *areac, and areac defaults to area); LTspice and "
                "standard SPICE use area. It shows in saturation (BC forward) and, at 125 C, in the BC leakage "
                "IS*area/BR at low current. The pnpMPA DC metrics (ic, ib, vbe_uV, out_fs, out_fs_sat) are therefore "
                "taken against the PDK subckt with `areac=1` on its Q line (which removes exactly the second area "
                "factor and is used for DC only, since areac also scales the BC capacitance); `pdk_e_h2` is the "
                "largest DC difference against the unmodified PDK.",
}

# name, subckt, instance params, extra nodes after (c b e), current scale, polarity
CASES = [
    ("npn13G2_nx1", "npn13G2", "Nx=1", "0", 1, 1),
    ("npn13G2_nx4", "npn13G2", "Nx=4", "0", 4, 1),
    ("npn13G2_nx10", "npn13G2", "Nx=10", "0", 10, 1),
    ("npn13G2_nx2_m2", "npn13G2", "Nx=2 m=2", "0", 2, 1),  # m: no electrical effect (as in the PDK)
    ("npn13G2_dtemp20", "npn13G2", "Nx=1 dtemp=20", "0", 1, 1),
    ("npn13G2_5t_nx2", "npn13G2_5t", "Nx=2", "0 t", 2, 1),
    ("npn13G2l_5t_nx2", "npn13G2l_5t", "Nx=2 le=2.5u", "0 t", 2, 1),
    ("npn13G2v_5t_nx2", "npn13G2v_5t", "Nx=2 le=2.5u", "0 t", 2, 1),
    ("npn13G2l_nx1_le1", "npn13G2l", "Nx=1 le=1u", "0", 0.4, 1),
    ("npn13G2l_nx4_le2p5", "npn13G2l", "Nx=4 le=2.5u", "0", 4, 1),
    ("npn13G2v_nx1_le2p5", "npn13G2v", "Nx=1 le=2.5u", "0", 1, 1),
    ("npn13G2v_nx4_le1", "npn13G2v", "Nx=4 le=1u", "0", 1.6, 1),
    ("pnpMPA_default", "pnpMPA", "", "", 0.01, -1),
    ("pnpMPA_a10p", "pnpMPA", "a=10p p=14u ac=30p pc=24u", "", 0.05, -1),
    ("pnpMPA_m3", "pnpMPA", "m=3", "", 0.03, -1),
]


def pnp_areac1() -> list[str]:
    """PDK pnpMPA subckt renamed pnpMPA_areac1, with areac=1 on its Q line (removes ngspice's second area factor)."""
    src = (ROOT / "pdk" / "ngspice" / "models" / "sg13g2_hbt_mod.lib").read_text().splitlines()
    i = next(k for k, l in enumerate(src) if l.lower().startswith(".subckt pnpmpa "))
    j = next(k for k in range(i, len(src)) if src[k].lower().startswith(".ends"))
    body = src[i:j + 1]
    body[0] = body[0].replace("pnpMPA", "pnpMPA_areac1", 1)
    q = next(k for k, l in enumerate(body) if l.startswith("QpnpMPA"))
    assert body[q].rstrip().endswith("area=dev_a"), body[q]
    body[q] = body[q].rstrip() + " areac=1"
    return body


def inst(name, nodes, case, ng, areac1=False):
    _, sub, par, extra, _, _ = case
    if areac1:
        sub = "pnpMPA_areac1"
    if extra.endswith("t"):
        extra = extra[:-1] + f"t{name}"
    sh = " selft=0" if ng and sub.startswith("npn") else ""
    return " ".join(f"X{name} {nodes} {extra} {sub} {par}{sh}".split())


def deck(body, ng, corner, temp, areac1=False):
    inc = ng_lib({"cornerHBT.lib": NGC[corner]}) if ng else [f'.lib "{LIB}" {corner}']
    if areac1:
        inc += pnp_areac1()
    return "\n".join(["* hbt validation", *inc, f".temp {temp}", OPTS, *body, ".end", ""])


def gummel(case, ng, areac1=False):
    p = case[5]
    b = ["VB b 0 0", "VCB0 c0x b 0", "VC0 c0x c0 0", "VI0 b b0 0", inst("0", "c0 b0 0", case, ng, areac1),
         f"VCB5 c5x b {0.5 * p}", "VC5 c5x c5 0", "VI5 b b5 0", inst("5", "c5 b5 0", case, ng, areac1)]
    lo, hi = sorted((0.3 * p, 1.05 * p))
    return b + [f".dc VB {lo} {hi} 0.005"]


def output(case, ng, areac1=False):
    p = case[5]
    b = ["VC c 0 0"]
    for i, vb in enumerate((0.80, 0.85, 0.90)):
        b += [f"VB{i} b{i} 0 {vb * p}", f"VC{i} c c{i} 0", inst(str(i), f"c{i} b{i} 0", case, ng, areac1)]
    lo, hi = sorted((0, 2.0 * p))
    return b + [f".dc VC {lo} {hi} 0.02"]


def ac(case, ng):
    p = case[5]
    b = []
    for i, vb in enumerate(VBE_AC):
        b += [f"VBa{i} ba{i} 0 {vb * p} ac 1", f"VCa{i} ca{i} 0 {1.2 * p}", inst(f"a{i}", f"ca{i} ba{i} 0", case, ng),
              f"VBb{i} bb{i} 0 {vb * p}", f"VCb{i} cb{i} 0 {1.2 * p} ac 1", inst(f"b{i}", f"cb{i} bb{i} 0", case, ng)]
    return b + [".ac dec 5 1e6 1e11"]


def noise(case, ng):
    p = case[5]
    # base fed from a 10k resistor, collector load 1k to the supply: output noise at the collector
    return ["VBB bb 0 0.95 ac 1" if p > 0 else "VBB bb 0 -0.95 ac 1", "RB bb b 10k", "VCC vcc 0 " + str(1.5 * p),
            "RL vcc c 1k", inst("n", "c b 0", case, ng), ".noise v(c) VBB dec 5 1 1e10"]


def ft_fmax(y11, y12, y21, y22, f):
    ft = np.abs(y21 / y11) * f
    den = 4 * (y11.real * y22.real - y12.real * y21.real)
    u = np.abs(y21 - y12) ** 2 / den if den > 0 else np.nan
    return ft, np.sqrt(u) * f


def compare(case, corner, temp):
    name, scale = case[0], case[4]
    out = VD / name
    tag = f"{corner}_T{temp}"
    m = {}
    pnp = case[1] == "pnpMPA"
    gl = run_ltspice(deck(gummel(case, False), False, corner, temp), out / "lt", f"g_{tag}")
    gn = run_ngspice(deck(gummel(case, True, pnp), True, corner, temp, pnp), out / "ng", f"g_{tag}")
    if pnp:  # unmodified PDK reference, for the E-H2 figure
        gp = run_ngspice(deck(gummel(case, True), True, corner, temp), out / "ng", f"gpdk_{tag}")
    vb = np.abs(gn["v(b)"])
    icmax = 3e-3 * scale
    if pnp:  # E-H3: LTspice's SPICE2 reverse-junction approximation on the reverse-BC copy ("5")
        lk = run_ltspice(deck([f"VC c 0 {0.5 * case[5]}", inst("k", "c 0 0", case, False), ".op"], False, corner, temp),
                         out / "lt", f"leak_{tag}")
        vt = 1.38064852e-23 * (temp + 273.15) / 1.6021766208e-19
        pred = abs(lk["i(vc)"][0]) * (3 * vt / (math.e * 0.5)) ** 3
        s5 = (np.abs(gn["i(vc5)"]) > 1e-10) & (np.abs(gn["i(vc5)"]) < icmax) & (np.abs(gn["i(vi5)"]) > 1e-14)
        m["e_h3"] = max(float(np.max(np.abs(gl[f"i({q}5)"][s5] / gn[f"i({q}5)"][s5] - 1))) for q in ("vc", "vi"))
        raw_lo = abs(gl["i(vi5)"][-1] - gn["i(vi5)"][-1])
        gl = dict(gl)
        gl["i(vi5)"] = gl["i(vi5)"] - pred
        gl["i(vc5)"] = gl["i(vc5)"] + pred
        assert abs(gl["i(vi5)"][-1] - gn["i(vi5)"][-1]) <= raw_lo + 1e-18, "E-H3 correction sign"
    ic = []
    for k in ("0", "5"):
        il, inn = np.abs(gl[f"i(vc{k})"]), np.abs(gn[f"i(vc{k})"])
        s = (inn > 1e-10) & (inn < icmax)
        ic.append(float(np.max(np.abs(il[s] / inn[s] - 1))))
    m["ic"] = max(ic)
    ic0 = np.abs(gn["i(vc0)"])
    eb = []
    for k in ("0", "5"):
        ibl, ibn = gl[f"i(vi{k})"], gn[f"i(vi{k})"]
        s = (np.abs(gn[f"i(vc{k})"]) > 1e-10) & (np.abs(gn[f"i(vc{k})"]) < icmax)
        big = s & (np.abs(ibn) > I_FLOOR)
        eb.append(float(np.max(np.abs(ibl[big] / ibn[big] - 1))) if big.any() else 0.0)
        if (s & ~big).any():
            m["ib_abs"] = max(m.get("ib_abs", 0.0), float(np.max(np.abs(ibl[s & ~big] - ibn[s & ~big]))))
    m["ib"] = max(eb)
    m.setdefault("ib_abs", 0.0)
    if pnp:
        e2 = []
        for k in ("0", "5"):
            s = (np.abs(gp[f"i(vc{k})"]) > 1e-10) & (np.abs(gp[f"i(vc{k})"]) < icmax)
            for q in ("vc", "vi"):
                a, b = gl[f"i({q}{k})"], gp[f"i({q}{k})"]
                t = s & (np.abs(b) > 1e-14)
                e2.append(float(np.max(np.abs(a[t] / b[t] - 1))))
        m["pdk_e_h2"] = max(e2)

    def vbe_at(i, t):  # np.interp needs increasing x: the pnp sweep runs towards lower |Vbe|
        o = np.argsort(i)
        return float(np.interp(np.log(t), np.log(np.maximum(i[o], 1e-30)), vb[o]))
    il0 = np.abs(gl["i(vc0)"])
    m["vbe_uV"] = max(abs(vbe_at(il0, t * scale) - vbe_at(ic0, t * scale)) * 1e6 for t in (1e-6, 1e-5, 1e-4))

    ol = run_ltspice(deck(output(case, False), False, corner, temp), out / "lt", f"o_{tag}")
    on = run_ngspice(deck(output(case, True, pnp), True, corner, temp, pnp), out / "ng", f"o_{tag}")
    fs = max(np.max(np.abs(on[f"i(vc{i})"])) for i in range(3))
    vce = np.abs(np.linspace(*sorted((0, 2.0 * case[5])), len(on["i(vc0)"])))
    act = vce >= 0.3  # forward active; below: saturation (BC forward)
    err = [np.abs(np.abs(ol[f"i(vc{i})"]) - np.abs(on[f"i(vc{i})"])) / fs for i in range(3)]
    m["out_fs"] = max(float(np.max(e[act])) for e in err)
    m["out_fs_sat"] = max(float(np.max(e[~act])) for e in err)
    if pnp:
        op = run_ngspice(deck(output(case, True), True, corner, temp), out / "ng", f"opdk_{tag}")
        fsp = max(np.max(np.abs(op[f"i(vc{i})"])) for i in range(3))
        m["pdk_e_h2"] = max(m["pdk_e_h2"], max(float(np.max(np.abs(np.abs(ol[f"i(vc{i})"]) - np.abs(op[f"i(vc{i})"])) / fsp))
                                               for i in range(3)))

    if temp == 27:
        al = run_ltspice(deck(ac(case, False), False, corner, temp), out / "lt", f"y_{tag}")
        an = run_ngspice(deck(ac(case, True), True, corner, temp), out / "ng", f"y_{tag}")
        f = np.real(an["frequency"])
        assert np.allclose(np.real(al["frequency"]), f, rtol=1e-9), "AC grids differ"
        ey = eft = efm = 0.0
        i10 = int(np.argmin(np.abs(f - 1e10)))
        for i, v in enumerate(VBE_AC):
            yl = [-al[f"i(vba{i})"], -al[f"i(vbb{i})"], -al[f"i(vca{i})"], -al[f"i(vcb{i})"]]
            yn = [-an[f"i(vba{i})"], -an[f"i(vbb{i})"], -an[f"i(vca{i})"], -an[f"i(vcb{i})"]]
            for a, b in zip(yl, yn):
                ey = max(ey, float(np.max(np.abs(a - b) / np.maximum(np.abs(b), 1e-15))))
            ftl, fml = ft_fmax(*[y[i10] for y in yl], f[i10])
            ftn, fmn = ft_fmax(*[y[i10] for y in yn], f[i10])
            if v >= 0.75:
                eft = max(eft, abs(ftl / ftn - 1))
                if np.isfinite(fmn) and np.isfinite(fml):
                    efm = max(efm, abs(fml / fmn - 1))
        m["y"], m["ft"], m["fmax"] = ey, float(eft), float(efm)
        nl = run_ltspice(deck(noise(case, False), False, corner, temp), out / "lt", f"n_{tag}")
        nn = run_ngspice(deck(noise(case, True), True, corner, temp), out / "ng", f"n_{tag}")
        a = np.abs(nl["v(onoise)"])
        b = np.abs(nn["v(onoise_spectrum)"])  # ngspice: V/sqrt(Hz)
        fq = np.real(nl["frequency"])
        m["noise"] = float(np.max(np.abs(a / b - 1)[fq <= 1e8]))
        m["noise_hf"] = float(np.max(np.abs(a / b - 1)))
        icc = [k for k in nl if k.endswith(".iccp)")]
        if icc:  # LTspice's VBIC adds Iccp shot noise, ngspice-47's does not (named exception)
            ax = np.sqrt(np.maximum(a ** 2 - np.abs(nl[icc[0]]) ** 2, 0))
            m["noise_x_iccp"] = float(np.max(np.abs(ax / b - 1)[fq <= 1e3]))
            m["e_h1b_lf"] = float(np.max(np.abs(ax / b - 1)[(fq > 1e3) & (fq <= 1e5)]))
        elif not pnp:
            raise ValueError(f"Missing the VBIC Iccp noise contribution for {name} {tag}")
    return m


def report(rows):
    keys = ["ic", "ib", "ib_abs", "vbe_uV", "out_fs", "out_fs_sat", "y", "ft", "fmax", "noise", "noise_x_iccp",
            "e_h1b_lf", "noise_hf", "pdk_e_h2", "e_h3"]
    worst = {k: max((r[k] for r in rows if k in r), default=0.0) for k in keys}
    lines = ["# HBT / pnpMPA validation: LTspice library vs ngspice PDK",
             "", f"PDK commit `{PDK_COMMIT}`. Reference: ngspice, PDK `cornerHBT.lib`, `selft=0` "
             "(the LTspice translation is isothermal; see the self-heating note in the README).",
             "sf/fs use the `hbt_typ` section, identical to tt, so they are not run separately.", "",
             "## Worst case against targets", "", "| metric | worst | target | pass |", "|---|---|---|---|"]
    for k in keys:
        ok = worst[k] <= TARGET[k]
        lines.append(f"| {k} | {worst[k]:.2e} | {TARGET[k]:.0e} | "
                     f"{'yes' if ok else ('named exception' if k in EXCEPTIONS else '**no**')} |")
    lines += ["", "## Named exceptions", ""] + [f"- `{k}`: {v}" for k, v in EXCEPTIONS.items()]
    lines += ["", "## All runs", "", "| case | corner | T | " + " | ".join(keys) + " |",
              "|---|---|---|" + "---|" * len(keys)]
    for r in rows:
        lines.append(f"| {r['case']} | {r['corner']} | {r['temp']} | " +
                     " | ".join(f"{r[k]:.1e}" if k in r else "" for k in keys) + " |")
    (VD / "report.md").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    return worst


def _reuse(out, name):
    """--rescore: read the raw file a previous run left instead of simulating again."""
    from sim import read_raw
    return read_raw((out / f"{name}.raw").read_bytes())


def main(argv):
    if "--rescore" in argv:  # re-evaluate the metrics from the last run's raw files (no simulation)
        global run_ltspice, run_ngspice
        run_ltspice = run_ngspice = lambda deck_text, out, name: _reuse(out, name)
    quick = "--quick" in argv
    only = [a for a in argv if not a.startswith("--")]
    rows = []
    for case in CASES:
        if only and case[0] not in only:
            continue
        for c in (("tt",) if quick else ("tt", "ss", "ff")):
            for t in ((27,) if quick else (-40, 27, 125)):
                m = compare(case, c, t)
                rows.append({"case": case[0], "corner": c, "temp": t, **m})
                print(case[0], c, t, " ".join(f"{k}={v:.1e}" for k, v in m.items()), flush=True)
    VD.mkdir(parents=True, exist_ok=True)
    (VD / "summary.json").write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    worst = report(rows)
    print("worst:", {k: f"{v:.2e}" for k, v in worst.items()})


if __name__ == "__main__":
    main(sys.argv[1:])
