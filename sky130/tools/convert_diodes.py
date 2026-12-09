"""sky130A junction diodes (level=3, tlevc=1) -> LTspice subcircuits, per MOSFET corner.

Called from convert.py (the diodes follow the tt/ff/ss/fs/sf corners through the *_junction_mult
parameters, so they live in the MOSFET library). Can also be run alone: python tools/convert_diodes.py

Why a subcircuit: LTspice's D element has no per-instance perimeter (pj) and its temperature model
for Cj/Vj is the classic SPICE one, not ngspice's tlevc=1. Each PDK diode model therefore becomes

  .subckt <pdk model name> N P area=1 pj=4 perim=-1 m=1      (area um^2, pj/perim um; first pin = anode)
  .model <name>__d D(... Tnom={temp} ...)    per-instance model, all temperature/area/perimeter
  D0 N P <name>__d m={m}                     scaling written out explicitly (ngspice diotemp.c, tlev=0)

with Tnom={temp} so LTspice applies no temperature scaling of its own:
  Is   = js*area*exp((T/T0-1)*eg/(n*vt) + xti/n*ln(T/T0))         T0 = tref (model tnom), kelvin
  Isw  = jsw*pj *exp((T/T0-1)*eg/vt + xti*ln(T/T0))                ngspice scales the sidewall with
                                                                  ns=1 but its I-V uses the bulk n
  Cjo  = cj*area*(1+cta*dT)   Vj   = pb-tpb*dT                     dT = temp - 27 (ngspice REFTEMP,
  Cjsw = cjsw*pj*(1+ctp*dT)   Vjsw = php-tphp*dT                   not tref, for tlevc=1)
  The depletion charge is NOT left to the D element: LTspice applies its own classic temperature
  scaling to Cjo/Vj even with Tnom={temp} (10-35 % off at -40/125 C). Cjo=Cjsw=0 in the model and
  a charge capacitor C0 (Q={...}, ngspice dioload.c equations, fc=fcs=0.5) sits across the diode.
  It is connected to the outer terminals, i.e. outside Rs (ngspice: inside). The difference is an
  Rs*C time constant of ~1 ps; keeping Rs inside the D element keeps LTspice's junction limiting,
  which deep-breakdown DC sweeps need to converge.
  Ikf = ik*area
  area=0 (e.g. the g5v0d16v0 drain diodes with the PDK default ad=0): ngspice gives no diode
  current; here Is=Ikf=0 and Rs=0 (instead of rs/0), and the knee solve is floored (isum>0).
  Breakdown: ngspice solves the knee xbv from bv, ibv*area and Is+Isw (diotemp.c iteration, 4 steps
  here) but its breakdown current is -Is*exp(-(xbv+V)/(n*vt)) (bulk Is only, checked against
  ngspice-47); the wrapper passes BV=xbv, Ibv=Is.
Parameters that must be zero/default for this mapping are checked (lm lp wm wp xm xp xw trs ttt1
ttt2 tm1 tm2 tcv ikr); anything unknown stops the converter.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402
from spice_expr import Evaluator, ExprError  # noqa: E402

MAPPED = {"js", "jsw", "n", "rs", "cj", "pb", "mj", "cjsw", "php", "mjsw", "bv", "ibv", "ik", "eg", "xti",
          "cta", "ctp", "tpb", "tphp", "tref", "tcv"}
MUST_BE_ZERO = {"lm", "lp", "wm", "wp", "xm", "xp", "xw", "trs", "ttt1", "ttt2", "tm1", "tm2", "ikr", "tcv"}
IGNORED = {  # value irrelevant for the mapping above (checked fixed where it matters)
    "level": "3 (geometry diode; geometry terms are all zero)",
    "tlevc": "1 (handled: linear Cj/Vj temperature model)",
    "area": "model default area, only used when the instance gives none (wrapper always passes area)",
    "gap1": "only used by tlev=1/2 or tlevc=0", "gap2": "only used by tlev=1/2 or tlevc=0",
    "xoi": "overlap-cap oxide, no effect with lm=lp=wm=wp=0", "xom": "overlap-cap oxide, no effect with lm=lp=wm=wp=0",
    "scalm": "HSPICE model scale; ngspice ignores it (checked by validation)",
}
FIXED = {"level": 3.0, "tlevc": 1.0}

WRAP = """.subckt {name} N P area=1 pj=4 perim=-1 m=1
.param pp={{if(perim<0, pj, perim)}} tk={{temp+273.15}} t0={t0k} dtc={{temp-27}}
.param vt={{8.617333262e-5*tk}}
.param ist={{{js}*area*exp((tk/t0-1)*{eg}/({n}*vt)+{xti}/{n}*ln(tk/t0))}}
.param iswt={{{jsw}*pp*exp((tk/t0-1)*{eg}/vt+{xti}*ln(tk/t0))}}
.param isum={{max(ist+iswt, 1e-300)}} cbv={{{ibv}*area}} nvb={{{n}*vt}}
.param xb0={{{bv}-nvb*ln(1+cbv/isum)}}
.param xb1={{{bv}-nvb*ln(cbv/isum+1-xb0/vt)}}
.param xb2={{{bv}-nvb*ln(cbv/isum+1-xb1/vt)}}
.param xbv={{if(cbv<isum*{bv}/vt, {bv}, {bv}-nvb*ln(cbv/isum+1-xb2/vt))}}
.param czb={{{cj}*area*(1+{cta}*dtc)}} vjb={{{pb}-{tpb}*dtc}} czs={{{cjsw}*pp*(1+{ctp}*dtc)}} vjs={{{php}-{tphp}*dtc}}
.param db={{0.5*vjb}} f1b={{vjb*(1-0.5**(1-{mj}))/(1-{mj})}} f2b={{0.5**(1+{mj})}} f3b={{1-0.5*(1+{mj})}}
.param ds={{0.5*vjs}} f1s={{vjs*(1-0.5**(1-{mjsw}))/(1-{mjsw})}} f2s={{0.5**(1+{mjsw})}} f3s={{1-0.5*(1+{mjsw})}}
.model {name}__d D(Is={{ist}} N={n} Isw={{iswt}} Ns={n} Perim=1 Isr=0 Rs={{{rs_expr}}} Ikf={{{ik}*area}}
+ Cjo=0 Cjsw=0 BV={{xbv}} Ibv={{ist}} Nbv={n} Eg={eg} Xti={xti} Tnom={{temp}})
D0 N P {name}__d m={{m}}
C0 N P Q={{m*(if(x<db, vjb*czb*(1-(1-min(x,db)/vjb)**(1-{mj}))/(1-{mj}), czb*f1b+czb/f2b*(f3b*(x-db)+{mj}/(2*vjb)*(x*x-db*db)))
+ +if(x<ds, vjs*czs*(1-(1-min(x,ds)/vjs)**(1-{mjsw}))/(1-{mjsw}), czs*f1s+czs/f2s*(f3s*(x-ds)+{mjsw}/(2*vjs)*(x*x-ds*ds))))}}
.ends {name}
"""


def fmt(v: float) -> str:
    return repr(float(v))


def diode_models(deck: sp.Deck):
    return sorted((m for m in deck.models if m.mtype.lower() == "d" and m.subckt is None), key=lambda m: m.name)


def convert(deck: sp.Deck, log: dict | None = None, only: set[str] | None = None, suffix: str = "") -> str:
    """Wrapper subckts for the deck's diode models (optionally only `only`, renamed name+suffix)."""
    ev = Evaluator(deck.params, overrides={"mc_mm_switch": 0, "mc_pr_switch": 0})
    out = []
    for m in diode_models(deck):
        if only is not None and m.name not in only:
            continue
        p = {}
        try:
            for k, v in m.params:
                if k not in MAPPED | MUST_BE_ZERO | set(IGNORED):
                    raise SystemExit(f"{m.name}: diode parameter {k} not handled")
                p[k] = ev.eval(v) if not sp.is_number(v) else float(v)
        except ExprError as e:   # e.g. 20 V device diodes whose corner params the deck does not define
            if log is not None:
                log.setdefault("diodes skipped (parameters undefined in the PDK deck)", {})[m.name] = str(e)
            continue
        for k in MUST_BE_ZERO:
            if p.get(k, 0.0) != 0.0:
                raise SystemExit(f"{m.name}: {k}={p[k]} must be 0 for the LTspice mapping")
        for k, want in FIXED.items():
            if p.get(k) != want:
                raise SystemExit(f"{m.name}: {k}={p.get(k)} (mapping assumes {want})")
        if log is not None:
            for k in sorted(set(p) & set(IGNORED)):
                log.setdefault("diode params not needed", {}).setdefault(k, IGNORED[k])
        tref = p.get("tref", 27.0)
        vals = {k: fmt(p.get(k, d)) for k, d in
                (("js", 1e-14), ("jsw", 0.0), ("n", 1.0), ("rs", 0.0), ("cj", 0.0), ("pb", 1.0), ("mj", 0.5),
                 ("cjsw", 0.0), ("php", 1.0), ("mjsw", 0.33), ("bv", 1e99), ("ibv", 1e-3), ("ik", 0.0),
                 ("eg", 1.11), ("xti", 3.0), ("cta", 0.0), ("ctp", 0.0), ("tpb", 0.0), ("tphp", 0.0))}
        if p.get("ik", 0.0) == 0.0:
            vals["ik"] = "1e99"   # ngspice: ikf=0 means off
        rs_expr = f"if(area>0, {vals['rs']}/area, 0)" if p.get("rs", 0.0) > 0 else "0"
        out.append(WRAP.format(name=m.name + suffix, tref=fmt(tref), t0k=fmt(tref + 273.15), rs_expr=rs_expr, **vals))
    return "\n".join(out)


def write(decks: dict[str, sp.Deck], models_dir: Path, log: dict | None = None) -> list[Path]:
    paths = []
    for corner, deck in decks.items():
        p = models_dir / corner / "sky130_fd_pr__diodes.lib"
        p.parent.mkdir(parents=True, exist_ok=True)
        head = [f"* sky130A junction diodes for LTspice, corner {corner}.",
                "* Generated by tools/convert_diodes.py from the SkyWater sky130A PDK (Apache-2.0). Do not edit.",
                "* Use: X1 anode cathode <name> area=<um^2> pj=<um> [m=]   (perim= is accepted as alias of pj)", ""]
        p.write_text("\n".join(head) + convert(deck, log), encoding="ascii", newline="\n")
        paths.append(p)
    return paths


if __name__ == "__main__":
    from devices import CORNERS
    ds = {c: sp.load(sp.NGSPICE / "sky130.lib.spice", lib_section=c) for c in CORNERS}
    lg = {}
    for q in write(ds, sp.ROOT / "out" / "models", lg):
        print(q)
    print(lg)
