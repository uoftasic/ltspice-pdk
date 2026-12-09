"""SG13G2 resistors for LTspice: rsil, rhigh, rppd (R3-CMC), ptap1, ntap1, Rparasitic.

  * rsil / rhigh / rppd: RE-IMPLEMENTATION of the PDK's R3-CMC 1.1.2 Verilog-A (verilog-a/r3_cmc,
    OSDI in ngspice) for the parameter set the PDK uses, equation for equation:
      - geometry: the PDK subckt's .param block (all of it overridable from the instance, as in ngspice);
        weff_um = W*1e6 + xw, leff_um = L*1e6 (W, L = the subckt's weff, leff)
      - body current Irb = geff*V(i2,i1), geff = gf*max(1 - df*sqrt(pe + |V|), grpo)/(1 + rmu):
        depletion modulation by the body terminal (pe = dp + 2*V1c, V1c from the lower-potential end),
        velocity saturation rmu(|V|/leff), gf = 1/(r0*tcr), r0 = rsh*(leff/weff)*(1 - df*sqrt(dp))
      - VrbEff = |V| exactly: with ats = 0 (PDK) the saturation smoothing is sqrt(x^2), so VrbEff = |V|
        whenever |V| < Vsat; Vsat (quartic of the model) is evaluated by this converter and logged
        (> 1 kV for all PDK geometries, far outside any use)
      - contact resistances rc/c per end, V = I*R form (valid down to R = 0), with tcrc
      - temperature: tdev = clip(T + trise + dt), tcr/tcrc with the model's soft clip at 0.01
      - fixed capacitances ca*a + cp*p from the body terminal to each internal end node
      - self-heating (sw_et = 1): thermal node dt with gth, cth and the dissipated power; sw_et = 0
        (PDK default) gives dt = 0 exactly as the model's 1e6 W/K shunt does
      - noise: body thermal 4k*T*geff (bias dependent), contact thermal 4k*T/rc, flicker
        kfn*|Irb/w|^afn*w/l / f^bfn (sw_fngeo = 0: drawn w, l)
    Noise generators (no LTspice element has bias-dependent white noise or a flicker exponent != 1):
      - thermal: a 1 Ohm resistor at circuit temperature gives V(h) with PSD 4k*Tc; a B source injects
        V(h)*sqrt(g*Tdev/Tc). V(h) = 0 at DC, so the operating point is untouched.
      - flicker: native diode Dn biased at KN*|Irb| through an inductor freeze (as in diodes.lib); its
        current is mirrored with gain 1/sqrt(KN*QN) into a 1 Ohm node, shaped by a Laplace source
        ((s+eps)/(2*pi))^((1-bfn)/2) (exact in .ac/.noise, eps = 2*pi*1e-9 keeps H(0) finite) and
        injected. Dn's kf carries QN = 1e12, so its shot noise 2q*KN*|I| ends 1e12 below 2q*|Irb|
        (resistors have no shot noise).
  * ptap1, ntap1: TRANSLATION (plain resistor R).
  * Rparasitic: TRANSLATION; the PDK multiplies by res_rpara, which no PDK file defines: here it is an
    instance parameter res_rpara = 1 (logged).
  * m: R3 instances get m from the PDK subckt (OSDI $mfactor): every current, charge and noise source is
    scaled by m here. ptap1/ntap1/Rparasitic declare no m: ngspice multiplies the instance, so R/m.
  * Not supported: mismatch / Monte Carlo (mm_ok, agauss), the res_stat/res_*_mismatch sections.
"""
from __future__ import annotations

import math
import re

from common import LIBDIR, MODELS, Log, header, lt_expr, write

SRC = MODELS / "resistors_mod.lib"
DEVICES = ("rsil", "rhigh", "rppd")
KN = 1e6     # flicker diode runs at KN*|Irb|: keeps LTspice's gmin current through Dn negligible
QN = 1e12    # flicker diode kf scaled up by QN, mirror gain down by sqrt(QN): shot noise of Dn -> 1e-12
ISN = 1e-9
EPS_HZ = 1e-9
KB, QQ = 1.3806505e-23, 1.60217653e-19  # R3-CMC uses NIST2004 constants

