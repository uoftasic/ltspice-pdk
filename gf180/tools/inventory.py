"""Inventory the installed GF180 ngspice decks and optionally probe both simulators."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import bintest
import model_probe
from simulators import CONTAINER, CONTAINER_MODELS, CONTAINER_NGSPICE, LTSPICE, docker_exec
from spice_expr import number
from spice_parse import PDK, ROOT, Deck, ModelCard, _strip_inline_comment, load, logical_lines, split_assignments


OUT = ROOT / "out"
TECH = Path("libs.tech/ngspice")
DESIGN = "design.ngspice"
MAIN = "sm141064.ngspice"
LDMOS = "smbb000149.ngspice"
FAMILIES = {
    "Core MOS": (MAIN, ("typical", "ss", "ff", "sf", "fs")),
    "BJT": (MAIN, ("bjt_typical", "bjt_ss", "bjt_ff")),
    "Diode": (MAIN, ("diode_typical", "diode_ss", "diode_ff")),
    "Resistor and eFuse": (MAIN, ("res_typical", "res_ss", "res_ff")),
    "MIM": (MAIN, ("mimcap_typical", "mimcap_ss", "mimcap_ff")),
    "MOS cap": (MAIN, ("moscap_typical", "moscap_ss", "moscap_ff")),
    "Asymmetric 10 V MOS": (LDMOS, ("typical", "ss", "ff", "sf", "fs")),
}
BOUNDS = ("lmin", "lmax", "wmin", "wmax")
PATTERNS = {
    **{f"{key}()": rf"\b{key}\s*\(" for key in ("agauss", "gauss", "aunif", "unif", "nint", "int", "tanh")},
    **{f".{key}": rf"^\s*\.{key}\b" for key in ("if", "elseif", "else", "endif", "func", "option")},
    **{f"{key}=": rf"\b{key}\s*=" for key in ("q", "dtemp", "tlev", "tlevc", "tref", "nkf", "subs", "area", "pj", "perim", "isnoisy", "noise", "delvto", "mulu0", "par", "mult")},
    "temper": r"\btemper\b",
    "^": r"\^",
    "**": r"\*\*",
    "ternary ?": r"\?",
    "== or !=": r"==|!=",
    "zero ibe or ibc": r"\b(?:ibe|ibc)\s*=\s*0(?:\.0*)?(?=\s|$)",
    "BJT tX1/tX2": r"\bt(?:bf|br|nf|nr|ikf|ikr|rb|rbm|rc|re|ne|nc|vaf|var|is|ise|isc)[12]\s*=",
    "diode tunneling assignments": r"\b(?:jtun|jtunsw|ntun|xtitun)\s*=",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def card_info(card: ModelCard) -> dict:
    info = {"name": card.name, "type": card.mtype, "level": card.get("level"), "version": card.get("version"),
            "owner": card.subckt, "line": card.lineno, "parameters": sorted(dict(card.params))}
    if all(card.get(key) is not None for key in BOUNDS):
        info["bounds_m"] = {key: number(card.get(key)) for key in BOUNDS}
        info["rbodymod"] = card.get("rbodymod")
    for key in ("nkf", "subs", "tlev", "tlevc", "tref"):
        if card.get(key) is not None:
            info[key] = card.get(key)
    return info


def scan_file(path: Path) -> tuple[dict, list[ModelCard]]:
    sections = {}
    section = None
    owner = None
    cards = []
    subckts = []
    imports = []
    counts = Counter({name: 0 for name in PATTERNS})
    counts.update({"$ comments": 0, "; comments": 0, "tc1/tc2 on R element": 0, "tc1/tc2 on V/I-dependent R": 0,
                   "voltage/current-dependent R element": 0, "C= on C element": 0,
                   "voltage/current-dependent C element": 0, "quoted assignments": 0})
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.lstrip()
        if line.startswith("*"):
            continue
        stripped = _strip_inline_comment(line)
        if line != stripped:
            suffix = line[len(stripped):].lstrip()
            if suffix.startswith(("$", ";")):
                counts[f"{suffix[0]} comments"] += 1
    for line in logical_lines(path):
        source = line.text
        parts = source.lower().split(None, 3)
        kind = parts[0]
        for name, pattern in PATTERNS.items():
            counts[name] += len(re.findall(pattern, source, flags=re.I))
        counts["quoted assignments"] += len(re.findall(r"=\s*['\"]", source))
        if kind.startswith("r") and owner:
            tc_count = len(re.findall(r"\btc[12]\s*=", source, re.I))
            dependent = bool(re.search(r"\b[vi]\s*\(", source, re.I))
            counts["tc1/tc2 on R element"] += tc_count
            counts["tc1/tc2 on V/I-dependent R"] += tc_count * dependent
            counts["voltage/current-dependent R element"] += dependent
        if kind.startswith("c") and owner:
            counts["C= on C element"] += len(re.findall(r"\bc\s*=", source, re.I))
            counts["voltage/current-dependent C element"] += bool(re.search(r"\b[vi]\s*\(", source, re.I))
        if kind == ".lib" and len(parts) == 2:
            section = parts[1]
            sections[section] = {"line": line.lineno, "imports": []}
        elif kind == ".endl":
            section = None
        elif kind in {".lib", ".inc", ".include"}:
            imported = {"line": line.lineno, "directive": source}
            if section:
                sections[section]["imports"].append(imported)
            else:
                imports.append(imported)
        elif kind == ".subckt":
            owner = parts[1]
            subckts.append({"line": line.lineno, "section": section, "name": owner, "header": source})
        elif kind == ".ends":
            owner = None
        elif kind == ".model":
            raw_params = source.split(None, 3)[3:]
            cards.append(ModelCard(parts[1], parts[2], split_assignments(" ".join(raw_params)), path, line.lineno, owner))
    return {"sha256": sha256(path), "sections": sections, "imports": imports, "constructs": counts,
            "subcircuits": subckts, "cards": [card_info(card) for card in cards]}, cards


def resolved(path: Path, name: str, section: str) -> Deck:
    deck = load(path / name, load(path / DESIGN), section)
    if deck.missing_includes:
        raise ValueError(f"Missing include(s) in {name} {section}: {deck.missing_includes}")
    return deck


def layout(pdk: Path) -> tuple[dict, dict, dict, Deck]:
    path = pdk / TECH
    files = {}
    groups = defaultdict(list)
    for file in sorted(path.glob("*.ngspice")):
        info, cards = scan_file(file)
        alias = file.with_suffix(".spice")
        if not alias.is_file() or sha256(alias) != info["sha256"]:
            raise ValueError(f"Missing or different .spice twin for {file}")
        info["byte_identical_alias"] = alias.name
        files[file.name] = info
        for card in cards:
            groups[model_probe.group(card)].append(card)
    families = {}
    nominal = {}
    typical_mos = None
    for family, (file, names) in FAMILIES.items():
        sections = {}
        for section in names:
            deck = resolved(path, file, section)
            bins = defaultdict(list)
            for card in deck.models:
                if card.mtype in {"nmos", "pmos"}:
                    bin_info = card_info(card)
                    del bin_info["parameters"]
                    bins[card.name.rsplit(".", 1)[0]].append(bin_info)
                nominal.setdefault(model_probe.group(card), (card, deck.params))
            sections[section] = {"subcircuits": list(deck.subckts),
                                 "models": [f"{card.file.name}:{card.lineno}" for card in deck.models],
                                 "model_types": Counter(card.mtype for card in deck.models),
                                 "mos_bins": bins, "options": deck.options}
            if family == "Core MOS" and section == "typical":
                typical_mos = deck
        families[family] = {"file": file, "sections": sections}
    return {"files": files, "families": families}, groups, nominal, typical_mos


def symbols(pdk: Path) -> dict:
    result = {}
    for path in sorted((pdk / "libs.tech/xschem/gf180mcu_fd_pr").glob("*.sym")):
        source = path.read_text(encoding="utf-8")
        format_match = re.search(r'^format="([\s\S]*?)"', source, re.M)
        model_match = re.search(r"\bmodel=([^\s\"}]+)", source)
        if not format_match or not model_match:
            continue
        pins = []
        for pin in re.findall(r"^B 5 .*?\{([^}]+)\}", source, re.M):
            values = dict(split_assignments(pin))
            pins.append((int(values.get("pinnumber", len(pins) + 1)), values["name"]))
        template_start = source.find('template="')
        template = source[template_start:].split("\n}", 1)[0] if template_start != -1 else ""
        result[path.stem] = {"sha256": sha256(path), "model": model_match[1], "format": format_match[1],
                             "pins": [pin for _, pin in sorted(pins)], "template": template}
    if not result:
        raise ValueError(f"No GF180 xschem device symbols under {pdk}")
    return result


def reference(container: str, data: dict) -> dict:
    version_text = docker_exec(container, CONTAINER_NGSPICE, "--version")
    version = re.search(r"ngspice-[\w.]+", version_text)[0]
    node_path = f"{CONTAINER_MODELS}/../../.config/nodeinfo.json"
    remote_node = json.loads(docker_exec(container, "cat", node_path))
    if remote_node != data["pdk"]:
        raise ValueError("Local PDK metadata and container metadata differ")
    hashes = {name: info["sha256"] for file, info in data["files"].items()
              for name in (file, info["byte_identical_alias"])}
    model_paths = [f"{CONTAINER_MODELS}/{name}" for name in hashes]
    remote_hashes = docker_exec(container, "sha256sum", *model_paths)
    for row in remote_hashes.splitlines():
        digest, name = row.split(maxsplit=1)
        if hashes[Path(name).name] != digest:
            raise ValueError(f"Source snapshot differs from container: {name}")
    return {"container": container, "version": version, "models": CONTAINER_MODELS,
            "resolved_pdk": docker_exec(container, "readlink", "-f", f"{CONTAINER_MODELS}/../..").strip(),
            "also_installed_c": docker_exec(container, "sh", "-c", "test -d /foss/pdks/gf180mcuC && echo yes || echo no").strip() == "yes"}


def code_list(values) -> str:
    return ", ".join(f"`{value}`" for value in values) or "—"


def markdown(data: dict) -> str:
    pdk = data["pdk"]
    families = data["families"]
    files = data["files"]
    main = families["Core MOS"]["sections"]["typical"]
    ldmos = families["Asymmetric 10 V MOS"]["sections"]["typical"]
    lines = ["# GF180MCU device inventory", "",
             "Phase 1 of the GF180 device library for LTspice. `inventory.json` lists every physical card,",
             "its source line, owner, declared level/version and parameter names. It also records the exact",
             "bin rectangles by resolved corner, all subcircuit headers, section imports and xschem templates.", "",
             "Regenerate from the local `pdk/` snapshot and the running iic-osic-tools container with",
             "`python tools/inventory.py --probe --bintest`.", "",
             "## Reference PDK and file layout", "",
             f"Variant `{pdk['node']}`. The installed `nodeinfo.json` identifies `METAL5`, 1.1 µm-thick top metal,",
             "and `MIM_2P0` (2 fF/µm²). The Magic technology file independently declares Metal5 routing.",
             f"The build is open_pdks `{pdk['build']['open_pdks']}` (`{pdk['commit']['open_pdks']}`), with",
             f"primitive models `{pdk['primitive']['gf180mcu_fd_pr']}`.", ""]
    if "reference" in data:
        ref = data["reference"]
        variant_c = "also installed" if ref["also_installed_c"] else "absent from `/foss/pdks`"
        lines += [f"Reference `{ref['version']}` ran in iic-osic-tools container `{ref['container']}`.",
                  f"`gf180mcuC` was {variant_c}. The program matched the snapshot metadata and the four",
                  "canonical source file hashes and their four `.spice` aliases against the running container. In Docker the decks are at",
                  f"`{ref['models']}` under the installed `gf180mcuD` symlink.", ""]
    lines += ["| Files in `libs.tech/ngspice/` | Role | Source SHA-256 |", "|---|---|---|"]
    roles = {DESIGN: "Global settings and statistics/noise switches", MAIN: "Core devices and family corners",
             "sm141064_mim.ngspice": "MIM subcircuits imported by `sm141064`", LDMOS: "Asymmetric 10 V MOS and its own corners"}
    for file, info in files.items():
        lines.append(f"| `{file}`, `{info['byte_identical_alias']}` | {roles.get(file, 'Additional deck')} | `{info['sha256']}` |")
    lines += ["", "The `.spice` files are byte-identical twins and required by the internal `.lib` directives.",
              "The installed xschem device symbols are under `libs.tech/xschem/gf180mcu_fd_pr/`.", "",
              "## Corner sections", "",
              "Start the ngspice deck with `.include …/design.ngspice`, then select a `.lib` section for",
              "each family in use. The proposed LTspice library maps the following source sections.", "",
              "| Family | Entry file | Available deterministic sections | Proposed LTspice behavior |",
              "|---|---|---|---|"]
    policies = ("`tt→typical`, `ss`, `ff`, `sf`, `fs`", "Typical at `tt/sf/fs`, matching `ss/ff` at those corners",
                "Typical at `tt/sf/fs`, matching `ss/ff` at those corners", "`res_typical` for all five",
                "`mimcap_typical` for all five", "`moscap_typical` for all five", "Own five sections, if validated")
    for (name, info), policy in zip(families.items(), policies, strict=True):
        lines.append(f"| {name} | `{info['file']}` | {code_list(info['sections'])} | {policy} |")
    lines += ["", "The 3.3 V core decks have separate bin cards for all five corners. The 6 V families",
              "reuse their `_t` card sections across all five and change the corner parameters upstream of those cards.",
              "The shared access resistors in the DSS cards also have their own corner parameters.", "",
              "All `.lib` headers, including helper and statistical sections, in file order", ""]
    for file, info in files.items():
        sections = code_list(info["sections"]) if info["sections"] else "global settings only"
        lines.append(f"- `{file}` — {sections}")
    lines += ["", "## Devices, model levels and geometry", "",
              "| Model/wrapper base | Cards per corner | L bounds (µm) | W bounds (µm) | Card level/version | `rbodymod` |",
              "|---|---:|---|---|---|---|"]
    for name, bins in {**main["mos_bins"], **ldmos["mos_bins"]}.items():
        ranges = []
        for axis in ("l", "w"):
            intervals = sorted({(b["bounds_m"][axis + "min"], b["bounds_m"][axis + "max"]) for b in bins})
            ranges.append(", ".join(f"{low * 1e6:g}–{high * 1e6:g}" for low, high in intervals))
        lines.append(f"| `{name}` | {len(bins)} | {ranges[0]} | {ranges[1]} | "
                     f"{code_list(sorted({b['level'] + '/' + b['version'] for b in bins}))} | "
                     f"{code_list(sorted({b['rbodymod'] for b in bins}))} |")
    lines += ["", "A geometry must fit a rectangle from the JSON. The ranges above list distinct intervals",
              "on each axis. The published maximum limits already include small offsets on several cards.",
              "The native 6 V device has one continuous rectangle.", "",
              "The regular 3.3/6 V parts are `X` wrappers around top-level binned cards. `fets_mm` adds",
              "mismatch through `delvto` and `mulu0`. `nfet_06v0_nvt` wraps its card directly. The 5 V",
              "aliases `nfet_05v0` and `pfet_05v0` have their own wrappers and use the corresponding 6 V",
              "core cards at their 5 V dimensions. The four additional wrappers `nfet_03v3_dss`,",
              "`pfet_03v3_dss`, `nfet_06v0_dss`, and `pfet_06v0_dss` add source/drain access resistors",
              "and body junctions through private `nplus_u_m1`, `pplus_u_m1`, `nplus_u_m2`, `pplus_u_m2`.", "",
              "| Family | Devices in deterministic sections | Cards |", "|---|---|---|"]
    for name in ("BJT", "Diode", "Resistor and eFuse", "MIM", "MOS cap"):
        typical = next(iter(families[name]["sections"].values()))
        devices = typical["subcircuits"]
        if name == "Diode":
            devices = [c["name"] for c in files[MAIN]["cards"] if f"sm141064.spice:{c['line']}" in typical["models"]]
        summary = {"BJT": "10 Gummel–Poon cards, level 1, version implicit",
                   "Diode": "9 standalone D cards, level 3, version implicit",
                   "Resistor and eFuse": "23 R and 9 C cards (implicit level/version), 5 embedded level-3 diodes",
                   "MIM": "12 C cards, implicit level/version",
                   "MOS cap": "8 behavioral C elements, no cards"}
        lines.append(f"| {name} | {code_list(devices)} | {summary[name]} |")
    lines += ["", "BJTs are six vertical NPN and four vertical PNP layouts, including both PNP stripe sizes.",
              "The NPN cards specify `subs=1` and have `C B E S` pins. The PNP cards omit `subs`",
              "and have `C B E` pins. `nkf=0.584` (NPN) and `0.4` (PNP) appear on all ten cards.",
              "[GF180MCU BJT model documentation](https://gf180mcu-pdk.readthedocs.io/en/latest/analog/model_parameters/LV/LV_5.html)", "",
              "The legacy MIM helper section `cap_mim` defines three more names, `cap_mim_1f0ff`,",
              "`cap_mim_1f5ff`, and `cap_mim_2f0ff`, which ship with the xschem symbols. The normal",
              "MIM sections instead import the 12 `*_m2m3/m3m4/m4m5/m5m6_noshield` variants. The M5–M6",
              "models exist in the deck even though D has five routing metals.", "",
              "## Units, xschem and multiplicity", "",
              "There is no `.option scale` in these decks. Use SI lengths/perimeters and square metres for",
              "areas throughout the library (e.g. `l=0.28u`, `w=1u`, `ad=0.18p`). This differs from sky130's",
              "numeric micrometre and square-micrometre convention. Core MOS pins are `D G S B`, while the",
              "two-pin diode primitive takes anode then cathode. The MIM and MOS-cap symbols map pin 1 to",
              "`B` and pin 2 to `G`; preserve the netlisted order and verify biased MOS-cap orientation.", "",
              "The core MOS xschem formats pass `L W nf ad as pd ps nrd nrs sa sb sd m`. There is no",
              "`mult` field. PDK MOS wrappers pass `m` to the core and use `par` in mismatch geometry.",
              "The wrapper headers accept `dtemp`, but the ordinary MOS `m0` lines do not pass it through.",
              "With `wf=W/nf` and `d=0.18u`, the installed symbols emit the following geometry.", "",
              "- `ad=int((nf+1)/2)*wf*d`, `as=int((nf+2)/2)*wf*d`.",
              "- `pd=2*int((nf+1)/2)*(wf+d)`, `ps=2*int((nf+2)/2)*(wf+d)`.",
              "- `nrd=nrs=d/W`, `sa=sb=sd=0` by default.", "",
              f"The installed `nfet_06v0_nvt.sym` actually names `{data['symbols']['nfet_06v0_nvt']['model']}`",
              "in its template. The standalone native wrapper in the deck is `nfet_06v0_nvt`.",
              "Keep both model names distinct and generate the native LTspice symbol from its actual wrapper.",
              "Diode symbols emit a `D` element with `area=W*L`, `pj=2*W+2*L`, and `m`. A translated",
              "diode subcircuit needs an `X` instance with the same model name, pin order and geometry.", ""]
    if "bintest" in data:
        test = data["bintest"]
        lines += ["### Measured width used for bin selection", "",
                  "`nfet_03v3`, typical, L = 0.30 µm. ngspice `show` reads the actual model name from the",
                  "original PDK wrapper. LTspice compares the binned instance against matching unbounded",
                  "copies of the real cards, with a 50 mV threshold marker on `.12` to resolve the edge.", "",
                  "| W total (µm) | `nf` | W/`nf` (µm) | ngspice | LTspice |",
                  "|---:|---:|---:|---|---|"]
        for case in bintest.CASES:
            width, fingers = test["cases"][case]
            lines.append(f"| {width * 1e6:.11g} | {fingers} | {width * 1e6 / fingers:.11g} | "
                         f"`{test['ngspice']['selected'][case]}` | `{test['ltspice']['selected'][case]}` |")
        results = [test[sim]["selected"] for sim in ("ngspice", "ltspice")]
        if all(result["total_nf4"] == result["total_nf1"] != result["finger_nf1"] for result in results):
            lines += ["", "Both simulators select by total W in this test. The four-finger device selects the",
                      "same card as the 12 µm single-finger control. The 3 µm single-finger control selects",
                      "the other card."]
        if results[0]["on_edge"] != results[1]["on_edge"] and results[0]["nudged_edge"] == results[1]["nudged_edge"]:
            lines += ["At exactly 10 µm ngspice selects the upper bin and LTspice selects the lower one.",
                      "Multiplying W by `1+1e-9` aligns the selection in this fixture."]
        lines += ["Multi-finger currents and capacitances require separate comparison.", ""]
    lines += ["## 10 V asymmetric topology", "",
              "`smbb000149.ngspice` defines `nfet_10v0_asym` and `pfet_10v0_asym` as four-pin subcircuits.",
              "Each has one level-54 version-4.6 BSIM4 core, a temperature-dependent drain drift resistor",
              "in series with a second resistor that depends on `V(d,s)` or `V(s,d)`, and four external",
              "capacitors. The drift path uses `w/nf`, even though this is independent of core binning.",
              "The wrappers use different drain lengths in their default junction geometry: 1.48 µm (N)",
              "and 1.78 µm (P), with 0.48 µm at the source for each. The xschem 10 V symbols reproduce",
              "those formulas with total W, leave `nrd/nrs=0`, and use the same `nf`/`m` fields as core MOS.", "",
              "## Constructs to resolve for LTspice", "",
              "Counts are per canonical `.ngspice` file, including helper and statistical sections. Each",
              "identical `.spice` twin has the same counts. SPICE comment lines are excluded. The `tc1/tc2`",
              "row counts assignments on R elements separately from model-card temperature coefficients.", "",
              "| Construct | " + " | ".join(f"`{name}`" for name in files) + " |",
              "|---|" + "---:|" * len(files)]
    for construct in next(iter(files.values()))["constructs"]:
        lines.append(f"| `{construct}` | " + " | ".join(str(info["constructs"][construct]) for info in files.values()) + " |")
    lines += ["", "`temper+dtemp` occurs in devices with explicit temperature equations. Diode cards",
              "add level-3 tunneling and sidewall parameters (`jtun`, `jtunsw`, `ntun`, `xtitun`, `jsw`,",
              "`cjp`, `php`) as well as diode temperature coefficients. Many resistor bodies look",
              "voltage-dependent syntactically but their nominal `r_vc1/r_vc2` values are zero. The model",
              "cards also specify flicker-noise coefficients, so thermal and flicker noise need direct tests.", ""]
    if "ltspice_probe" in data:
        probes = data["ltspice_probe"]
        version = next(item["original_selector"]["version"] for item in probes.values()
                       if item["original_selector"]["version"])
        lines += ["## LTspice parameter probes", "",
                  f"LTspice {version} for Windows ran the cases serially. Each probe tries the union of names",
                  "from all physical cards in a model type/level/version group, with one name on each source line.",
                  "An intentionally invalid sentinel confirms that the parser reports unknown parameters.",
                  "Each usable probe also completed an operating point. Recognition alone does not establish",
                  "that LTspice applies the same equations or accepts all parameter values.", "",
                  "| Card group | Names tested | Source level/version | LTspice outcome |",
                  "|---|---:|---|---|"]
        for item in probes.values():
            attempt = item["original_selector"]
            tested = item.get("followups", [attempt])[-1]
            outcome = "Unknown " + code_list(tested["unknown"]) if tested["unknown"] else "All names recognized"
            if item["rejected"]:
                outcome = "Rejected " + code_list(item["rejected"]) + ". Follow-up: " + outcome
            stem = tested["deck"]
            lines.append(f"| `{item['model_type']}` | {len(item['parameters'])} | "
                         f"{item['level'] or 'implicit'} / {item['version'] or 'implicit'} | {outcome}. [Deck](probe/{stem}) |")
        lines.append("")
    else:
        lines += ["## LTspice parameter probes", "", "This report was generated without `--probe`.", ""]
    return "\n".join([*lines, PLAN])


PLAN = """## Conversion and validation plan

