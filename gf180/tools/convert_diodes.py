"""Map GF180's level-3 diodes to explicit junction current, charge and series resistance."""
from __future__ import annotations

from port_common import Log, fmt, numeric
from spice_parse import Deck, ModelCard


DEFAULTS = {
    "area": 1, "pj": 0, "is": 1e-14, "jsw": 0, "n": 1, "eg": 1.11, "xti": 3,
    "jtun": 0, "jtunsw": 0, "ntun": 30, "xtitun": 3, "bv": 1e6, "ibv": 1e-3,
    "tcv": 0, "rs": 0, "trs": 0, "ik": 0, "ikr": 0,
    "cj": 0, "pb": 1, "mj": 0.5, "cjsw": 0, "php": 1, "mjsw": 0.33,
    "tref": 27, "cta": 0, "ctp": 0, "tpb": 0, "tphp": 0, "level": 3, "tlev": 0, "tlevc": 1,
}
SYNONYMS = {"js": "is", "cjo": "cj", "cjp": "cjsw", "vj": "pb"}


def junction(deck: Deck, card: ModelCard, name: str, log: Log) -> list[str]:
    numbers = numeric(deck.params, card)
    unknown = set(numbers) - (set(DEFAULTS) | set(SYNONYMS))
    if unknown:
        raise ValueError(f"{name}: unknown diode parameters {sorted(unknown)}")
    p = {**DEFAULTS, **{SYNONYMS.get(key, key): value for key, value in numbers.items()}}
    if (p["level"], p["tlevc"]) != (3, 1) or p["tlev"] not in (0, 1):
        raise ValueError(f"{name}: unexpected diode selector")
    for alias in set(numbers) & set(SYNONYMS):
        log.add("Diode model aliases", f"`{card.name}` `{alias}` → `{SYNONYMS[alias]}`")
    if "ikr" in numbers and numbers["ikr"] <= 1e-30:
        log.add("Diodes", f"`{card.name}` `ikr={numbers['ikr']:g}` is below the ngspice reference's `epsmin`; the reverse injection knee is disabled.")
        p["ikr"] = 0
    f = {key: fmt(value) for key, value in p.items()}
    node = "j" if p["rs"] else "a"
    nominal = fmt(p["tref"] + 273.15)
    bv = f"{f['bv']}*(1-({f['tcv']})*dt)" if p["tlev"] else f"{f['bv']}-({f['tcv']})*dt"
    result = [
        f".subckt {name} a k area={f['area']} pj={f['pj']} m=1 dtemp=0 perim=-1 d_gmin=1p",
        f".param tk={{temp+dtemp+273.15}} dt={{temp+dtemp-({f['tref']})}} tr={{tk/{nominal}}}",
        ".param vt={8.617333262145e-5*tk} pp={if(perim<0,pj,perim)}",
        f".param nv={{{f['n']}*vt}} tv={{{f['ntun']}*vt}}",
        f".param jsb={{{f['is']}*area*m*exp((tr-1)*{f['eg']}/nv+({f['xti']})/{f['n']}*ln(tr))}}",
        f".param jss={{{f['jsw']}*pp*m*exp((tr-1)*{f['eg']}/vt+({f['xti']})*ln(tr))}}",
        f".param vb={{{bv}}} cb={{{f['ibv']}*area*m}} isum={{max(jsb+jss,1e-100)}}",
        ".param b0={vb-nv*ln(1+cb/isum)}",
    ]
    for i in range(1, 6):
        result.append(f".param b{i}={{vb-nv*ln(max(cb/isum+1-b{i-1}/vt,1))}}")
    result += [".param knee={if(cb<isum*vb/vt,vb,b5)}",
               ".func safeexp(y) {exp(min(y,80))}",
               ".func jcurr(y) {if(y>=-3*nv,safeexp(y/nv)-1,if(y>=-knee,"
               "-(1-(3*nv/(max(-y,3*nv)*exp(1)))**3),-safeexp(-(knee+y)/nv)))}",
               ".func jhi(z,lim) {z/(1+sqrt(abs(z)/max(lim,1e-300)))}",
               f".param ikf={{{f['ik']}*area*m}} ikr={{{f['ikr']}*area*m}}",
               f".func jun(y) {{jsb*jcurr(y)-{f['jtun']}*area*m*exp((tr-1)*{f['eg']}/tv+({f['xtitun']})/{f['ntun']}*ln(tr))*(safeexp(-y/tv)-1)}}",
               ".func jbottom(y) {if(y>=-3*nv,if(ikf>0&jun(y)>1e-18,jhi(jun(y),ikf),jun(y)),"
               "if(ikr>0&jun(y)<-1e-18,jhi(jun(y),ikr),jun(y)))}",
               f".func jsidetun(y) {{{f['jtunsw']}*pp*m*exp((tr-1)*{f['eg']}/tv+({f['xtitun']})/{f['ntun']}*ln(tr))*(safeexp(-y/tv)-1)}}",
               ".func jswcurr(y) {if(y>=-knee,jcurr(y),-safeexp(-knee/nv))}",
               f"Bcurrent {node} k I={{jbottom(V({node},k))+jss*jswcurr(V({node},k))-jsidetun(V({node},k))+d_gmin*V({node},k)}}"]
    if p["rs"]:
        result.append(f"Rseries a j {{if(area>0,{f['rs']}*(1+({f['trs']})*dt)/max(area*m,1e-100),1u)}}")
    if p["cj"] or p["cjsw"]:
        result += [f".param qb={{{f['cj']}*area*m*(1+({f['cta']})*(temp+dtemp-27))}}",
                   f".param qs={{{f['cjsw']}*pp*m*(1+({f['ctp']})*(temp+dtemp-27))}}",
                   f".param pb0={{{f['pb']}-({f['tpb']})*(temp+dtemp-27)}} ps0={{{f['php']}-({f['tphp']})*(temp+dtemp-27)}}",
                   ".func qlow(y,p,c,g) {p*c*(1-(1-min(y,0.5*p)/p)**(1-g))/(1-g)}",
                   ".func qhi(y,p,g) {((1-0.5*(1+g))*(y-0.5*p)+g/(2*p)*(y*y-(0.5*p)**2))/0.5**(1+g)}",
                   ".func qj(y,p,c,g,cross) {if(y<0.5*p,qlow(y,p,c,g),c*(cross+qhi(y,p,g)))}",
                   f"Ccharge {node} k Q={{qj(x,pb0,qb,{f['mj']},qlow(0.5*pb0,pb0,1,{f['mj']}))"
                   f"+qj(x,ps0,qs,{f['mjsw']},qlow(0.5*pb0,pb0,1,{f['mj']}))}}"]
    result += [f".ends {name}", ""]
    log.add("Diodes", "Level-3 current and depletion charge are explicit. Temperature coefficients, SI area and perimeter, reverse cubic law, tunneling, series resistance and separate bottom injection limits are translated. Above its transition the sidewall charge uses the source bulk offset.")
    log.add("Diodes", "The breakdown knee uses five fixed-point iterations. Exponent arguments above 80 are limited for convergence. Zero-area series branches use 1 µΩ. `d_gmin` defaults to 1 pS per junction and can be aligned with a custom reference `.options gmin`.")
    log.add("Diodes", "In the shared-resistance breakdown branch ngspice evaluates the sidewall exponential at the separate sidewall voltage initialized to zero. This behavior is preserved; sidewall tunneling continues to use the junction voltage.")
    log.add("Diodes", "The behavioral junction has no native diode shot noise. A nonzero series resistor retains its thermal noise.")
    return result


def convert(deck: Deck, log: Log) -> str:
    return "\n".join(line for card in deck.models if card.mtype == "d" and card.subckt is None
                     for line in junction(deck, card, card.name, log))