# R3-CMC defaults (r3_cmc.va) for every parameter the equations below read
DEF = {"xw": 0.0, "xl": 0.0, "xlw": 0.0, "nwxw": 0.0, "wexw": 0.0, "fdxwinf": 0.0, "dxlsat": 0.0,
       "nst": 1.0, "ats": 0.0, "atsl": 0.0, "dfinf": 0.01, "dfw": 0.0, "dfl": 0.0, "dfwl": 0.0,
       "dp": 2.0, "dpw": 0.0, "dpl": 0.0, "dpwl": 0.0, "ecrit": 4.0, "ecorn": 0.4, "du": 0.02,
       "sw_vsatt": 0, "sw_accpo": 0, "grpo": 1e-12, "rc": 0.0, "rcw": 0.0, "ca": 0.0, "cp": 0.0,
       "isa": 0.0, "isp": 0.0, "cja": 0.0, "cjp": 0.0, "vbv": 0.0, "kfn": 0.0, "afn": 2.0, "bfn": 1.0,
       "sw_fngeo": 0, "tc1": 0.0, "tc2": 0.0, "tc1l": 0.0, "tc2l": 0.0, "tc1w": 0.0, "tc2w": 0.0,
       "tc1wl": 0.0, "tc2wl": 0.0, "tc1rc": 0.0, "tc2rc": 0.0, "tc1dp": 0.0, "tc2dp": 0.0, "tc1kfn": 0.0,
       "tegth": 0.0, "gth0": 1e6, "gthp": 0.0, "gtha": 0.0, "gthc": 0.0, "cth0": 0.0, "cthp": 0.0,
       "ctha": 0.0, "cthc": 0.0, "type": -1, "tnom": 27.0, "tminclip": -100.0, "tmaxclip": 500.0,
       "scale": 1.0, "shrink": 0.0, "sw_dfgeo": 1, "sw_mmgeo": 0, "xvsat": 0.0}
# parameters whose value must stay at the R3 default for the equations here to be the model's
MUST_DEFAULT = ("xl", "xlw", "nwxw", "wexw", "fdxwinf", "dxlsat", "ats", "atsl", "dfw", "dfl", "dfwl",
                "dpw", "dpl", "dpwl", "sw_vsatt", "sw_accpo", "rcw", "isa", "isp", "cja", "cjp", "vbv",
                "sw_fngeo", "tc1l", "tc2l", "tc1w", "tc2w", "tc1wl", "tc2wl", "tc1dp", "tc2dp", "tc1kfn",
                "tegth", "type", "tnom", "tminclip", "tmaxclip", "scale", "shrink", "sw_mmgeo")
STAT = ("nsig_rsh", "nsig_w", "nsig_l", "sig_rsh", "sig_w", "sig_l", "smm_rsh", "smm_w", "smm_l")


def logical_lines(text: str) -> list[str]:
    out = []
    for raw in text.splitlines():
        s = raw.split("$")[0].rstrip()
        if not s.strip() or s.lstrip().startswith("*"):
            continue
        if s.lstrip().startswith("+") and out:
            out[-1] += " " + s.lstrip()[1:].strip()
        else:
            out.append(s.strip())
    return out


def assigns(s: str) -> list[tuple[str, str]]:
    """k=v pairs; values may be quoted '...' or contain spaces inside quotes."""
    s = re.sub(r"\s*=\s*", "=", s)
    out, i = [], 0
    toks = re.finditer(r"(\w+)=('([^']*)'|\{[^}]*\}|\S+)", s)
    for m in toks:
        v = m.group(3) if m.group(3) is not None else m.group(2)
        out.append((m.group(1), v))
    return out


