"""sky130 digital standard cells (sky130_fd_sc_hd, sky130_fd_sc_hvl) for LTspice.

  python tools/convert_stdcells.py            convert from the snapshot in out/stdcells/_src
  python tools/convert_stdcells.py --fetch    refresh the snapshot from the container first

Sources (snapshot of the open_pdks install in the chipalooza-sky130 container, Apache-2.0):
  libs.ref/sky130_fd_sc_{hd,hvl}/spice/*.spice    transistor-level cell netlists (SkyWater)
  libs.tech/xschem/sky130_stdcells/*.sym          xschem symbols for the hd cells (S. Schippers)

Outputs:
  out/stdcells/sky130_fd_sc_hd.lib, sky130_fd_sc_hvl.lib
      The cells, with explicit-supply ports exactly as in the PDK (inputs, VGND VNB VPB VPWR, outputs).
      Netlist changes: special_nfet_01v8 / special_pfet_01v8_hvt (PDK aliases of the plain devices)
      are renamed to those devices, and MOSFETs without junction geometry get ad=as=pd=ps=0 nrd=nrs=0,
      which is what ngspice uses for the PDK netlists (this library's MOSFET wrappers would otherwise
      fill in the xschem area formulas). Sizes are already in um, as the MOSFET wrappers expect.
  out/stdcells/sky130_fd_sc_hd_global.lib, sky130_fd_sc_hvl_global.lib
      <cell>_g wrappers without VGND VNB VPB VPWR: VGND = VNB = 0 (ground), VPWR = VPB = a global node,
      $G_VPWR for hd and $G_VPWR_HV for hvl. Other supply-like ports (KAPWR, LVPWR, LOWHVPWR) stay pins.
      Cells with only supply ports (decap, fill, tap) have no global flavour.
  out/symbols/sky130_fd_sc_{hd,hvl}[_global]/<lib>__<family>[_g].asy
      One symbol per cell family (drive strengths share it: edit the Value, e.g. nand2_1 -> nand2_4).
      hd drawings are converted from the xschem symbols (scale 0.8: xschem's 20-unit pin pitch becomes
      LTspice's 16); hvl families with the same name and logic pins as an hd family reuse its drawing;
      the rest get a generated box. Pin flavour: VPWR VPB on top, VGND VNB at the bottom.
Deterministic; stale outputs in these folders are removed.
"""
from __future__ import annotations

import os
import argparse
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "stdcells"
SRC = OUT / "_src"
SYMS = ROOT / "out" / "symbols"
CONTAINER = os.environ.get("LTSPICE_PDK_CONTAINER", "chipalooza-sky130")
FETCH = ["libs.ref/sky130_fd_sc_hd/spice", "libs.ref/sky130_fd_sc_hvl/spice",
         "libs.tech/xschem/sky130_stdcells", "libs.tech/xschem/LICENSE", "SOURCES"]

SUPPLY = ["VGND", "VNB", "VPB", "VPWR"]
LIBS = {
    "hd": dict(name="sky130_fd_sc_hd", files=["sky130_fd_sc_hd.spice", "sky130_ef_sc_hd__*.spice"],
               gpwr="$G_VPWR", corner_note="1.8 V"),
    "hvl": dict(name="sky130_fd_sc_hvl", files=["sky130_fd_sc_hvl.spice"],
                gpwr="$G_VPWR_HV", corner_note="3.3-5 V"),
}
FET = re.compile(r"^sky130_fd_pr__(special_)?([np]fet_\w+)$")
NO_JUNCTION = ("ad", "as", "pd", "ps", "nrd", "nrs")
SCALE = 0.8
GRID = 16


# ------------------------------------------------------------------ sources
def fetch():
    env_cmd = "cd $PDK_ROOT/sky130A && tar cf - " + " ".join(FETCH)
    tar = subprocess.run(["docker", "exec", CONTAINER, "sh", "-c", env_cmd], check=True, capture_output=True).stdout
    SRC.mkdir(parents=True, exist_ok=True)
    subprocess.run(["tar", "xf", "-", "-C", str(SRC)], input=tar, check=True)


