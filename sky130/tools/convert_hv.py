"""sky130A high-voltage composite MOSFETs (g5v0d16v0, 20v0 family) -> LTspice subcircuits, per corner.

SHELVED (2026-12-08): built only with `convert.py --hv`; not validated against ngspice yet
(tools/validate_hv.py; the PDK subckts need explicit ad/pd in ngspice, see that script).

Called from convert.py; writes out/models/<corner>/sky130_fd_pr__hv.lib (included by every corner
section of sky130_ltspice.lib).

These PDK devices are subcircuits, not plain binned models: a core MOSFET plus a drain drift
resistor (constant + tc for g5v0d16v0; a node-voltage dependent behavioural resistor for 20v0)
and drain/source junction diodes. They are translated element by element, the same way as the
passives (tools/convert_passives.py), with these additions:
  * corner parameters the subcircuit uses are evaluated per corner and written as local .params
    at the top of the subckt (so nothing clashes between devices or with the passives library);
    those that depend on temper stay expressions (temper -> temp)
  * M elements: instance l w ad as pd ps sa sb sd are scaled from the PDK's .option scale=1u
    (um, um^2) to metres; nrd nrs delvto m are passed through
  * .model cards inside a subckt (the 20v0 core models) are baked to numbers per corner with the
    MOSFET converter's rules (mismatch off) and kept inside the subckt, under their PDK names
  * the g5v0d16v0 cores (sky130_fd_pr__[np]fet_g5v0d16v0__base) are binned devices of
    tools/devices.py (wrapper + cards from convert.py); the composite calls them by PDK name
  * D elements -> the diode wrapper subckts of sky130_fd_pr__diodes.lib (same corner), by PDK name
  * m: the PDK subckts declare m themselves and apply it explicitly to their elements (ngspice:
    "m=xx on .subckt line will override multiplier m hierarchy"); reproduced as written
Deterministic; never writes to ./pdk.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402
import convert_passives as cp  # noqa: E402

TARGETS = [
    "sky130_fd_pr__nfet_g5v0d16v0", "sky130_fd_pr__pfet_g5v0d16v0",
    "sky130_fd_pr__nfet_20v0", "sky130_fd_pr__nfet_20v0_nvt", "sky130_fd_pr__nfet_20v0_zvt",
    "sky130_fd_pr__nfet_20v0_iso", "sky130_fd_pr__nfet_20v0_reverse_iso", "sky130_fd_pr__pfet_20v0",
]
M_SCALE = {"l": "1u", "w": "1u", "ad": "1p", "as": "1p", "pd": "1u", "ps": "1u", "sa": "1u", "sb": "1u", "sd": "1u"}
M_PASS = {"nrd", "nrs", "delvto", "m", "nf"}


def mos_inst(toks, log) -> str:
    name, d, g, s, b, model, rest = toks[0], toks[1], toks[2], toks[3], toks[4], toks[5], toks[6:]
    out = [f"M{name[1:]}" if name[0] in "mM" else name, d, g, s, b, model]
    for t in rest:
        k, v = cp.split_kv(t)
        if not k:
            raise ValueError(f"{name}: positional MOSFET parameter {t}")
        e = cp.tr(v)
        if k in M_SCALE:
            out.append(f"{k}={{({e})*{M_SCALE[k]}}}")
        elif k in M_PASS:
            out.append(f"{k}={cp.brace(e)}")
        else:
            raise ValueError(f"{name}: MOSFET instance parameter {k} not handled")
    log["hv: MOSFET instances (scale=1u -> metres)"]["count"] += 1
    return " ".join(out)


def diode_inst(toks, log) -> str:
    name, a, k, model, rest = toks[0], toks[1], toks[2], toks[3], toks[4:]
    args = []
    for t in rest:
        kk, v = cp.split_kv(t)
        if kk not in ("area", "pj", "m"):
            raise ValueError(f"{name}: diode instance parameter {t} not handled")
        args.append(f"{kk}={cp.brace(cp.tr(v))}")
    log["hv: diodes (wrapper subckts of sky130_fd_pr__diodes.lib)"][model.lower()] += 1
    return f"X{name} {a} {k} {model.lower()} " + " ".join(args)


def bake_model(m: sp.ModelCard, deck: sp.Deck, local: dict, unsup: dict, mlog: dict) -> list[str]:
    """Bake a core card with the deck's corner params plus the subckt's own .params."""
    import convert as cv   # late import: convert imports this module
    from spice_expr import Evaluator

    def env(l, w, mult):
        return Evaluator({**deck.params, **local}, overrides={"mc_mm_switch": 0, "mc_pr_switch": 0,
                                                              "l": l, "w": w, "mult": mult, "nf": 1})
    env, env2 = env(1.0, 1.0, 1.0), env(0.37, 2.9, 3.0)
    params = cv.convert_card(m, env, env2, unsup, mlog)
    lines = [f".model {m.name} {m.mtype.lower()}"]
    for i in range(0, len(params), 6):
        lines.append("+ " + " ".join(params[i:i + 6]))
    return lines


def translate(deck: sp.Deck, name: str, ctx: cp.Ctx, unsup: dict, mlog: dict) -> tuple[str, list[str]]:
    lines = deck.subckts[name]
    head = cp.tokens(lines[0].text)
    pins, params, local = [], [], set()
    for t in head[2:]:
        k, v = cp.split_kv(t)
        if k:
            params.append(f"{k}={cp.tr(v)}")
            local.add(k)
        else:
            pins.append(t)
    body, refs, models = [], set(), []
    lparams = {}
    for ll in lines[1:]:
        t, low = ll.text, ll.text.lower()
        if low.startswith(".param"):
            for k, v in sp.split_assignments(t[6:]):
                e = cp.tr(v)
                body.append(f".param {k}={cp.brace(e)}")
                refs |= cp.idents(e)
                local.add(k)
                lparams[k] = v
            continue
        if low.startswith(".model"):
            continue
        toks = cp.tokens(t)
        c = low[0]
        if c == "m":
            line = mos_inst(toks, ctx.log)
        elif c == "r":
            line = cp.resistor(ctx, name, local, toks)
        elif c == "d":
            line = diode_inst(toks, ctx.log)
        elif c == "x":
            line = cp.subinst(ctx, toks)
        else:
            raise ValueError(f"{name}: element {t[:40]} not supported")
        body.append(line)
        for e in re.findall(r"\{(.*?)\}(?=\s|$)", line):
            refs |= cp.idents(e)
        for tok in line.split()[1:]:          # bare identifiers passed as X params (k=v without braces)
            if "=" in tok and not tok.split("=", 1)[1].startswith("{"):
                refs |= cp.idents(tok.split("=", 1)[1])
    for m in deck.models:                     # core model cards defined inside this subckt
        if m.subckt == name:
            models += bake_model(m, deck, lparams, unsup, mlog)
    for p in params:
        refs |= cp.idents(p.split("=", 1)[1])
    pins_set = {p.lower() for p in pins}
    globals_ = sorted(r for r in refs if r not in local and r not in pins_set and r not in ("temp", "m"))
    gvals = cp.resolve_globals(deck, set(globals_))
    gl = [f".param {k}={v}" for k, v in gvals.items()]
    hdr = f".subckt {name} {' '.join(pins)} {' '.join(params)}".rstrip()
    text = "\n".join([hdr, *(["* corner parameters (this corner)"] + gl if gl else []), *models, *body, f".ends {name}"])
    return text, sorted(gvals)


def convert(deck: sp.Deck, unsup: dict, log: dict) -> str:
    ctx = cp.Ctx(deck)
    mlog = {"dropped": {}, "translated": {}, "baked": {}}
    from collections import Counter
    mlog = {k: Counter() for k in mlog}
    parts = []
    for n in TARGETS:
        if n not in deck.subckts:
            raise SystemExit(f"{n} not in the PDK deck")
        t, _ = translate(deck, n, ctx, unsup, mlog)
        parts.append(t)
    for k, c in ctx.log.items():
        for n, v in c.items():
            log.setdefault(k, {})[n] = str(v)
    for (k, why), n in mlog["dropped"].items():
        log.setdefault("hv: core model params dropped (unsupported by LTspice)", {})[k] = why
    for k, n in mlog["baked"].items():
        log.setdefault("hv: core model expressions baked", {})[k] = f"{n} cards"
    return "\n\n".join(parts)


def write(decks: dict[str, sp.Deck], models_dir: Path, unsup: dict, log: dict) -> list[Path]:
    paths = []
    for corner, deck in decks.items():
        p = models_dir / corner / "sky130_fd_pr__hv.lib"
        p.parent.mkdir(parents=True, exist_ok=True)
        head = [f"* sky130A high-voltage composite MOSFETs for LTspice, corner {corner}.",
                "* Generated by tools/convert_hv.py from the SkyWater sky130A PDK (Apache-2.0). Do not edit.",
                "* Instance l, w as in the PDK subckt (microns, scale=1u convention). Pins d g s b [sub].", ""]
        p.write_text("\n".join(head) + convert(deck, unsup, log) + "\n", encoding="ascii", newline="\n")
        paths.append(p)
    return paths