def parse() -> dict:
    L = logical_lines(SRC.read_text())
    devs, cur = {}, None
    for l in L:
        low = l.lower()
        if low.startswith(".subckt"):
            t = l.split()
            cur = {"name": t[1], "pins": t[2:], "params": [], "inst": None, "model": {}}
            devs[t[1]] = cur
        elif low.startswith(".ends"):
            cur = None
        elif cur is None:
            continue
        elif low.startswith(".param"):
            cur["params"] += assigns(l[6:])
        elif low.startswith(".model"):
            t = l.split()
            assert t[2].lower() in ("r3_cmc", ), t
            cur["model"] = {k.lower(): v for k, v in assigns(" ".join(t[3:]))}
        elif low.startswith("n"):
            t = l.split()
            cur["inst"] = {"nodes": t[1:5], "model": t[5], "params": {k.lower(): v for k, v in assigns(" ".join(t[6:]))}}
        else:
            cur.setdefault("other", []).append(l)
    return devs


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def vsat_min(dp, dfinf, ecrit, ecorn, leff_um):
    """R3-CMC Vsat (iecrit > 0 quartic) at pe = dp, for the logged validity statement."""
    dfmin = math.sqrt(dp) / (dp + 1e4)
    dfsq = dfmin * dfmin if dfinf < dfmin else dfinf * dfinf
    pe, lde = dp, min(leff_um * (ecrit - ecorn), 1e5)
    a0 = dfsq * pe * pe - pe; a1 = -1 + 3 * dfsq * pe; a2 = dfsq * (9 / 4 + pe / lde); a3 = 1.5 * dfsq / lde
    a4 = 4 * lde * lde / dfsq
    d, c, b, a = a0 * a4, a1 * a4, a2 * a4, a3 * a4
    asq = a * a; p = -b; q = a * c - 4 * d; r = 4 * b * d - c * c - d * asq
    aa = q - p * p / 3; bb = r - p * (q + 2 * aa) / 9; a27 = aa ** 3 / 27; sd = math.sqrt(0.25 * bb * bb + a27)
    if bb < 0:
        rp = -0.5 * bb + sd; rm = -a27 / rp
    else:
        rm = -0.5 * bb - sd; rp = -a27 / rm
    cb = lambda x: math.copysign(abs(x) ** (1 / 3), x) if abs(x) > 1e-6 else 1e4 * x
    y = cb(rp) + cb(rm) - p / 3; rv = math.sqrt(0.25 * asq - b + y)
    v1 = 0.75 * asq - rv * rv - 2 * b; v2 = (a * b - 2 * c - 0.25 * asq * a) / rv
    if v1 + v2 > 0:
        return -0.25 * a + 0.5 * (math.sqrt(v1 + v2) + rv)
    return -0.25 * a + 0.5 * (math.sqrt(math.sqrt((v1 - v2) ** 2 + 1e-4)) - rv)


