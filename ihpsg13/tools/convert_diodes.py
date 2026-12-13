"""Re-implement the SG13G2 diodes (diodes.lib, sg13g2_esd.lib, sg13g2_dschottky_nbl1_mod.lib) for LTspice.

RE-IMPLEMENTATION, not a fit: every ngspice diode card becomes a behavioural junction subcircuit
that evaluates the ngspice-47 diode equations (diotemp.c, dioload.c, dionoise.c) term by term:
  * temperature: tlev 0/1/2 saturation-current and band-gap forms, tlevc 0/1 junction potential
    and capacitance, BV(T) (tlev 0 linear, else relative), rs(T) with trs/trs2
  * breakdown knee: the same fixed-point iteration as diotemp.c, stop test reltol*cbv
    (reltol = global .param sg13_dio_reltol, default 1e-3 = ngspice default), level 1 vs 3 cbv scaling
  * forward / cubic reverse / exponential breakdown, recombination isr with gen_fac, ik knee,
    sidewall jsw/ns with its own voltage when rsw is given, ikp knee, gmin*vd (gmin = 1e-12, the
    ngspice default)
  * depletion charge with fc linearisation (bottom and sidewall, including ngspice's use of the
    bottom F1 in the sidewall charge above fcs*vjsw), diffusion charge tt*cd
  * noise: rs/rsw thermal (native resistors); shot 2q|cd| and flicker kf*|cd/m|^af/f*m from a
    native LTspice diode biased at |cd| through a DC-frozen source (see NOISE below)
Why not LTspice's own D: its ik knee, recombination, tlev 2 / tlevc 1 temperature forms, sidewall
diode and breakdown-knee matching differ from ngspice's (out/feasibility.md 3.2).

NOISE: Bz drives V(z0) = vt*ln(1+KN*|cd|/ISN); Lz (1e15 H, Rser=0) into Rz (1e9 Ohm, noiseless) passes it
at DC and blocks it in AC (corner 1.6e-7 Hz), so the native diode Dn carries KN*|cd| at DC and no signal
in AC. Fn mirrors Dn's current with gain 1/sqrt(KN) into node h, which Lh shorts to ground at DC, so only
the noise reaches Rh (1 Ohm, noiseless) and Gn injects it into the junction: exactly zero at DC, shot
noise 2q|cd|, flicker kf*|cd/m|^af/f*m with Dn's kf = kf*m^(1-af)*KN^(1-af). KN = 1e6 keeps LTspice's
gmin current through Dn (which LTspice counts as shot noise, probed) below 2e-5 of the bias. Dn has
xti=0, eg=0.1 (LTspice's floor), tnom=27; the bias uses its Is(T). (A capacitor freeze does not work:
LTspice lets the large capacitors conduct in .dc, measured.)
"""
from __future__ import annotations

import math
import re

from common import LIBDIR, MODELS, Log, brace, fmt, header, lt_expr, write
from spice_expr import number
from spice_parse import logical_lines, split_assignments

FILES = {"dio": MODELS / "diodes.lib", "esd": MODELS / "sg13g2_esd.lib",
         "sch": MODELS / "sg13g2_dschottky_nbl1_mod.lib"}

# ngspice-47 const.h
CHARGE = 1.6021766208e-19
BOLTZ = 1.38064852e-23
KQ = BOLTZ / CHARGE
REFTEMP = 300.15
E = math.e
ISN = 1e-9  # noise diode saturation current
DESELECTED_SAFE = {"bv": 1000.0, "nbv": 1.0, "vj": 0.7, "php": 0.7, "mj": 0.33, "mjsw": 0.33}
KN = 1e6    # noise diode runs at KN*|cd| (keeps LTspice's gmin current, which it counts as shot noise, negligible)

