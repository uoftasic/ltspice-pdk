"""SG13G2 capacitors for LTspice: MIM (cap_cmim), RF-MIM (cap_rfcmim), cparasitic, MOM (cap_cmomi,
cap_cmomf) and the bondpad placeholder.

  * cap_cmim, cap_rfcmim, cparasitic: TRANSLATION of capacitors_mod.lib (plain SPICE R/L/C). The
    ngspice semiconductor-capacitor model cmim_core (CJ, CJSW, TC1, TC2, TNOM) is written out as
    C = (CJ*l*w + 2*CJSW*(l+w))*(1+TC1*dT+TC2*dT^2) with l, w in um (the PDK passes l/sf, w/sf).
    `.if` blocks become if() expressions; the `ic` parameter is accepted but not applied (see log). ngspice inductors are ideal: Rser=0 here (LTspice's
    default is 1 mOhm).
  * cap_cmomi, cap_cmomf: RE-IMPLEMENTATION of the PDK Verilog-A models (OSDI in ngspice) as the same
    linear RLC network, equation for equation (verilog-a/cap_cmom*/cap_cmom*.va). The Verilog-A
    resistors are I<+V/R contributions without noise statements, so they are `noiseless` here.
  * bondpad: the PDK subckt is empty (layout/LVS only); so is this one.
  * m: none of these PDK subckts declares m except the MOM wrappers (.param m=1 passed to the OSDI
    instance); in both cases ngspice multiplies by an instance m, so m scales every element here.
"""
from __future__ import annotations

from common import LIBDIR, Log, header, write

CJSW_MIM = 40e-18
TC1_MIM, TC2_MIM = 3.6e-6, 2e-9


def mim_c(l, w):
    """cmim_core value expression, l and w in metres; sf = 1e-6 in the PDK."""
    return (f"(cap_carea*({l}/sf)*({w}/sf)+2*{CJSW_MIM!r}*(({l}/sf)+({w}/sf)))"
            f"*(1+{TC1_MIM!r}*(temp-27)+{TC2_MIM!r}*(temp-27)*(temp-27))")


IC = ""  # the PDK's ic parameter is accepted but not applied: LTspice enforces a capacitor ic even in .op (measured)


def mim() -> list[str]:
    return [
        "", "* cap_cmim: MIM capacitor (translation of capacitors_mod.lib)",
        ".subckt cap_cmim PLUS MINUS l=7u w=7u mm_ok=0 sf=1E-6 ic=1E10 m=1",
        f".param cmim={{{mim_c('l', 'w')}}}",
        "R1 PLUS 1 {55m/m}",
        "C1 1 MINUS {cmim*m}",
        ".ends cap_cmim",
        "", "* cap_rfcmim: RF MIM capacitor (translation of capacitors_mod.lib)",
        ".subckt cap_rfcmim PLUS MINUS bn l=7u w=7u mm_ok=0 wfeed=2E-6 ic=1E10 sf=1E-6 cic0=1E-18"
        " lplate_val={(0.353158*(l/sf)+0.485684*l/w)*1e-12}"
        " lfeed_val={(6.03468+0.0814268*(w/sf)-0.821243*log(wfeed/sf)/log(1.55))*1e-12}"
        " lskin_val={1.18545e-012+6.95462e-014*(l/sf)}"
        " cox_val={(0.48922+0.0965145*(w+l)/sf+0.00610947*(w*l)/(sf*sf)+0.017*(wfeed/sf)*5)*1e-15}"
        " csub_val={(50.1021+0.277881*(w+l)/sf+1.25023e-005*(w*l)/(sf*sf))*1e-15}"
        " rsub_val={610.132-1.11685*(w+l)/sf+0.00434371*(w*l)/(sf*sf)}"
        " rmim_val={0.0463973+0.00219577*l/w+0.961292/(wfeed/sf)+0.00307712*(l/sf)+0.000217076*(l/sf)*l/w}"
        " rskin_val={0.154618+0.00702016*(l/sf)} m=1",
        f".param cmim={{{mim_c('l', 'w')}}}",
        "Cic1 PLUS bn {cic0*m}",
        "Cic2 MINUS bn {cic0*m}",
        "Lskin PLUS 2 {lskin_val/m} Rser=0",
        "Rskin PLUS 2 {rskin_val/m}",
        "Lmim 2 3 {if(lplate_val+lfeed_val-lskin_val>1E-18,lplate_val+lfeed_val-lskin_val,1E-18)/m} Rser=0",
        "Rmim 3 4 {rmim_val/m}",
        "Cmim 4 5 {cmim*m}",
        "Cox 5 51 {cox_val*m}",
        "Csub 51 bn {csub_val*m}",
        "Rsub 51 bn {if(rsub_val>10m,rsub_val,10m)/m}",
        "Lfeed 5 MINUS {if(lfeed_val>1E-18,lfeed_val,1E-18)/m} Rser=0",
        "Rdummy 5 bn {1G/m}",
        ".ends cap_rfcmim",
        "", "* cparasitic (translation of capacitors_mod.lib)",
        ".subckt cparasitic PLUS MINUS c=0 w=0 l=0 ic=1E10 tc1=0 tc2=0 m=1",
        "C1 PLUS MINUS {c*cap_cpara*(1+tc1*(temp-27)+tc2*(temp-27)*(temp-27))*m}",
        ".ends cparasitic",
    ]