def r3_subckt(d: dict, log: Log) -> list[str]:
    name, mp, ip = d["name"], d["model"], d["inst"]["params"]
    assert d["pins"] == ["1", "2", "bn"], d["pins"]
    assert d["inst"]["nodes"] == ["1", "bn", "2", "dt"], d["inst"]["nodes"]
    unknown = set(mp) - set(DEF) - set(STAT) - {"rsh", "level"}
    assert not unknown, (name, unknown)
    P = dict(DEF)
    for k, v in mp.items():
        P[k] = v
    for k in MUST_DEFAULT:
        assert num(P[k]) == DEF[k], (name, k, P[k])
    for k in ("ecrit", "ecorn", "du", "dfinf", "dp", "kfn", "afn", "bfn"):
        assert num(P[k]) is not None, (name, k)
    assert float(P["ecrit"]) > 0
    # instance line of the PDK subckt
    assert ip["l"] == "leff" and ip["w"] == "weff" and ip["m"] == "m", ip
    assert ip["a1"] == ip["a2"] and ip["p1"] == ip["p2"] and ip["c1"] == ip["c2"] == "1", ip
    assert ip["trise"] == "trise" and ip["sw_et"] == "sw_et", ip
    log.add("Resistors", f"`{name}`: model card parameters outside the implemented set are at their R3-CMC defaults "
                         "(asserted by the converter): no diode/junction terms (isa, isp, cja, cjp, vbv = 0), no length/width "
                         "offsets other than xw, ats = 0, sw_accpo = 0, tegth = 0, tc1kfn = 0.")
    log.add("Resistors", "Mismatch and statistics are not supported: mm_ok and the nsig/sig/smm parameters are "
                         "accepted but have no effect (they are 0 in res_typ/res_bcs/res_wcs, asserted).")
    vs = min(vsat_min(float(P["dp"]), float(P["dfinf"]), float(P["ecrit"]), float(P["ecorn"]), lu)
             for lu in (0.1, 0.5, 1.0))
    log.add("Resistors", f"`{name}`: VrbEff = |V| exactly for |V(1,2)| below the model's Vsat; with ats = 0 the "
                         f"smoothing is sqrt(x^2). Vsat at leff >= 0.1 um is >= {vs:.0f} V (computed from the model "
                         "card), so the Vsat quartic is not carried.")
    hp = [(k, v) for k, v in d["params"]]
    hdr = " ".join(f"{k}={'{' + lt_expr(v) + '}' if num(v) is None else v}" for k, v in hp)
    g = lambda k: P[k] if num(P[k]) is None else repr(float(P[k]))
    tk0 = 273.15
    L = ["", f"* {name}: R3-CMC re-implementation (see file header)",
         f".subckt {name} 1 2 bn {hdr}"]
    if "m" not in dict(hp):
        L[-1] += " m=1"
    L += [
        ".param w_um={weff*1e6} l_um={leff*1e6}",
        f".param weff_um={{w_um+{g('xw')}}} leff_um={{l_um}}",
        ".param a_um2={l_um*w_um} p_um={2*l_um+2*w_um}",
        f".param a1_um2={{({lt_expr(ip['a1'])})*1e12}} p1_um={{({lt_expr(ip['p1'])})*1e6}}",
        f".param dpi={{max({g('dp')},0.1)}} dfmin={{sqrt(dpi)/(dpi+1e4)}} df0={g('dfinf')}",
        ".param df={max(df0,0)} dfsq={if(df0<dfmin,dfmin*dfmin,df0*df0)} vpo={0.5/dfsq-dpi*0.5}",
        f".param tini={{{g('tnom')}+{tk0}}} tdcu={{temp+trise}}",
        f".param phit0={{{KB!r}/{QQ!r}*(tclip(tdcu)+{tk0})}} nsteff={{{g('nst')}*phit0}}",
        f".param r0={{{g('rsh')}*(leff_um/weff_um)*(1-df*sqrt(dpi))}}",
        f".param rc1={{if({g('rc')}>0,{g('rc')},0)}}",
        f".param gth={{{g('gth0')}+{g('gthp')}*p_um+{g('gtha')}*a_um2+{g('gthc')}*2}}",
        f".param cth={{{g('cth0')}+{g('cthp')}*p_um+{g('ctha')}*a_um2+{g('cthc')}*2}}",
        f".param cf={{{g('ca')}*a1_um2+{g('cp')}*p1_um}}",
        f".param ecrit={g('ecrit')} ecorn={g('ecorn')} du={g('du')} grpo={g('grpo')}",
        ".param ecrneff={sqrt(ecorn*ecorn+4*du*du*ecrit*ecrit)-2*du*ecrit} dufctr={du*ecrneff/ecrit}",
        ".param uoff={sqrt(ecrneff*ecrneff/(ecrit*ecrit)+4*dufctr)} iecrit={1/ecrit}",
        f".param leffe={{leff_um+{g('dxlsat')}}}",
        f".param tc1={g('tc1')} tc2={g('tc2')} tc1rc={g('tc1rc')} tc2rc={g('tc2rc')}",
        f".param tck={{temp+{tk0}}} vtn={{{KB!r}/{QQ!r}*tck}}",
        f".param isn={{{ISN!r}*exp((tck/300.15-1)*0.1/vtn)}}",
        f".param kfd={{{g('kfn')}*pow(w_um,1-{g('afn')})/l_um*pow({KN!r},1-{g('afn')})*{QN!r}}}",
        f".param pexp={{(1-{g('bfn')})/2}}",
        # functions of the thermal node voltage x (= dt, K) and the branch voltages
        ".func tclip(x) {if(x<-99,-100+exp(x+99),if(x>499,500-exp(499-x),x))}",
        f".func tdk(x) {{tclip(tdcu+x)+{tk0}}}",
        ".func dtk(x) {tdk(x)-tini}",
        ".func clip01(x) {if(x<0.11,0.01+0.1*exp(10*(x-0.01)-1),x)}",
        ".func tcr(x) {clip01(1+dtk(x)*(tc1+dtk(x)*tc2))}",
        ".func tcrc(x) {clip01(1+dtk(x)*(tc1rc+dtk(x)*tc2rc))}",
        ".func v1cl(u) {if(u>vpo,vpo-nsteff*log(1+exp(min((vpo-u)/nsteff,700))),"
        "u-nsteff*log(1+exp(min((u-vpo)/nsteff,700))))}",
        ".func v1c(u) {max(v1cl(u),-0.4*dpi)}",
        ".func rmu(e) {sqrt((0.5*(e/leffe-ecrneff)*iecrit)**2+dufctr)+sqrt((0.5*(e/leffe+ecrneff)*iecrit)**2+dufctr)-uoff}",
        ".func geff(vb,c1,c2,x) {max(1-df*sqrt(dpi+2*v1c(if(vb<0,-c2,-c1))+abs(vb)),grpo)/(r0*tcr(x)*(1+rmu(abs(vb))))}",
        # contacts (V = I*R form) and body
        "Bc1 1 i1 V={I(Bc1)*rc1*tcrc(V(dt))/m}",
        "Bc2 2 i2 V={I(Bc2)*rc1*tcrc(V(dt))/m}",
        # Rk gives i1/i2 a DC path for LTspice's topology check (all body elements are current sources);
        # its current is subtracted in Bb, so the terminal current is unchanged. noiseless: Bn1 carries the noise.
        "Bb i2 i1 I={m*geff(V(i2,i1),V(bn,i1),V(bn,i2),V(dt))*V(i2,i1)-V(i2,i1)*1e-9}",
        "Rk i2 i1 1e9 noiseless",
        "Cf1 bn i1 {cf*m}",
        "Cf2 bn i2 {cf*m}",
        # self-heating: power per device into dt; sw_et = 0 -> 1e6 W/K shunt (dt = 0) as in the model
        "Bp 0 dt I={sw_et*(geff(V(i2,i1),V(bn,i1),V(bn,i2),V(dt))*V(i2,i1)**2"
        "+if(rc1>0,(V(1,i1)**2+V(2,i2)**2)/(rc1*tcrc(V(dt))),0))}",
        "Rth dt 0 {if(sw_et>0.5,1/gth,1e-6)} noiseless",
        "Cth dt 0 {cth}",
        # thermal noise generators
        # LTspice drops a resistor whose node is only sensed by a B-source; the 1 aF capacitor keeps it in
        # .noise (pole above 1e17 Hz)
        "Rn1 hn1 0 1",
        "Chn1 hn1 0 1e-18",
        "Bn1 i2 i1 I={V(hn1)*sqrt(m*geff(V(i2,i1),V(bn,i1),V(bn,i2),V(dt))*tdk(V(dt))/tck)}",
        "Rn2 hn2 0 1",
        "Chn2 hn2 0 1e-18",
        "Bn2 1 i1 I={V(hn2)*sqrt(if(rc1>0,m*tdk(V(dt))/(tck*rc1*tcrc(V(dt))),0))}",
        "Rn3 hn3 0 1",
        "Chn3 hn3 0 1e-18",
        "Bn3 2 i2 I={V(hn3)*sqrt(if(rc1>0,m*tdk(V(dt))/(tck*rc1*tcrc(V(dt))),0))}",
        # flicker generator
        f"Bz z0 0 V={{vtn*log(1+{KN!r}*abs(geff(V(i2,i1),V(bn,i1),V(bn,i2),V(dt))*V(i2,i1))/isn)}}",
        "Lz z0 z 1e15 Rser=0", "Rz z 0 1e9 noiseless", "Ez e 0 z 0 1",
        "Dn e s dnr", "Vn s 0 0", f"Fn 0 h Vn {(KN * QN) ** -0.5!r}",
        "Lh h 0 1e15 Rser=0", "Rh h 0 1 noiseless",
        f"Ef sf 0 h 0 Laplace=((s+2*pi*{EPS_HZ!r})/(2*pi))**pexp",
        "Gf i2 i1 sf 0 {sqrt(m)}",
        f".model dnr D(is={ISN!r} n=1 xti=0 eg=0.1 tnom=27 kf={{kfd}} af={g('afn')})",
        f".ends {name}",
    ]
    return L


