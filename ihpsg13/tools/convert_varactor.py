"""SG13G2 HV MOS varactor (sg13_hv_svaricap) for LTspice.

  * sg13_hv_svaricap: TRANSLATION of the PDK wrapper subckt (sg13g2_svaricaphv_mod.lib): two mosvar
    instances, well resistance rww, well-substrate diode dsubw (ngspice level-1 diode, written with the
    junction generator of convert_diodes.py), rsubw, gate-gate coupling ck_g12 + rk, and the tiny cic
    capacitors.
  * sg13_hv_mosvar: RE-IMPLEMENTATION of the PDK's mosvar 1.3.0 Verilog-A (verilog-a/mosvar, OSDI in
    ngspice) for the parameter set the PDK uses, statement for statement:
      - surface potential: the PSP-style explicit sp_s (static, gives the static inversion charge Qi0
        and the accumulation-resistance factor) and sp_ov (time-dependent, gate charge), all branches
        of both macros, with the macros' own exp extrapolations (expl, expl_low, expl_high)
      - inversion-charge node n: I = V(n) + d(tau*V(n))/dt - Qi0 (1 Ohm, tau F, a B current source)
      - gate charge Qg = TYPE*(Vgb1 - phi_s)*Leff*Weff*Cox_qm (QM-corrected Cox, bias dependent)
        through a charge-follower: B voltage source 1e15*Qg, 1e-15 F, current mirrored onto gi-ci
        (all partial derivatives, including d/dV(n), are stamped)
      - fringe capacitance cfr between gii and bi, series resistances rgsal, rgpv, rsub || rac(bias),
        rend with the model's clipping and temperature laws
      - noise: thermal 4k*Tdev*g of rgsal, rgpv, rend, rsub and of rac at its zero-bias value gac0
        (RACNOISE = 1), injected by generators at the device temperature T + dta
    The converter asserts the PDK settings that remove the rest of the model: all gate-tunnelling
    pre-factors 0 (Igc = Igov = 0 and no shot noise), NPO >= 1e27 (no poly depletion), DNSUBO = 0
    (doping independent of bias), SWRES = 1, RACNOISE = 1.
  * Not supported: ic_ (initial voltage on the cic capacitors; LTspice has no netlist .if), mismatch.
"""
from __future__ import annotations

import re

from common import LIBDIR, MODELS, Log, header, lt_expr, write
from spice_parse import logical_lines, split_assignments
import convert_diodes as cd

SRC = MODELS / "sg13g2_svaricaphv_mod.lib"

# mosvar.va defaults for the parameters the equations read
DEF = {"tr": 21.0, "swres": 1, "type": -1, "typep": -1, "toxo": 20e-10, "epsroxo": 3.9, "tau": 0.1, "vfbo": 0.0,
       "nsubo": 3e23, "mnsubo": 1.0, "dnsubo": 0.0, "vnsubo": 0.0, "nslpo": 0.1, "npo": 1e27, "qmc": 1.0,
       "dlq": 0.0, "dwq": 0.0, "dwr": 0.0, "cfrl": 0.0, "cfrw": 0.0, "rshg": 1.0, "rpv": 0.0, "rend": 1e-4,
       "rshs": 1000.0, "uac": 5e-2, "uacred": 0.0, "stvfb": 0.0, "strshg": 0.0, "strpv": 0.0, "strend": 0.0,
       "strshs": 0.0, "stuac": 0.0, "feta": 1.0, "swigate": 0, "iginvlw": 0.0, "igovw": 0.0, "igchvlw": 0.0,
       "igovhvw": 0.0, "racnoise": 1}
IGNORED = {"version", "subversion", "revision", "level", "tmin", "tmax", "vmax", "lmin", "lmax", "wmin", "wmax",
           "chibo", "chibpo", "stig", "lov", "novo", "gcoo", "gc2o", "gc3o", "gcohvo", "gc2hvo", "gc3hvo",
           "igmax"}