ALIAS = {"var": "bv", "vb": "bv", "vrb": "bv", "cj": "cj0", "cjo": "cj0", "cjp": "cjsw", "ctc": "cta",
         "ib": "ibv", "ikf": "ik", "js": "is", "isw": "jsw", "mj": "m", "nz": "nbv", "tbv1": "tcv",
         "tref": "tnom", "tvj": "tpb", "trs1": "trs", "pb": "vj", "vjsw": "php"}
DEFAULT = {"level": 1, "n": 1, "is": 1e-14, "jsw": 0, "ns": 1, "ibv": 1e-3, "vj": 1, "m": 0.5,
           "tm1": 0, "tm2": 0, "fc": 0.5, "fcs": 0.5, "tt": 0, "ttt1": 0, "ttt2": 0, "cj0": 0, "cjsw": 0,
           "php": 1, "mjsw": 0.33, "tlev": 0, "tlevc": 0, "gap1": 7.02e-4, "gap2": 1108.0, "xti": 3,
           "cta": 0, "ctp": 0, "tpb": 0, "tphp": 0, "kf": 0, "af": 1, "trs": 0, "trs2": 0, "tcv": 0,
           "nr": 2, "isr": 1e-14, "tnom": 27, "rs": 0, "rsw": 0}
SUPPORTED = set(DEFAULT) | {"eg", "bv", "nbv", "ik", "ikp"}


class Model:
    """An ngspice diode card. Values are numbers or LTspice expressions (strings)."""

    def __init__(self, name: str, scope: str, params: list[tuple[str, str]], src: str):
        self.name, self.scope, self.src = name, scope, src
        self.given: dict[str, object] = {}
        for k, v in params:
            k = ALIAS.get(k, k)
            if k not in SUPPORTED:
                raise ValueError(f"{name}: unsupported diode parameter {k}={v}")
            try:
                self.given[k] = number(v.strip("'\"{}"))
            except Exception:
                self.given[k] = lt_expr(v)
        lvl = self.given.get("level", 1)
        assert lvl in (1, 3), (name, lvl)
        self.level = int(lvl)
        for k in ("tlev", "tlevc"):
            assert isinstance(self.given.get(k, 0), float | int), (name, k)
        self.tlev = int(self.given.get("tlev", 0))
        self.tlevc = int(self.given.get("tlevc", 0))
        if "rsw" in self.given and self.given["rsw"] != 0:
            assert self.given.get("cjsw", 0) == 0, f"{name}: rsw with cjsw (ngspice stores C as Q) not handled"
        if "jsw" in self.given:
            assert "ns" in self.given, f"{name}: jsw without ns (ngspice vdsw=0 bug path) not handled"

    def g(self, k):
        return k in self.given

    def p(self, k) -> str:
        """Value as LTspice text: a number, or the junction-subckt parameter name for expressions."""
        if k in self.given:
            v = self.given[k]
            return f"({fmt(v)})" if isinstance(v, float | int) else f"p_{k}"
        if k == "eg":
            return fmt(1.16 if self.tlev == 2 else 1.11)
        if k == "nbv":
            return self.p("n")
        return f"({fmt(DEFAULT[k])})"

    def expr_params(self) -> dict[str, str]:
        return {k: v for k, v in self.given.items() if isinstance(v, str)}

    def num(self, k):
        v = self.given.get(k, DEFAULT.get(k))
        return v if isinstance(v, float | int) else None

    @property
    def subckt(self) -> str:
        return f"sg13dj_{self.scope}_{self.name}".lower()