def pdk_version() -> str:
    p = SRC / "SOURCES"
    return " ".join(p.read_text().split()) if p.exists() else "unknown"


def logical(path: Path):
    """Lines of a SPICE file with '+' continuations joined (comments and blanks dropped)."""
    out = []
    for raw in path.read_text().splitlines():
        s = raw.strip()
        if not s or s.startswith("*"):
            continue
        if s.startswith("+") and out:
            out[-1] += " " + s[1:].strip()
        else:
            out.append(s)
    return out


def read_cells(lib: str):
    """[(cellname, ports, body_lines)] in source order."""
    d = SRC / "libs.ref" / f"sky130_fd_sc_{lib}" / "spice"
    files = []
    for pat in LIBS[lib]["files"]:
        files += sorted(d.glob(pat))
    cells, cur = [], None
    for f in files:
        for ln in logical(f):
            t = ln.split()
            k = t[0].lower()
            if k == ".subckt":
                cur = (t[1], t[2:], [])
            elif k == ".ends":
                cells.append(cur)
                cur = None
            elif cur is not None:
                cur[2].append(ln)
    return cells


def convert_line(ln: str, log: dict) -> str:
    t = ln.split()
    if not t[0].upper().startswith("X"):
        return ln
    nodes, params = [], []
    for x in t[1:]:
        (params if "=" in x else nodes).append(x)
    m = FET.match(nodes[-1])
    if not m:
        return ln
    if m.group(1):
        log["special"] += 1
        nodes[-1] = f"sky130_fd_pr__{m.group(2)}"
    have = {p.split("=", 1)[0].lower() for p in params}
    add = [f"{k}=0" for k in NO_JUNCTION if k not in have]
    if add and not have & {"ad", "as", "pd", "ps"}:
        log["zero_junction"] += 1
    return " ".join([t[0]] + nodes + params + add)


def family(cell: str, prefix: str) -> str:
    base = cell[len(prefix) + 2:] if cell.startswith(prefix + "__") else cell
    return re.sub(r"_\d+$", "", base)


def write_lib(lib: str, cells, log) -> None:
    name = LIBS[lib]["name"]
    hdr = [f"* {name} standard cells for LTspice (transistor level, from the PDK SPICE netlists).",
           f'* Usage:  .lib "sky130_ltspice.lib" tt      (MOSFET corner: tt ff ss fs sf)',
           f'*         .lib "sky130_passives.lib" typical (only for conb: res_generic_po)',
           f'*         .include "stdcells/{name}.lib"',
           "* Ports as in the PDK: inputs, VGND VNB VPB VPWR, outputs.",
           f"* Source: {pdk_version()}; SkyWater PDK cell netlists, Apache-2.0",
           "* (Copyright 2020 The SkyWater PDK Authors). Modified: special_* FETs renamed to the plain",
           "* devices; ad=as=pd=ps=0 nrd=nrs=0 added where the netlist gives no junction geometry.",
           "* Generated by tools/convert_stdcells.py - do not edit.", ""]
    body = []
    for c, ports, lines in cells:
        body.append(f".subckt {c} {' '.join(ports)}")
        body += [convert_line(ln, log) for ln in lines]
        body.append(f".ends {c}\n")
    (OUT / f"{name}.lib").write_text("\n".join(hdr + body), newline="\n")


def write_global(lib: str, cells) -> None:
    name, g = LIBS[lib]["name"], LIBS[lib]["gpwr"]
    conn = {"VGND": "0", "VNB": "0", "VPB": g, "VPWR": g}
    hdr = [f"* {name} standard cells, global-supply flavour: <cell>_g has no VGND VNB VPB VPWR pins.",
           f"* VGND = VNB = ground (node 0); VPWR = VPB = global node {g}: drive it with a source on a net",
           f"* labelled {g}. Other supply ports (KAPWR, LVPWR, LOWHVPWR) remain pins.",
           f'* Usage:  .lib "sky130_ltspice.lib" tt   and   .include "stdcells/{name}_global.lib"',
           "* Generated by tools/convert_stdcells.py from the SkyWater sky130A PDK (Apache-2.0) - do not edit.", "",
           f'.include "{name}.lib"', ""]
    body = []
    for c, ports, _ in cells:
        sig = [p for p in ports if p not in conn]
        if not sig:         # decap / fill / tap: nothing left once the supplies are global, and
            continue        # LTspice rejects a subckt without ports
        body.append(f".subckt {c}_g {' '.join(sig)}".rstrip())
        body.append(f"X1 {' '.join(conn.get(p, p) for p in ports)} {c}")
        body.append(f".ends {c}_g\n")
    (OUT / f"{name}_global.lib").write_text("\n".join(hdr + body), newline="\n")


