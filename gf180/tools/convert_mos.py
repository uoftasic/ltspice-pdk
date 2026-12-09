"""GF180 normal MOS wrappers and bin cards for Windows LTspice."""
from __future__ import annotations

from port_common import Log, model, numeric, subckt_header
from spice_parse import Deck, is_number
from verify_nf_bins import lt_bounds, model_bins


ALIASES = {"nfet_05v0": "nfet_06v0", "pfet_05v0": "pfet_06v0"}
BOUND_KEYS = ("lmin", "wmin", "lmax", "wmax")
XSCHEM = {"nfet_03v3": ("0.28u", "0.22u"), "pfet_03v3": ("0.28u", "0.22u"),
          "nfet_06v0": ("0.70u", "0.30u"), "pfet_06v0": ("0.55u", "0.30u"),
          "nfet_06v0_nvt": ("1.80u", "0.80u"), "nfet_05v0": ("0.60u", "0.30u"),
          "pfet_05v0": ("0.50u", "0.30u")}


def cards(deck: Deck, log: Log) -> list[str]:
    lines = []
    for base, bins in model_bins(deck).items():
        adjusted = lt_bounds(bins)
        for region in bins:
            card = region.card
            values = numeric(deck.params, card)
            values["version"] = card.get("version")
            if values.get("rbodymod", 0) != 0:
                raise ValueError(f"{card.name}: rbodymod changed from verified value 0")
            for key, expression in card.params:
                if not is_number(expression):
                    log.add("MOS card expressions baked by corner", f"`{base}` `{key}`")
            bounded = adjusted[card.name]
            for key, before, after in zip(BOUND_KEYS, (*region.low, *region.high), (*bounded.low, *bounded.high), strict=True):
                values[key] = format(after, ".15g")
                if before != after:
                    log.add("MOS bin bounds adjusted for ngspice 47", f"`{card.name}` `{key}` {before:.9g} m → {after:.9g} m")
            lines += [*model(card.name, card.mtype, values), ""]
    return lines


GEOMETRY = {"ad": "floor((nf+1)/2)*w/nf*0.18u", "as": "floor((nf+2)/2)*w/nf*0.18u",
            "pd": "2*floor((nf+1)/2)*(w/nf+0.18u)", "ps": "2*floor((nf+2)/2)*(w/nf+0.18u)",
            "nrd": "0.18u/w", "nrs": "0.18u/w"}


def wrapper(deck: Deck, name: str) -> list[str]:
    _, pins, defaults = subckt_header(deck.subckts[name][0].text)
    head = " ".join(f"{key}={value}" for key, value in defaults.items())
    ins = f"M0 d g s b {ALIASES.get(name, name)} l={{l}} w={{w}} nf={{nf}} m={{m}}"
    extras = " ".join(f"{key}={{if({key}<0,{expression},{key})}}" for key, expression in GEOMETRY.items())
    return [f".subckt {name} {' '.join(pins)} {head} mult=1", ins, f"+ {extras}",
            "+ sa={sa} sb={sb} sd={sd}", f".ends {name}", ""]


def convert(deck: Deck, log: Log) -> str:
    result = cards(deck, log)
    for name in XSCHEM:
        result.extend(wrapper(deck, name))
    log.add("Core MOS wrappers", "Native `nf`, total width, and direct instance `m` are retained. `rbodymod=0` on all cards.")
    log.add("Core MOS wrappers", "Geometry defaults match the PDK. Negative junction/square values opt into the installed xschem 0.18 µm formulas.")
    log.add("Core MOS wrappers", "Mismatch instance terms `delvto=mis_vth*sw_stat_mismatch` and `mulu0=1-mis_k*sw_stat_mismatch` fold to their neutral values. `par` and compatibility `mult` have no nominal effect. Source `dtemp` is accepted by the wrapper and unused by its M element.")
    return "\n".join(result)
