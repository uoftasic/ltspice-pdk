"""Integrate the GF180 MOS-cap differential C(V) to an LTspice charge law."""
from __future__ import annotations

from port_common import Log, fmt
from spice_expr import Evaluator
from spice_parse import Deck, split_assignments


def convert(deck: Deck, log: Log) -> str:
    result = []
    for name, body in deck.subckts.items():
        local = dict(item for line in body[1:] if line.text.lower().startswith(".param ")
                     for item in split_assignments(line.text[6:]))
        env = Evaluator({**deck.params, **local})
        a, b, k, center = (fmt(env.value(f"cvar{key}")) for key in range(1, 5))
        mult = fmt(env.value(f"{name}_corner"))
        result += [f".subckt {name} 1 2 c_length=1u c_width=1u dtemp=0 m=1",
                   ".func logcosh(z) {abs(z)+ln(1+exp(-2*abs(z)))}",
                   f"Cmos 1 2 Q={{m*{mult}*c_length*c_width*(({a})*x+({b})/({k})*"
                   f"(logcosh(({k})*x+({center}))-logcosh({center})))}}", f".ends {name}", ""]
    log.add("MOS capacitors", "The eight behavioral `C=` laws are differential capacitances, as verified by a 1 MHz reference at the C–V transition. LTspice `Q=` uses their analytic integral. The stable log-cosh expression preserves the tanh transition; source `dtemp` has no active coefficient.")
    log.add("MOS capacitors", "LTspice `m` scales charge. The reference decks use explicit parallel copies because ngspice 47 fails to parse its expanded behavioral capacitor when this parameter is passed explicitly.")
    return "\n".join(result)
