"""LTspice symbols (.asy) for every user-facing device of the library -> out/symbols/.

  python tools/symbols.py        (also run at the end of convert.py and convert_passives.py)

Pins and default parameters are read from the generated subckt headers, so a symbol always
matches its subckt. One symbol per subckt, named after it, Prefix X:
  * binned MOSFETs (devices.py):   D G S B, SpiceLine l w nf=1 m=1
  * g5v0d16v0 / 20v0 composites:   D G S B [SUB], SpiceLine from the PDK subckt (20v0: m only)
  * diodes:                        anode (top) cathode (bottom), area pj m
  * varactors:                     c0 c1 b, w l vm m
  * bipolars:                      C B E [S] (npn: substrate pin; pnp: substrate = collector), m
  * resistors / capacitors:        their subckt pins (r0 r1 [b|sub], c0 c1 [b] [m4|m5], ...)
Internal helpers (__base cores, parasitic junction models, __in_passives / __extended_drain
diodes, res_xhigh_po__base) get no symbol. Deterministic; stale .asy files are removed.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402
from devices import DEVICES  # noqa: E402

OUT = sp.ROOT / "out"
SYMS = OUT / "symbols"
MOS_LIB = 'Needs .lib "sky130_ltspice.lib" <corner> (tt ff ss fs sf)'
PAS_LIB = 'Needs .lib "sky130_passives.lib" <corner> (typical hh hl lh ll)'
SKIP = re.compile(r"__base$|parasitic|__in_passives$|__extended_drain$")
HIDE = {"mult", "perim"}          # accepted by the subckts, not shown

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


def headers(path: Path) -> list[tuple[str, list[str], list[tuple[str, str]]]]:
    out = []
    if not path.exists():
        return out
    for ln in path.read_text(encoding="ascii").splitlines():
        if ln.lower().startswith(".subckt "):
            toks = ln.split()
            pins = [t for t in toks[2:] if "=" not in t]
            params = [tuple(t.split("=", 1)) for t in toks[2:] if "=" in t]
            out.append((toks[1], pins, params))
    return out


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


def spiceline(params, keep=None):
    return " ".join(f"{k}={v}" for k, v in params if k.lower() not in HIDE and (keep is None or k.lower() in keep))


def build() -> dict[str, str]:
    syms = {}
    for dev, d in DEVICES.items():
        if d.get("internal"):
            continue
        syms[d["subckt"]] = mos(d["subckt"], d["polarity"], f"l={d['default_l']} w={d['default_w']} nf=1 m=1",
                                f"sky130 {dev} (binned BSIM4; l, w in um). {MOS_LIB}")
    tt = OUT / "models" / "tt"
    for name, pins, params in headers(tt / "sky130_fd_pr__hv.lib"):
        pol = "p" if "pfet" in name else "n"
        short = name.replace("sky130_fd_pr__", "")
        pn = [p.upper() for p in pins]
        if "20v0" in name:
            sl, what = spiceline(params, {"m"}), "fixed-size 20 V MOSFET (PDK geometry; w, l ignored)"
        else:
            sl = spiceline(params, {"w", "l", "ad", "as", "pd", "ps", "m"})
            what = "16 V drain-extended MOSFET (discrete w/l; ad/as/pd/ps in um^2/um, 0 = no junction diodes)"
        syms[name] = mos(name, pol, sl, f"sky130 {short}: {what}. {MOS_LIB}", pn)
    for name, pins, params in headers(tt / "sky130_fd_pr__diodes.lib"):
        if SKIP.search(name):
            continue
        syms[name] = (HEAD + DIODE + DIODE_WIN + attrs(name, spiceline(params),
                      f"sky130 {name[14:]} diode (pin 1 anode, pin 2 cathode; area um^2, pj um). {MOS_LIB}")
                      + pins_text(DIODE_PINS, ["A", "K"], False))
    for name, pins, params in headers(tt / "sky130_fd_pr__varactors.lib"):
        syms[name] = (HEAD + CAP + VAR_ARROW + CAP_EXTRA[2] + SIDE_WIN + attrs(name, spiceline(params),
                      f"sky130 {name[14:]} MOS varactor (w, l in um). {MOS_LIB}") + pins_text(CAP_PINS, pins, True))
    for name, pins, params in headers(tt / "sky130_fd_pr__bjts.lib"):
        pol = "pnp" if "pnp" in name else "npn"
        sub = len(pins) == 4
        syms[name] = (HEAD + BJT + BJT_ARROW[pol] + (BJT_SUB if sub else "") + attrs(name, spiceline(params),
                      f"sky130 {name[14:]} bipolar (fixed layout; pins C B E" + (" S" if sub else ", substrate = C")
                      + f"). {MOS_LIB}") + pins_text(BJT_PINS, ["C", "B", "E", "S"][:len(pins)], True))
    for name, pins, params in headers(OUT / "passives" / "sky130_passives_subckts.lib"):
        if SKIP.search(name):
            continue
        short = name[14:]
        if short.startswith("res_"):
            if len(pins) > 3:
                raise SystemExit(f"{name}: {len(pins)} pins, no resistor symbol for that")
            body = RES + (RES_EXTRA + SIDE_WIN if len(pins) == 3 else RES_WIN)
            spec, kind = RES_PINS, "resistor"
        else:
            if len(pins) > 4:
                raise SystemExit(f"{name}: {len(pins)} pins, no capacitor symbol for that")
            body = CAP + "".join(CAP_EXTRA[2:len(pins)]) + (SIDE_WIN if len(pins) > 2 else CAP_WIN)
            spec, kind = CAP_PINS, "capacitor"
        syms[name] = (HEAD + body + attrs(name, spiceline(params), f"sky130 {short} {kind}. {PAS_LIB}")
                      + pins_text(spec, pins, True))
    return syms


def write() -> int:
    SYMS.mkdir(parents=True, exist_ok=True)
    syms = build()
    for p in SYMS.glob("*.asy"):
        if p.stem not in syms:
            p.unlink()
    for name, body in sorted(syms.items()):
        (SYMS / f"{name}.asy").write_text(body, encoding="ascii", newline="\n")
    return len(syms)


if __name__ == "__main__":
    print(f"{write()} symbols -> {SYMS}")
