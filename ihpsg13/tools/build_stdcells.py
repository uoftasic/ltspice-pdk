"""Generate explicit-rail cells for PSP and for native LTspice logic simulation."""

import json
import re
from common import CORNERS, OUT, PDK_COMMIT, ROOT, MODELS, sha256, write
from spice_parse import logical_lines, split_assignments
from fit_logic import GEOS, SOURCE, FIT

DIR = OUT / "stdcells"
LIB = DIR / "sg13g2_logic.lib"
SYMS = OUT / "symbols/sg13g2_stdcell"
OUTPUTS = {"X", "Y", "Z", "Q", "Q_N", "SH", "L_HI", "L_LO", "GCLK"}


def cells():
    result = {}
    for line in SOURCE.read_text().splitlines():
        if line.lower().startswith(".subckt "):
            _, name, *pins = line.split()
            if name in result or pins[-2:] != ["VDD", "VSS"]:
                raise ValueError(line)
            result[name] = pins
    return result


def family(name):
    return re.sub(r"_\d+$", "", name.removeprefix("sg13g2_"))


def drawing(name, pins):
    # Reuse gate outlines with just the two supply pins used by SG13.
    kind = family(name)
    template = ROOT.parent / "sky130/out/symbols/sky130_fd_sc_hd" / f"sky130_fd_sc_hd__{kind}.asy"
    if not re.fullmatch(r"inv|buf|x?n?(and|or)[234]|xnor2", kind) or not template.exists():
        return None
    lines = template.read_text().splitlines()
    roles = {"VPWR": "VDD", "VGND": "VSS"}
    coords = {}
    removed = set()
    for i, line in enumerate(lines):
        if line.startswith("PIN "):
            label = lines[i + 1].split()[-1]
            if label in ("VPB", "VNB"):
                removed.add(tuple(line.split()[1:3]))
                continue
            coords[roles.get(label, label)] = line
    if set(coords) != set(pins):
        return None
    body = []
    for line in lines:
        if line.startswith(("PIN", "SYMATTR")) or line.endswith((" VPB", " VNB")):
            continue
        if line.startswith("LINE ") and any(tuple(line.split()[j : j + 2]) in removed for j in (2, 4)):
            continue
        body.append(line.replace(" VPWR", " VDD").replace(" VGND", " VSS"))
    return body, coords


def symbol(name, pins):
    art = drawing(name, pins)
    if art:
        lines, coords = art
    else:
        ins = [p for p in pins[:-2] if p not in OUTPUTS]
        outs = [p for p in pins[:-2] if p in OUTPUTS]
        height = 32 * (1 + max(1, len(ins), len(outs)))
        # On large cells place the family name between rows of pin labels.
        label_y = height // 2
        if height > 64 and label_y % 32 == 0:
            label_y += 16
        lines = [
            "Version 4",
            "SymbolType CELL",
            f"RECTANGLE Normal 0 0 160 {height}",
            "WINDOW 0 168 -16 Left 1",
            f"WINDOW 3 80 {height+40} Center 1",
            f"TEXT 80 {label_y} Center 1 {family(name).upper()}",
        ]
        coords = {"VDD": "PIN 80 0 TOP 8", "VSS": f"PIN 80 {height} BOTTOM 8"}
        for ports, x, side in ((ins, 0, "LEFT"), (outs, 160, "RIGHT")):
            for i, p in enumerate(ports, 1):
                coords[p] = f"PIN {x} {i*32} {side} 8"
    lines += [
        f"SYMATTR Value {name}",
        "SYMATTR Prefix X",
        f"SYMATTR Description IHP {name}. Use .lib ihp-sg13g2/stdcells/sg13g2_logic.lib tt. Connect VDD and VSS.",
    ]
    for i, p in enumerate(pins, 1):
        lines += [coords[p], f"PINATTR PinName {p}", f"PINATTR SpiceOrder {i}"]
    return write(SYMS / (name + ".asy"), lines)


def antenna():
    # The six area, perimeter and corner branches use native junctions in
    # the logic deck. Preserve their PDK area factors and series resistances.
    models = {}
    for line in logical_lines(MODELS / "diodes.lib"):
        m = re.match(r"\.model (dp?(?:area|perim|corner)) D \((.*)\)", line.text, re.I)
        if m:
            params = dict(split_assignments(m[2]))
            keep = ("tnom", "is", "n", "rs", "cj0", "m", "vj", "fc", "xti", "eg", "tt")
            models[m[1]] = " ".join(f"{k}={params[k]}" for k in keep if k in params)
    for prefix in ("d", "dp"):
        yield f".subckt ihpsc_{prefix}antenna a k l=780n w=780n"
        for suffix, scale in (("area", "l*w/1p"), ("perim", "(l+w)/0.5u"), ("corner", "4")):
            tag = prefix + suffix
            yield f".model ihpsc_{tag} D({models[tag]})"
            yield f"D{tag} a k ihpsc_{tag} {{{scale}}}"
        yield f".ends ihpsc_{prefix}antenna"


def build():
    fit = json.loads(FIT.read_text())
    if fit["source"] != sha256(SOURCE):
        raise ValueError("Logic source changed. Rerun fit_logic.py.")
    source = SOURCE.read_text().splitlines()
    note = [f"* IHP SG13G2 libs.ref/sg13g2_stdcell at {PDK_COMMIT}"]
    outputs = [write(DIR / "sg13g2_stdcell.lib", note + [l.rstrip() for l in source])]
    native = list(antenna())
    for line in source:
        fields = line.split()
        if fields and fields[0].startswith(("XN", "XP")):
            idx = GEOS.index(" ".join(fields[5:]))
            line = " ".join(fields[:5] + [f"ihplogic{idx}"])
        elif fields and fields[0].startswith("XD"):
            if fields[-1] != "m=1":
                raise ValueError("Unsupported antenna multiplicity")
            fields[3] = "ihpsc_" + fields[3]
            line = " ".join(fields[:-1])
        native.append(line.rstrip())
    outputs.append(write(DIR / "sg13g2_logic_cells.lib", note + native))
    lines = note + [
        "* Native switching approximation. Do not use for sign-off or leakage.",
        "* Select one section. No additional model libraries required.",
    ]
    for c in CORNERS:
        lines.append(f".lib {c}")
        for i, geo in enumerate(GEOS):
            vt, kp, lam, rs, cgs, cgd, cdb = fit["corners"][c][geo]
            kind = "nmos" if "nmos" in geo else "pmos"
            if kind == "pmos":
                vt = -vt
            if rs < 0.01:
                rs = 0
            lines += [
                f"* {geo}",
                f".subckt ihplogic{i} d g s b",
                f".model ihpsc{i} {kind} level=1 vto={vt} kp={kp} lambda={lam} rs={rs} rd={rs} gamma=0.35 phi=0.7 tnom=27",
                f"M1 d g s b ihpsc{i} w=100u l=100u",
                f"Cgs g s {cgs}",
                f"Cgd g d {cgd}",
                f"Cdb d b {cdb}",
                f"Csb s b {cdb}",
                "Rpath d s 1T noiseless",
                f".ends ihplogic{i}",
            ]
        lines += ['.include "sg13g2_logic_cells.lib"', f".endl {c}"]
    outputs.append(write(LIB, lines))
    outputs.extend(symbol(n, p) for n, p in cells().items())
    return outputs


if __name__ == "__main__":
    print(len(build()), "standard-cell files")