def mom() -> list[str]:
    nlay = "max(mmax-mmin+1,1)"
    return [
        "", "* cap_cmomi: interdigitated MOM capacitor (re-implementation of cap_cmomi.va; SUB = ground as in",
        "* the PDK wrapper). feed: 0 = none, 1 = same, 2 = double (.params none/same/double are defined).",
        ".subckt cap_cmomi PLUS MINUS w=5e-6 l=5e-6 mmin=1 mmax=5 feed=2 subblock=0 mm_ok=1 m=1",
        ".param lu={l*1e6} wu={w*1e6} lw={wu+lu} ratio={lu/wu}",
        f".param nlay={{{nlay}}}",
        ".param ax={floor(lu/0.84+1e-6)} ay={floor(wu/0.89+1e-6)}",
        ".param actx={if(ax<1,1,ax)} acty={if(ay<2,2,ay)}",
        ".param area={actx*acty*0.84*0.89} padlen={acty*0.89+0.42}",
        ".param issame={if(feed==1,1,0)} isdbl={if(feed==2,1,0)}",
        ".param dens={if(nlay<=2,0.55,if(nlay==3,0.82,if(nlay==4,1.09,1.36)))}",
        ".param cmain={(dens*area+issame*(0.1625*padlen+0.0916)+isdbl*(0.152*padlen))*1e-15}",
        ".param rser0={if(issame>0.5,0.22+0.40*ratio,if(nlay<=3,0.10+0.31*ratio,if(nlay==4,0.14+0.27*ratio,0.15+0.26*ratio)))}",
        ".param rser={if(rser0<1e-3,1e-3,rser0)}",
        ".param srf={if(nlay<=3,1e9/(7.68e-5+6.64e-5*lu),if(nlay==4,1e9/(8.82e-4+4.72e-5*lu),1e9/(2.85e-4+6.87e-5*lu)))}",
        f".param lcore0={{if(feed==2,(4.886+3.117*ratio+0.510*lu-2.526*sqrt(lu))*1e-12,"
        f"1/((2*{3.141592653589793!r}*srf)*(2*{3.141592653589793!r}*srf)*cmain))}}",
        ".param lcore={if(lcore0<1e-18,1e-18,lcore0)}",
        ".param rskin0={if(nlay<=3,0.031,0.035)*lu} rskin={if(rskin0<1e-3,1e-3,rskin0)}",
        ".param lskin={(if(nlay<=3,0.214,0.010)+if(nlay<=3,0.02256,0.0626)*lu)*1e-12}",
        ".param cox0={if(mmin==1,1.725,if(mmin==2,1.240,1.052))}",
        ".param cox1={if(mmin==1,0.1192,if(mmin==2,0.1139,0.09867))}",
        ".param cox2={if(mmin==1,0.019406,if(mmin==2,0.011417,0.011364))}",
        ".param cox={(cox0+cox1*lw+cox2*wu*lu)*1e-15}",
        ".param rsub0={3144.0-9.6942*lw+0.0207848*wu*lu} rsub={if(rsub0<1e-2,1e-2,rsub0)}",
        ".param csub={(9.8833+0.089195*lw+0.000675931*wu*lu)*1e-15}",
        "Lskin PLUS nsk {lskin/m} Rser=0",
        "Rskin PLUS nsk {rskin/m} noiseless",
        "Cmain nsk ncap {cmain*m}",
        "Lcore ncap nl {lcore/m} Rser=0",
        "Rser nl MINUS {rser/m} noiseless",
        "Cox nl nox {cox*m}",
        "Rsub nox 0 {rsub/m} noiseless",
        "Csub nox 0 {csub*m}",
        "Rlkp PLUS 0 {1e12/m} noiseless",
        "Rlkm MINUS 0 {1e12/m} noiseless",
        ".ends cap_cmomi",
        "", "* cap_cmomf: fringe MOM capacitor (re-implementation of cap_cmomf.va)",
        ".subckt cap_cmomf PLUS MINUS w=5e-6 l=5e-6 mmin=1 mmax=5 subblock=0 mm_ok=1 m=1",
        f".param nlay={{{nlay}}}",
        ".param cmain={(if(mmin==1,0.372,0.305)+(nlay-1)*0.305)*(l*1e6)*(w*1e6)*1e-15}",
        "Cmain PLUS MINUS {cmain*m}",
        "Rlk PLUS MINUS {1e12/m} noiseless",
        ".ends cap_cmomf",
    ]