def taps_and_parasitic(devs: dict, log: Log) -> list[str]:
    L = []
    for nm in ("ptap1", "ntap1"):
        d = devs[nm]
        pv = dict(d["params"])
        assert d["other"] == ["R1 1 2 R=R"], d["other"]
        L += ["", f"* {nm}: translation", f".subckt {nm} 1 2 R={pv['R']} w={pv['w']} l={pv['l']} m=1",
              "R1 1 2 {R/m}", f".ends {nm}"]
    d = devs["Rparasitic"]
    pv = dict(d["params"])
    assert d["other"] == ["R1 1 2 R=r*res_rpara TC1=TC1 TC2=TC2"], d["other"]
    L += ["", "* Rparasitic: translation; res_rpara is undefined in the PDK (instance parameter here, default 1)",
          f".subckt Rparasitic 1 2 R={pv['R']} w={pv['w']} l={pv['l']} TC1={pv['TC1']} TC2={pv['TC2']} res_rpara=1 m=1",
          "R1 1 2 {R*res_rpara*(1+TC1*(temp-27)+TC2*(temp-27)**2)/m}", ".ends Rparasitic"]
    log.add("Resistors", "`Rparasitic`: the PDK writes R = r*res_rpara, and no PDK file defines `res_rpara` (ngspice "
                         "stops with an undefined parameter). Here res_rpara is an instance parameter with default 1 "
                         "(assumption: nominal aluminium process tolerance).")
    log.add("Resistors", "`ptap1`, `ntap1`, `Rparasitic` declare no m: ngspice multiplies the instance, so R/m here.")
    log.add("Resistors", "Resistor TC1/TC2 are written out as R(T) = R*(1+TC1*(T-27)+TC2*(T-27)^2) (ngspice tnom = 27 C).")
    return L


