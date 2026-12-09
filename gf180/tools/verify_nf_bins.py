"""Verify GF180 core MOS bin selection, finger count and multiplicity in both simulators."""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import combinations, product
from pathlib import Path

from bintest import baked_card
from inventory import MAIN, resolved
from simulators import CONTAINER, CONTAINER_MODELS, CONTAINER_NGSPICE, LTSPICE, docker_exec, read_log, read_lt_single_point, run_lt
from spice_expr import Evaluator, number
from spice_parse import NGSPICE, ROOT, Deck, ModelCard


OUT = ROOT / "out" / "nf_bins"
CORNERS = {"tt": "typical", "ss": "ss", "ff": "ff", "sf": "sf", "fs": "fs"}
NUDGE = 1 + 1e-9
NG_BIN_TOLERANCE = 1e-9
FREQUENCY = 1e6
# Device wrappers, their BSIM4 cores, nominal test lengths and voltage ratings.
DEVICES = {
    "nfet_03v3": ("nfet_03v3", 0.34e-6, 3.3),
    "pfet_03v3": ("pfet_03v3", 0.34e-6, 3.3),
    "nfet_06v0": ("nfet_06v0", 0.80e-6, 6.0),
    "pfet_06v0": ("pfet_06v0", 0.80e-6, 6.0),
    "nfet_06v0_nvt": ("nfet_06v0_nvt", 2e-6, 6.0),
    "nfet_05v0": ("nfet_06v0", 0.64e-6, 5.0),
    "pfet_05v0": ("pfet_06v0", 0.53e-6, 5.0),
}


@dataclass(frozen=True)
class Bin:
    card: ModelCard
    low: tuple[float, float]
    high: tuple[float, float]

    @property
    def name(self) -> str:
        return self.card.name

    def contains(self, geometry: tuple[float, float], closed: bool = False) -> bool:
        if closed:
            tolerance = 1e-17
            return all(lo - tolerance <= value <= hi + tolerance
                       for lo, hi, value in zip(self.low, self.high, geometry))
        return all(lo <= value < hi for lo, hi, value in zip(self.low, self.high, geometry))


@dataclass(frozen=True)
class Selection:
    device: str
    stage: str
    geometry: tuple[float, float]
    nf: int = 1


@dataclass(frozen=True)
class Bias:
    device: str
    l: float
    w: float
    vd: float
    vg: float
    nf: int
    m: int


def model_bins(deck: Deck) -> dict[str, list[Bin]]:
    bins = defaultdict(list)
    for card in deck.models:
        if card.mtype in {"nmos", "pmos"}:
            base = card.name.rsplit(".", 1)[0]
            bins[base].append(Bin(card, tuple(number(card.get(k)) for k in ("lmin", "wmin")),
                                  tuple(number(card.get(k)) for k in ("lmax", "wmax"))))
    return dict(bins)


def select(bins: list[Bin], geometry: tuple[float, float]) -> Bin:
    matches = [bin for bin in bins if bin.contains(geometry)]
    if len(matches) != 1:
        raise ValueError(f"Expected unique half-open bin at {geometry}: {[bin.name for bin in matches]}")
    return matches[0]


def select_ng(bins: list[Bin], geometry: tuple[float, float]) -> Bin:
    # ngspice 47 scans the model table in reverse source order. Bounds within 1 nm match.
    return next(bin for bin in reversed(bins) if all(
        lo < value < hi or abs(value - lo) < NG_BIN_TOLERANCE or abs(value - hi) < NG_BIN_TOLERANCE
        for lo, hi, value in zip(bin.low, bin.high, geometry)))


def lt_bounds(bins: list[Bin]) -> dict[str, Bin]:
    """Diagnostic ranges that reproduce ngspice's precedence without changing device L or W."""
    targets = {}
    for axis in (0, 1):
        lows = {bin.low[axis] for bin in bins}
        highs = {bin.high[axis] for bin in bins}
        for edge in lows | highs:
            if edge in lows and edge in highs:
                preferred = next(bin for bin in reversed(bins) if edge in (bin.low[axis], bin.high[axis]))
                shift = -NG_BIN_TOLERANCE if preferred.low[axis] == edge else NG_BIN_TOLERANCE
            else:
                shift = -NG_BIN_TOLERANCE if edge in lows else NG_BIN_TOLERANCE
            targets[axis, edge] = edge + shift
    return {bin.name: replace(bin, low=tuple(targets[i, x] for i, x in enumerate(bin.low)),
                              high=tuple(targets[i, x] for i, x in enumerate(bin.high))) for bin in bins}


