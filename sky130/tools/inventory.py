"""Step 1: inventory the sky130A ngspice model deck.

Usage:  python tools/inventory.py            -> writes out/inventory.md + out/inventory.json
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402

CORNERS = ["tt", "ff", "ss", "fs", "sf"]
TARGETS = ["nfet_01v8", "pfet_01v8", "nfet_01v8_lvt", "pfet_01v8_lvt", "pfet_01v8_hvt"]
OUT = sp.ROOT / "out"


def base_of(model_name: str) -> str:
    return re.sub(r"\.\d+$", "", model_name)


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def coverage(bins):
    """Check W/L tiling of bins (values in metres). Returns (gaps, overlaps) on a probe grid."""
    ls = sorted({b[0] for b in bins} | {b[1] for b in bins})
    ws = sorted({b[2] for b in bins} | {b[3] for b in bins})
    # probe at midpoints between consecutive edges
    lp = [(a + b) / 2 for a, b in zip(ls, ls[1:])]
    wp = [(a + b) / 2 for a, b in zip(ws, ws[1:])]
    gaps, overlaps = [], []
    for L in lp:
        for W in wp:
            hits = [i for i, b in enumerate(bins) if b[0] <= L < b[1] and b[2] <= W < b[3]]
            if not hits:
                gaps.append((L, W))
            elif len(hits) > 1:
                overlaps.append((L, W, hits))
    return gaps, overlaps


def main():
    OUT.mkdir(exist_ok=True)
    report: dict = {"corners": {}, "devices_all": {}}
    md = ["# sky130A model inventory", ""]

    decks = {}
    for c in CORNERS:
        decks[c] = sp.load(sp.NGSPICE / "sky130.lib.spice", lib_section=c)

    # ---------------- all devices in tt deck
    tt = decks["tt"]
    groups = defaultdict(list)
    for m in tt.models:
        groups[base_of(m.name)].append(m)
    md += ["## All .model groups in the `tt` corner (via sky130.lib.spice)", "",
           f"Files loaded: {len(tt.files)}; missing includes: {len(tt.missing_includes)}", "",
           "| model base | type | level | cards |", "|---|---|---|---|"]
    for base in sorted(groups):
        ms = groups[base]
        lvl = ms[0].get("level", "-")
        md.append(f"| {base} | {ms[0].mtype} | {lvl} | {len(ms)} |")
        report["devices_all"][base] = {"type": ms[0].mtype, "level": lvl, "cards": len(ms)}
    if tt.missing_includes:
        # Relative to the project, so the report doesn't carry the local checkout path.
        md += ["", "Missing includes:",
               *[f"- {Path(os.path.relpath(p, sp.ROOT)).as_posix()}" for p in tt.missing_includes]]
    md += ["", f"Other dot-commands seen: {dict(sorted(tt.other_dot.items()))}",
           f"Options: {tt.options}", ""]

    # ---------------- target devices
    all_param_names = Counter()
    expr_params = defaultdict(Counter)
    funcs_used = Counter()
    undefined = defaultdict(set)
    geom_by_corner = {}
    per_dev = {}
    for dev in TARGETS:
        pref = f"sky130_fd_pr__{dev}__model."
        info = {}
        for c in CORNERS:
            ms = [m for m in decks[c].models if m.name.startswith(pref)]
            bins = []
            for m in ms:
                g = tuple(fnum(m.get(k)) for k in ("lmin", "lmax", "wmin", "wmax"))
                bins.append(g)
                for k, v in m.params:
                    all_param_names[k] += 1
                    if not sp.is_number(v):
                        expr_params[dev][k] += 1
                        f, vs = sp.identifiers(v)
                        funcs_used.update(f)
                        for name in vs:
                            if name not in decks[c].params and name not in {"l", "w", "mult", "nf"}:
                                undefined[dev].add(name)
            src = sorted({m.file.name for m in ms})
            gaps, overlaps = coverage(bins)
            info[c] = {"bins": len(ms), "files": src, "gaps": len(gaps), "overlaps": len(overlaps),
                       "levels": sorted({m.get("level") for m in ms}),
                       "versions": sorted({m.get("version") for m in ms}),
                       "binunit": sorted({m.get("binunit") for m in ms}),
                       "subckt": sorted({str(m.subckt) for m in ms})}
            geom_by_corner[(dev, c)] = sorted(bins)
            if c == "tt":
                info["_bins_tt"] = sorted(bins)
                info["_gap_examples"] = gaps[:5]
                info["_overlap_examples"] = overlaps[:5]
        same_geom = all(geom_by_corner[(dev, c)] == geom_by_corner[(dev, "tt")] for c in CORNERS)
        info["geometry_identical_across_corners"] = same_geom
        per_dev[dev] = info

    md += ["## Target devices", "",
           "| device | corner | bins | level | version | binunit | source file(s) | in subckt | gaps | overlaps |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for dev in TARGETS:
        for c in CORNERS:
            i = per_dev[dev][c]
            md.append(f"| {dev} | {c} | {i['bins']} | {','.join(map(str, i['levels']))} | "
                      f"{','.join(map(str, i['versions']))} | {','.join(map(str, i['binunit']))} | "
                      f"{', '.join(i['files'])} | {', '.join(i['subckt'])} | {i['gaps']} | {i['overlaps']} |")
    md.append("")
    for dev in TARGETS:
        bins = per_dev[dev]["_bins_tt"]
        Ls = sorted({round(b[0] * 1e6, 4) for b in bins} | {round(b[1] * 1e6, 4) for b in bins})
        Ws = sorted({round(b[2] * 1e6, 4) for b in bins} | {round(b[3] * 1e6, 4) for b in bins})
        md += [f"### {dev}", f"- bin geometry identical across corners: {per_dev[dev]['geometry_identical_across_corners']}",
               f"- L edges (um): {Ls}", f"- W edges (um): {Ws}",
               f"- gap probe examples (L,W in m): {per_dev[dev]['_gap_examples']}",
               f"- overlap probe examples: {per_dev[dev]['_overlap_examples']}",
               f"- model params given as expressions (param: #cards across 5 corners): "
               f"{dict(sorted(expr_params[dev].items()))}",
               f"- identifiers referenced but not defined as .param: {sorted(undefined[dev]) or 'none'}", ""]

    md += ["## Expression functions used", f"{dict(sorted(funcs_used.items()))}", "",
           "## Union of model parameter names in target devices", "",
           ", ".join(sorted(all_param_names)), ""]
    report["targets"] = {d: {k: v for k, v in per_dev[d].items() if not k.startswith("_")} for d in TARGETS}
    report["param_names"] = sorted(all_param_names)
    report["functions"] = sorted(funcs_used)
    report["undefined"] = {d: sorted(v) for d, v in undefined.items()}

    (OUT / "inventory.md").write_text("\n".join(md), encoding="utf-8")
    (OUT / "inventory.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
