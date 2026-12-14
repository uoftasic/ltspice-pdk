"""Check every generated LTspice symbol against the subcircuit it instantiates.

For each .asy under <project>/out/symbols, the pins sorted by SpiceOrder must
have the same count and names (case-insensitive) as the ports of the .subckt
named by the symbol's Value, as written in the project's generated libraries.

These naming differences are allowed:
  * bipolar symbols name pins C B E where a subckt says collector base emitter;
  * diode symbols name pins A K (anode, cathode) where the sky130 subckts keep
    the PDK port names N P. There the first D element inside the subckt must
    run from the first port to the second, so pin 1 is the anode;
  * IHP MOS capacitor symbols label the last (body) pin sub or nw where the
    subckt says b. Only the label differs; the order is checked.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ("sky130", "gf180", "ihpsg13")
SUBCKT = re.compile(r"^\.subckt\s+(\S+)\s+(.*)$", re.IGNORECASE)


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data[:2] == b"\xff\xfe":
        return data.decode("utf-16-le")
    return data.decode("utf-8", errors="replace")


LONG_NAMES = {"collector": "c", "base": "b", "emitter": "e", "substrate": "s"}
# A MOS capacitor's body port "b" may be labelled after the region it contacts.
BODY_LABELS = {"sub", "nw"}


def subckt_ports(project: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Ports and body lines of every .subckt in the project's generated libraries."""
    ports: dict[str, list[str]] = {}
    bodies: dict[str, list[str]] = {}
    for lib in (ROOT / project / "out").rglob("*.lib"):
        if any(part.startswith(("_", ".")) for part in lib.relative_to(ROOT / project / "out").parts):
            continue
        lines = read_text(lib).splitlines()
        for i, line in enumerate(lines):
            m = SUBCKT.match(line.strip())
            if not m:
                continue
            text = m.group(2)
            j = i + 1
            while j < len(lines) and lines[j].startswith("+"):
                text += " " + lines[j][1:]
                j += 1
            nodes = []
            for token in text.split():
                if "=" in token or token.lower() in ("params:",):
                    break
                nodes.append(token.lower())
            key = m.group(1).lower()
            if key not in ports:
                ports[key] = nodes
                body = []
                for k in range(j, len(lines)):
                    if lines[k].lower().startswith(".ends"):
                        break
                    body.append(lines[k].strip())
                bodies[key] = body
    return ports, bodies


def diode_direction_ok(ports: list[str], body: list[str]) -> bool:
    for line in body:
        if line[:1].lower() == "d":
            nodes = [n.lower() for n in line.split()[1:3]]
            return nodes == ports[:2]
    return False


def pins_match(pins: list[str], ports: list[str], body: list[str]) -> bool:
    if len(pins) != len(ports):
        return False
    if pins == ports:
        return True
    if pins == [LONG_NAMES.get(p, p) for p in ports]:
        return True
    if pins[:-1] == ports[:-1] and ports[-1] == "b" and pins[-1] in BODY_LABELS:
        return True
    return pins == ["a", "k"] and diode_direction_ok(ports, body)


def symbol_pins(path: Path) -> tuple[str | None, str | None, list[str]]:
    value = prefix = None
    pins: list[tuple[int, str]] = []
    name = None
    for line in read_text(path).splitlines():
        parts = line.split(maxsplit=2)
        if parts[:2] == ["SYMATTR", "Value"] and len(parts) == 3:
            value = parts[2].strip()
        elif parts[:2] == ["SYMATTR", "Prefix"] and len(parts) == 3:
            prefix = parts[2].strip()
        elif parts[:2] == ["PINATTR", "PinName"] and len(parts) == 3:
            name = parts[2].strip()
        elif parts[:2] == ["PINATTR", "SpiceOrder"] and len(parts) == 3:
            pins.append((int(parts[2]), name.lower() if name else ""))
    return value, prefix, [n for _, n in sorted(pins)]


def check(project: str) -> list[tuple[str, str | None]]:
    """Return (symbol path, failure message or None) for every symbol."""
    ports, bodies = subckt_ports(project)
    results = []
    for asy in sorted((ROOT / project / "out" / "symbols").rglob("*.asy")):
        rel = asy.relative_to(ROOT).as_posix()
        value, prefix, pins = symbol_pins(asy)
        if not value:
            results.append((rel, "no SYMATTR Value"))
        elif (prefix or "").upper() != "X":
            results.append((rel, f"Prefix {prefix!r}, expected X"))
        elif value.lower() not in ports:
            results.append((rel, f"no .subckt {value} in {project}/out"))
        elif not pins_match(pins, ports[value.lower()], bodies[value.lower()]):
            results.append((rel, f"pins {pins} != subckt ports {ports[value.lower()]}"))
        else:
            results.append((rel, None))
    return results


def main() -> int:
    failed = 0
    total = 0
    for project in PROJECTS:
        for rel, problem in check(project):
            total += 1
            if problem:
                failed += 1
                print(f"FAIL {rel}: {problem}")
    print(f"{total - failed} of {total} symbols match their subcircuit ports")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
