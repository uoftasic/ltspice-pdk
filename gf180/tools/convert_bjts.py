"""GF180 vertical bipolar devices with explicit ngspice temperature coefficients."""
from __future__ import annotations

from bjt_fit import nkf_fit
from port_common import Log, fmt, model, numeric, subckt_header
from spice_parse import Deck, split_assignments


TEMPERED = {key: (f"t{key}1", f"t{key}2") for key in
            ("bf", "br", "nf", "nr", "ne", "nc", "ikf", "ikr", "rb", "re", "rc", "vaf", "var", "tf", "tr")}
TEMPERED["rbm"] = ("trm1", "trm2")
COEFFS = {key for pair in TEMPERED.values() for key in pair}
CAP_TEMP = {"cje": "cte", "cjc": "ctc", "cjs": "cts", "vje": "tvje", "vjc": "tvjc", "vjs": "tvjs"}
SELECTORS = {"level", "subs", "tlev", "tlevc", "tref", "tnom", "nkf"}


def translate(deck: Deck, name: str, log: Log, fit: bool = True) -> list[str]:
    source = deck.subckts[name]
    _, pins, defaults = subckt_header(source[0].text)
    if set(defaults) != {"par", "dtemp"}:
        raise ValueError(f"Unexpected BJT declaration for {name}")
    scope = {**defaults, **dict(item for line in source[1:] if line.text.lower().startswith(".param ")
                                 for item in split_assignments(line.text[6:]))}
    card, = [card for card in deck.models if card.subckt == name]
    p = numeric(deck.params, card, scope)
    if p.get("level", 1) != 1 or p.get("subs", 1) != 1 or p.get("tlev", 0) != 0 or p.get("tlevc", 0) not in (0, 1):
        raise ValueError(f"Unexpected BJT selector on {name}")
    tnom = p.get("tref", p.get("tnom", 27))
    ratio = f"(tk/{fmt(tnom + 273.15)})"
    vals = {key: value for key, value in p.items() if key not in SELECTORS | COEFFS | set(CAP_TEMP.values())}
    lines = [f".subckt {name} {' '.join(pins)} par=1 dtemp=0 m=1",
             f".param tj={{temp+dtemp}} tk={{tj+273.15}} dt={{tj-({fmt(tnom)})}} btr={{{ratio}}}",
             f".param faclog={{{fmt(p.get('eg', 1.11))}*(btr-1)/(8.617333262145e-5*tk)+{fmt(p.get('xti', 3))}*ln(btr)}}",
             f".param bfactor={{btr**{fmt(p.get('xtb', 0))}}}"]
    for key, pair in TEMPERED.items():
        first, second = (p.get(item, 0) for item in pair)
        if key in vals and (first or second):
            vals[key] = f"{{{fmt(vals[key])}*(1+({fmt(first)})*dt+({fmt(second)})*dt**2)}}"
            log.add("BJT temperature coefficients", f"`{name}` `{pair[0]}/{pair[1]}` applied to `{key}`")
        elif key in {"bf", "br"} and key in vals and not any(item in p for item in pair):
            vals[key] = f"{{{fmt(vals[key])}*bfactor}}"
    for key in ("is", "iss", "ise", "isc"):
        if key in p:
            exponent = "faclog" if key in {"is", "iss"} else f"faclog/({fmt(p.get('ne' if key=='ise' else 'nc', 1))})"
            suffix = "/bfactor" if key in {"ise", "isc"} else ""
            vals[key] = f"{{{fmt(p[key])}*exp({exponent}){suffix}}}"
    if p.get("tlevc") == 1:
        for cap in ("cje", "cjc", "cjs"):
            potential = "v" + cap[1:]
            if cap in vals:
                vals[cap] = f"{{{fmt(p[cap])}*(1+({fmt(p.get(CAP_TEMP[cap], 0))})*dt)}}"
            if potential in vals:
                vals[potential] = f"{{{fmt(p[potential])}-({fmt(p.get(CAP_TEMP[potential], 0))})*dt}}"
        log.add("BJT temperature coefficients", f"`{name}` uses linear `tlevc=1` area capacitance and potential shifts.")
    else:
        lines += [".func bbpf(t) {1.16-7.02e-4*t*t/(t+1108)-1.1150877*t/300.15-3*8.617333262145e-5*t*ln(t/300.15)}",
                  f".param bt0={fmt(tnom + 273.15)}"]
        for suffix in ("je", "jc", "js"):
            cap, potential, grading = "c" + suffix, "v" + suffix, "m" + suffix
            if cap not in vals or potential not in vals:
                continue
            orig = fmt(p[potential])
            g = fmt(p.get(grading, 0.33))
            ref, shifted = "bo" + suffix, "bp" + suffix
            lines.append(f".param {ref}={{({orig}-bbpf(bt0))/(bt0/300.15)}} {shifted}={{tk/300.15*{ref}+bbpf(tk)}}")
            vals[potential] = f"{{{shifted}}}"
            vals[cap] = (f"{{{fmt(p[cap])}*(1+{g}*(4e-4*(tk-300.15)-({shifted}-{ref})/{ref}))"
                         f"/(1+{g}*(4e-4*(bt0-300.15)-({orig}-{ref})/{ref}))}}")
    coeffs = nkf_fit(p, tnom) if fit else None
    if coeffs:
        a, b, c = map(fmt, coeffs)
        lines.append(f".param nkfit={{{a}+({b})*dt+({c})*dt**2}}")
        for key in ("ikf", "ikr"):
            if p.get(key, 0):
                inner = str(vals[key]).strip("{}")
                vals[key] = f"{{({inner})/nkfit}}"
        log.add("BJT high-injection fit", f"`{name}` `nkf={p['nkf']}` → divide `ikf/ikr` by `{a} + ({b})*dt + ({c})*dt^2`. Fit range 1 µA–1 mA at −40…125 °C.")
    for key in ("ibe", "ibc"):
        if key in vals and not vals[key]:
            del vals[key]
            log.add("BJT model defaults", f"`{name}` zero `{key}` falls back to `is` in ngspice.")
    vals.update(tnom="{tj}", xti=0, xtb=0)
    lines += [*model(name, card.mtype, vals), f"Q0 {' '.join(pins)} {name} m={{m}} temp={{tj}}", f".ends {name}", ""]
    return lines


def convert(deck: Deck, log: Log, fit: bool = True) -> str:
    log.add("BJT model defaults", "All layouts use vertical level-1 Gummel–Poon models. The temperature and `tlevc` selectors are replaced by per-device expressions; `par` has no effect with mismatch off.")
    if not fit:
        log.add("BJT high-injection fit", "The no-refit diagnostic build uses LTspice's native exponent 0.5 and retains the source `ikf/ikr` values.")
    return "\n".join(line for name in deck.subckts for line in translate(deck, name, log, fit))