def convert(log: Log) -> list[str]:
    out = header("IHP SG13G2 capacitors for LTspice: MIM, RF-MIM, cparasitic, MOM, bondpad", "translation",
                 ["cap_cmim / cap_rfcmim / cparasitic: TRANSLATION (plain SPICE in the PDK).",
                  "cap_cmomi / cap_cmomf: RE-IMPLEMENTATION of the PDK Verilog-A (same RLC equations).",
                  "cap_carea / cap_cpara are set by the section (typ/bcs/wcs) of ihp_sg13g2_passives.lib."])
    out += [".param none=0 same=1 double=2"]
    out += mim() + mom()
    out += ["", "* bondpad: empty in the PDK (layout/LVS only)", ".subckt bondpad PAD size=80u shape=0 padtype=0",
            ".ends bondpad"]
    log.add("Capacitors", "`cmim_core` (ngspice C model: CJ, CJSW, TC1/TC2, TNOM=27) is written out as "
                          "C = (CJ*l*w + 2*CJSW*(l+w))*(1+TC1*dT+TC2*dT^2), l and w in um.")
    log.add("Capacitors", "The PDK's `ic` instance parameter (initial voltage, used by ngspice only with `uic`) is "
                          "accepted but not applied: LTspice enforces a capacitor `ic` in every operating point "
                          "(measured: 1 V across ic=0 draws 1000 A). Use `.ic V(node)=...` in LTspice instead.")
    log.add("Capacitors", "Inductors have `Rser=0` (ngspice inductors are ideal; LTspice's default is 1 mOhm).")
    log.add("Capacitors", "`cap_cmomi` / `cap_cmomf`: re-implemented from the PDK Verilog-A as the same RLC network "
                          "(SUB tied to ground as in the PDK wrapper); resistors `noiseless` (no noise in the Verilog-A).")
    log.add("Capacitors", "`m` multiplies every element (C*m, R/m, L/m): ngspice multiplies these subcircuit "
                          "instances by `m`.")
    log.add("Capacitors", "`bondpad` is empty, as in the PDK.")
    return out


def main(log: Log):
    return write(LIBDIR / "capacitors.lib", convert(log))


if __name__ == "__main__":
    lg = Log("capacitor conversion log")
    print(main(lg))
    print(lg.render())
