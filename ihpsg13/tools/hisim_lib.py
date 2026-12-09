"""Emit LTspice subcircuits that wrap a fitted HiSIM-HV (level 73) card like the PDK wraps PSP.

Card values may be numbers or LTspice expressions of the subckt parameters (l, w, ng ...), which
LTspice evaluates per instance inside the subckt's .model.
"""
from __future__ import annotations

from convert_psp import HEADER, WRAPPER_PARAMS
from psp_card import card as psp_card


def gate_resistance(device: str) -> str | None:
    """PSP's gate resistor for this PDK: interface term rint/(W*L) (rshg sheet term on HV devices)."""
    n, _, _ = psp_card(device)
    rint, rshg = n.get("rint", 0.0), n.get("rshg", 0.0)
    if rint == 0 and rshg == 0:
        return None
    terms = []
    if rint:
        terms.append(f"{rint!r}/(w*l)")
    if rshg:
        terms.append(f"RSHG_TERM")   # placeholder: HV sheet term is derived in hisim_hv (not used for LV)
    return "+".join(terms)


def fmt(v) -> str:
    return f"{{{v}}}" if isinstance(v, str) else repr(float(v))


def subckt(device: str, card: dict, model_name: str = "hsm") -> list[str]:
    pol = "nmos" if device.endswith("nmos") else "pmos"
    lines = [f".subckt {device} d g s b {HEADER}", *WRAPPER_PARAMS]
    rg = gate_resistance(device)
    gate = "g"
    if rg:
        lines.append(f"RG g gi {{{rg}}}")
        gate = "gi"
    lines.append(f"M1 d {gate} s b {model_name} l={{l}} w={{w}} nf={{ng}} as={{psp_as}} ad={{psp_ad}} "
                 f"ps={{psp_ps}} pd={{psp_pd}} m={{m}}")
    lines.append(f".model {model_name} {pol} level=73")
    lines += [f"+ {k}={fmt(v)}" for k, v in sorted(card.items())]
    lines.append(f".ends {device}")
    return lines


def interpolated_card(cards: dict[tuple[float, float], dict], log_names: set[str]) -> dict:
    """Card whose varying parameters are LTspice table() interpolations over the fitted grid.

    cards: {(l_um, wf_um): card}. Interpolation is linear in ln(l), then ln(w per finger); log-scaled
    parameters interpolate in ln(value). Outside the grid table() holds the end value."""
    import math
    ls = sorted({k[0] for k in cards})
    ws = sorted({k[1] for k in cards})
    first = cards[(ls[0], ws[0])]
    out = {}
    for name, v0 in first.items():
        vals = {k: c[name] for k, c in cards.items()}
        if all(v == v0 for v in vals.values()):
            out[name] = v0
            continue
        use_log = name in log_names and all(v > 0 for v in vals.values())
        rows = []
        for w in ws:
            pts = []
            for l in ls:
                v = vals[(l, w)]
                pts += [f"{math.log(l):.6g}", repr(math.log(v) if use_log else v)]
            rows.append(f"table(hsm_lx,{','.join(pts)})")
        expr = rows[0] if len(ws) == 1 else \
            "table(hsm_wx," + ",".join(f"{math.log(w):.6g},{r}" for w, r in zip(ws, rows)) + ")"
        out[name] = f"exp({expr})" if use_log else expr
    return out


def subckt_interp(device: str, cards: dict, log_names: set[str]) -> list[str]:
    card = interpolated_card(cards, log_names)
    lines = subckt(device, card)
    # geometry coordinates used by the tables: ln(L/um), ln(W per finger/um)
    i = lines.index(next(x for x in lines if x.startswith("RG ") or x.startswith("M1 ")))
    lines[i:i] = [".param hsm_lx={ln(l/1u)}", ".param hsm_wx={ln(psp_wf/1u)}"]
    return lines
