"""Generate GF180 symbols from subcircuit headers using the sky130 symbol drawings."""
from pathlib import Path

from convert_mos import XSCHEM
from port_common import subckt_header

HEAD = "Version 4\nSymbolType CELL\n"

# MOSFET drawing for this project. Pins stay where LTspice's own 4-terminal MOSFET puts them
# (D 48,0  G 0,80  S 48,96  B 48,48), so schematics drawn with earlier versions still connect.
# Body arrow: NMOS points into the channel, PMOS points out of it.
MOS_N = """LINE Normal 22 48 32 43
LINE Normal 22 48 32 53
LINE Normal 32 43 32 53
LINE Normal 32 48 48 48
"""
MOS_P = """LINE Normal 36 48 26 43
LINE Normal 36 48 26 53
LINE Normal 26 43 26 53
LINE Normal 22 48 26 48
LINE Normal 36 48 48 48
"""
MOS_BODY = """LINE Normal 0 80 12 80
LINE Normal 12 24 12 80
LINE Normal 22 14 22 30
LINE Normal 22 40 22 56
LINE Normal 22 66 22 82
LINE Normal 48 0 48 22
LINE Normal 48 22 22 22
LINE Normal 48 96 48 74
LINE Normal 48 74 22 74
WINDOW 0 56 16 Left 2
WINDOW 3 56 48 Left 2
WINDOW 39 56 80 Left 2
"""
MOS_PINS = [(48, 0, "NONE"), (0, 80, "NONE"), (48, 96, "NONE"), (48, 48, "NONE"), (0, 112, "LEFT")]
MOS_SUB = "LINE Normal 0 112 22 112\nLINE Normal 22 112 22 90\n"

DIODE = """LINE Normal 16 0 16 24
LINE Normal 16 40 16 64
LINE Normal 0 24 32 24
LINE Normal 0 24 16 40
LINE Normal 32 24 16 40
LINE Normal 0 40 32 40
"""
DIODE_WIN = """WINDOW 0 40 8 Left 2
WINDOW 3 40 32 Left 2
WINDOW 39 40 56 Left 2
"""
DIODE_PINS = [(16, 0, "NONE"), (16, 64, "NONE")]

RES = """LINE Normal 16 0 16 16
LINE Normal 16 16 0 24
LINE Normal 0 24 32 40
LINE Normal 32 40 0 56
LINE Normal 0 56 32 72
LINE Normal 32 72 16 80
LINE Normal 16 80 16 96
"""
RES_WIN = """WINDOW 0 40 16 Left 2
WINDOW 3 40 40 Left 2
WINDOW 39 40 88 Left 2
"""
RES_PINS = [(16, 0, "NONE"), (16, 96, "NONE"), (64, 48, "RIGHT")]
RES_EXTRA = "LINE Normal 32 48 64 48\n"

CAP = """LINE Normal 16 0 16 24
LINE Normal 0 24 32 24
LINE Normal 0 40 32 40
LINE Normal 16 40 16 64
"""
CAP_WIN = """WINDOW 0 40 8 Left 2
WINDOW 3 40 32 Left 2
WINDOW 39 40 56 Left 2
"""
VAR_ARROW = "LINE Normal 0 52 32 12\nLINE Normal 32 12 22 14\nLINE Normal 32 12 28 22\n"
SIDE_WIN = """WINDOW 0 -8 8 Right 2
WINDOW 3 -8 32 Right 2
WINDOW 39 -8 56 Right 2
"""   # text on the left: the right side carries the extra pins
CAP_PINS = [(16, 0, "NONE"), (16, 64, "NONE"), (64, 48, "RIGHT"), (64, 16, "RIGHT")]
CAP_EXTRA = ["", "", "LINE Normal 32 48 64 48\n", "LINE Normal 32 16 64 16\n"]

BJT = """LINE Normal 16 16 16 80
LINE Normal 0 48 16 48
LINE Normal 16 32 48 16
LINE Normal 48 16 48 0
LINE Normal 16 64 48 80
LINE Normal 48 80 48 96
WINDOW 0 56 16 Left 2
WINDOW 3 56 48 Left 2
WINDOW 39 56 80 Left 2
"""
BJT_ARROW = {"npn": "LINE Normal 48 80 36 80\nLINE Normal 48 80 40 70\n",   # out of the emitter
             "pnp": "LINE Normal 18 65 30 66\nLINE Normal 18 65 26 75\n"}   # into the base
