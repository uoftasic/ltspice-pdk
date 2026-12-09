"""Compare the generated GF180D library with the original GF180D ngspice models."""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path

import numpy as np

from inventory import MAIN, resolved
from simulators import CONTAINER, LTSPICE
from spice_parse import NGSPICE, ROOT, load
from validation_io import Runner
from verify_nf_bins import CORNERS, DEVICES, model_bins, selection_cases


FREQUENCY = 1e6
AC = f".ac lin 1 {FREQUENCY:g} {FREQUENCY:g}"
DC = ".dc vscan 0 100 1"
FAMILIES = ("core", "diodes", "passives", "bjts", "moscaps", "ldmos")
LIMITS = {"diode_nd2ps_03v3": 12, "diode_pd2nw_03v3": 12, "diode_nd2ps_06v0": 12,
          "diode_pd2nw_06v0": 12, "diode_nw2ps_03v3": 12, "diode_nw2ps_06v0": 15,
          "diode_pw2dw": 16, "diode_dw2ps": 32, "sc_diode": 18}


@dataclass(frozen=True)
class Error:
    family: str
    metric: str
    device: str
    label: str
    corner: str
    temperature: int
    relative: float
    full_scale: float
    index: int
    ref: float
    test: float


def add(rows, family, metric, device, label, corner, temp, ref, test, floor=0) -> None:
    ref, test = np.asarray(ref, dtype=float), np.asarray(test, dtype=float)
    delta = np.abs(test - ref)
    good = np.abs(ref) > floor
    relative = np.divide(delta, abs(ref), out=np.zeros_like(delta), where=good)
    index = int(np.argmax(relative if np.any(good) else delta))
    peak = float(np.max(abs(ref)))
    rows.append(Error(family, metric, device, label, corner, temp, float(relative[index]),
                      float(np.max(delta)) / max(peak, 1e-300), index, float(ref[index]), float(test[index])))


def current(raw: dict, source: str) -> np.ndarray:
    return raw[f"i({source})"]


def cap(raw: dict, source: str, index: int = 0) -> float:
    return float(-current(raw, source).imag[index] / (2 * math.pi * FREQUENCY))


def ac_current(raw: dict, source: str) -> float:
    return float(-current(raw, source).real[0])


def scan_dc(node, at_start, at_end):
    return [f"Voffset{node} off{node} 0 {at_start:.14g}",
            f"Escan{node} {node} off{node} scan 0 {(at_end - at_start) / 100:.14g}"]


def geometry(l, w, nf, dss=False):
    ext = 0.18e-6
    nd, ns = (nf + 1) // 2, (nf + 2) // 2
    vals = (nd*w/nf*ext, ns*w/nf*ext, 2*nd*(w/nf+ext), 2*ns*(w/nf+ext), ext/w, ext/w)
    return " ".join(f"{key}={v:.14g}" for key, v in zip(("ad", "as", "pd", "ps", "nrd", "nrs"), vals, strict=True))


def mos_sizes(corner, category, quick, spot=False):
    if category == "ldmos":
        return [(name, l, w, nf) for name in ("nfet_10v0_asym", "pfet_10v0_asym")
                for l, w, nf in ((0.6e-6, 25e-6, 1), (0.6e-6, 25e-6, 4), (2e-6, 12e-6, 2), (10e-6, 40e-6, 1))]
    deck = resolved(NGSPICE, MAIN, CORNERS[corner])
    cases = selection_cases(model_bins(deck))
    if quick or spot:
        cases = [case for case in cases if case.stage == "center"]
        names = set()
        keep = []
        for case in cases:
            if case.device not in names:
                names.add(case.device)
                keep.append(case)
        cases = keep
    else:
        cases = [case for case in cases if case.stage in {"center", "near limits", "fingers"} or
                 case.stage.endswith((" exact", " below", " above"))]
    result = [(case.device, *case.geometry, case.nf) for case in cases]
    result += [(name, 0.64e-6 if name.startswith("n") else 0.53e-6, 4e-6, nf)
               for name in ("nfet_05v0", "pfet_05v0") for nf in (1, 4)]
    result += [(name, values[1], 8e-6, nf) for name, values in DEVICES.items() if name in
               {"nfet_03v3", "pfet_03v3", "nfet_06v0", "pfet_06v0"} for nf in (1, 4)]
    result += [(name + "_dss", values[1], 8e-6, nf) for name, values in DEVICES.items() if name in
               {"nfet_03v3", "pfet_03v3", "nfet_06v0", "pfet_06v0"} for nf in (1, 4)]
    return result


