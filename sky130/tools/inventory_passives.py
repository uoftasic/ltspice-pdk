"""Inventory of constructs used by the sky130A passive devices (resistors, capacitors, diodes,
inductors) in the ngspice deck, to plan the separate passives library.

  python tools/inventory_passives.py      -> out/inventory_passives.md
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402

PASSIVE_RE = re.compile(r"res_|cap_|diode|ind_|mrc|mcm|mcl|mcp|mcrdl|short|reshead|resbody|rhead|rbody|pnp|npn")
EXPR_RE = re.compile(r"\{[^{}]*\}|'[^']*'")
FUNC_RE = re.compile(r"([A-Za-z_]\w*)\s*\(")
CORNERS = ["tt", "ff", "ss", "fs", "sf", "ll", "hh", "hl", "lh"]


def scan_expr(e, out):
    out["functions"].update(f.lower() for f in FUNC_RE.findall(e))
    if "?" in e:
        out["constructs"]["ternary ?:"] += 1
    for op in ("==", "!=", "<=", ">=", "&&", "||"):
        if op in e:
            out["constructs"][f"operator {op}"] += 1
    if re.search(r"(?<![\w=<>!])[<>](?![=])", e):
        out["constructs"]["operator < or >"] += 1
    if re.search(r"\btemper\b", e, re.I):
        out["constructs"]["temper (circuit temperature)"] += 1
    if re.search(r"\bv\s*\(", e, re.I):
        out["constructs"]["node voltage v(a,b) inside expression"] += 1
    if re.search(r"\bi\s*\(", e, re.I):
        out["constructs"]["branch current i() inside expression"] += 1
    if "**" in e or "^" in e:
        out["constructs"]["power operator ** or ^"] += 1
    if e.startswith("'"):
        out["constructs"]["single-quoted expression '...'"] += 1


def main():
    md = ["# sky130A passives: construct inventory", ""]
    decks = {c: sp.load(sp.NGSPICE / "sky130.lib.spice", lib_section=c) for c in CORNERS}
    tt = decks["tt"]
    out = {"functions": Counter(), "constructs": Counter()}
    elem = Counter()
    per_sub = {}
    rmodel_params = Counter()
    model_types = Counter()
    for name, lines in sorted(tt.subckts.items()):
        if not PASSIVE_RE.search(name):
            continue
        info = {"elements": Counter(), "constructs": set(), "nested": set()}
        head = lines[0].text
        for ll in lines:
            t = ll.text
            for e in EXPR_RE.findall(t):
                before = Counter(out["constructs"])
                scan_expr(e, out)
                info["constructs"].update(k for k in out["constructs"] if out["constructs"][k] != before[k])
            if ll is lines[0] or t.lower().startswith(".param"):
                continue
            c = t[0].lower()
            elem[c] += 1
            info["elements"][c] += 1
            if c == "x":
                info["nested"].add(t.split()[-1] if "=" not in t.split()[-1] else
                                   [w for w in t.split() if "=" not in w][-1])
            if c in "rc" and re.search(r"\bv\s*\(", t, re.I):
                info["constructs"].add(f"{c.upper()} element with voltage-dependent value")
        info["pins"] = head.split()[2:]
        per_sub[name] = info
    for m in tt.models:
        if PASSIVE_RE.search(m.name):
            model_types[m.mtype] += 1
            for k, v in m.params:
                if m.mtype == "r":
                    rmodel_params[k] += 1
                if not sp.is_number(v):
                    scan_expr(v, out)
    # .param expressions defined for passives (corner files)
    pexpr = Counter()
    for k, v in tt.params.items():
        if not sp.is_number(v):
            scan_expr(v, out)
            pexpr["expression"] += 1
        else:
            pexpr["number"] += 1
    # corner dependence of passive params: which params differ between tt and ll/hh/...
    diff = defaultdict(list)
    for c in ("ll", "hh", "hl", "lh", "ff", "ss"):
        for k, v in decks[c].params.items():
            if tt.params.get(k) != v:
                diff[c].append(k)
    md += ["## Subcircuits (tt deck) matching passive/bipolar names", "",
           "| subckt | pins | elements | nested | constructs |", "|---|---|---|---|---|"]
    for n, i in per_sub.items():
        md.append(f"| {n} | {' '.join(i['pins'])} | {dict(i['elements'])} | {', '.join(sorted(i['nested']))} | "
                  f"{'; '.join(sorted(i['constructs']))} |")
    md += ["", "## Totals", f"- element letters: {dict(elem)}", f"- passive .model types: {dict(model_types)}",
           f"- R .model parameters used: {dict(rmodel_params)}",
           f"- functions in expressions: {dict(out['functions'])}",
           f"- constructs: {dict(out['constructs'])}",
           f"- global .params (tt): {dict(pexpr)}", "",
           "## Global .params that change between corners (vs tt)"]
    for c, ks in diff.items():
        md.append(f"- {c}: {len(ks)} params, e.g. {sorted(ks)[:12]}")
    p = sp.ROOT / "out" / "inventory_passives.md"
    p.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[-20:]))
    print(f"\nsubckts: {len(per_sub)}  -> {p}")


if __name__ == "__main__":
    main()