# ------------------------------------------------------------------ xschem symbols
def parse_sym(path: Path):
    """Elements of an xschem .sym: dict with lines, arcs, pins (name, x, y, dir), texts.
    Pins are matched to the netlist by name (LTspice's SpiceOrder), not by the xschem format order."""
    s = path.read_text()
    els = {"L": [], "A": [], "B": [], "T": []}
    order = []
    m = re.search(r'format="@name (.*?) @prefix', s)
    if m:
        order = [w.lstrip("@") for w in m.group(1).split()]
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c in "vGKVSE" and (i == 0 or s[i - 1] == "\n"):      # skip header blocks {...}
            j = s.index("{", i)
            i = _match_brace(s, j) + 1
            continue
        if c in "LABT" and (i == 0 or s[i - 1] == "\n"):
            if c == "T":
                j = s.index("{", i)
                k = _match_brace(s, j)
                text = s[j + 1:k]
                j2 = s.index("{", k + 1)
                k2 = _match_brace(s, j2)
                nums = s[k + 1:j2].split()
                els["T"].append((text, [float(x) for x in nums], s[j2 + 1:k2]))
                i = k2 + 1
            else:
                j = s.index("{", i)
                k = _match_brace(s, j)
                nums = [float(x) for x in s[i + 1:j].split()]
                els[c].append((nums, s[j + 1:k]))
                i = k + 1
            continue
        i += 1
    pins = []
    for nums, attr in els["B"]:
        _, x1, y1, x2, y2 = nums
        nm = re.search(r"name=(\S+)", attr).group(1)
        d = re.search(r"dir=(\w+)", attr)
        pins.append((nm, (x1 + x2) / 2, (y1 + y2) / 2, d.group(1) if d else "in"))
    return dict(lines=[n[1:] for n, _ in els["L"]], arcs=[n[1:] for n, _ in els["A"]], pins=pins,
                texts=els["T"], order=order)


def _match_brace(s: str, j: int) -> int:
    depth = 0
    for k in range(j, len(s)):
        if s[k] == "\\":
            continue
        if s[k] == "{" and (k == 0 or s[k - 1] != "\\"):
            depth += 1
        elif s[k] == "}" and s[k - 1] != "\\":
            depth -= 1
            if depth == 0:
                return k
    raise ValueError("unbalanced braces")