def check_corners(log: Log):
    text = (MODELS / "cornerRES.lib").read_text()
    for sec in ("res_typ", "res_bcs", "res_wcs"):
        body = text.split(f".LIB {sec}\n", 1)[1].split(".ENDL", 1)[0]
        for k, v in re.findall(r"\.param\s+(\w+)\s*=\s*(\S+)", body):
            if re.match(r"(nsig_|drsh_|d[lw]_r(sil|ppd|high)$)", k):
                assert float(v) == 0.0, (sec, k, v)


def convert(log: Log) -> list[str]:
    devs = parse()
    check_corners(log)
    out = header("IHP SG13G2 resistors for LTspice: rsil, rhigh, rppd, ptap1, ntap1, Rparasitic", "re-implementation",
                 ["rsil / rhigh / rppd: RE-IMPLEMENTATION of the PDK R3-CMC Verilog-A (same equations).",
                  "ptap1 / ntap1 / Rparasitic: TRANSLATION (plain resistors in the PDK).",
                  "rsh_* / dw_*_par are set by the section (typ/bcs/wcs) of ihp_sg13g2_passives.lib.",
                  "Noise: body and contact thermal noise and R3 flicker noise (1/f^bfn) through generators;",
                  "the flicker path uses a Laplace source (exact in .ac/.noise)."])
    for nm in DEVICES:
        out += r3_subckt(devs[nm], log)
    out += taps_and_parasitic(devs, log)
    log.add("Resistors", "R3-CMC `m` ($mfactor in ngspice/OSDI) scales every current, capacitance and noise source of "
                         "rsil/rhigh/rppd; the thermal node sees power and conductance per device (unchanged dt).")
    log.add("Resistors", f"Flicker generator: native diode at {KN:g}*|Irb| (inductor freeze, as diodes.lib), kf scaled "
                         f"by {QN:g} and mirror gain 1/sqrt({KN:g}*{QN:g}) so its shot noise is 1e-12 of 2q|Irb|; "
                         "the 1/f^bfn shape is a Laplace source ((s+2*pi*1e-9)/(2*pi))^((1-bfn)/2), exact in .ac/.noise "
                         "above 1e-6 Hz.")
    log.add("Resistors", "Thermal noise generators: a 1 Ohm resistor at circuit temperature, injected with gain "
                         "sqrt(g*Tdev/Tc) (bias-dependent body conductance; contact conductance with tcrc).")
    return out


def main(log: Log):
    return write(LIBDIR / "resistors.lib", convert(log))


if __name__ == "__main__":
    lg = Log("resistor conversion log")
    print(main(lg))
    print(lg.render())