1. **Core MOS first.** Use the shape of the sky130 wrappers with SI geometry and the name-preserving
   GF180 entry points. Select bins using the measured width basis and preserve native `nf` if both
   simulators agree. Apply the `1+1e-9` nudge where needed for edge parity. Compare maxima first,
   because the source already extends several bounds. Retain the intended out-of-range behavior.
   Every inventoried card has `rbodymod=0`, so no body-resistance scaling is expected. Bake card
   expressions by corner with both statistical switches off and assert that no baked card value
   references instance geometry. Keep `m` as the electrical multiplicity. Use the 0.18 µm formulas on
   generated symbols and preserve PDK zero junction defaults for direct `X` netlists. Carry the 5 V
   aliases with their own wrapper defaults. Track DSS separately from the five core devices and
   apply the diode/resistor translations to its access network before testing it. Validate Id–Vgs,
   Id–Vds, gm/Id, Cgg and Cdd across all five corners, through both dimensions' bin edges, at minimum
   and large geometries, and for multiple `nf` and `m`. Spot-check at −40 and 125 °C.
2. **Junction diodes.** Port SI area/perimeter, `tlev` and `tlevc` explicitly. Start with the sky130
   temperature and depletion-charge treatment, and derive the GF180 level-3 tunneling contribution
   from the ngspice implementation. Compare forward, leakage, breakdown and C–V at several temperatures
   and geometries. Prove that the converted `X` syntax fits the xschem import flow.
