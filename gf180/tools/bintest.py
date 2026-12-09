"""Adapt the sky130 bin feasibility check to GF180's real 3.3 V bin table."""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

from simulators import CONTAINER, CONTAINER_MODELS, CONTAINER_NGSPICE, LTSPICE, docker_exec, run_lt
from spice_expr import Evaluator
from spice_parse import NGSPICE, ROOT, Deck, ModelCard, is_number, load


OUT = ROOT / "out" / "probe"
CASES = {
    "below_edge": (9.999e-6, 1),
    "on_edge": (10e-6, 1),
    "nudged_edge": (10e-6 * (1 + 1e-9), 1),
    "above_edge": (10.001e-6, 1),
    "total_nf1": (12e-6, 1),
    "total_nf4": (12e-6, 4),
    "finger_nf1": (3e-6, 1),
}
LENGTH = 0.30e-6


def baked_card(card: ModelCard, env: Evaluator, name: str, bounded: bool, tag: float) -> str:
    lines = [f".model {name} {card.mtype}"]
    for key, raw in card.params:
        if not bounded and key in ("lmin", "lmax", "wmin", "wmax"):
            continue
        value = raw if is_number(raw) else f"{env.eval(raw):.16g}"
        if key == "vth0":
            # Mark the two bins so identical currents at an exact edge are distinguishable.
            value = f"{env.eval(raw) + tag:.16g}"
        lines.append(f"+ {key}={value}")
    return "\n".join(lines)


def check_lt(exe: Path, deck: Deck, directory: Path) -> dict:
    env = Evaluator(deck.params)
    cards = [next(card for card in deck.models if card.name == name)
             for name in ("nfet_03v3.8", "nfet_03v3.12")]
    lines = ["* GF180 LTspice width selection with two adjacent real PDK bins", "VD d 0 0.1", "VG g 0 1.5"]
    lines.extend(baked_card(card, env, card.name, True, i * 0.05) for i, card in enumerate(cards))
    lines.extend(baked_card(card, env, f"fixed_{i}", False, i * 0.05) for i, card in enumerate(cards))
    for case, (width, fingers) in CASES.items():
        for name, model in (("auto", "nfet_03v3"), ("ref0", "fixed_0"), ("ref1", "fixed_1")):
            tag = f"{name}_{case}"
            lines += [f"V{tag} d d_{tag} 0", f"M{tag} d_{tag} g 0 0 {model} w={width:.12g} l={LENGTH:.12g} nf={fingers}",
                      f".meas op i_{tag} find I(V{tag})"]
    path = directory / "bin_lt.net"
    path.write_text("\n".join([*lines, ".op", ".end", ""]), encoding="ascii", newline="\n")
    status, log = run_lt(exe, path)
    currents = {name.lower(): float(value) for name, value in
                re.findall(r"^i_(\w+):\s*i\(\w+\)\s*=\s*([-+0-9.eE]+)", log, re.I | re.M)}
    if status or len(currents) != 3 * len(CASES):
        raise RuntimeError(f"LTspice bin measurements incomplete; see {path.with_suffix('.log')}")
    selected = {}
    for case in CASES:
        auto = currents[f"auto_{case}"]
        matching = [card.name for i, card in enumerate(cards)
                    if math.isclose(auto, currents[f"ref{i}_{case}"], rel_tol=1e-8)]
        if len(matching) != 1:
            raise ValueError(f"Expected one matching reference bin for {case}: {matching}")
        selected[case] = matching[0]
    return {"selected": selected, "current_a": currents}


def check_ng(container: str, directory: Path) -> dict:
    typical = f"{CONTAINER_MODELS}/sm141064.ngspice"
    lines = ["* GF180 ngspice width selection using the original PDK", f".include {CONTAINER_MODELS}/design.ngspice",
             f".lib {typical} typical", "Vd d 0 0.1", "Vg g 0 1.5"]
    for case, (width, fingers) in CASES.items():
        lines.append(f"X{case} d g 0 0 nfet_03v3 w={width:.12g} l={LENGTH:.12g} nf={fingers}")
    lines += [".control", "op", "show " + " ".join(f"m.x{case}.m0" for case in CASES), "quit", ".endc", ".end", ""]
    source = "\n".join(lines)
    (directory / "bin_ng.cir").write_text(source, encoding="ascii", newline="\n")
    log = docker_exec(container, CONTAINER_NGSPICE, "-n", "-b", stdin=source)
    case_by_inst = {f"m.x{case}.m0": case for case in CASES}
    selected = {}
    for devices, models in re.findall(r"^\s*device +([^\n]+)\n\s*model +([^\n]+)", log, re.M):
        for device, model in zip(devices.split(), models.split(), strict=True):
            selected[case_by_inst[device]] = model
    if set(selected) != CASES.keys() or re.search(r"^\s*(?:fatal|error)\b", log, re.I | re.M):
        raise RuntimeError(f"ngspice bin measurements incomplete:\n{log}")
    return {"selected": selected}


def run(exe: Path, container: str, deck: Deck, directory: Path) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    return {"length_m": LENGTH, "cases": CASES, "ngspice": check_ng(container, directory),
            "ltspice": check_lt(exe, deck, directory)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ltspice", type=Path, default=LTSPICE)
    parser.add_argument("--container", default=CONTAINER)
    args = parser.parse_args()
    deck = load(NGSPICE / "sm141064.ngspice", load(NGSPICE / "design.ngspice"), "typical")
    result = run(args.ltspice, args.container, deck, OUT)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