class Sym:
    """LTspice symbol under construction (coordinates already in LTspice units)."""

    def __init__(self):
        self.lines, self.arcs, self.circles, self.texts, self.windows = [], [], [], [], {}
        self.pins = []          # (name, x, y)

    def points(self, skip_stubs=False, body=False):
        """Points sampled along the drawing (arcs along the arc, not their bounding box).
        skip_stubs: leave out straight lines that end on a pin (pin leads)."""
        pins = {(x, y) for _, x, y in self.pins}
        pts = []
        for x1, y1, x2, y2 in self.lines:
            if skip_stubs and ((x1, y1) in pins or (x2, y2) in pins):
                continue
            if body and y1 != y2:       # vertical lines are mostly internal wiring
                continue
            n = max(1, int(2 * max(abs(x2 - x1), abs(y2 - y1))))
            pts += [(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n) for k in range(n + 1)]
        for a in self.arcs + self.circles:
            cx, cy, rx, ry = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2, abs(a[2] - a[0]) / 2, abs(a[3] - a[1]) / 2
            if len(a) == 8:      # LTspice arc: start -> end counter-clockwise on screen
                a1 = math.atan2(-(a[5] - cy), a[4] - cx)
                sw = (math.atan2(-(a[7] - cy), a[6] - cx) - a1) % (2 * math.pi)
            else:
                a1, sw = 0.0, 2 * math.pi
            n = max(8, int(sw * max(rx, ry) * 2))
            pts += [(cx + rx * math.cos(a1 + sw * k / n), cy - ry * math.sin(a1 + sw * k / n)) for k in range(n + 1)]
        return pts

    def bbox(self, skip_stubs=False):
        pts = self.points(skip_stubs) + ([] if skip_stubs else [(x, y) for _, x, y in self.pins])
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return int(math.floor(min(xs))), int(math.floor(min(ys))), int(math.ceil(max(xs))), int(math.ceil(max(ys)))

    def surface(self, x, top=True):
        """Outermost y of the gate bodies at abscissa x (arcs, circles and horizontal edges; pin leads
        and vertical wiring excluded), or None."""
        ys = [py for px, py in self.points(True, body=True) if abs(px - x) <= 0.5]
        if not ys:
            return None
        return int(round(min(ys) if top else max(ys)))

    def shift(self, dx, dy):
        self.lines = [(a + dx, b + dy, c + dx, d + dy) for a, b, c, d in self.lines]
        self.arcs = [tuple(v + (dx if i % 2 == 0 else dy) for i, v in enumerate(a)) for a in self.arcs]
        self.circles = [tuple(v + (dx if i % 2 == 0 else dy) for i, v in enumerate(a)) for a in self.circles]
        self.texts = [(x + dx, y + dy, j, sz, t) for x, y, j, sz, t in self.texts]
        self.windows = {k: (x + dx, y + dy, j, sz) for k, (x, y, j, sz) in self.windows.items()}
        self.pins = [(nm, x + dx, y + dy) for nm, x, y in self.pins]


def r(v: float) -> int:
    return int(math.floor(v * SCALE + 0.5))


def from_xschem(x: dict) -> Sym:
    s = Sym()
    for x1, y1, x2, y2 in x["lines"]:
        s.lines.append((r(x1), r(y1), r(x2), r(y2)))
    for cx, cy, rad, a0, sw in x["arcs"]:
        box = (r(cx - rad), r(cy - rad), r(cx + rad), r(cy + rad))
        if abs(sw) >= 359.999:
            s.circles.append(box)
            continue
        if sw < 0:
            a0, sw = a0 + sw, -sw
        # xschem: angles counter-clockwise on screen (y = cy - r sin a); LTspice draws start -> end
        # counter-clockwise on screen too
        pt = [(r(cx + rad * math.cos(math.radians(a))), r(cy - rad * math.sin(math.radians(a))))
              for a in (a0, a0 + sw)]
        s.arcs.append(box + pt[0] + pt[1])
    for nm, px, py, _ in x["pins"]:
        s.pins.append((nm, r(px), r(py)))
    for text, nums, attr in x["texts"]:
        tx, ty, _rot, flip, hs, _vs = nums
        just = "Center" if "hcenter=true" in attr else ("Right" if flip else "Left")
        size = 1 if hs <= 0.25 else 2
        y = ty + hs * 30           # xschem anchors at the text top, LTspice at its middle
        if text == "@name":
            s.windows[0] = (r(tx), r(y), just, 1)
        elif text == "@symname":
            s.windows[3] = (r(tx), r(y), just, 1)
        elif not text.startswith("@"):
            s.texts.append((r(tx), r(y), just, size, text))
    return s


EXTRA_SUPPLY = ("LVPWR", "LOWHVPWR")     # level-shifter second supply: top edge, left of VPWR/VPB