3. **Resistors and MIM.** Use typical R/C inside `tt ss ff sf fs` as the contract requests. Preserve
   contact/body partitioning, junctions and capacitor density/edge terms. Test `s`, `par`, `dtemp`
   and electrical `m` independently. Measure I–V and body capacitance, including at temperature
   extremes, plus thermal and flicker noise. Add noise variants only if measurements establish the
   same issue as sky130. Verify the legacy MIM names used by installed symbols against the `cap_mim`
   helper and restrict physical stack claims to GF180D. Include or explicitly log other stack cells
   and the eFuse.
4. **BJTs.** Preserve the substrate connection and verify vertical PNP saturation behavior.
   Implement the source temperature coefficients, confirm `dtemp` behavior, and fit `nkf` only after
   establishing the error without a fit. Compare Gummel and output sweeps, Vbe, beta, and Cbe/Cbc
   at the specified temperatures. Log any high-injection approximation and its current range.
5. **MOS caps and 10 V last.** Establish whether ngspice's voltage-dependent `C=` is equivalent
   to the specified differential charge before implementing LTspice `Q=`. Check fixed-bias C–V
   and transient charge. For the asymmetric MOS models, port the drift path and added capacitors,
   then test full 10 V drain sweeps, forward/reverse orientation, multi-finger and temperature cases.
   Defer devices whose current or charge cannot be matched with a documented error envelope.