def selection_cases(models: dict[str, list[Bin]]) -> list[Selection]:
    result = []
    for device, bins in models.items():
        geometries = {}
        wmin = min(bin.low[1] for bin in bins)
        for bin in bins:
            center = tuple((lo + hi) / 2 for lo, hi in zip(bin.low, bin.high))
            geometries[(center, 1)] = "center"
            for nf in (2, 4):
                if center[1] / nf >= wmin:
                    geometries[(center, nf)] = "fingers"
            for fraction in (1e-6, 1 - 1e-6):
                near = tuple(lo + fraction * (hi - lo) for lo, hi in zip(bin.low, bin.high))
                geometries[(near, 1)] = "near limits"
        for a, b in combinations(bins, 2):
            for axis in (0, 1):
                cross = 1 - axis
                if a.high[axis] == b.low[axis]:
                    edge = a.high[axis]
                elif b.high[axis] == a.low[axis]:
                    edge = b.high[axis]
                else:
                    continue
                lo, hi = max(a.low[cross], b.low[cross]), min(a.high[cross], b.high[cross])
                if lo >= hi:
                    continue
                offsets = [(-1.5, "below tolerance"), (-0.5, "below"), (0, "exact"),
                           (0.5, "above"), (1.5, "above tolerance")]
                for offset, side in offsets:
                    values = [0.0, 0.0]
                    values[axis], values[cross] = edge + offset * NG_BIN_TOLERANCE, (lo + hi) / 2
                    dimensions = "L" if axis == 0 else "W"
                    geometries[(tuple(values), 1)] = f"{dimensions} edge {side}"
        result.extend(Selection(device, stage, geo, nf) for (geo, nf), stage in geometries.items())
    return result


def electrical_cases() -> list[Bias]:
    cases = []
    for device, (_, length, rating) in DEVICES.items():
        polarity = 1 if device.startswith("n") else -1
        for width, (vd, vg), (nf, m) in product((4e-6, 12e-6), ((0.1, 0.5 * rating), (0.8 * rating, rating)),
                                               ((1, 1), (2, 1), (4, 1), (4, 2))):
            cases.append(Bias(device, length, width, polarity * vd, polarity * vg, nf, m))
    return cases


