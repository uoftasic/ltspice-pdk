"""Port GF180 resistors, embedded junctions, eFuse and MIM capacitors."""
from __future__ import annotations

import re

from convert_diodes import junction
from port_common import Log, NOMINAL, brace, fmt, lt_expr, subckt_header, tc_factor, tokens
from spice_expr import Evaluator
from spice_parse import Deck, split_assignments


R_MODELS = {"af", "kf", "noise", "rsh", "tc1", "tc2", "tnom"}
C_MODELS = {"cap", "cj", "tc1", "tc2", "tnom"}
DSS = {
    "nfet_03v3_dss": ("nfet_03v3", "nplus_u_m1"), "pfet_03v3_dss": ("pfet_03v3", "pplus_u_m1"),
    "nfet_06v0_dss": ("nfet_06v0", "nplus_u_m2"), "pfet_06v0_dss": ("pfet_06v0", "pplus_u_m2"),
}


class Scope:
    def __init__(self, deck: Deck, locals_: set[str]):
        self.env = Evaluator(deck.params, overrides=NOMINAL)
        self.globals = set(deck.params) | set(NOMINAL)
        self.locals = locals_

    def expr(self, text: str) -> str:
        def bake(match):
            key = match[0]
            if key in self.globals and key not in self.locals:
                return f"({fmt(self.env.value(key))})"
            return key
        return re.sub(r"\b[a-z_]\w*\b", bake, lt_expr(text))


def parameter(value: str) -> str:
    return value if re.fullmatch(r"[-+.0-9eE]+[a-zA-Z]*", value) else brace(value)


def device(deck: Deck, name: str, log: Log, private: bool = False, fullnoise: bool = False) -> list[str]:
    source = deck.subckts[name]
    _, pins, header = subckt_header(source[0].text)
    internal = f"gf180_internal_{name}" if private else name
    params = dict(item for line in source[1:] if line.text.lower().startswith(".param ")
                  for item in split_assignments(line.text[6:]))
    scope = Scope(deck, set(params) | set(header) | {"m"})
    jr = {card.name: card for card in deck.models if card.subckt == name and card.mtype == "d"}
    cards = {card.name: card for card in deck.models if card.subckt == name and card.mtype in {"r", "c"}}
    result = [line for key, card in jr.items() for line in junction(deck, card, f"gf180_internal_{name}_{key}", log)]
    public = {"r_length", "r_width", "c_length", "c_width", "s", "par", "dtemp", "pblow", "lr", "wr"}
    defaults = {}
    for key, value in header.items():
        if key in {"r_length", "r_width", "c_length", "c_width", "lr", "wr"}:
            defaults[key] = "1u"
        elif key in public:
            defaults[key] = parameter(scope.expr(value))
        else:
            params[key] = value
    result.append(f".subckt {internal} {' '.join(pins)} " + " ".join(f"{k}={v}" for k, v in defaults.items()) + " m=1")
    for key, value in params.items():
        if key not in {"c_vcr1", "c_vcr2"}:
            result.append(f".param {key}={parameter(scope.expr(value))}")
    for line in source[1:]:
        if line.text.startswith("."):
            continue
        fields = tokens(line.text)
        element, a, b = fields[:3]
        kind = element[0].lower()
        remainder = fields[3:]
        positionals = [item for item in remainder if not re.match(r"^[a-z_]\w*=", item, re.I)]
        kv = {k: scope.expr(v) for k, v in split_assignments(" ".join(remainder))}
        ref = positionals[0].lower() if positionals else ""
        if kind == "d":
            if set(kv) - {"area", "pj", "dtemp"} or ref not in jr:
                raise ValueError(f"Unsupported embedded diode {line.text}")
            device_name = f"gf180_internal_{name}_{ref}"
            extra = " ".join(f"{key}={parameter(value)}" for key, value in kv.items())
            result.append(f"X{element} {a} {b} {device_name} m={{m}} {extra}".rstrip())
            continue
        card = cards.get(ref)
        fields = {k: scope.expr(v) for k, v in card.params} if card else {}
        if kind not in {"r", "c"} or set(fields) - (R_MODELS if kind == "r" else C_MODELS):
            raise ValueError(f"Unsupported passive {name}: {line.text}")
        if set(kv) - {"w", "l", "r", "c", "tc1", "tc2", "dtemp"}:
            raise ValueError(f"Unsupported instance parameters {name}: {line.text}")
        explicit = kv.get(kind) or (scope.expr(positionals[0]) if positionals and not card else None)
        if kind == "r":
            value = explicit or f"({fields['rsh']})*({kv['l']})/({kv['w']})"
            factor = tc_factor(kv.get("tc1", fields.get("tc1", "0")), kv.get("tc2", fields.get("tc2", "0")),
                               fields.get("tnom", "27"), kv.get("dtemp", "0"))
            controlled = bool(re.search(r"\b[vi]\s*\(", value))
            expression = f"({value})*{factor}/m"
            result.append(f"{element} {a} {b} " + ("R=" if controlled else "") + brace(expression))
            if controlled:
                log.add("Passive noise", f"`{name}` `{element}` uses the source voltage-dependent resistance expression. The behavioral LTspice element is noiseless.")
                if fullnoise:
                    if re.search(r"\bi\s*\(", expression):
                        raise ValueError(f"No current-dependent resistor noise translation for {name}/{element}")
                    value_at_zero = re.sub(r"\bv\s*\([^()]+\)", "0", expression)
                    tag = f"noise_{element}"
                    result += [f"R{tag} {tag} 0 {brace(value_at_zero)}", f"V{tag} {tag} 0 0", f"F{tag} {a} {b} V{tag} 1"]
            if card and set(fields) & {"af", "kf", "noise"}:
                log.add("Passive noise", f"`{name}` `{card.name}` `af`, `kf`, `noise` are omitted. No resistor flicker-noise source is synthesized.")
        else:
            value = explicit or fields.get("cap") or f"({fields['cj']})*({kv['l']})*({kv['w']})"
            factor = tc_factor(fields.get("tc1", "0"), fields.get("tc2", "0"),
                               fields.get("tnom", "27"), kv.get("dtemp", "0"))
            result.append(f"{element} {a} {b} " + brace(f"m*({value})*{factor}"))
    result += [f".ends {internal}", ""]
    return result