# mosvar constants (macrosAndDefines_cmc.va / mosvarpspMacros.va)
C = {"KB": 1.3806505e-23, "QE": 1.6021918e-19, "EPSSI": 1.045e-10, "EPSOX": 3.453e-11, "QMN": 5.951993,
     "QMP": 7.448711}
SE, SE05, KE, KE05, KE05INV = 4.6051701859880916e+02, 2.3025850929940458e+02, 1e-200, 1e-100, 1e100
X1 = 1.25
INVSQRT2 = 7.0710678118654746e-01


def num(v):
    try:
        return float(v)
    except ValueError:
        return None


def parse():
    wrapper_params, card, elements, models = [], {}, [], {}
    inside, cur_model = False, None
    for ll in logical_lines(SRC):
        t = ll.text.strip()
        low = t.lower()
        if low.startswith(".subckt sg13_hv_svaricap"):
            inside = True
            pins = t.split()[2:6]
            continue
        if not inside:
            continue
        if low.startswith(".ends"):
            break
        if low.startswith(".params") or low.startswith(".param"):
            wrapper_params += split_assignments(t.split(None, 1)[1])
        elif low.startswith(".model"):
            toks = t.split(None, 3)
            name, kind = toks[1].lower(), toks[2].lower()
            kv = split_assignments(toks[3]) if len(toks) > 3 else []
            if kind == "mosvar":
                card = {k.lower(): v for k, v in kv}
            else:
                models[name] = (kind, kv)
        elif low.startswith((".if", ".else", ".endif")):
            elements.append(low)
        else:
            elements.append(t)
    return pins, wrapper_params, card, elements, models