BJT_SUB = "LINE Normal 0 96 8 96\nLINE Normal 8 96 8 88\n"
BJT_PINS = [(48, 0, "NONE"), (0, 48, "NONE"), (48, 96, "NONE"), (0, 96, "LEFT")]


def pins_text(spec, names, show_names):
    s = ""
    for i, (name, (x, y, just)) in enumerate(zip(names, spec), 1):
        s += f"PIN {x} {y} {just if show_names else 'NONE'} 8\nPINATTR PinName {name}\nPINATTR SpiceOrder {i}\n"
    return s


def attrs(name, spiceline, desc):
    return (f"SYMATTR Value {name}\nSYMATTR Prefix X\nSYMATTR SpiceLine {spiceline}\n"
            f"SYMATTR Description {desc}\n")


def mos(name, pol, spiceline, desc, pins=("D", "G", "S", "B")):
    body = HEAD + (MOS_N if pol == "n" else MOS_P) + (MOS_SUB if len(pins) == 5 else "") + MOS_BODY
    body += attrs(name, spiceline, desc)
    for i, (p, (x, y, just)) in enumerate(zip(pins, MOS_PINS), 1):
        body += f"PIN {x} {y} {just if i == 5 else 'NONE'} {8 if i == 5 else 0}\nPINATTR PinName {p}\nPINATTR SpiceOrder {i}\n"
    return body


def render(name, pins, params, family):
    desc = 'GF180D ' + name + '. Load gf180_ltspice.lib.'
    if family in {"mos", "ldmos"} or name.endswith("_dss"):
        l, w = XSCHEM.get(name.removesuffix("_dss"), (params.get("l", "0.6u"), params.get("w", "25u")))
        line = f"l={l} w={w} nf=1 m=1"
        if family != "ldmos":
            line += " ad=-1 as=-1 pd=-1 ps=-1 nrd=-1 nrs=-1"
        line += "".join(f" {key}={params[key]}" for key in ("s_sab", "d_sab") if key in params)
        return mos(name, name[0], line, desc, tuple(pin.upper() for pin in pins))
    if family == "diodes":
        line = "area=4p pj=8u m=1"
        return HEAD + DIODE + DIODE_WIN + attrs(name, line, desc) + pins_text(DIODE_PINS, pins, False)
    if family == "bjts":
        arrow = BJT_ARROW[name[:3]]
        return (HEAD + BJT + arrow + (BJT_SUB if len(pins) == 4 else "") + attrs(name, "m=1", desc)
                + pins_text(BJT_PINS, [pin.upper() for pin in pins], True))
    line = " ".join(f"{key}={params[key]}" for key in ("r_length", "r_width", "c_length", "c_width", "pblow", "m") if key in params)
    if name.startswith("cap_"):
        return HEAD + CAP + CAP_WIN + attrs(name, line, desc) + pins_text(CAP_PINS, pins, True)
    body = RES + (RES_EXTRA + SIDE_WIN if len(pins) > 2 else RES_WIN)
    return HEAD + body + attrs(name, line, desc) + pins_text(RES_PINS, pins, True)


def generate(destination: Path, model_files: list[Path]) -> list[Path]:
    folder = destination / "symbols"
    folder.mkdir(parents=True, exist_ok=True)
    symbols = {}
    for path in model_files:
        for line in (destination / path).read_text(encoding="utf-8").splitlines():
            if not line.lower().startswith(".subckt "):
                continue
            name, pins, params = subckt_header(line)
            if name.startswith("gf180_internal_"):
                continue
            if name in symbols:
                raise ValueError(f"Duplicate device {name}")
            symbols[name] = render(name, pins, params, path.stem)
    for old in folder.glob("*.asy"):
        if old.stem not in symbols and "GF180D " in old.read_text(encoding="ascii"):
            old.unlink()
    paths = []
    for name, contents in sorted(symbols.items()):
        path = Path("symbols") / f"{name}.asy"
        (destination / path).write_text(contents, encoding="ascii", newline="\n")
        paths.append(path)
    return paths