def mos(runner, rows, corner, temp, category, quick=False, spot=False, modes=None):
    sizes = mos_sizes(corner, category, quick, spot)
    family = "ldmos" if category == "ldmos" else "mos"
    # One group per family/corner/bias lets both simulators share a sweep source.
    for mode in modes or ("idvg_low", "idvg_high", "idvd_035", "idvd_060", "idvd_100", "cgg", "cdd"):
        if quick and mode not in {"idvg_high", "cgg", "cdd"}:
            continue
        is_cap = mode in {"cgg", "cdd"}
        included = sizes
        if is_cap and len(sizes) > 60:
            included = sizes[::max(1, len(sizes)//60)] + sizes[-20:]
        separate = category == "ldmos" and temp != 125 and (mode == "idvg_low" or (is_cap and temp != 27))
        groups = [[size] for size in included] if separate else [included]
        for group_index, group in enumerate(groups):
            details, lines, probes = [], ["Vscan scan 0 0"], []
            for index, ((name, l, w, nf), bias) in enumerate(product(group, (0.15, 0.5, 0.9) if is_cap else (1,))):
                tag = str(index)
                negative = name.startswith("p")
                pol = -1 if negative else 1
                vdmax = 10 if family == "ldmos" else DEVICES[name.removesuffix("_dss")][2]
                vgmax = 5 if family == "ldmos" else vdmax
                if mode.startswith("idvg"):
                    lines += scan_dc(f"g{tag}", 0, pol*vgmax)
                    lines.append(f"Vd{tag} d{tag} 0 {pol*(0.05 if mode.endswith('low') else vdmax):g}")
                    source = "vd" + tag
                elif mode.startswith("idvd"):
                    lines += scan_dc(f"ds{tag}", 0, pol*vdmax)
                    lines += [f"Vd{tag} d{tag} ds{tag} 0", f"Vg{tag} g{tag} 0 {pol*vgmax*int(mode[-3:])/100:g}"]
                    source = "vd" + tag
                else:
                    vg = pol*vgmax*(bias if mode == "cgg" else 0.2)
                    vd = pol*vdmax*(bias if mode == "cdd" else 0.05)
                    lines += [f"Vd{tag} d{tag} 0 {vd:g} ac {int(mode=='cdd')}",
                              f"Vg{tag} g{tag} 0 {vg:g} ac {int(mode=='cgg')}"]
                    source = ("vg" if mode == "cgg" else "vd") + tag
                auto = "" if family == "ldmos" else geometry(l, w, nf)
                lines.append(f"X{tag} d{tag} g{tag} 0 0 {name} l={l:.14g} w={w:.14g} nf={nf} {auto}".rstrip())
                probes.append(f"i({source})")
                details.append((name, f"L/W={l*1e6:.8g}/{w*1e6:.8g} µm nf={nf}" + (f" bias={bias}" if is_cap else ""), source, vgmax))
            suffix = f"_{group_index}" if len(groups) > 1 else ""
            a, b = runner.comparison(f"{category}_{corner}_{temp}_{mode}{suffix}", f"GF180 {category} {mode}", corner, temp,
                                     {family}, lines, lines, probes, AC if is_cap else DC)
            for name, detail, source, vgmax in details:
                if is_cap:
                    add(rows, category, mode, name, detail, corner, temp, [cap(a, source)], [cap(b, source)], floor=1e-17)
                    continue
                x, y = abs(current(a, source)), abs(current(b, source))
                add(rows, category, mode, name, detail, corner, temp, x, y, floor=1e-9)
                if mode.startswith("idvg"):
                    keep = (x > 1e-9) & (y > 1e-9)
                    dx, dy = np.gradient(x, vgmax/100), np.gradient(y, vgmax/100)
                    keep &= dx > 0.05*x
                    if np.any(keep):
                        add(rows, category, "gm/Id " + mode, name, detail, corner, temp, dx[keep]/x[keep], dy[keep]/y[keep])


def diodes(runner, rows, corner, temp, quick=False):
    for mode in ("iv", "cv"):
        combos = product(LIMITS.items(), ((4e-12, 8e-6, 1), (100e-12, 40e-6, 2)), (0, -1, -4) if mode == "cv" else (0,))
        a_lines, b_lines, probes, details = ["Vscan scan 0 0"], ["Vscan scan 0 0"], [], []
        for i, ((name, limit), (area, pj, m), bias) in enumerate(combos):
            if mode == "iv":
                bias_sources = [*scan_dc(f"dp{i}", -limit, 1), f"Vs{i} d{i} dp{i} 0"]
            else:
                bias_sources = [f"Vs{i} d{i} 0 {bias:g} ac 1"]
            ng = f"D{i} d{i} 0 {name} area={area:.12g} pj={pj:.12g} m={m}"
            lt = "X" + ng[1:]
            a_lines += [*bias_sources, ng]
            b_lines += [*bias_sources, lt]
            probes.append(f"i(vs{i})")
            details.append((name, f"area/pj={area*1e12:g}/{pj*1e6:g} m={m}", f"vs{i}", limit, bias))
        a, b = runner.comparison(f"diodes_{corner}_{temp}_{mode}", f"GF180 diodes {mode}", corner, temp,
                                 {"diode"}, a_lines, b_lines, probes, AC if mode == "cv" else DC)
        for name, label, probe, limit, bias in details:
            if mode == "cv":
                add(rows, "diodes", "C(V)", name, f"{label}, bias={bias}", corner, temp, [cap(a, probe)], [cap(b, probe)], 1e-17)
                continue
            x, y = current(a, probe), current(b, probe)
            volts = np.linspace(-limit, 1, len(x))
            for metric, keep, floor in (("forward current", volts > 0, 1e-10),
                                        ("reverse leakage", (volts < 0) & (abs(x) < 1e-6), 1e-13),
                                        ("breakdown current", (volts < 0) & (abs(x) >= 1e-6), 1e-6)):
                if np.any(keep):
                    add(rows, "diodes", metric, name, label, corner, temp, x[keep], y[keep], floor)


def passives(runner, rows, corner, temp, quick=False):
    resistors = resolved(NGSPICE, MAIN, "res_typical")
    mim = resolved(NGSPICE, MAIN, "mimcap_typical")
    load(NGSPICE / MAIN, mim, "cap_mim")
    for mode in ("iv", "cap"):
        lines, probes, checks = ["Vscan scan 0 0"], [], []
        for i, (name, m) in enumerate(product((*resistors.subckts, *mim.subckts), (1, 2))):
            is_r = name in resistors.subckts
            body_node = is_r and len(resistors.subckts[name][0].text.split()) >= 5 and resistors.subckts[name][0].text.split()[4] == "3"
            if mode == "iv" and not is_r and not name.startswith(("cap_mim_2f0", "cap_mim_2f0ff")):
                continue
            if mode == "cap" and is_r and not body_node:
                continue
            test_body = mode == "cap" and is_r
            nodes = f"d{i} 0" + (f" b{i}" if body_node else "")
            source = f"vs{i}"
            if mode == "iv":
                lines += [*scan_dc(f"dp{i}", -2, 2), f"V{source[1:]} d{i} dp{i} 0"]
                if body_node:
                    # Keep the diffusion/body diodes reverse biased or at zero for R I–V.
                    guard = 2 if name.startswith("pplus") else -2 if name.startswith(("nplus", "nwell")) else 0
                    lines.append(f"Vbody{i} b{i} 0 {guard}")
            elif test_body:
                lines += [f"V{source[1:]} b{i} 0 0 ac 1", f"Vbias{i} d{i} 0 0"]
            else:
                lines.append(f"V{source[1:]} d{i} 0 0.6 ac 1")
            size = "r_length=10u r_width=1u" if is_r else "c_length=10u c_width=10u"
            if name == "efuse":
                size = "pblow=0.5"
            lines.append(f"X{i} {nodes} {name} {size} m={m}")
            probes.append(f"i({source})")
            checks.append((name, m, source, test_body))
        a, b = runner.comparison(f"passives_{corner}_{temp}_{mode}", f"GF180 passives {mode}", corner, temp,
                                 {"res", "mim", "legacy"}, lines, lines, probes, DC if mode == "iv" else AC)
        for name, m, source, test_body in checks:
            if mode == "iv":
                add(rows, "passives", "I(V)", name, f"m={m}", corner, temp, current(a, source), current(b, source), 1e-10)
            else:
                add(rows, "passives", "Body C" if test_body else "MIM C", name, f"m={m}", corner, temp,
                    [cap(a, source)], [cap(b, source)], 1e-17)


def moscaps(runner, rows, corner, temp, quick=False):
    deck = resolved(NGSPICE, MAIN, "moscap_typical")
    ng, lt, probes, details = [], [], [], []
    for i, (name, level, m) in enumerate(product(deck.subckts, (-1, -0.6, -0.2, 0, 0.2, 0.6, 1), (1, 2))):
        bias = level * (3.3 if "03v3" in name else 6)
        source = f"vdrive{i}"
        driver = f"{source} in{i} 0 {bias:.12g} ac 1"
        cell = f"in{i} 0 {name} c_length=10u c_width=4u"
        # ngspice 47 misparses its generated dependent source when m is explicitly passed to these cells.
        ng += [driver, *(f"X{i}_{j} {cell}" for j in range(m))]
        lt += [driver, f"X{i} {cell} m={m}"]
        probes.append(f"i({source})")
        details.append((name, bias, m, source))
    a, b = runner.comparison(f"moscaps_{corner}_{temp}", "GF180 MOS-cap C-V", corner, temp, {"moscap"},
                             ng, lt, probes, AC)
    for name, bias, m, source in details:
        add(rows, "moscaps", "C(V)", name, f"bias={bias:g} V m={m}", corner, temp, [cap(a, source)], [cap(b, source)], 1e-18)


def bjts(runner, rows, corner, temp, quick=False):
    deck = resolved(NGSPICE, MAIN, "bjt_" + (corner if corner in {"ss", "ff"} else "typical"))
    modes = ("gummel", "cbe", "cbc") if quick else ("gummel", "output", "cbe", "cbc")
    for mode in modes:
        ac = mode.startswith("c")
        sweep = not ac
        biases = ((0.65, 0.70, 0.75, 0.80) if mode == "output" else
                  (-1, -0.5, 0, 0.3, 0.6) if mode == "cbe" else (0, 0.5, 1, 2, 4) if mode == "cbc" else (0,))
        groups = ([[name for name in deck.subckts if name.startswith(p)] for p in ("npn", "pnp")]
                  if mode == "gummel" and not quick else [list(deck.subckts)])
        for group_index, group in enumerate(groups):
            lines, probes, details = ["Vscan scan 0 0"], [], []
            for i, (name, bias) in enumerate(product(group, biases)):
                p = -1 if name.startswith("pnp") else 1
                if mode == "gummel":
                    lines += [*scan_dc(f"input{i}", p*0.2, p*1.02), f"Vb{i} b{i} input{i} 0",
                              f"Ec{i} u{i} 0 input{i} 0 1", f"Vc{i} c{i} u{i} 0"]
                elif mode == "output":
                    lines += [f"Vb{i} b{i} 0 {p*bias:g}", *scan_dc(f"u{i}", 0, p*5), f"Vc{i} c{i} u{i} 0"]
                else:
                    vbe, vce = ((p*bias, p*2) if mode == "cbe" else (0, p*bias))
                    lines += [f"Vb{i} b{i} 0 {vbe:g} ac {int(mode=='cbe')}",
                              f"Vc{i} c{i} 0 {vce:g} ac {int(mode=='cbc')}"]
                nodes = f"c{i} b{i} 0" + (" 0" if name.startswith("npn") else "")
                lines.append(f"X{i} {nodes} {name}")
                probes.extend([f"i(vc{i})", f"i(vb{i})"])
                details.append((name, bias, i))
            a, b = runner.comparison(f"bjts_{corner}_{temp}_{mode}_{group_index}", f"GF180 BJT {mode}", corner,
                                     temp, {"bjt"}, lines, lines, probes, DC if sweep else AC)
            for name, bias, i in details:
                if ac:
                    source = ("vb" if mode == "cbe" else "vc") + str(i)
                    add(rows, "bjts", mode, name, f"bias={bias:g} V", corner, temp, [cap(a, source)], [cap(b, source)], 1e-17)
                else:
                    ia, ib = abs(current(a, f"vc{i}")), abs(current(b, f"vc{i}"))
                    add(rows, "bjts", mode + " Ic", name, f"bias={bias:g} V", corner, temp, ia, ib, 1e-8)
                    if mode == "gummel":
                        ba, bb = abs(current(a, f"vb{i}")), abs(current(b, f"vb{i}"))
                        add(rows, "bjts", "Gummel Ib", name, "Vbc=0", corner, temp, ba, bb, 1e-9)
                        volt = np.linspace(0.2, 1.02, len(ia))
                        for level in (1e-6, 10e-6, 100e-6):
                            if min(ia[-1], ib[-1]) <= level or max(ia[0], ib[0]) >= level:
                                continue
                            va, vb = np.interp(np.log(level), np.log(np.maximum(ia, 1e-300)), volt), np.interp(np.log(level), np.log(np.maximum(ib, 1e-300)), volt)
                            beta_a, beta_b = level / np.interp(va, volt, ba), level / np.interp(vb, volt, bb)
                            add(rows, "bjts", "Vbe at Ic", name, f"Ic={level:g}", corner, temp, [va], [vb])
                            add(rows, "bjts", "β at Ic", name, f"Ic={level:g}", corner, temp, [beta_a], [beta_b])


def render(rows, quick):
    by_metric = defaultdict(list)
    for row in rows:
        by_metric[row.family, row.metric].append(row)
    lines = ["# GF180D cross-simulator validation", "",
             "Reference ngspice 47 runs the original PDK in iic-osic-tools. LTspice 24.1.9 runs serially.",
             "The relative-error thresholds run from 1 nA for MOS current to 0.1 pA for reverse diode leakage.",
             "Full-scale errors use the peak magnitude of each reference trace.", ""]
    if quick:
        lines += ["This run uses the reduced smoke-test geometry, bias and temperature matrix.", ""]
    lines += ["| Family | Metric | Worst relative | Worst full-scale | Worst relative case |",
              "|---|---|---:|---:|---|"]
    for (family, metric), group in by_metric.items():
        worst = max(group, key=lambda row: row.relative)
        full = max(row.full_scale for row in group)
        lines.append(f"| {family} | {metric} | {worst.relative*100:.5g}% | {full*100:.5g}% | "
                     f"`{worst.device}` {worst.label}, {worst.corner}, {worst.temperature} °C |")
    lines += ["", "`measurements.json` names each test fixture and records the reference and converted",
              "value at its worst relative sample. See the README Pitfalls for model limits and outlier diagnoses.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=ROOT / "out" / "gf180_ltspice.lib")
    parser.add_argument("--out", type=Path, default=ROOT / "out" / "validation" / "library")
    parser.add_argument("--ltspice", type=Path, default=LTSPICE)
    parser.add_argument("--container", default=CONTAINER)
    parser.add_argument("--families", nargs="+", choices=FAMILIES, default=list(FAMILIES))
    parser.add_argument("--corners", nargs="+", choices=CORNERS, default=list(CORNERS))
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    runner = Runner(args.ltspice, args.container, args.library, args.out, args.reuse)
    rows = []
    for family in args.families:
        corners = args.corners if family in {"core", "ldmos", "bjts", "diodes"} else ["tt"]
        if family in {"diodes", "bjts"}:
            corners = [x for x in corners if x in {"tt", "ss", "ff"}]
        temps = (27,) if args.quick or family in {"core", "ldmos"} else (-40, 27, 125)
        points = list(product(corners, temps))
        if not args.quick and "tt" in args.corners and family in {"core", "ldmos"}:
            points += [("tt", -40), ("tt", 125)]
        for corner, temp in points:
            print(f"{family} {corner} {temp} C", flush=True)
            if family in {"core", "ldmos"}:
                # The hot, low-drain LDMOS reference stalls with sub-fA absolute tolerance.
                active = (Runner(args.ltspice, args.container, args.library, args.out, args.reuse, abstol="1e-12")
                          if family == "ldmos" and temp == 125 else runner)
                mos(active, rows, corner, temp, family, args.quick, temp != 27)
            else:
                {"diodes": diodes, "passives": passives, "bjts": bjts, "moscaps": moscaps}[family](runner, rows, corner, temp, args.quick)
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / "measurements.json").write_text(json.dumps([asdict(row) for row in rows], indent=2, allow_nan=False) + "\n", encoding="utf-8")
            (args.out / "report.md").write_text(render(rows, args.quick), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