def mosvar_subckt(card: dict[str, str], log: Log) -> list[str]:
    p = dict(DEF)
    expr = {}
    for k, v in card.items():
        if k in IGNORED:
            continue
        assert k in DEF, f"mosvar: unsupported model parameter {k}={v}"
        n = num(v.strip("'\""))
        if n is None:
            expr[k] = lt_expr(v)
        else:
            p[k] = n
    # the PDK settings this re-implementation relies on
    for k in ("iginvlw", "igovw", "igchvlw", "igovhvw"):
        assert p[k] == 0, (k, p[k])
    assert p["npo"] >= 1e27 and p["dnsubo"] == 0 and p["swres"] == 1 and p["racnoise"] == 1
    assert p["type"] in (-1, 1)
    log.add("Varactor", "`sg13_hv_svaricap` mosvar card: IGINVLW = IGOVW = IGCHVLW = IGOVHVW = 0, so the gate "
                        "tunnelling currents and their shot noise are exactly 0 although SWIGATE = 1; NPO = 1e27 "
                        "(no poly surface-potential correction); DNSUBO = 0 (bias-independent doping); SWRES = 1; "
                        "RACNOISE = 1 (rac noise at the zero-bias conductance gac0). Asserted by the converter.")
    # model parameters given as expressions (corner factors) become subckt parameters set by the wrapper
    hdr = ["l=1e-6", "w=1e-6", "m=1", "dta=0"] + [f"p_{k}=0" for k in sorted(expr)]

    def P(k):
        return f"p_{k}" if k in expr else repr(float(p[k]))

    L = ["", "* sg13_hv_mosvar: mosvar 1.3.0 re-implementation (see file header); pins g bi b",
         f".subckt sg13_hv_mosvar g bi b {' '.join(hdr)}"]
    prm = []

    def par(name, e):
        prm.append(f".param {name}={{{e}}}")

    T = P("type")
    par("cox", f"{C['EPSOX']!r}*({P('epsroxo')}/3.9)/{P('toxo')}")
    qq = (f"0.4*{C['QMN']!r}*{P('qmc')}*pow(cox,2/3)" + (f"*{C['QMP'] / C['QMN']!r}" if p["type"] < 0 else ""))
    par("qq", f"if({P('qmc')}>0,{qq},0)")
    par("eta_mu", f"{P('feta')}/3" if p["type"] < 0 else f"0.5*{P('feta')}")
    par("norm_tox", f"{P('toxo')}/1e-9")
    par("tkr", f"273.15+max({P('tr')},-273)")
    par("tkd", "temp+dta+273.15")
    par("tck", "temp+273.15")
    par("dtk", "tkd-tkr")
    par("rt", "tkd/tkr")
    par("rtn", "tkr/tkd")
    par("phit", f"tkd*{C['KB']!r}/{C['QE']!r}")
    par("qlim2", "100*phit*phit")
    par("vfb_t", f"{P('vfbo')}+dtk*{P('stvfb')}")
    par("rshg_t", f"{P('rshg')}*pow(rtn,{P('strshg')})")
    par("rpv_t", f"{P('rpv')}*pow(rtn,{P('strpv')})")
    par("rend_t", f"{P('rend')}*pow(rtn,{P('strend')})")
    par("rshs_t", f"{P('rshs')}*pow(rtn,{P('strshs')})")
    par("uac_t", f"{P('uac')}*pow(rt,{P('stuac')})")
    par("leff", f"l+{P('dlq')}")
    par("weff", f"w+{P('dwq')}")
    par("eg", "1.179-tkd*(9.025e-05+tkd*3.05e-07)")
    par("phibfac", "max((1.045+4.5e-04*tkd)*(0.523+1.4e-03*tkd-1.48e-06*tkd*tkd)*tkd*tkd/9.0e+04,1.0e-03)")
    par("inv_ni", "1/(2.5e+25*sqrt(phibfac)*sqrt(sqrt(phibfac)))")
    par("cfr", f"2*({P('cfrw')}*w+{P('cfrl')}*l)")
    par("rgsal", "min(max(rshg_t*w/(3*l),1e-3),1e3)")   # NGCON = 1 (not an instance parameter of the PDK)
    par("rgpv", "min(max(rpv_t/(w*l),1e-3),1e2)")
    par("rend0", f"min(max(rend_t/(2*(w+{P('dwr')})),1e-3),1e3)")
    par("rsub", f"min(max(rshs_t*l/(12*(w+{P('dwr')})),1e-3),1e3)")
    par("uac_c", "min(max(uac_t,1e-3),2e1)")
    par("gac0", "12*uac_c*w/l")
    # evaluateStatic, bias-independent with DNSUBO = 0
    par("nb_v", f"{P('nsubo')}*0.5*(1+{P('mnsubo')}-sqrt((1-{P('mnsubo')})**2+1e-6))")
    par("norm_nsub", "nb_v/1e23")
    par("phib0", "eg+2*phit*log(nb_v*inv_ni)")
    par("gam0", f"sqrt(2*{C['QE']!r}*{C['EPSSI']!r}*nb_v)/cox")
    par("qb0", "sqrt(gam0*gam0*phib0)")
    par("dphibq", "0.75*qq*pow(qb0,2/3)")
    par("phib", f"if({P('qmc')}>0,phib0+dphibq,phib0)")
    par("gams", f"if({P('qmc')}>0,gam0*(1+4/3*dphibq/qb0),gam0)")
    par("gg", "gams*sqrt(1/phit)")
    par("g2", "gg*gg")
    par("ig2", "1/g2")
    par("xi", f"1+gg*{INVSQRT2!r}")
    par("ixi", "1/xi")
    par("mrg", "1e-05*xi")
    par("xn", "phib/phit")
    par("dlt", f"if(xn<{SE!r},exp(-min(xn,{SE!r})),{KE!r}/mv_p3(max(xn,{SE!r})-{SE!r}))")
    par("xg1", f"{X1!r}+gg*sqrt(exp(-{X1!r})+{X1!r}-1)")
    par("eps", "1.62*(1+norm_nsub)**2*(1+0.37*norm_tox)**2*rtn*sqrt(rtn)*phit*phit")
    par("bxc", "xn+3")
    par("afac", f"(xi*{X1!r}/xg1-1)/xg1")

    s05, ke05, ke05i, se, ke = repr(SE05), repr(KE05), repr(KE05INV), repr(SE), repr(KE)
    F = [
        ".func mv_p3(u) {1+u*(1+0.5*u*(1+u/3))}",
        ".func mv_mina(x,y,a) {0.5*(x+y-sqrt((x-y)**2+a))}",
        ".func mv_maxa(x,y,a) {0.5*(x+y+sqrt((x-y)**2+a))}",
        # exp extrapolations (arguments clamped inside each branch: LTspice evaluates both sides of if())
        f".func mv_expl(x) {{if(abs(x)<{s05},exp(max(min(x,{s05}),-{s05})),"
        f"if(x<0,{ke05}/mv_p3(max(-{s05}-x,0)),{ke05i}*mv_p3(max(x-{s05},0))))}}",
        f".func mv_expl_lo(x) {{if(x>-{s05},exp(max(x,-{s05})),{ke05}/mv_p3(max(-{s05}-x,0)))}}",
        f".func mv_expl_hi(x) {{if(x<{s05},exp(min(x,{s05})),{ke05i}*mv_p3(max(x-{s05},0)))}}",
        # sigma / sigma2
        ".func mv_mu(a,c,t) {(a+c)**2+(0.5*c*c-a)*t}",
        ".func mv_sig(a,c,t,e) {e+a*(a+c)*t/(mv_mu(a,c,t)+((a+c)*t*t/mv_mu(a,c,t))*c*(c*c/3-a))}",
        ".func mv_mu2(a,b,c,t) {(a+c)**2+(0.5*c*c-a*b)*t}",
        ".func mv_sig2(a,b,c,t,e) {if(abs(t)<1e-120,e,"
        "e+a*(a+c)*t/(mv_mu2(a,b,c,t)+((a+c)*t*t/mv_mu2(a,b,c,t))*c*(c*c/3-a*b)))}",
        # depletion/accumulation side (xg < -margin), shared start of sp_s and sp_ov: y = -xg
        ".func mv_neta(y) {0.5*(1.25*y*ixi+10-sqrt((1.25*y*ixi-6)**2+64))}",
        ".func mv_na(y) {(y-mv_neta(y))**2+g2*(mv_neta(y)+1)}",
        ".func mv_nc(y) {2*(y-mv_neta(y))-g2}",
        ".func mv_ntau(y) {log(mv_na(y)*ig2)-mv_neta(y)}",
        ".func mv_ny0(y) {mv_sig(mv_na(y),mv_nc(y),mv_ntau(y),mv_neta(y))}",
        # sp_s, xg < -margin: final step from y0
        ".func mv_sb_d1(y0) {1/mv_expl_hi(y0)}",
        ".func mv_sb_pc(y,y0) {2*(y-y0)+g2*(mv_expl_hi(y0)-1-dlt*mv_sb_d1(y0)+dlt)}",
        ".func mv_sb_qc(y,y0) {(y-y0)**2-g2*(mv_expl_hi(y0)-y0-1+dlt*mv_sb_d1(y0)+dlt*(y0-1))}",
        ".func mv_sb_tm(y0) {2-g2*(mv_expl_hi(y0)+dlt*mv_sb_d1(y0))}",
        # sp_s, xg > margin
        f".func mv_cx1(x) {{x+g2*0.5-gg*sqrt(max(x+g2*0.25-(1-mv_expl_lo(-(x*ixi*(1+afac*x)))),1e-200))}}",
        ".func mv_ceta(x) {mv_mina(mv_cx1(x),bxc,5)-0.5*(bxc-sqrt(bxc*bxc+5))}",
        ".func mv_ca(x,e) {max(1e-40,(x-e)**2-g2*(exp(min(-e,700))+e-1-dlt*(e+1)))}",
        ".func mv_cb(e) {1-0.5*g2*exp(min(-e,700))}",
        ".func mv_cc(x,e) {2*(x-e)+g2*(1-exp(min(-e,700))-dlt)}",
        ".func mv_ctau(x,e) {xn-e+log(mv_ca(x,e)/g2)}",
        ".func mv_cx0(x,e) {mv_sig2(mv_ca(x,e),mv_cb(e),mv_cc(x,e),mv_ctau(x,e),e)}",
        # (delta0, delta1) of the final step, three branches
        f".func mv_cd0(x0) {{if(x0<{s05},dlt*exp(min(x0,{s05})),if(x0>xn-{s05},exp(min(x0-xn,{s05})),"
        f"{ke05}/mv_p3(max(xn-x0-{s05},0))))}}",
        f".func mv_cd1(x0) {{if(x0<{s05},exp(-min(x0,{s05})),if(x0>xn-{s05},dlt/exp(min(x0-xn,{s05})),"
        f"{ke05}/mv_p3(max(x0-{s05},0))))}}",
        ".func mv_sc_pc(x,x0) {2*(x-x0)+g2*(1-mv_cd1(x0)+mv_cd0(x0)-dlt)}",
        ".func mv_sc_qc(x,x0) {(x-x0)**2-g2*(mv_cd1(x0)+x0-1+mv_cd0(x0)-dlt*(x0+1))}",
        ".func mv_sc_tm(x0) {2-g2*(mv_cd1(x0)+mv_cd0(x0))}",
        # sp_s, |xg| <= margin
        f".func mv_sa(x) {{x*ixi*(1+x*(1-dlt)*gg*ixi*ixi/6*{INVSQRT2!r})}}",
        # sp_ov, xg > margin
        f".func mv_okexp(u) {{if(u<{se},exp(-min(u,{se})),{ke}/mv_p3(max(u-{se},0)))}}",
        ".func mv_ox0(x) {x+0.5*g2-gg*sqrt(max(x+0.25*g2-(1-mv_okexp((x/xi)*(1+afac*x))),1e-200))}",
        ".func mv_op(x,x0) {2*(x-x0)+g2*(1-mv_okexp(x0))}",
        ".func mv_oq(x,x0) {(x-x0)**2-g2*(x0-1+mv_okexp(x0))}",
        ".func mv_oxi(x0) {1-0.5*g2*mv_okexp(x0)}",
        # sp_ov, xg < -margin (y = -xg), from y0
        ".func mv_onp(y,y0) {2*(y-y0)+g2*(mv_expl(y0)-1)}",
        ".func mv_onq(y,y0) {(y-y0)**2+g2*(y0+1-mv_expl(y0))}",
        ".func mv_onxi(y0) {1-0.5*g2*mv_expl(y0)}",
        # static inversion charge qis(xphi_s0, xg)
        f".func mv_qes(s) {{if(s<{s05},exp(-min(s,{s05})),if(s>xn-{s05},dlt/exp(min(s-xn,{s05})),"
        f"{ke05}/mv_p3(max(s-{s05},0))))}}",
        f".func mv_qds(s) {{if(s<1e-05,dlt*s*s*s/6*(1+1.75*s),if(s<{s05},dlt*(exp(min(s,{s05}))-s-1),"
        f"if(s>xn-{s05},exp(min(s-xn,{s05}))-dlt*(s+1),{ke05}/mv_p3(max(xn-s-{s05},0))-dlt*(s+1))))}}",
        ".func mv_qps(s) {if(s<1e-05,0.5*s*s*(1-s/3*(1-0.25*s)),s-1+mv_qes(s))}",
        f".func mv_qsq(s) {{if(s<1e-05,{INVSQRT2!r}*s*sqrt(1-s/3*(1-0.25*s)),sqrt(max(s-1+mv_qes(s),1e-200)))}}",
        ".func mv_qis(s,x) {if(min(x,s)<=0,0,phit*g2*mv_qds(s)/max(gg*sqrt(max(mv_qps(s)+mv_qds(s),1e-200))+gg*mv_qsq(s),1e-300))}",
        # time-dependent: Es, Sqs of xphi_s
        f".func mv_tes(s) {{if(s<{s05},exp(-min(s,{s05})),if(s>xn-{s05},dlt*exp(min(xn-s,{s05})),"
        f"{ke05}/mv_p3(max(s-{s05},0))))}}",
        f".func mv_tsq(s) {{if(s<-mrg,-sqrt(max(mv_tes(s)+s-1,1e-200)),if(abs(s)<=mrg,"
        f"{INVSQRT2!r}*s*sqrt(1-s/3*(1-0.25*s)),sqrt(max(s-1+mv_tes(s),1e-200))))}}",
        ".func mv_coxqm(s,vn) {if(qq>0,cox/(1+qq*pow((mv_maxa(phit*mv_tsq(s)*gg,-phit*mv_tsq(s)*gg,eps)"
        "+eta_mu*mv_maxa(-vn,vn,eps))**2+qlim2,-1/6)),cox)}",
    ]
    F = [re.sub(r"\bmv_", "mvr_", f) for f in F]  # one namespace for this subckt's functions
    prm = [re.sub(r"\bmv_", "mvr_", x) for x in prm]
    L += prm + F
    # LTspice expands .func calls inline. Stamp the reused solver terms as voltages
    # so elaboration and numerical differentiation do not repeat the expression trees.
    xg, xgt = "V(xg)", "V(xgt)"
    L += [
        f"Bxg xg 0 V={{({T})*(V(gi,ci)-vfb_t)/phit}}",
        "Bxgt xgt 0 V={V(xg)+V(n)/phit}",
        "* static surface potential sp_s(xg): the two iterative branches on their own nodes",
        "Bsneg sneg 0 V={max(-V(xg),mrg)}",
        "Bspos spos 0 V={max(V(xg),mrg)}",
        "Bsy sy 0 V={mvr_ny0(max(V(sneg),mrg))}",
        "Bse se 0 V={mvr_ceta(max(V(spos),mrg))}",
        "Bsx sx 0 V={mvr_cx0(max(V(spos),mrg),V(se))}",
        "Bsbp sbp 0 V={mvr_sb_pc(V(sneg),V(sy))}",
        "Bsbq sbq 0 V={mvr_sb_qc(V(sneg),V(sy))}",
        "Bscp scp 0 V={mvr_sc_pc(V(spos),V(sx))}",
        "Bscq scq 0 V={mvr_sc_qc(V(spos),V(sx))}",
        f"Bs0 s0 0 V={{if(abs({xg})<=mrg,mvr_sa({xg}),if({xg}<-mrg,"
        "-V(sy)-2*V(sbq)/max(V(sbp)+sqrt(max(V(sbp)**2-2*V(sbq)*mvr_sb_tm(V(sy)),1e-200)),1e-12),"
        "V(sx)+2*V(scq)/max(V(scp)+sqrt(max(V(scp)**2-2*V(scq)*mvr_sc_tm(V(sx)),1e-200)),1e-12)))}",
        "* inversion-charge node: I(n) = V(n) + tau*dV(n)/dt - Qi0, Qi0 = -qis",
        "Rqn n 0 1 noiseless",
        f"Cqn n 0 {{{P('tau')}}}",
        f"Bqi 0 n I={{-mvr_qis(V(s0),{xg})}}",
        "* time-dependent surface potential sp_ov(xgt)",
        "Btneg tneg 0 V={max(-V(xgt),mrg)}",
        "Btpos tpos 0 V={max(V(xgt),mrg)}",
        "Bty ty 0 V={mvr_ny0(max(V(tneg),mrg))}",
        "Btx tx 0 V={mvr_ox0(max(V(tpos),mrg))}",
        "Btop top 0 V={mvr_op(V(tpos),V(tx))}",
        "Btoq toq 0 V={mvr_oq(V(tpos),V(tx))}",
        "Btonp tonp 0 V={mvr_onp(V(tneg),V(ty))}",
        "Btonq tonq 0 V={mvr_onq(V(tneg),V(ty))}",
        f"Bts ts 0 V={{if(abs({xgt})<=mrg,{xgt}/xi,if({xgt}<-mrg,"
        "-V(ty)-2*V(tonq)/max(V(tonp)+sqrt(max(V(tonp)**2-4*mvr_onxi(V(ty))*V(tonq),1e-200)),1e-12),"
        "V(tx)+2*V(toq)/max(V(top)+sqrt(max(V(top)**2-4*mvr_oxi(V(tx))*V(toq),1e-200)),1e-12)))}",
        "* gate charge Qg = TYPE*(Vgb1 - phi_s)*leff*weff*Cox_qm through a charge follower (x1e15)",
        f"Bq q 0 V={{1e15*({T})*(({T})*(V(gi,ci)-vfb_t)-V(ts)*phit)*leff*weff*mvr_coxqm(V(ts),V(n))}}",
        "Cq q qc 1e-15",
        "Vq qc 0 0",
        "Fq gi ci Vq {m}",
        "Cfr gii bi {cfr*m}",
        "* series resistances (noiseless; their noise comes from the generators below)",
        "Rgs g gii {rgsal/m} noiseless",
        "Rgc gii gi {rgpv/m} noiseless",
        "Rsb ci bi {rsub/m} noiseless",
        "Ren bi b {rend0/m} noiseless",
        f"Bac ci bi I={{m*gac0*gams*mvr_coxqm(V(ts),V(n))"
        f"*sqrt(phit*exp(-mvr_mina(V(s0),10,0.01)))"
        f"/(1+{P('uacred')}*0.5*(-({T})*(V(gi,ci)-vfb_t)+sqrt((V(gi,ci)-vfb_t)**2+0.04)))*V(ci,bi)}}",
        "* thermal noise generators at Tdev = T + dta: V(h) has PSD 4k*Tc; the 1 aF keeps h in LTspice's .noise",
    ]
    for tag, n1, n2, g in (("gs", "g", "gii", "1/rgsal"), ("gc", "gii", "gi", "1/rgpv"),
                           ("en", "bi", "b", "1/rend0"), ("sb", "ci", "bi", "1/rsub+gac0")):
        L += [f"Rh{tag} h{tag} 0 1", f"Ch{tag} h{tag} 0 1e-18",
              f"Bn{tag} {n1} {n2} I={{V(h{tag})*sqrt(m*({g})*tkd/tck)}}"]
    L.append(".ends sg13_hv_mosvar")
    return L, sorted(expr), expr


