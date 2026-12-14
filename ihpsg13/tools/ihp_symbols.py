"""Convert pinned SG13G2 Xschem gate artwork to LTspice on the existing pin grid."""

import math
import re
from common import PDK

SOURCE_DIR = PDK / "xschem/sg13g2_stdcell"


class Drawing:
    def __init__(self):
        self.lines = ["Version 4", "SymbolType CELL"]
        self.pins = {}

    def path(self, *points):
        for (x, y), (u, v) in zip(points, points[1:]):
            if (x, y) != (u, v):
                self.lines.append(f"LINE Normal {x} {y} {u} {v}")

    def text(self, x, y, word, align="Center", size=1):
        self.lines.append(f"TEXT {x} {y} {align} {size} {word}")

    def bubble(self, x, y, r=4):
        self.lines.append(f"CIRCLE Normal {x-r} {y-r} {x+r} {y+r}")

    def power(self, x, top, bottom):
        for y, sign, label in [(top, 1, "VDD"), (bottom, -1, "VSS")]:
            self.pins[label] = (x, y)
            self.path((x, y), (x, y + sign * 10))
            self.text(x + 4, y + sign * 4, label, "Left", 0)

    def finish(self, x, top, bottom):
        self.lines.extend([f"WINDOW 0 {x} {top-14} Center 1", f"WINDOW 3 {x} {bottom+16} Center 1"])
        return self.lines, {p: f"PIN {x} {y} NONE 0" for p, (x, y) in self.pins.items()}


def read_symbol(name, pins):
    ports = {}
    graphics = []
    for l in (SOURCE_DIR / (name + ".sym")).read_text(encoding="utf8").splitlines():
        if l[:2] not in ("L ", "A ", "B "):
            continue
        values = [float(v) for v in l.partition("{")[0].split()[2:]]
        if l.startswith("B "):
            x, y, u, v = values
            key = re.search(r"name=(\w+)", l)[1]
            ports[key] = ((x + u) / 2, (y + v) / 2)
        else:
            graphics.append((l[0], values))
    if set(ports) != set(pins[:-2]):
        raise ValueError(f"{name}: Xschem ports differ from SPICE")
    return ports, graphics


def convert(d, graphics, ox, oy):
    # Xschem uses a 20-unit pitch. LTspice uses 16. Both arc conventions
    # are counterclockwise from the positive x axis with y down.
    def point(x, y):
        return round(ox + 0.8 * x), round(oy + 0.8 * y)

    for op, values in graphics:
        if op == "L":
            x, y, u, v = values
            d.path(point(x, y), point(u, v))
        else:
            x, y, r, start, sweep = values
            if sweep == 360:
                d.bubble(*point(x, y), round(0.8 * r))
                continue

            def end(deg):
                a = math.radians(deg)
                return point(x + r * math.cos(a), y - r * math.sin(a))

            arc = (*point(x - r, y - r), *point(x + r, y + r), *end(start), *end(start + sweep))
            d.lines.append("ARC Normal " + " ".join(map(str, arc)))
    return point


def gate(d, kind, ports, graphics):
    point = convert(d, graphics, 0, 0)
    for p, xy in ports.items():
        x, y = d.pins[p] = point(*xy)
        d.text(x + (3 if x < 0 else -3), y - 7, p, "Left" if x < 0 else "Right", 0)
    half = max(32, 16 + max(abs(y) for x, y in d.pins.values()))
    if half == 32 and len(ports) > 2:
        half = 48
    x = -32 if kind in {"and3", "and4", "or4", "xor2"} else -16
    d.power(x, -half, half)
    return d.finish(0, -half, half)


def compound(d, kind, ports, graphics, h):
    # Inputs and outputs of the earlier rectangular symbols occupied
    # different rows from the native drawing. Extend leads to the old pins.
    cy = (
        32
        if kind.startswith(("dly", "e"))
        else (80 if kind == "mux4" else 48) if kind.startswith("mux") else h // 2
    )
    point = convert(d, graphics, 80, cy)
    for p, xy in ports.items():
        x, y = point(*xy)
        target = d.pins[p]
        if target[0] == 0:
            if y == target[1]:
                d.path(target, (x, y))
            elif kind == "mux4" and p == "S1":
                d.path(target, (32, 192), (32, y), (x, y))
            else:
                raise ValueError((kind, p, target, x, y))
            d.text(4, target[1] - 8, p, "Left")
        else:
            bend = 150 if x > 124 else 128
            d.path((x, y), (bend, y), (bend, target[1]), target)
            d.text(157, target[1] - 8, p, "Right")
    if kind.startswith("mux"):
        d.text(79, cy, "MUX", size=0)


