"""Port the GF180 10 V asymmetric drain networks and BSIM4 cores."""
from __future__ import annotations

import re

from convert_passives import Scope, parameter
from port_common import Log, brace, model, numeric, subckt_header, tc_factor, tokens
from spice_parse import Deck, split_assignments
from verify_nf_bins import model_bins, lt_bounds


def convert(deck: Deck, log: Log) -> str:
    lines = []
    bins = model_bins(deck)
    for name, body in deck.subckts.items():
        _, pins, headers = subckt_header(body[0].text)
        params = dict(item for line in body[1:] if line.text.lower().startswith(".param ")
                      for item in split_assignments(line.text[6:]))
        scope = Scope(deck, set(headers) | set(params))
        head = " ".join(f"{key}={parameter(scope.expr(value))}" for key, value in headers.items())
        lines.append(f".subckt {name} {' '.join(pins)} {head}")
        for key, value in params.items():
            lines.append(f".param {key}={parameter(scope.expr(value))}")
        core = f"{name}_core"
        region, = bins[core]
        bounded = lt_bounds([region])[region.name]
        p = numeric(deck.params, region.card, params)
        p["version"] = region.card.get("version")
        p.update({key: format(value, ".15g") for key, value in
                  zip(("lmin", "wmin", "lmax", "wmax"), (*bounded.low, *bounded.high), strict=True)})
        lines.extend(model(region.name, region.card.mtype, p))
        for row in body[1:]:
            if row.text.startswith("."):
                continue
            fields = tokens(row.text)
            element = fields[0]
            kind = element[0].lower()
            if kind == "m":
                kv = split_assignments(" ".join(fields[6:]))
                lines.append(" ".join(fields[:6]) + " " + " ".join(f"{key}={brace(scope.expr(value))}" for key, value in kv))
            elif kind in {"r", "c"}:
                kv = {key: scope.expr(value) for key, value in split_assignments(" ".join(fields[3:]))}
                expr = kv.pop(kind, None) or scope.expr(fields[3])
                if kind == "r":
                    mult = kv.pop("m", "1")
                    expr = f"({expr})/{mult}*" + tc_factor(kv.pop("tc1", "0"), kv.pop("tc2", "0"), "27", "0")
                    val = ("R=" if re.search(r"\bv\(", expr) else "") + brace(expr)
                else:
                    val = brace(expr)
                if kv:
                    raise ValueError(f"Unsupported LDMOS element: {row.text}")
                lines.append(" ".join([*fields[:3], val]))
            else:
                raise ValueError(f"Unsupported LDMOS topology: {row.text}")
        lines += [f".ends {name}", ""]
    log.add("Asymmetric 10 V MOS", "Both BSIM4.6 cores are baked at their own corner and the one-bin bounds include the ngspice 1 nm tolerance. The two drain-path resistance expressions and all four added capacitors are carried over. The drift path uses source W/nf; the MOS keeps native `nf` and total W.")
    log.add("Asymmetric 10 V MOS", "Temperature-dependent drift resistance is explicit. The voltage-dependent drain resistor is behavioral and noiseless.")
    return "\n".join(lines)