def junction(md: Model, *, noise_bias_resistance="1e9") -> list[str]:
    P = md.p
    rs_on = md.g("rs") and md.num("rs") != 0
    rsw_on = md.g("rsw") and md.num("rsw") != 0
    bv_on = md.g("bv")
    sw_on = md.g("jsw")
    has_cj = not (md.num("cj0") == 0)
    has_cjsw = not (md.num("cjsw") == 0) and not rsw_on
    has_tt = not (md.num("tt") == 0)
    hdr = ["area=1", "pj=0", "m=1", "gmin={sg13_dio_gmin}"] + [f"p_{k}=0" for k in md.expr_params()]
    L = ["", f"* {md.name} ({md.src}{'' if md.scope in ('dio', 'esd', 'sch') else ', in ' + md.scope}): "
             f"ngspice level {md.level}, tlev {md.tlev}, tlevc {md.tlevc}",
         f".subckt {md.subckt} a c {' '.join(hdr)}"]
    prm = []

    def par(name, e):
        prm.append(f".param {name}={{{e}}}")

    par("tk", "temp+273.15")
    par("tn", f"{P('tnom')}+273.15")
    par("vt", f"{KQ!r}*tk")
    par("vtn", f"{KQ!r}*tn")
    par("dt", "tk-tn")
    par("lntr", "log(tk/tn)")
    par("vte", f"{P('n')}*vt")
    par("vts", f"{P('ns')}*vt")
    par("vtr", f"{P('nr')}*vt")
    par("vtb", f"{P('nbv')}*vt")
    par("mt", f"{P('m')}*(1+{P('tm1')}*dt+{P('tm2')}*dt*dt)")
    if md.tlev in (0, 1):
        par("egf", "1.16-(7.02e-4*tk*tk)/(tk+1108)")
        par("egf1", "1.16-(7.02e-4*tn*tn)/(tn+1108)")
    else:
        par("egf", f"{P('eg')}-({P('gap1')}*tk*tk)/(tk+{P('gap2')})")
        par("egf1", f"{P('eg')}-({P('gap1')}*tn*tn)/(tn+{P('gap2')})")
    par("fact2", f"tk/{REFTEMP!r}")
    par("pbfact", f"-2*vt*(1.5*log(fact2)+{CHARGE!r}*(-egf/(2*{BOLTZ!r}*tk)+1.1150877/({BOLTZ!r}*2*{REFTEMP!r})))")
    par("fact1", f"tn/{REFTEMP!r}")
    par("pbfact1", f"-2*vtn*(1.5*log(fact1)+{CHARGE!r}*(-egf1/({BOLTZ!r}*2*tn)+1.1150877/(2*{BOLTZ!r}*{REFTEMP!r})))")
    if md.tlevc == 0:
        par("pbo", f"({P('vj')}-pbfact1)/fact1")
        par("vjt", "pbfact+fact2*pbo")
        par("cjt", f"{P('cj0')}/(1+mt*(400e-6*(tn-{REFTEMP!r})-({P('vj')}-pbo)/pbo))"
                   f"*(1+mt*(400e-6*(tk-{REFTEMP!r})-(vjt-pbo)/pbo))")
        par("pbosw", f"({P('php')}-pbfact1)/fact1")
        par("vjswt", "pbfact+fact2*pbosw")
        par("cjswt", f"{P('cjsw')}/(1+{P('mjsw')}*(400e-6*(tn-{REFTEMP!r})-({P('php')}-pbosw)/pbosw))"
                     f"*(1+{P('mjsw')}*(400e-6*(tk-{REFTEMP!r})-(vjswt-pbosw)/pbosw))")
    else:
        par("vjt", f"{P('vj')}-{P('tpb')}*(tk-{REFTEMP!r})")
        par("cjt", f"{P('cj0')}*(1+{P('cta')}*(tk-{REFTEMP!r}))")
        par("vjswt", f"{P('php')}-{P('tphp')}*(tk-{REFTEMP!r})")
        par("cjswt", f"{P('cjsw')}*(1+{P('ctp')}*(tk-{REFTEMP!r}))")
    am, pm = "area*m", "pj*m"
    if md.tlev in (0, 1):
        def sat(i0, nn, vtx, scale):
            return f"{i0}*{scale}*exp(((tk/tn)-1)*{P('eg')}/{vtx}+{P('xti')}/{nn}*lntr)"
    else:
        def sat(i0, nn, vtx, scale):
            return f"{i0}*{scale}*exp(egf1/({nn}*vtn)-egf/{vtx}+{P('xti')}/{nn}*lntr)"
    par("csat", sat(P("is"), P("n"), "vte", am))
    par("csatsw", sat(P("jsw"), P("ns"), "vts", pm) if sw_on else "0")
    if md.g("isr"):
        par("cisr", sat(P("isr"), P("nr"), "vtr", am))
    par("xfc", f"log(1-{P('fc')})")
    par("xfcs", f"log(1-{P('fcs')})")
    par("f1", "vjt*(1-exp((1-mt)*xfc))/(1-mt)")
    par("dcap", f"{P('fc')}*vjt")
    par("dswcap", f"{P('fcs')}*vjswt")
    par("f2", "exp((1+mt)*xfc)")
    par("f3", f"1-{P('fc')}*(1+mt)")
    par("f2sw", f"exp((1+{P('mjsw')})*xfcs)")
    par("f3sw", f"1-{P('fcs')}*(1+{P('mjsw')})")
    par("ttt", f"{P('tt')}*(1+{P('ttt1')}*dt+{P('ttt2')}*dt*dt)")
    par("isat", "csat+csatsw")
    # noise diode Dn (eg=0.1 is LTspice's floor, xti=0, tnom=27): Is(T) = ISN*exp((T/300.15-1)*0.1/vt)
    par("isn", f"{ISN!r}*exp((tk/300.15-1)*0.1/vt)")
    if bv_on:
        par("tbv", f"{P('bv')}-{P('tcv')}*dt" if md.tlev == 0 else f"{P('bv')}*(1-{P('tcv')}*dt)")
        par("cbv", f"m*{P('ibv')}" if md.level == 1 else f"{P('ibv')}*area*m")
        par("tol", "sg13_dio_reltol*cbv")
        # diotemp.c: x0 before the loop, then up to 25 passes, each followed by the stop test
        par("bx0", "tbv-vtb*log(1+cbv/isat)")
        prev, done = "bx0", "0"
        for i in range(1, 6):
            par(f"bx{i}", f"if({done},{prev},tbv-vtb*log(cbv/isat+1-{prev}/vt))")
            par(f"bd{i}", f"if({done},1,abs(isat*(exp((tbv-bx{i})/vtb)-1+bx{i}/vt)-cbv)<=tol)")
            prev, done = f"bx{i}", f"bd{i}"
        par("xbv", f"if(cbv<isat*tbv/vt,tbv,{prev})")
    rec = md.g("isr")
    # bottom junction current (dioload.c), v = V(ap,c)
    fwd = "csat*(exp(x/vte)-1)"
    if rec:
        fwd += "+cisr*(exp(x/vtr)-1)*pow((1-x/vjt)*(1-x/vjt)+0.005,mt/2)"
    recc = "+cisr*(exp((-3*vte)/vtr)-1)*pow((1+3*vte/vjt)*(1+3*vte/vjt)+0.005,mt/2)" if rec else ""
    rev = f"-csat*(1+cube(3*vte/(x*{E!r}))){recc}"
    brk = f"-csat*exp(-(xbv+x)/vtb){recc}"
    fl = [".func cube(u) {u*u*u}", f".func cdf(x) {{{fwd}}}"]
    if md.g("ik"):
        fl.append(f".func cdk(x) {{if(cdf(x)>1e-18,cdf(x)/(1+sqrt(max(cdf(x),1e-18)/(({P('ik')})*area*m))),cdf(x))}}")
        fk = "cdk(x)"
    else:
        fk = "cdf(x)"
    if bv_on:
        fl.append(f".func cdb(x) {{if(x>=-3*vte,{fk},if(x>=-xbv,{rev},{brk}))}}")
    else:
        fl.append(f".func cdb(x) {{if(x>=-3*vte,{fk},{rev})}}")
    if sw_on:
        sfwd = "csatsw*(exp(x/vts)-1)"
        srev = f"-csatsw*(1+cube(3*vts/(x*{E!r})))"
        sbrk = "0" if rsw_on else "-csatsw*exp(-(xbv+x)/vtb)"
        s = f"if(x>=-3*vts,{sfwd},if(x>=-xbv,{srev},{sbrk}))" if bv_on else f"if(x>=-3*vts,{sfwd},{srev})"
        fl.append(f".func cswr(x) {{{s}}}")
        if md.g("ikp"):
            fl.append(f".func csw(x) {{if(cswr(x)>1e-18,cswr(x)/(1+sqrt(max(cswr(x),1e-18)/(({P('ikp')})*pj*m))),cswr(x))}}")
        else:
            fl.append(".func csw(x) {cswr(x)}")
    gm = "gmin"
    if sw_on and not rsw_on:
        fl.append(f".func cd(x) {{cdb(x)+csw(x)+{gm}*x}}")
    else:
        fl.append(f".func cd(x) {{cdb(x)+{gm}*x}}")
    if sw_on and rsw_on:
        fl.append(f".func cdsw(x) {{csw(x)+{gm}*x}}")
    # charges
    q = []
    if has_cj:
        fl.append(".func qdep(x) {if(x<dcap,vjt*cjt*area*m*(1-max(1-x/vjt,1e-9)*exp(-mt*log(max(1-x/vjt,1e-9))))/(1-mt),"
                  "cjt*area*m*f1+cjt*area*m/f2*(f3*(x-dcap)+(mt/(vjt+vjt))*(x*x-dcap*dcap)))}")
        q.append("qdep(x)")
    if has_cjsw:
        fl.append(f".func qsw(x) {{if(x<dswcap,vjswt*cjswt*pj*m*(1-max(1-x/vjswt,1e-9)*exp(-{P('mjsw')}*log(max(1-x/vjswt,1e-9))))/(1-{P('mjsw')}),"
                  f"cjswt*pj*m*f1+cjswt*pj*m/f2sw*(f3sw*(x-dswcap)+({P('mjsw')}/(vjswt+vjswt))*(x*x-dswcap*dswcap)))}}")
        q.append("qsw(x)")
    if has_tt:
        q.append("ttt*cd(x)")
    fn = md.subckt[7:] + "_"
    fl = [re.sub(r"\b(cube|cdf|cdk|cdb|cswr|csw|cdsw|cd|qdep|qsw)\(", lambda mm: fn + mm.group(1) + "(", f) for f in fl]
    q = [re.sub(r"\b(cd|qdep|qsw)\(", lambda mm: fn + mm.group(1) + "(", x) for x in q]
    L += prm + fl
    ap = "ap" if rs_on else "a"
    if rs_on:
        L.append(f"Rs a ap {{{P('rs')}/(area*m)*(1+{P('trs')}*dt+{P('trs2')}*dt*dt)}}")
    L.append(f"Bd {ap} c I={fn}cd(V({ap},c))")
    if q:
        L.append(f"Cq {ap} c Q={'+'.join(q)}")
    branches = [("d", ap, fn + "cd")]
    if sw_on and rsw_on:
        L.append(f"Rsw a as {{if(pj*m>0,{P('rsw')}/(pj*m),1e30)*(1+{P('trs')}*dt+{P('trs2')}*dt*dt)}}")
        L.append(f"Bsw as c I={fn}cdsw(V(as,c))")
        branches.append(("s", "as", fn + "cdsw"))
    kf = md.num("kf")
    for tag, node, fn in branches:
        L += [f"* noise of {fn}: shot 2q|I|" + ("" if kf == 0 else ", flicker kf*|I/m|^af/f*m"),
              f"Bz{tag} z0{tag} 0 V=vt*log(1+{KN!r}*abs({fn}(V({node},c)))/isn)",
              f"Lz{tag} z0{tag} z{tag} 1e15 Rser=0", f"Rz{tag} z{tag} 0 {noise_bias_resistance} noiseless",
              f"Ez{tag} e{tag} 0 z{tag} 0 1", f"Dn{tag} e{tag} s{tag} dn", f"Vn{tag} s{tag} 0 0",
              f"Fn{tag} 0 h{tag} Vn{tag} {KN ** -0.5!r}",
              f"Lh{tag} h{tag} 0 1e15 Rser=0", f"Rh{tag} h{tag} 0 1 noiseless",
              f"Gn{tag} {node} c h{tag} 0 1"]
    if kf == 0 and not md.g("kf"):
        L.append(f".model dn D(is={ISN!r} n=1 xti=0 eg=0.1 tnom=27)")
    else:
        L.append(f".model dn D(is={ISN!r} n=1 xti=0 eg=0.1 tnom=27 "
                 f"kf={{{P('kf')}*pow(m,1-{P('af')})*pow({KN!r},1-{P('af')})}} af={{{P('af')}}})")
    L.append(f".ends {md.subckt}")
    return L