def storage(d, kind, h):
    # Retain the IHP storage pin names, explicitly mark falling polarity and
    # use a clock triangle only for positive-edge-triggered data inputs.
    d.lines.append(f"RECTANGLE Normal 24 12 136 {h-12}")
    for p, (x, y) in d.pins.items():
        if p in ("VDD", "VSS"):
            continue
        left = x == 0
        bubble = p in {"GATE_N", "RESET_B", "SET_B", "Q_N"}
        edge = 24 if left else 136
        sign = 1 if left else -1
        d.path((x, y), (edge - sign * 8 * bubble, y))
        if bubble:
            d.bubble(edge - sign * 4, y)
        if p == "CLK" and "df" in kind:
            d.path((24, y - 7), (34, y), (24, y + 7))
            d.text(39, y, p, "Left")
        else:
            d.text(edge + sign * 6, y, p, "Left" if left else "Right")
    if kind in ("lgcp", "slgcp"):
        d.path((69, h - 26), (76, h - 26), (76, h - 36), (84, h - 36), (84, h - 26), (91, h - 26))
    elif kind.startswith("dl"):
        d.text(106, h - 26, "LATCH", size=0)
    elif kind.startswith("sdf"):
        d.text(108, h - 26, "SCAN", size=0)


def physical(d, kind):
    if kind in ("tiehi", "tielo"):
        high = kind == "tiehi"
        d.path((80, 32), (160, 32))
        y = 20 if high else 44
        d.path((80, 32), (80, y))
        d.path((69, y), (91, y))
        if not high:
            d.path((73, 48), (87, 48))
            d.path((77, 52), (83, 52))
        d.text(154, 23, "L_HI" if high else "L_LO", "Right")
    elif kind == "decap":
        for y, end in [(10, 28), (54, 36)]:
            d.path((80, y), (80, end))
            d.path((55, end), (105, end))
    elif kind == "antennanp":
        d.path((0, 32), (80, 32))
        d.text(5, 23, "A", "Left")
        for y in (14, 36):
            d.path((80, y), (80, y + 10))
            d.path((72, y + 10), (88, y + 10), (80, y), (72, y + 10))
            d.path((72, y), (88, y))
        d.path((80, 10), (80, 14))
        d.path((80, 24), (80, 36))
        d.path((80, 46), (80, 54))
        d.bubble(80, 32, 2)
    elif kind == "sighold":
        d.text(156, 24, "SH", "Right")
        d.path((160, 32), (116, 32))
        d.path((38, 32), (38, 20), (62, 20))
        d.path((62, 11), (62, 29), (82, 20), (62, 11))
        d.bubble(86, 20)
        d.path((90, 20), (116, 20), (116, 32), (116, 44), (94, 44))
        d.path((94, 35), (94, 53), (74, 44), (94, 35))
        d.bubble(70, 44)
        d.path((66, 44), (38, 44), (38, 32))
    elif kind == "fill":
        d.lines.append("RECTANGLE Normal 40 14 120 50")
        for x in (46, 53, 94, 101):
            d.path((x, 44), (x + 12, 20))
        d.text(80, 32, "FILL", size=0)
    else:
        raise ValueError(kind)


def drawing(name, kind, pins, outputs):
    ports, graphics = read_symbol(name, pins)
    d = Drawing()
    if re.fullmatch(r"inv|buf|x?n?(and|or)[234]|xnor2", kind):
        return gate(d, kind, ports, graphics)
    ins = [p for p in pins[:-2] if p not in outputs]
    outs = [p for p in pins[:-2] if p in outputs]
    height = 32 * (1 + max(1, len(ins), len(outs)))
    for x, side in ((0, ins), (160, outs)):
        for i, p in enumerate(side, 1):
            d.pins[p] = (x, i * 32)
    d.power(80, 0, height)
    if kind.startswith(("df", "sdf", "dlh", "dll")) or kind in ("lgcp", "slgcp"):
        storage(d, kind, height)
    elif kind in ("tiehi", "tielo", "decap", "fill", "sighold", "antennanp"):
        physical(d, kind)
    else:
        compound(d, kind, ports, graphics, height)
    return d.finish(80, 0, height)