def dss(deck: Deck, name: str, core: str, access: str, log: Log) -> list[str]:
    _, pins, params = subckt_header(deck.subckts[name][0].text)
    head = " ".join(f"{key}={value}" for key, value in params.items())
    stress = "sa={sa} sb={sb} sd={sd}" if "03v3" in name else "sa=0 sb=0 sd=0"
    from convert_mos import GEOMETRY
    geom = " ".join(f"{key}={{if({key}<0,{expr},{key})}}" for key, expr in GEOMETRY.items())
    log.add("DSS wrappers", f"`{name}` preserves the two access resistors and their body junctions. A zero access length is replaced with the source's 1e-15 m value. Regular core MOS default junction and multiplicity handling is reused.")
    return [f".subckt {name} {' '.join(pins)} {head}",
            f"Xdr d d1 b gf180_internal_{access} wr={{w}} lr={{if(d_sab==0,1e-15,d_sab)}}",
            f"Xsr s s1 b gf180_internal_{access} wr={{w}} lr={{if(s_sab==0,1e-15,s_sab)}}",
            f"Xcore d1 g s1 b {core} l={{l}} w={{w}} nf={{nf}} m={{m}} {stress}",
            f"+ {geom}", f".ends {name}", ""]


def convert(deck: Deck, core: Deck, log: Log, *, fullnoise: bool = False, include_dss: bool = True) -> str:
    log.add("Passives", "R and C card geometry, contacts, temperature factors and junctions are expanded as expressions. SI `r_length/r_width` and `c_length/c_width` are retained and get 1 µm convenience defaults; dimensions should normally be supplied.")
    log.add("Passives", "Unused `c_vcr1/c_vcr2` assignments are omitted. The active MIM elements use fixed capacitance with temperature coefficients. Legacy `cap_mim_*ff` sections and the supplied stack-specific models are included.")
    log.add("Passives", "`temper` is mapped to `temp` with source `dtemp` where used. Resistor multiplicity scales resistance inversely and capacitor multiplicity scales capacitance directly.")
    result = []
    for name in deck.subckts:
        result.extend(device(deck, name, log, fullnoise=fullnoise))
    if include_dss:
        for name, (base, access) in DSS.items():
            result.extend(device(core, access, log, private=True))
            result.extend(dss(core, name, base, access, log))
        log.add("DSS wrappers", "The core receives `m`; the two access resistance values remain unchanged with `m`, as measured in the original wrapper.")
    if fullnoise:
        log.add("Passive noise", "The opt-in full-noise library mirrors thermal noise from a shorted resistor at each behavioral resistor's 0 V value. The loop has zero DC bias. DSS access and LDMOS drift noise retain their original treatment.")
    return "\n".join(result)