def box_sym(ins, outs, tops=()) -> Sym:
    """Generated box: inputs left, outputs right (32-unit pitch), extra supplies on the top edge."""
    s = Sym()
    rows = max(len(ins), len(outs), 1)
    lw = max([len(p) for p in ins] + [1])
    rw = max([len(p) for p in outs] + [1])
    w = max(64, 32 * len(tops) + 96, int(math.ceil((lw + rw) * 7 / 16.0 + 2)) * 16)
    h = (rows + 1) * 32
    s.lines += [(0, 0, w, 0), (w, 0, w, h), (w, h, 0, h), (0, h, 0, 0)]
    for i, p in enumerate(ins):
        y = 32 + 32 * i
        s.lines.append((-16, y, 0, y))
        s.pins.append((p, -16, y))
        s.texts.append((4, y, "Left", 1, p))
    for i, p in enumerate(outs):
        y = 32 + 32 * i
        s.lines.append((w, y, w + 16, y))
        s.pins.append((p, w + 16, y))
        s.texts.append((w - 4, y, "Right", 1, p))
    for i, p in enumerate(tops):
        x = 16 + 32 * i
        s.lines.append((x, -16, x, 0))
        s.pins.append((p, x, -16))
        s.texts.append((x - 4, 12, "Left", 1, p))
    s.windows[3] = (w // 2, -12, "Center", 1)
    s.windows[0] = (w // 2, h - 12, "Center", 1)     # inside, clear of the supply pins
    return s


def snap(s: Sym) -> None:
    """Shift so the logic pins sit on LTspice's 16-unit wiring grid (when one shift does it)."""
    for axis in (0, 1):
        vals = {(p[1 + axis]) % GRID for p in s.pins}
        if len(vals) == 1:
            d = (-vals.pop()) % GRID
            if d > GRID // 2:
                d -= GRID
            s.shift(d if axis == 0 else 0, d if axis == 1 else 0)


def add_supply_pins(s: Sym, ports) -> None:
    """Pin flavour: VPWR, VPB on top and VGND, VNB at the bottom, one grid step outside the drawing."""
    x0, y0, x1, y1 = s.bbox()
    d0, e0, d1, e1 = s.bbox(skip_stubs=True)
    top = (y0 // GRID - 1) * GRID
    bot = (-(-y1 // GRID) + 1) * GRID
    cx = ((d0 + d1) // 2 // GRID) * GRID
    for nm, x, edge in (("VPWR", cx - GRID, top), ("VPB", cx + GRID, top),
                        ("VGND", cx - GRID, bot), ("VNB", cx + GRID, bot)):
        if nm not in ports:
            continue
        up = edge == top
        # the lead touches the drawing only where its outer edge lies right under the pin (box edge,
        # flat gate top); elsewhere it stops short, so it never runs across internal wiring
        hit, outer = s.surface(x, up), (e0 if up else e1)
        inner = hit if hit is not None and abs(hit - outer) <= 1 else edge + (8 if up else -8)
        s.lines.append((x, edge, x, inner))
        s.pins.append((nm, x, edge))
        s.texts.append((x, edge + (-8 if up else 8), "Center", 0, nm))
    if 3 in s.windows:          # the value (cell name) moves below the bottom supply labels
        s.windows[3] = (cx, bot + 24, "Center", 1)


def write_asy(path: Path, s: Sym, value: str, desc: str, order) -> None:
    out = ["Version 4", "SymbolType CELL"]
    out += [f"LINE Normal {a} {b} {c} {d}" for a, b, c, d in s.lines]
    out += ["CIRCLE Normal " + " ".join(map(str, c)) for c in s.circles]
    out += ["ARC Normal " + " ".join(map(str, a)) for a in s.arcs]
    out += [f"TEXT {x} {y} {j} {sz} {t}" for x, y, j, sz, t in s.texts]
    for k in sorted(s.windows):
        x, y, j, sz = s.windows[k]
        out.append(f"WINDOW {k} {x} {y} {j} {sz}")
    out += [f"SYMATTR Value {value}", "SYMATTR Prefix X", f"SYMATTR Description {desc}"]
    pos = {nm: (x, y) for nm, x, y in s.pins}
    for i, nm in enumerate(order, 1):
        x, y = pos[nm]
        out += [f"PIN {x} {y} NONE 0", f"PINATTR PinName {nm}", f"PINATTR SpiceOrder {i}"]
    path.write_text("\n".join(out) + "\n", newline="\n")


def build_symbols(lib: str, cells, hd_draw: dict, log: dict) -> dict:
    """Write both flavours for one library; return {family: (ports, drawing-source)} for reuse."""
    name = LIBS[lib]["name"]
    fams: dict[str, list] = {}
    for c, ports, _ in cells:
        pre = c.split("__")[0]
        fams.setdefault((pre, family(c, pre)), []).append((c, ports))
    xdir = SRC / "libs.tech" / "xschem" / "sky130_stdcells"
    draws = {}
    for flavour in ("", "_global"):
        d = SYMS / f"{name}{flavour}"
        d.mkdir(parents=True, exist_ok=True)
        for p in d.glob("*.asy"):
            p.unlink()
    for (pre, fam), members in sorted(fams.items()):
        groups: dict[tuple, list] = {}
        for c, ports in members:
            groups.setdefault(tuple(ports), []).append(c)
        for gi, (ports, names) in enumerate(sorted(groups.items(), key=lambda kv: kv[1][0])):
            ports = list(ports)
            logic = [p for p in ports if p not in SUPPLY]
            sym_name = f"{pre}__{fam}" + (f"_{gi + 1}" if len(groups) > 1 else "")
            sizes = [n[len(pre) + 2 + len(fam):].lstrip("_") or "-" for n in names]
            default = next((n for n in names if n.endswith("_1")), names[0])
            src = "box"
            x = None
            if lib == "hd":
                for n in [default] + names:
                    f = xdir / f"{n[len(pre) + 2:]}.sym"
                    if f.exists():
                        x = parse_sym(f)
                        break
                if x is not None and sorted(nm for nm, *_ in x["pins"]) != sorted(logic):
                    log["order_mismatch"].append(default)
                    x = None
                if x is not None:
                    src = "xschem"
                    draws[fam] = (logic, x)
            elif fam in hd_draw and hd_draw[fam][0] == logic:
                x = hd_draw[fam][1]
                src = "hd"
            if x is None:
                ins, outs, tops, seen_sup = [], [], [], False
                for p in ports:
                    if p in SUPPLY:
                        seen_sup = True
                    elif p in EXTRA_SUPPLY:
                        tops.append(p)
                    elif not seen_sup:
                        ins.append(p)
                    else:
                        outs.append(p)
            log["src"][src] = log["src"].get(src, 0) + 1
            for flavour in ("", "_global") if logic else ("",):
                s = from_xschem(x) if x is not None else box_sym(ins, outs, tops)
                snap(s)
                if flavour:
                    order, value = logic, default + "_g"
                    need = (f'Needs .lib "sky130_ltspice.lib" <corner> and .include '
                            f'"stdcells/{name}_global.lib"; VGND=VNB=0, VPWR=VPB={LIBS[lib]["gpwr"]}')
                else:
                    add_supply_pins(s, ports)
                    order, value = ports, default
                    need = f'Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/{name}.lib"'
                desc = (f"{name} {fam}{flavour and ' (global supplies)'}, drive strengths: "
                        f"{' '.join(sizes)} (edit the Value). {need}")
                write_asy(SYMS / f"{name}{flavour}" / f"{sym_name}{'_g' if flavour else ''}.asy",
                          s, value, desc, order)
    return draws


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fetch", action="store_true", help="refresh out/stdcells/_src from the container")
    a = ap.parse_args()
    if a.fetch or not SRC.exists():
        fetch()
    OUT.mkdir(parents=True, exist_ok=True)
    report = ["# Standard-cell conversion log", "", f"Source: {pdk_version()}", ""]
    hd_draw = {}
    for lib in ("hd", "hvl"):
        cells = read_cells(lib)
        log = {"special": 0, "zero_junction": 0, "order_mismatch": [], "src": {}}
        write_lib(lib, cells, log)
        write_global(lib, cells)
        draws = build_symbols(lib, cells, hd_draw, log)
        if lib == "hd":
            hd_draw = draws
        report += [f"## {LIBS[lib]['name']}", "",
                   f"* cells: {len(cells)}",
                   f"* special_* FET instances renamed: {log['special']}",
                   f"* FET instances given ad=as=pd=ps=0 nrd=nrs=0: {log['zero_junction']}",
                   "* symbols by drawing source: " + ", ".join(f"{k} {v}" for k, v in sorted(log["src"].items())),
                   "* xschem pins differ from the netlist ports (box used): "
                   + (", ".join(log["order_mismatch"]) or "none"), ""]
    (OUT / "convert_stdcells_log.md").write_text("\n".join(report), newline="\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