# ------------------------------------------------------------------ PDK file parsing / subckt translation
def parse(tag):
    """Yield ('model', Model) and ('subckt', dict) items in file order."""
    cur = None
    for ll in logical_lines(FILES[tag]):
        t = ll.text.strip()
        low = t.lower()
        if low.startswith(".subckt"):
            toks = t.split()
            cur = {"name": toks[1], "pins": [x for x in toks[2:] if "=" not in x],
                   "params": split_assignments(" ".join(x for x in toks[2:] if "=" in x)),
                   "elements": [], "models": [], "cond": None}
        elif low.startswith(".ends"):
            yield "subckt", cur
            cur = None
        elif low.startswith(".model"):
            mm = re.match(r"\.model\s+(\S+)\s+([A-Za-z]+)\s*(.*)$", t, re.I)
            rest = mm.group(3).strip()
            if rest.startswith("("):
                rest = rest[1:].rstrip()
                assert rest.endswith(")"), t
                rest = rest[:-1]
            body = [".model", mm.group(1), mm.group(2), rest]
            assert body[2].lower() == "d" or body[2].lower() in ("npn", "pnp"), t
            if body[2].lower() == "d":
                m = Model(body[1], cur["name"] if cur else tag, split_assignments(body[3]), FILES[tag].name)
                if cur:
                    cur["models"].append(m)
                else:
                    yield "model", m
            else:
                yield "bjt", (body[1], body[2], split_assignments(body[3]), t)
        elif low.startswith((".param", ".params")):
            cur["params"] += split_assignments(t.split(None, 1)[1] if " " in t else "")
        elif low.startswith(".if"):
            cur["cond"] = (lt_expr(t[3:].strip()), "if")
        elif low.startswith(".else"):
            cur["cond"] = (cur["cond"][0], "else")
        elif low.startswith(".endif"):
            cur["cond"] = None
        elif cur is not None:
            cur["elements"].append((t, cur["cond"]))
        else:
            raise ValueError(f"{tag}: unexpected top-level line {t}")


