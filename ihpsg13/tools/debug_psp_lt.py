"""Find emitted PSP expressions that LTspice evaluates to NaN.

A NaN anywhere poisons the whole LTspice solution, so each run keeps a subset of
the helper nodes live (B sources) and replaces the others by their numpy value
(V sources). Parameters are probed through B sources that read them. Bisection
over the subset finds the offending lines.
"""
from __future__ import annotations

import re
import sys

import numpy as np

from common import OUT, write
from convert_psp import subckt
from psp_card import compile_device
from psp_check import leaves_for
from sim import run_ltspice
from va_compile import evaluate

FOLDER = OUT / "validation" / "mos" / "psp_lt" / "debug"


class Probe:
    def __init__(self, device, l, w, ng, vg, vd):
        self.device, self.l, self.w, self.ng, self.vg, self.vd = device, l, w, ng, vg, vd
        self.lines = subckt(device)
        model, wrapper, deck_params = compile_device(device)
        leaves = leaves_for(wrapper, deck_params, l * 1e-6, w * 1e-6, ng, 27, vd, np.array([vg]), 1)
        find = model.node_map()
        for n in model.graph.nodes:
            if n.op == "v":
                rep = find(n.val)
                leaves[f"v:{n.val}"] = leaves[f"v:{rep if rep in 'DGSB' else rep[0]}"]
        byid = {n.id: n for n in model.graph.nodes}
        self.helpers = [ln.split()[1] for ln in self.lines if ln.startswith("Bh")]
        self.params = [ln.split("=", 1)[0].split()[1] for ln in self.lines if ln.startswith(".param q")]
        names = self.params + self.helpers
        vals = evaluate([byid[int(x[1:])] for x in names], leaves)
        self.value = {k: float(np.ravel(v)[0]) for k, v in zip(names, vals)}
        self.runs = 0

    def run(self, live_params, live_helpers, currents=()):
        """True if LTspice solves without NaN with these params probed and these helpers live."""
        body = []
        for ln in self.lines[:-1]:
            if ln.startswith("Bi") and ln.split()[0] not in currents:
                continue
            if ln.startswith("Bh"):
                h = ln.split()[1]
                if h not in live_helpers:
                    ln = f"V{h} {h} 0 {self.value[h]!r}"
            body.append(ln)
        body += [f"Bp{q} p{q} 0 V={{{q}}}" for q in live_params]
        lib = write(FOLDER / f"{self.device}_{self.runs}.lib", body + [self.lines[-1]])
        deck = "\n".join(["* debug", f".include {lib.name}", ".temp 27", f"VG g 0 {self.vg}", f"VD d 0 {self.vd}",
                          f"X1 d g 0 0 {self.device} l={self.l}u w={self.w}u ng={self.ng}",
                          *[f".save V(x1:p{q})" for q in live_params], *[f".save V(x1:{h})" for h in live_helpers],
                          ".save I(VD)", ".op", ".end", ""])
        raw = run_ltspice(deck, FOLDER, f"op{self.runs}")
        self.runs += 1
        bad = [k for k, v in raw.items() if not np.all(np.isfinite(v))]
        self.last = raw
        return not bad

    def bisect(self, items, test):
        """Return one minimal failing item from items (test(subset) is False when it fails)."""
        while len(items) > 1:
            half = items[:len(items) // 2]
            items = half if not test(half) else items[len(items) // 2:]
        return items[0]


def main(device="sg13_lv_nmos", l=1.0, w=1.0, ng=1, vg=1.5, vd=1.5):
    p = Probe(device, float(l), float(w), int(ng), float(vg), float(vd))
    if not p.run(p.params, []):
        q = p.bisect(p.params, lambda s: p.run(s, []))
        print("NaN parameter:", q, "numpy", p.value[q])
        print(next(ln for ln in p.lines if ln.startswith(f".param {q}=")))
        return
    print("all parameters finite; comparing")
    raw = p.last
    worst = max(abs(float(raw[f"v(x1:p{q})"][0]) / p.value[q] - 1) if p.value[q] else 0 for q in p.params)
    print("worst parameter rel diff", worst)
    order = p.helpers
    if not p.run([], order):
        h = p.bisect(order, lambda s: p.run([], s))
        print("NaN helper:", h, "numpy", p.value[h])
        print(next(ln for ln in p.lines if ln.startswith(f"B{h} "))[:3000])
        return
    print("all helpers finite")
    bis = [ln.split()[0] for ln in p.lines if ln.startswith("Bi")]
    for b in bis:
        ok = p.run([], order, [b])
        print(b, "ok" if ok else "NaN", float(p.last["i(vd)"][0]))


if __name__ == "__main__":
    main(*sys.argv[1:])