def convert(log: Log) -> list[str]:
    pins, wp, card, elements, models = parse()
    out = header("IHP SG13G2 HV MOS varactor for LTspice: sg13_hv_svaricap", "re-implementation",
                 ["sg13_hv_svaricap: TRANSLATION of the PDK wrapper; sg13_hv_mosvar: RE-IMPLEMENTATION of the",
                  "PDK mosvar 1.3.0 Verilog-A (same equations). sg13g2_hv_svaricap_* are set by the corner section.",
                  "Needs sg13_dio_gmin (defined in diodes.lib, included before this file by ihp_sg13g2.lib)."])
    mv, expr_keys, expr = mosvar_subckt(card, log)
    wnames = [k for k, _ in wp]
    # model-card expressions reference wrapper params (toxo, vfbo) and corner params: passed as p_<key>
    hp = " ".join(f"{k}={lt_expr(v)}" for k, v in wp if k != "ic_") + " ic_=1e10 m=1"
    W = ["", "* sg13_hv_svaricap: translation of the PDK wrapper (see file header); pins G1 W G2 bn",
         f".subckt sg13_hv_svaricap {' '.join(pins)} {hp}"]
    log.add("Varactor", "`sg13_hv_svaricap`: `ic_` (initial voltage on the 1 aF cic capacitors, through ngspice "
                        "`.if`) is accepted and ignored; use `.ic` on the gate nodes instead.")
    log.add("Varactor", "`sg13_hv_svaricap`: the PDK's rww depends on v(2,4) through rwellvw/rwellwvw/rwellnxvw; "
                        "all three are 0 (asserted), so rww is a fixed resistor. rdummy1/rdummy2 (to the sense "
                        "nodes 2 and 4, which carry no current) are dropped.")
    vals = {k: num(v) for k, v in wp}
    assert vals["rwellvw"] == 0 and vals["rwellwvw"] == 0 and vals["rwellnxvw"] == 0
    mv_extra = " ".join(f"p_{k}={{{expr[k]}}}" for k in expr_keys)
    for t in elements:
        if t.startswith((".if", ".else", ".endif")):
            continue
        toks = t.split()
        ref = toks[0].lower()
        if ref.startswith("cic") and "ic=" in t.lower():
            continue  # the .else copy (ic given)
        if ref.startswith("rdummy"):
            continue
        if ref.startswith("cic"):
            W.append(f"{toks[0]} {toks[1]} {toks[2]} {{cic0*m}}")
        elif ref.startswith("nmvcap"):
            W.append(f"X{toks[0]} {toks[1]} {toks[2]} {toks[3]} sg13_hv_mosvar l={{l}} w={{w}} m={{Nx*Ny*m}} "
                     f"dta={{trise}} {mv_extra}")
        elif ref == "rww":
            e = lt_expr(t.split("=", 1)[1].strip().strip("'"))
            e = re.sub(r"v\(2,\s*4\)", "0", e, flags=re.I)
            # ngspice stamps the voltage-dependent expression as a behavioral branch.
            W.append(f"Rww {toks[1]} {toks[2]} {{({e})/m}} noiseless")
        elif ref == "dsubw":
            kv = dict(split_assignments(re.sub(r"\s*=\s*", "=", " ".join(x for x in toks[4:] if x.lower() != "off"))))
            a, pj = lt_expr(kv.pop("area").strip("'")), lt_expr(kv.pop("pj").strip("'"))
            assert not kv
            W.append(f"Xdsubw {toks[1]} {toks[2]} sg13dj_var_dsubw area={{{a}}} pj={{{pj}}} m={{m}}")
            log.add("Varactor", "`sg13_hv_svaricap`: dsubw's `off` (initial-guess hint) is dropped.")
        elif ref[0] in "rc":
            mm = re.match(r"(\S+)\s+(\S+)\s+(\S+)\s+[rc]\s*=\s*(.+)$", t, re.I)
            e = lt_expr(mm.group(4).strip().strip("'"))
            W.append(f"{mm.group(1)} {mm.group(2)} {mm.group(3)} " + (f"{{({e})*m}}" if ref[0] == "c" else f"{{({e})/m}}"))
        else:
            raise ValueError(f"varactor wrapper: unexpected element {t}")
    W.append(".ends sg13_hv_svaricap")
    kind, kv = models["dsubw"]
    assert kind == "d"
    md = cd.Model("dsubw", "var", kv, SRC.name)
    # Suppress AC feedthrough from the shot noise bias circuit at 1 mHz.
    out += cd.junction(md, noise_bias_resistance="1") + mv + W
    log.add("Varactor", "Rww is noiseless to match the PDK behavioral resistor. The isolated shot-noise "
            "bias uses a 1 ohm load behind 1e15 H to reject signal feedthrough down to 1 mHz.")
    log.add("Varactor", "`dsubw` (ngspice level-1 diode with jsw/ns, cjp/php/mjsw) uses the junction subckt of "
                        "diodes.lib (`sg13dj_var_dsubw`).")
    log.add("Varactor", "`m` on sg13_hv_svaricap multiplies every element (as ngspice's subckt m does); the "
                        "mosvar instances get m = Nx*Ny*m.")
    return out


def main(log: Log):
    return write(LIBDIR / "varactor.lib", convert(log))