def val(v: str) -> str:
    e = lt_expr(v)
    return e if re.fullmatch(r"[-+0-9.eE]+[a-zA-Z]*", e) else brace(e)


def translate_subckt(sc, models: dict[str, Model], log: Log) -> list[str]:
    hp = [(k, v) for k, v in sc["params"] if k != "m"]
    own_m = len(hp) != len(sc["params"])  # the PDK subckt already has an m parameter (ESD): m=m on elements
    out = ["", f".subckt {sc['name']} {' '.join(sc['pins'])} "
               + " ".join(f"{k}={val(v)}" for k, v in hp) + " m=1"]
    local = {m.name.lower(): m for m in sc["models"]}
    for t, cond in sc["elements"]:
        toks = t.split()
        ref, kind = toks[0], toks[0][0].lower()
        sel = "1" if cond is None else (f"if({cond[0]},1,0)" if cond[1] == "if" else f"if({cond[0]},0,1)")
        if cond is not None:
            log.add("Diodes", f"`{sc['name']}`: ngspice `.if ({cond[0]})` becomes two instances weighted 1/0 "
                              "(LTspice has no netlist .if); the de-selected one has area = perimeter = 1e-30 and gmin = 0 (contributes < 1e-40 A).")
        if kind == "d":
            # D n+ n- model area=.. pj=.. [m=..]
            n1, n2, mname = toks[1], toks[2], toks[3]
            kv = dict(split_assignments(re.sub(r"\s*=\s*", "=", " ".join(toks[4:]))))
            md = local.get(mname.lower()) or models[mname.lower()]
            a = lt_expr(kv.pop("area", "1"))
            pj = lt_expr(kv.pop("pj", "0"))
            mm = lt_expr(kv.pop("m", "1"))
            assert not kv, (sc["name"], kv)
            if sel == "1":
                extra = " ".join(f"p_{k}={{{v}}}" for k, v in md.expr_params().items())
            else:
                # the de-selected copy is still evaluated: its expressions may be undefined there (log(0) in
                # dsubedgexds_mod bv at xd=0 made LTspice's op fail), so it gets a benign finite value instead
                extra = " ".join(f"p_{k}={{if({sel}>0.5,{v},{DESELECTED_SAFE.get(k, 1.0)!r})}}"
                                 for k, v in md.expr_params().items())
                if md.expr_params():
                    log.add("Diodes", f"`{sc['name']}`: the de-selected `.if` copy takes benign finite values for its "
                                      "expression-valued parameters (e.g. bv = 1000 V): the PDK expressions can be undefined "
                                      "outside their branch (log(xds) at xd = 0), which made LTspice's operating point fail. "
                                      "The copy carries area = perimeter = 1e-30 and gmin = 0, so this changes nothing electrically.")
            mul = f"{mm}" if own_m else f"m*({mm})"
            if sel == "1":
                out.append(f"X{ref} {n1} {n2} {md.subckt} area={{{a}}} pj={{{pj}}} m={{{mul}}} {extra}".rstrip())
            else:
                out.append(f"X{ref} {n1} {n2} {md.subckt} area={{max(({a})*{sel},1e-30)}} pj={{max(({pj})*{sel},1e-30)}} "
                           f"m={{{mul}}} {extra} gmin={{sg13_dio_gmin*{sel}}}".rstrip())
        elif kind == "x":
            nodes = [x for x in toks[1:] if "=" not in x]
            kv = split_assignments(re.sub(r"\s*=\s*", "=", " ".join(x for x in toks[1:] if "=" in x)))
            out.append(f"{ref} {' '.join(nodes)} " + " ".join(f"{k}={val(v)}" for k, v in kv) + " m={m}")
        elif kind in "rc":
            m = re.match(r"(\S+)\s+(\S+)\s+(\S+)\s+(?:[RCrc]\s*=\s*)?(\S+)(.*)$", t)
            r, n1, n2, v, rest = m.groups()
            kv = dict(split_assignments(rest))
            e = lt_expr(v)
            if kind == "r" and ("tc1" in kv or "tc2" in kv):
                tc1, tc2 = lt_expr(kv.pop("tc1", "0")), lt_expr(kv.pop("tc2", "0"))
                e = f"({e})*(1+({tc1})*(temp-27)+({tc2})*(temp-27)*(temp-27))"
                log.add("Diodes", "Resistor tc1/tc2 are written out as R(T) = R*(1+tc1*(T-27)+tc2*(T-27)^2) "
                                  "(ngspice tnom = 27 C).")
            assert not kv, (sc["name"], t)
            out.append(f"{r} {n1} {n2} {brace(e)} m={{m}}")
        elif kind == "q":
            nodes = [x for x in toks[1:4]]
            mname = toks[4]
            kv = dict(split_assignments(re.sub(r"\s*=\s*", "=", " ".join(toks[5:]))))
            a = lt_expr(kv.pop("area", "1"))
            assert not kv
            out.append(f"{ref} {' '.join(nodes)} {mname} {brace(a)} m={{m}}")
            # LTspice's BJT m does not multiply the junction gmin (m=2 carries one gmin per junction, two
            # parallel devices two; measured); ngspice's m equals the parallel devices. (m-1)*gmin restores it.
            c_, b_, e_ = nodes
            out.append(f"G{ref[1:]}gbc {b_} {c_} {b_} {c_} {{(m-1)*sg13_dio_gmin}}")
            out.append(f"G{ref[1:]}gbe {b_} {e_} {b_} {e_} {{(m-1)*sg13_dio_gmin}}")
            log.add("Diodes", "BJT instances with `m` get (m-1)*sg13_dio_gmin across BC and BE: LTspice 24.1.9 "
                              "adds the junction gmin once per Q regardless of m, ngspice once per parallel device "
                              "(measured on a bare pnp: difference exactly gmin*V per missing device).")
        else:
            raise ValueError(f"{sc['name']}: unexpected element {t}")
    out.append(f".ends {sc['name']}")
    return out