def circuit_bias(case: Bias, tag: str, model: str, ng: bool, excite: str = "") -> list[str]:
    w, nf = case.w, case.nf
    d = 0.18e-6
    shared = ((nf + 1) // 2, (nf + 2) // 2)
    geometry = {"ad": shared[0] * w / nf * d, "as": shared[1] * w / nf * d,
                "pd": 2 * shared[0] * (w / nf + d), "ps": 2 * shared[1] * (w / nf + d),
                "nrd": d / w, "nrs": d / w}
    params = " ".join(f"{name}={value:.15g}" for name, value in geometry.items())
    instance = "x" if ng else "m"
    return [f"vd{tag} d{tag} 0 {case.vd:.12g} ac {int(excite == 'd')}",
            f"vg{tag} g{tag} 0 {case.vg:.12g} ac {int(excite == 'g')}",
            f"{instance}{tag} d{tag} g{tag} 0 0 {model} l={case.l:.12g} w={w:.12g} nf={nf} m={case.m} {params}"]


def write_net(path: Path, lines: list[str], reuse: bool = False) -> str:
    source = "\n".join([*lines, ".end", ""])
    if reuse:
        if path.read_text(encoding="ascii") != source:
            raise ValueError(f"Saved deck differs from the expected deck: {path}")
    else:
        path.write_text(source, encoding="ascii", newline="\n")
    return source


def batches(values, size: int = 15):
    items = list(values)
    return (items[i:i + size] for i in range(0, len(items), size))


def run_ng(corner: str, cases: list[Selection], bias: list[Bias], container: str, directory: Path,
           reuse: bool = False) -> dict:
    lines = ["* GF180 core MOS tests on the original ngspice PDK",
             f".include {CONTAINER_MODELS}/design.ngspice", f".lib {CONTAINER_MODELS}/{MAIN} {CORNERS[corner]}",
             "Vdn dn 0 0.1", "Vgn gn 0 1.5", "Vdp dp 0 -0.1", "Vgp gp 0 -1.5"]
    for idx, case in enumerate(cases):
        p = case.device[0]
        l, w = case.geometry
        lines.append(f"xb{idx} d{p} g{p} 0 0 {case.device} l={l:.12g} w={w:.12g} nf={case.nf}")
    for idx, case in enumerate(bias):
        for excite in ("g", "d"):
            lines.extend(circuit_bias(case, f"{excite}{idx}", case.device, True, excite))
    lines += [".control", "set numdgt=15", "set width=240", "op"]
    for chunk in batches(f"m.xb{i}.m0" for i in range(len(cases))):
        lines.append("show " + " ".join(chunk) + " : model")
    for chunk in batches(f"i(vdg{i})" for i in range(len(bias))):
        lines.append("print " + " ".join(chunk))
    lines.append(f"ac lin 1 {FREQUENCY:g} {FREQUENCY:g}")
    for idx in range(len(bias)):
        lines += [f"let cgg{idx} = -imag(i(vgg{idx}))/{2 * math.pi * FREQUENCY:.16g}",
                  f"let cdd{idx} = -imag(i(vdd{idx}))/{2 * math.pi * FREQUENCY:.16g}"]
    for chunk in batches(f"c{axis}{i}" for i in range(len(bias)) for axis in ("gg", "dd")):
        lines.append("print " + " ".join(chunk))
    source = write_net(directory / f"{corner}.cir", [*lines, "quit", ".endc"], reuse)
    log_path = directory / f"{corner}.log"
    if reuse:
        log = log_path.read_text(encoding="utf-8")
    else:
        log = docker_exec(container, CONTAINER_NGSPICE, "-n", "-b", stdin=source)
        log_path.write_text(log, encoding="utf-8")
    selected = {}
    for devices, models in re.findall(r"^\s*device +([^\n]+)\n\s*model +([^\n]+)", log, re.M):
        for device, model in zip(devices.split(), models.split(), strict=True):
            idx = re.fullmatch(r"m\.xb(\d+)\.m0", device)
            if idx:
                selected[int(idx[1])] = model
    values = {name: float(value) for name, value in re.findall(
        r"^\s*(i\(vdg\d+\)|c(?:gg|dd)\d+)\s*=\s*([-+0-9.eE]+)\s*$", log, re.M | re.I)}
    if len(selected) != len(cases) or len(values) != len(bias) * 3:
        raise RuntimeError(f"Incomplete ngspice {corner}: {len(selected)}/{len(cases)} bins, "
                           f"{len(values)}/{len(bias) * 3} measurements. See {directory / f'{corner}.log'}")
    return {"bins": selected, "id": [abs(values[f"i(vdg{i})"]) for i in range(len(bias))],
            **{metric: [values[f"{metric}{i}"] for i in range(len(bias))] for metric in ("cgg", "cdd")}}


def measure_lt(exe: Path, path: Path, lines: list[str], analysis: str, reuse: bool) -> dict:
    write_net(path, [*lines, ".options numdgt=15", analysis], reuse)
    if reuse:
        status, log = 0, read_log(path.with_suffix(".log"))
    else:
        status, log = run_lt(exe, path, timeout=180)
    if status or "Total elapsed time:" not in log or re.search(r"ignored|ignoring|unknown|unrecognized", log, re.I):
        raise RuntimeError(f"LTspice diagnostics in {path.with_suffix('.log')}")
    return read_lt_single_point(path.with_suffix(".raw"))


def run_lt_corner(corner: str, deck: Deck, models: dict[str, list[Bin]], cases: list[Selection],
                  bias: list[Bias], exe: Path, directory: Path, reuse: bool = False) -> dict:
    env = Evaluator(deck.params)
    native_cards = []
    selector_cards = []
    references = {}
    all_adjusted = {}
    for group, (base, bins) in enumerate(models.items()):
        adjusted = lt_bounds(bins)
        all_adjusted.update(adjusted)
        for idx, bin in enumerate(bins):
            sign = 1 if base.startswith("n") else -1
            suffix = bin.name.rsplit(".", 1)[1]
            ref = f"ref{group}_{idx}"
            native_cards.append(baked_card(bin.card, env, bin.name, True, 0))
            selector_cards.append(baked_card(bin.card, env, f"sel{base}.{suffix}", True, 0.05 * idx * sign))
            bounds = adjusted[bin.name]
            params = dict(zip(("lmin", "wmin", "lmax", "wmax"), (*bounds.low, *bounds.high)))
            fit = replace(bin.card, params=[(key, f"{params[key]:.15g}" if key in params else value)
                                             for key, value in bin.card.params])
            selector_cards.append(baked_card(fit, env, f"fit{base}.{suffix}", True, 0.05 * idx * sign))
            selector_cards.append(baked_card(bin.card, env, ref, False, 0.05 * idx * sign))
            references[bin.name] = ref
    dc = ["* GF180 LTspice bin selectors and unmodified core DC comparison", *native_cards, *selector_cards,
          "Vdn dn 0 0.1", "Vgn gn 0 1.5", "Vdp dp 0 -0.1", "Vgp gp 0 -1.5"]
    checks = {}
    for idx, case in enumerate(cases):
        geometries = {"raw": case.geometry, "adjusted": case.geometry}
        if case.stage.endswith("exact"):
            geometries["nudged"] = tuple(value * NUDGE for value in case.geometry)
        bins = models[case.device]
        for variant, geometry in geometries.items():
            l, w = geometry
            candidates = [bin.name for bin in bins if bin.contains(geometry, closed=True)
                          or bin.contains((l, w / case.nf), closed=True)
                          or variant == "adjusted" and all_adjusted[bin.name].contains(geometry, closed=True)]
            tag = f"{variant}{idx}"
            checks[tag] = candidates
            p = case.device[0]
            selector = "fit" if variant == "adjusted" else "sel"
            names = [f"{selector}{case.device}", *(references[name] for name in candidates)]
            for j, model in enumerate(names):
                sense = f"s{tag}_{j}"
                dc += [f"v{sense} d{p} {sense} 0", f"m{sense} {sense} g{p} 0 0 {model} "
                       f"l={l:.12g} w={w:.12g} nf={case.nf}"]
    ac = ["* GF180 LTspice small-signal capacitance with native nf", *native_cards]
    for idx, case in enumerate(bias):
        core = DEVICES[case.device][0]
        dc.extend(circuit_bias(case, f"b{idx}", core, False))
        for excite in ("g", "d"):
            ac.extend(circuit_bias(case, f"{excite}{idx}", core, False, excite))
    dc_values = measure_lt(exe, directory / f"{corner}_dc.net", dc, ".op", reuse)
    ac_values = measure_lt(exe, directory / f"{corner}_ac.net", ac, f".ac lin 1 {FREQUENCY:g} {FREQUENCY:g}", reuse)
    selected = {}
    for tag, candidates in checks.items():
        match = [name for j, name in enumerate(candidates, 1) if
                 math.isclose(dc_values[f"i(vs{tag}_0)"], dc_values[f"i(vs{tag}_{j})"], rel_tol=1e-9, abs_tol=1e-17)]
        if len(match) != 1:
            raise ValueError(f"Ambiguous LTspice bin in {corner} {tag}: {match}; candidate bins {candidates}")
        selected[tag] = match[0]
    result = {"bins": selected, "id": [abs(dc_values[f"i(vdb{i})"]) for i in range(len(bias))]}
    for excite, metric in (("g", "cgg"), ("d", "cdd")):
        result[metric] = [-ac_values[f"i(v{excite}{excite}{i})"].imag / (2 * math.pi * FREQUENCY)
                          for i in range(len(bias))]
    return result


def relative(actual: float, reference: float) -> float:
    return abs(actual - reference) / abs(reference)


def verify_width_limit(deck: Deck, exe: Path, container: str, directory: Path) -> list[dict]:
    """Exercise one tolerated and one rejected total width on the original and adjusted decks."""
    bins = model_bins(deck)["nfet_03v3"]
    bin = next(b for b in bins if b.name == "nfet_03v3.12")
    adjusted = lt_bounds(bins)[bin.name]
    env = Evaluator(deck.params)
    fmt_bounds = dict(zip(("lmin", "wmin", "lmax", "wmax"), (*adjusted.low, *adjusted.high)))
    fit = replace(bin.card, params=[(key, f"{fmt_bounds[key]:.15g}" if key in fmt_bounds else value)
                                    for key, value in bin.card.params])
    result = []
    for index, offset in enumerate((0.5e-9, 1.5e-9), 1):
        width = bin.high[1] + offset
        title = "* Total width limit with nf=4, L=0.34 um"
        sources = ["Vd d 0 0.1", "Vg g 0 1.5"]
        ng = [title, f".include {CONTAINER_MODELS}/design.ngspice",
              f".lib {CONTAINER_MODELS}/{MAIN} typical", *sources,
              f"X1 d g 0 0 nfet_03v3 l=0.34u w={width:.12g} nf=4",
              ".control", "op", "show m.x1.m0 : model", "quit", ".endc"]
        ngpath = directory / "ngspice" / f"width_limit_{index}.cir"
        try:
            nglog = docker_exec(container, CONTAINER_NGSPICE, "-n", "-b", stdin=write_net(ngpath, ng))
        except RuntimeError as exc:
            nglog = str(exc)
        ngpath.with_suffix(".log").write_text(nglog, encoding="utf-8")
        if re.search(r"^\s*model\s+nfet_03v3\.12\s*$", nglog, re.M):
            ng_accepted = True
        elif "could not find a valid modelname" in nglog:
            ng_accepted = False
        else:
            raise RuntimeError(f"Unexpected ngspice width-limit exit: {ngpath.with_suffix('.log')}")
        row = {"total_width_m": width, "finger_width_m": width / 4, "ngspice": ng_accepted}
        for label, card in (("raw", bin.card), ("adjusted", fit)):
            lt = [title, *sources, f"M1 d g 0 0 nfet_03v3 l=0.34u w={width:.12g} nf=4",
                  baked_card(card, env, bin.name, True, 0), ".op"]
            path = directory / "ltspice" / f"width_limit_{index}_{label}.net"
            write_net(path, lt)
            status, log = run_lt(exe, path)
            if not status and "point succeeded" in log:
                row[label] = True
            elif re.search(r"length [^\n]+width [^\n]+don't match", log, re.I):
                row[label] = False
            else:
                raise RuntimeError(f"Unexpected LTspice width-limit exit: {path.with_suffix('.log')}")
        result.append(row)
    return result


def summarize(corner: str, cases: list[Selection], bias: list[Bias], lt: dict, ng: dict,
              models: dict) -> dict:
    selected = []
    for idx, case in enumerate(cases):
        expected = select_ng(models[case.device], case.geometry).name
        ng_name, raw = ng["bins"][idx], lt["bins"][f"raw{idx}"]
        nudged = lt["bins"].get(f"nudged{idx}")
        selected.append({**vars(case), "expected": expected, "ngspice": ng_name,
                         "ltspice": raw, "ltspice_nudged": nudged,
                         "ltspice_adjusted_bounds": lt["bins"][f"adjusted{idx}"]})
    electrical = []
    for idx, case in enumerate(bias):
        entry = {**vars(case), "corner": corner}
        for metric in ("id", "cgg", "cdd"):
            left, right = lt[metric][idx], ng[metric][idx]
            entry[metric] = {"ltspice": left, "ngspice": right, "relative_difference": relative(left, right)}
        electrical.append(entry)
    return {"bins": selected, "electrical": electrical}


def report(results: dict) -> str:
    lines = ["# GF180 core MOS finger-count and bin verification", "",
             "Reference is ngspice 47 using the original GF180D model wrappers. LTspice 24.1.9 runs",
             "diagnostic decks with the same nominal cards. This check precedes library conversion.", "",
             "Run `python tools/verify_nf_bins.py` to repeat the test. `results.json` records individual cases.", "",
             "## Bin selection", "",
             "Bin interiors and points near both limits cover every core rectangle. Every shared length and",
             "width edge is measured at the edge and at ±0.5 and ±1.5 nm. Multi-finger cases keep total W fixed",
             "at a bin centre and test `nf=2/4` where W/nf fits the minimum width. ngspice reports the model",
             "name through `show`. For LTspice, a threshold-voltage marker distinguishes adjacent cards.",
             "Unbounded references keep that marker and use the same geometry as the auto-binned device.", "",
             "ngspice 47 in native mode selects by total W. Its parser accepts geometries within 1 nm of",
             "either bound and uses the first matching entry in its model table. For these GF180 decks,",
             "that table searches reverse source order. This gives the 3.3 V devices' upper bins priority",
             "at shared edges and `nfet_06v0`'s lower bin priority at L=0.7 µm.",
             "[ngspice 47 parser source](https://raw.githubusercontent.com/danchitnis/ngspice-sf-mirror/ngspice-47/src/spicelib/parser/inpgmod.c)", "",
             "| Corner | Geometry cases | `nf>1` cases | Cases distinguishing W from W/nf | Raw LTspice mismatches | Nudge mismatches | Adjusted-bound mismatches |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    edge_examples = {}
    deviations = []
    for corner, result in results.items():
        bins = result["bins"]
        models = model_bins(resolved(NGSPICE, MAIN, CORNERS[corner]))
        distinguishes = []
        for entry in bins:
            if entry["nf"] > 1:
                l, w = entry["geometry"]
                finger = select(models[entry["device"]], (l, w / entry["nf"]))
                if finger.name != entry["expected"]:
                    distinguishes.append(entry)
            if entry["ltspice"] != entry["ngspice"]:
                edge_examples.setdefault(entry["stage"], entry)
                if entry["device"] == "nfet_06v0" and entry["stage"] == "L edge exact":
                    edge_examples.setdefault("6 V NMOS length edge", entry)
            if entry["ltspice_adjusted_bounds"] != entry["ngspice"] or entry["ngspice"] != entry["expected"]:
                deviations.append((corner, entry))
        ng_fail = sum(x["ngspice"] != x["expected"] for x in bins)
        lt_fail = sum(x["ltspice"] != x["ngspice"] for x in bins)
        nudged_fail = sum((x["ltspice_nudged"] or x["ltspice"]) != x["ngspice"] for x in bins)
        adjusted_fail = sum(x["ltspice_adjusted_bounds"] != x["ngspice"] for x in bins)
        lines.append(f"| {corner} | {len(bins)} | {sum(x['nf'] > 1 for x in bins)} | {len(distinguishes)} | "
                     f"{lt_fail} | {nudged_fail} | {adjusted_fail} |")
        if ng_fail or any(x["ngspice"] != x["expected"] or x["ltspice"] != x["expected"] for x in distinguishes):
            deviations.append((corner, {"device": "unexpected reference/width basis", "geometry": None, "nf": None}))
    lines += ["", "The nudge column applies `1+1e-9` to L and W only at exact shared edges. In the",
              "adjusted-bound fixture, each shared boundary moves 1 nm toward the lower-priority bin",
              "and each external bound extends 1 nm. The instance dimensions stay at the original values."]
    for stage, entry in sorted(edge_examples.items()):
        l, w = (x * 1e6 for x in entry["geometry"])
        lines += ["", f"{stage}, `{entry['device']}`, L={l:.9g} µm and W={w:.9g} µm. "
                  f"ngspice `{entry['ngspice']}`, raw LTspice `{entry['ltspice']}`, "
                  f"and LTspice with adjusted bounds `{entry['ltspice_adjusted_bounds']}`."]
    for corner, entry in deviations[:10]:
        lines += ["", f"Remaining difference at {corner} for `{entry['device']}` with "
                  f"L/W={entry['geometry']} m and nf={entry['nf']}."]
    if "width_limit" in results.get("tt", {}):
        lines += ["", "### Outside the published width limit", "",
                  "Typical `nfet_03v3`, L=0.34 µm, `nf=4`. The selected bin's Wmax is 100.001 µm.",
                  "Both finger widths fit the original bin table.", "",
                  "| Total W (µm) | W/nf (µm) | ngspice | Raw LTspice | Adjusted LTspice |", "|---:|---:|---|---|---|"]
        for row in results["tt"]["width_limit"]:
            outcomes = ["accepted" if row[key] else "rejected" for key in ("ngspice", "raw", "adjusted")]
            lines.append(f"| {row['total_width_m'] * 1e6:.7g} | {row['finger_width_m'] * 1e6:.9g} | "
                         + " | ".join(outcomes) + " |")
    lines += ["", "## Electrical behavior with native `nf`", "",
              f"Corners {', '.join(results)}, both widths (4 and 12 µm), and two gate/drain biases per device.",
              "The test includes the PDK's 5 V aliases. It passes the installed xschem junction-geometry",
              "formulas to both simulators and measures DC Id plus 1 MHz Cgg and Cdd at the same bias.", "",
              "| Metric | Worst `nf=1` difference | Worst `nf=2/4`, `m=1` difference | Worst multi-finger case |",
              "|---|---:|---:|---|"]
    rows = [entry for data in results.values() for entry in data["electrical"]]
    for metric, label in (("id", "Id"), ("cgg", "Cgg"), ("cdd", "Cdd")):
        single = max(entry[metric]["relative_difference"] for entry in rows if entry["nf"] == 1)
        worst = max((entry for entry in rows if entry["nf"] > 1 and entry["m"] == 1),
                    key=lambda entry: entry[metric]["relative_difference"])
        detail = worst[metric]
        lines.append(f"| {label} | {single * 100:.5g}% | {detail['relative_difference'] * 100:.5g}% | "
                     f"`{worst['device']}` {worst['corner']}, `nf={worst['nf']}`, W={worst['w'] * 1e6:g} µm, "
                     f"Vgs={worst['vg']:g} V, Vds={worst['vd']:g} V. "
                     f"LTspice {detail['ltspice']:.7g}, ngspice {detail['ngspice']:.7g} |")
    single = {(row["corner"], row["device"], row["w"], row["vd"], row["vg"]): row for row in rows if row["nf"] == 1}
    lines += ["", "Changing `nf` at fixed total width changes the device geometry. The table compares",
              "each simulator's `nf=4` values with its own `nf=1` values at the same W and bias.", "",
              "| Simulator | Id ratio range | Cgg ratio range | Cdd ratio range |", "|---|---:|---:|---:|"]
    for sim in ("ngspice", "ltspice"):
        limits = []
        for metric in ("id", "cgg", "cdd"):
            ratios = [row[metric][sim] / single[(row["corner"], row["device"], row["w"], row["vd"], row["vg"])][metric][sim]
                      for row in rows if row["m"] == 1 and row["nf"] == 4]
            limits.append(f"{min(ratios):.4f}–{max(ratios):.4f}×")
        lines.append(f"| {sim} | " + " | ".join(limits) + " |")
    lines += ["", "At `nf=4`, doubling `m` should double all three measurements.", "",
              "| Simulator | Worst departure from exactly 2× |", "|---|---:|"]
    base = {(row["corner"], row["device"], row["w"], row["vd"], row["vg"]): row
            for row in rows if row["m"] == 1 and row["nf"] == 4}
    for sim in ("ngspice", "ltspice"):
        worst = max(relative(row[metric][sim], 2 * base[(row["corner"], row["device"], row["w"], row["vd"], row["vg"])][metric][sim])
                    for row in rows if row["m"] == 2 for metric in ("id", "cgg", "cdd"))
        lines.append(f"| {sim} | {worst * 100:.5g}% |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ltspice", type=Path, default=LTSPICE)
    parser.add_argument("--container", default=CONTAINER)
    parser.add_argument("--corners", nargs="+", choices=CORNERS, default=list(CORNERS))
    parser.add_argument("--reuse-runs", action="store_true", help="Reuse corner outputs if their decks are identical")
    args = parser.parse_args()
    for name in ("ltspice", "ngspice"):
        (OUT / name).mkdir(parents=True, exist_ok=True)
    results = {}
    bias = electrical_cases()
    for corner in args.corners:
        deck = resolved(NGSPICE, MAIN, CORNERS[corner])
        models = model_bins(deck)
        cases = selection_cases(models)
        print(f"{corner}: {len(cases)} bin cases, {len(bias)} bias/finger/multiplicity cases", flush=True)
        ng = run_ng(corner, cases, bias, args.container, OUT / "ngspice", args.reuse_runs)
        lt = run_lt_corner(corner, deck, models, cases, bias, args.ltspice, OUT / "ltspice", args.reuse_runs)
        results[corner] = summarize(corner, cases, bias, lt, ng, models)
    if "tt" in results:
        results["tt"]["width_limit"] = verify_width_limit(resolved(NGSPICE, MAIN, "typical"),
                                                           args.ltspice, args.container, OUT)
    (OUT / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (OUT / "report.md").write_text(report(results), encoding="utf-8")
    print(OUT / "report.md")


if __name__ == "__main__":
    main()
