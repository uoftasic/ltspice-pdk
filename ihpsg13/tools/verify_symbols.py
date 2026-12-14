"""Verify packaged IHP symbols using LTspice's schematic netlister."""

import re
import subprocess
from zipfile import ZipFile

from build_symbols import inventory
from build_stdcells import cells
from common import OUT, ROOT, write
from sim import LTSPICE

PACKAGE = ROOT.parent / "downloads/ihpsg13.zip"
WORK = OUT / ".build" / "symbol check"
EXPECTED = {**inventory(), **cells()}


def schematic():
    with ZipFile(PACKAGE) as z:
        for file in z.namelist():
            if file.endswith(".asy"):
                z.extract(file, WORK)
    base = WORK / "lib/sym"
    symbols = sorted(base.rglob("*.asy"))
    if len(symbols) != len(EXPECTED) or {s.stem for s in symbols} != set(EXPECTED):
        raise ValueError("Unexpected symbol inventory")
    lines = ["Version 4", "SHEET 1 22000 20000"]
    wanted = {}
    styles = [(m, r) for m in ("R", "M") for r in range(4)]
    for i, path in enumerate(symbols * len(styles)):
        mirror, rotation = styles[i // len(symbols)]
        style = mirror + str(rotation * 90)
        name = path.stem
        x, y = 320 + 640 * (i % 32), 320 + 640 * (i // 32)
        inst = f"X{i+1}"
        sym = path.read_text().splitlines()
        pins = {}
        for j, l in enumerate(sym):
            if l.startswith("PIN "):
                dx, dy = map(int, l.split()[1:3])
                pin = sym[j + 1].split()[-1].lower()
                if dx % 16 or dy % 16 or pin in pins or (dx, dy) in pins.values():
                    raise ValueError((path, pin, dx, dy))
                pins[pin] = (dx, dy)
        nets = []
        for k, label in enumerate(EXPECTED[name]):
            dx, dy = pins[label.lower()]
            for _ in range(rotation):
                dx, dy = -dy, dx
            if mirror == "M":
                dx = -dx
            net = f"p{i+1}_{k+1}"
            nets.append(net)
            lines.append(f"FLAG {x+dx} {y+dy} {net}")
        if len(pins) != len(nets):
            raise ValueError(name)
        lines += [
            f"SYMBOL {path.relative_to(base).with_suffix('')} {x} {y} {style}",
            f"SYMATTR InstName {inst}",
        ]
        params = {"Rparasitic": ["R=100"], "cparasitic": ["C=1p"]}.get(name, [])
        if name.endswith(("_nmos", "_pmos")):
            params = ["l=1u", "w=1u", "ng=1", "m=1"]
        wanted[inst] = nets + [name] + params
    asc = write(base / "check.asc", lines)
    return asc, wanted


def main():
    asc, wanted = schematic()
    net = asc.with_suffix(".net")
    net.unlink(missing_ok=True)
    subprocess.run([str(LTSPICE), "-netlist", asc.name], cwd=asc.parent, check=True, timeout=120)
    data = net.read_text(encoding="utf-8-sig")
    seen = set()
    for line in data.splitlines():
        if not line.startswith("X"):
            continue
        # LTspice 26 appends the pin names as a ";" comment
        first, *values = line.split(";")[0].split()
        instance = re.sub(r"^X\xa7", "", first)
        if instance in seen or values != wanted.get(instance):
            raise ValueError((instance, values, wanted.get(instance)))
        seen.add(instance)
    if seen != wanted.keys():
        raise ValueError(f"Missing netlisted symbols {wanted.keys()-seen}")
    print(len(seen), "instances matched", len(EXPECTED), "symbols across eight orientations")


if __name__ == "__main__":
    main()