def convert(log: Log) -> list[str]:
    out = header("IHP SG13G2 diodes, ESD diodes and Schottky for LTspice", "re-implementation",
                 ["Behavioural junctions evaluating the ngspice-47 diode equations (see convert_diodes.py).",
                  "Global .params: sg13_dio_gmin (default 1e-12 = ngspice gmin),",
                  "sg13_dio_reltol (default 1e-3 = ngspice reltol, used only in the breakdown-knee match).",
                  "schottky_nbl1_is / schottky_nbl1_kf are set by the corner section."])
    out += [".param sg13_dio_gmin=1e-12 sg13_dio_reltol=1e-3"]
    juncs, subs, bjts = [], [], []
    for tag in FILES:
        gmodels: dict[str, Model] = {}
        items = list(parse(tag))
        for kind, it in items:
            if kind == "model":
                gmodels[it.name.lower()] = it
            elif kind == "bjt":
                bjts.append(it)
        for kind, it in items:
            if kind == "subckt":
                subs += translate_subckt(it, gmodels, log)
                for m in it["models"]:
                    juncs += junction(m)
        for m in gmodels.values():
            juncs += junction(m)
    for name, typ, params, _ in bjts:
        out += ["", f".model {name} {typ}"]
        for k, v in params:
            out.append(f"+ {k}={val(v)}")
        log.add("Diodes", f"`{name}` (Gummel-Poon {typ}, Schottky parasitic) is a native LTspice BJT model (translation).")
    log.add("Diodes", "Every ngspice diode card is a behavioural junction subcircuit `sg13dj_<scope>_<model>` "
                      "(ngspice-47 equations); the PDK subcircuits keep their names, pins and parameters.")
    log.add("Diodes", "Subcircuit-level `.param`/`.params` become header parameters with the same defaults "
                      "(ngspice lets an instance override them; measured).")
    log.add("Diodes", "`m` is a header parameter of every diode subcircuit and multiplies every element "
                      "(ngspice multiplies a subcircuit instance by `m`; measured on diodevdd_2kv).")
    log.add("Diodes", "Shot and flicker noise come from a native diode biased at |I| through a DC-frozen source; "
                      "series-resistance noise from native resistors.")
    return out + juncs + subs


def main(log: Log):
    return write(LIBDIR / "diodes.lib", convert(log))


if __name__ == "__main__":
    lg = Log("diode conversion log")
    print(main(lg))
    print(lg.render())