6. **Packaging and final validation.** Keep the exact PDK device names and generate one `Prefix X`
   symbol per released device from its pin order. Record source/output SHA-256 and every conversion,
   approximation, dropped parameter and skipped device. Run the original PDK in container ngspice
   and LTspice serially. Report worst cases per metric and explain each outlier above 1% in Pitfalls.
   Write the final README using sky130's structure, with GF180 units, corner names and pin orders.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdk", type=Path, default=PDK, help="Root of the local installed-PDK snapshot")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--probe", action="store_true", help="Run the LTspice model parameter probes serially")
    parser.add_argument("--bintest", action="store_true", help="Check bin selection in LTspice and Docker ngspice")
    parser.add_argument("--ltspice", type=Path, default=LTSPICE)
    parser.add_argument("--container", default=CONTAINER)
    args = parser.parse_args()
    pdk = args.pdk.resolve()
    data, groups, nominal, typical_mos = layout(pdk)
    data["pdk"] = json.loads((pdk / ".config/nodeinfo.json").read_text(encoding="utf-8"))
    data["symbols"] = symbols(pdk)
    data["switches"] = load(pdk / TECH / DESIGN).params
    if args.probe:
        data["ltspice_probe"] = model_probe.probe(groups, nominal, args.ltspice, args.out / "probe")
    if args.bintest:
        data["reference"] = reference(args.container, data)
        data["bintest"] = bintest.run(args.ltspice, args.container, typical_mos, args.out / "probe")
    args.out.mkdir(parents=True, exist_ok=True)
    for name, output in (("inventory.json", json.dumps(data, indent=2, sort_keys=True)),
                         ("inventory.md", markdown(data))):
        file = args.out / name
        file.write_text(output.rstrip() + "\n", encoding="utf-8", newline="\n")
        print(file)


if __name__ == "__main__":
    main()
