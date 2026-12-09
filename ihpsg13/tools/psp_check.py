"""Check the compiled PSP model against the ngspice (OSDI) DC references.

Evaluates the symbolic compile of psp103.va with numpy at every reference
geometry and bias and reports the relative drain-current difference. This tests
the Verilog-A compiler, not LTspice.
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np

from common import OUT
from psp_card import compile_device, wrapper_instance
from spice_expr import Evaluator
from va_compile import evaluate

REF = OUT / "validation" / "mos" / "reference"


def leaves_for(wrapper, deck_params, l, w, ng, temperature_c, vd, vg, polarity):
    inst = wrapper_instance(l, w, ng)
    ev = Evaluator(deck_params, {"l": l, "w": w, "ng": ng, "m": 1, "pre_layout": 1, "trise": 0})
    leaves = {f"p:{k}": v for k, v in inst.items()}
    leaves.update({f"p:card_{k}": ev.eval(e) for k, e in wrapper.items()})
    leaves["p:$temperature"] = temperature_c + 273.15
    zero = np.zeros_like(vg)
    leaves.update({"v:D": polarity * vd + zero, "v:G": polarity * vg, "v:GP": polarity * vg, "v:S": zero,
                   "v:B": zero})
    return leaves


def main(device="sg13_lv_nmos", name="tt_T27"):
    t0 = time.time()
    model, wrapper, deck_params = compile_device(device)
    term = model.terminal_currents()
    print(f"compiled {device} in {time.time() - t0:.1f} s: {len(model.graph.nodes)} nodes; "
          f"wrapper-dependent card entries {sorted(wrapper)}")
    ref = json.loads((REF / device / f"{name}.json").read_text())
    polarity = 1 if device.endswith("nmos") else -1
    vg = np.asarray(ref["vgs_v"])
    checks = [n for _, n in model.assumptions]
    find = model.node_map()
    probes = {n.val for n in model.graph.nodes if n.op == "v"} | {"D", "G", "S", "B", "GP"}
    worst_on, worst_all = 0.0, 0.0
    rows = []
    for (l, w, ng), curves in zip(ref["geometry_um"], ref["id_a"]):
        for vd, iref in zip(ref["vds_v"], curves):
            iref = np.asarray(iref)
            leaves = leaves_for(wrapper, deck_params, l * 1e-6, w * 1e-6, ng, ref["temperature_c"], vd, vg, polarity)
            # reference: current into the drain source = -I(VD); in device polarity -polarity*I(VD)
            for probe in probes:
                rep = find(probe)
                leaves[f"v:{probe}"] = leaves[f"v:{rep if rep in 'DGSB' else rep[0]}"]
            ours, *ok = evaluate([term["D"], *checks], leaves)
            ours = polarity * ours
            assert all(np.all(x != 0) for x in ok), "compile-time assumption violated"
            rel = np.abs(ours / iref - 1)
            on = iref > max(1e-10, 0.05 * iref.max())
            worst_on = max(worst_on, rel[on].max())
            sel = np.abs(iref) > 1e-13
            worst_all = max(worst_all, rel[sel].max())
            rows.append((l, w, ng, vd, rel[on].max(), rel[sel].max()))
    print(f"{device} {name}: worst on-state |rel| {worst_on:.3e}; worst over |Id|>100 fA {worst_all:.3e}")
    for r in sorted(rows, key=lambda r: -r[5])[:5]:
        print("  L=%g W=%g ng=%d Vds=%g on %.2e all %.2e" % r)
    return worst_on, worst_all


if __name__ == "__main__":
    main(*sys.argv[1:])


def dc_check(device="sg13_lv_nmos"):
    """Compare with the direct-DC references of psp_dc_reference.py (body bias, temperature, Vds < 0)."""
    model, wrapper, deck_params = compile_device(device)
    term = model.terminal_currents()
    checks = [n for _, n in model.assumptions]
    find = model.node_map()
    probes = {n.val for n in model.graph.nodes if n.op == "v"} | {"D", "G", "S", "B", "GP"}
    ref = json.loads((REF / device / "dc_check.json").read_text())
    p = 1 if device.endswith("nmos") else -1
    vg, vd = np.meshgrid(np.asarray(ref["vgs_v"]), np.asarray(ref["vds_v"]))
    worst = 0.0
    for c in ref["cases"]:
        leaves = leaves_for(wrapper, deck_params, c["l"] * 1e-6, c["w"] * 1e-6, c["ng"], c["temp"], 0.0, vg, p)
        leaves["v:D"] = p * vd
        leaves["v:B"] = -p * c["vsb"] + 0 * vg
        for probe in probes:
            rep = find(probe)
            leaves[f"v:{probe}"] = leaves[f"v:{rep if rep in 'DGSB' else rep[0]}"]
        ours, *ok = evaluate([term["D"], *checks], leaves)
        assert all(np.all(x != 0) for x in ok), "compile-time assumption violated"
        iref = np.asarray(c["id_a"])
        ours = p * ours
        sel = np.abs(iref) > 1e-12
        rel = np.abs(ours[sel] / iref[sel] - 1)
        worst = max(worst, rel.max())
        print(f"  L={c['l']:g} W={c['w']:g} ng={c['ng']} Vsb={c['vsb']:g} T={c['temp']}: max |rel| {rel.max():.2e} "
              f"over {sel.sum()} points with |Id| > 1 pA")
    print(f"{device} DC check: worst {worst:.2e}")
    return worst
