"""Package the two GF180D foundry logic decks and generate explicit-supply LTspice symbols."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from spice_parse import PDK, ROOT


LIBRARIES = tuple(f"gf180mcu_fd_sc_mcu{tracks}t5v0" for tracks in (7, 9))
SKY = ROOT.parent / "sky130-ltspice/out/symbols/sky130_fd_sc_hd"
SUPPLY = {"VPWR": "VDD", "VPB": "VNW", "VGND": "VSS", "VNB": "VPW"}
OUTPUTS = {"Z", "ZN", "Q", "CO"}


def role_map(family: str):
    if family in {"inv", "buf", "clkbuf", "clkinv"}:
        output = {"Y": "ZN"} if "inv" in family else {"X": "Z"}
        return family, {"A": "I", **output}
    if re.fullmatch(r"(?:and|or|nand|nor|xor|xnor)[234]", family):
        roles = dict(zip("ABCD", (f"A{i+1}" for i in range(int(family[-1])))))
        output = {"Y": "ZN"} if family.startswith(("nand", "nor", "xnor")) else {"X": "Z"}
        return family, {**roles, **output}
    if m := re.fullmatch(r"(ao|oa)i(\d+)", family):
        a, b = m[1]
        groups = dict(zip("ABC", map(int, m[2])))
        roles = {f"{letter}1": letter for letter, size in groups.items() if size == 1}
        return f"{a}{m[2]}{b}i", {**roles, "Y": "ZN"}
    if family in {"mux2", "mux4"}:
        return family, {**{f"A{i}": f"I{i}" for i in range(int(family[-1]))}, "X": "Z"}
    sequential = {"dffq": "dfxtp", "dffrnq": "dfrtp", "dffnrnq": "dfrtn", "dffsnq": "dfstp",
                  "sdffq": "sdfxtp", "sdffrnq": "sdfrtp", "sdffsnq": "sdfstp",
                  "latq": "dlxtp", "latrnq": "dlrtp"}
    if family in sequential:
        return sequential[family], {"RESET_B": "RN", "SET_B": "SETN", "CLK_N": "CLKN",
                                     "SCD": "SI", "SCE": "SE", "GATE": "E"}
    if family in {"addf", "addh"}:
        return ("fah" if family == "addf" else "ha"), {"COUT": "CO", "SUM": "S"}
    return None


def artwork(path: Path, roles: dict, pins: tuple) -> list[str] | None:
    old = path.read_text(encoding="ascii").splitlines()
    slots = {roles.get(old[i + 1].split()[-1], old[i + 1].split()[-1]): line
             for i, line in enumerate(old) if line.startswith("PIN ")}
    if set(slots) != set(pins) or len(slots) != len(pins):
        return None
    result = []
    for line in old:
        if line.startswith(("PIN ", "PINATTR ", "SYMATTR ")):
            continue
        if line.startswith("TEXT "):
            a, label = line.rsplit(" ", 1)
            line = f"{a} {roles.get(label, label)}"
        result.append(line)
    for order, pin in enumerate(pins, 1):
        result += [slots[pin], f"PINATTR PinName {pin}", f"PINATTR SpiceOrder {order}"]
    return result


def box(pins, family):
    output_roles = OUTPUTS | ({"S"} if family in {"addf", "addh"} else set())
    inputs = [p for p in pins if p not in output_roles and p not in SUPPLY.values()]
    outputs = [p for p in pins if p in output_roles]
    height = 32 * (1 + max(len(inputs), len(outputs), 1))
    width = 144
    lines = ["Version 4", "SymbolType CELL", f"RECTANGLE Normal 0 0 {width} {height}",
             "WINDOW 0 144 -16 Left 1", f"WINDOW 3 0 {height+32} Left 1"]
    coords = {}
    for ports, x, inner, tx, justification in ((inputs, -16, 0, 8, "Left"), (outputs, width+16, width, width-8, "Right")):
        for i, pin in enumerate(ports, 1):
            y = i * 32
            coords[pin] = (x, y)
            lines += [f"LINE Normal {x} {y} {inner} {y}", f"TEXT {tx} {y} {justification} 1 {pin}"]
    for pin, x, y, edge in (("VDD", 48, -16, 0), ("VNW", 96, -16, 0),
                             ("VSS", 48, height+16, height), ("VPW", 96, height+16, height)):
        if pin in pins:
            coords[pin] = (x, y)
            lines += [f"LINE Normal {x} {y} {x} {edge}", f"TEXT {x} {y+(-8 if y<0 else 8)} Center 0 {pin}"]
    for i, pin in enumerate(pins, 1):
        x, y = coords[pin]
        lines += [f"PIN {x} {y} NONE 0", f"PINATTR PinName {pin}", f"PINATTR SpiceOrder {i}"]
    return lines


def build(pdk: Path, sky: Path, out: Path) -> dict:
    manifest = {"sources": {}, "drawings": {}, "outputs": {}, "cells": {}}

    def write(path, lines):
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
        manifest["outputs"][path] = hashlib.sha256(target.read_bytes()).hexdigest()

    for library in LIBRARIES:
        source = Path(f"libs.ref/{library}/spice/{library}.spice")
        data = (pdk / source).read_bytes()
        manifest["sources"][source.as_posix()] = hashlib.sha256(data).hexdigest()
        contents, cells = [], {}
        for line in data.decode("ascii").splitlines():
            fields = line.split()
            if fields and fields[0].lower() == ".subckt":
                name, *pins = fields[1:]
                if name in cells or not name.startswith(library + "__") or not {"VDD", "VSS"} <= set(pins):
                    raise ValueError(f"Unexpected cell header {line}")
                cells[name] = tuple(pins)
            if fields and fields[0][0].lower() == "d":
                if fields[3].lower() not in {"diode_nd2ps_06v0", "diode_pd2nw_06v0"}:
                    raise ValueError(f"Unmapped diode {line}")
                line = "X" + line.lstrip()
            contents.append(line)
        write(f"stdcells/{library}.lib", contents)
        for name, pins in cells.items():
            family = re.sub(r"_(?:x?\d+)$", "", name.split("__", 1)[1])
            mapping = role_map(family)
            symbol = None
            drawing = None
            if mapping:
                template, roles = mapping
                candidate = sky / f"sky130_fd_sc_hd__{template}.asy"
                if candidate.is_file():
                    symbol = artwork(candidate, {**SUPPLY, **roles}, pins)
                    if symbol is not None:
                        drawing = candidate.name
                        manifest["drawings"][drawing] = hashlib.sha256(candidate.read_bytes()).hexdigest()
            if symbol is None:
                symbol = box(pins, family)
            symbol += [f"SYMATTR Value {name}", "SYMATTR Prefix X",
                       f"SYMATTR Description GF180D 5 V {family}. Include stdcells/{library}.lib"]
            write(f"symbols/{library}/{name}.asy", symbol)
            manifest["cells"][name] = {"pins": list(pins), "drawing": drawing}
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdk", type=Path, default=PDK)
    parser.add_argument("--sky-symbols", type=Path, default=SKY)
    parser.add_argument("--out", type=Path, default=ROOT / "out")
    args = parser.parse_args()
    manifest = build(args.pdk, args.sky_symbols, args.out)
    path = args.out / "stdcells/MANIFEST.json"
    path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="ascii", newline="\n")
    print(f"{len(manifest['cells'])} cells, {sum(bool(c['drawing']) for c in manifest['cells'].values())} reused drawings")


if __name__ == "__main__":
    main()
