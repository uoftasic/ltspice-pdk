"""Exact PSP 103.6 targets from the compiled PDK model (numpy): drain current on bias grids.

Matches ngspice/OSDI to ~3e-8 (psp_check.py). Internal nodes that do not collapse
(gate resistor, HV bulk network) carry only leakage, so they are tied to their terminal.
"""
from __future__ import annotations

import numpy as np

from psp_card import compile_device, wrapper_instance
from spice_expr import Evaluator
from va_compile import evaluate


class PSP:
    def __init__(self, device: str, section: str = "mos_tt", *, spectra=False):
        self.device = device
        self.polarity = 1 if device.endswith("nmos") else -1
        self.model, self.wrapper, self.deck_params = compile_device(device, section, spectra=spectra)
        self.term = self.model.terminal_currents()
        self.find = self.model.node_map()
        self.probes = {n.val for n in self.model.graph.nodes if n.op == "v"} | {"D", "G", "S", "B", "GP"}

    def leaves(self, l, w, ng, temp, vd, vg, vb):
        """l, w in metres; voltages in device polarity (arrays broadcast together)."""
        p = self.polarity
        inst = wrapper_instance(l, w, ng)
        ev = Evaluator(self.deck_params, {"l": l, "w": w, "ng": ng, "m": 1, "pre_layout": 1, "trise": 0})
        lv = {f"p:{k}": v for k, v in inst.items()}
        lv.update({f"p:card_{k}": ev.eval(e) for k, e in self.wrapper.items()})
        lv["p:$temperature"] = temp + 273.15
        vd, vg, vb = np.broadcast_arrays(np.asarray(vd, float), np.asarray(vg, float), np.asarray(vb, float))
        base = {"D": p * vd, "G": p * vg, "S": 0 * vd, "B": p * vb}
        for probe in self.probes:
            rep = self.find(probe)
            key = rep if rep in "DGSB" else rep[0]
            lv[f"v:{probe}"] = base[key]
        return lv

    def id(self, l, w, ng, temp, vd, vg, vb):
        """Drain current in device polarity (positive for on-state)."""
        return self.polarity * evaluate([self.term["D"]], self.leaves(l, w, ng, temp, vd, vg, vb))[0]

    def grid(self, l, w, ng, temp, vg, vd, vb):
        """Id[vb, vd, vg] on a full grid."""
        B, D, G = np.meshgrid(np.asarray(vb), np.asarray(vd), np.asarray(vg), indexing="ij")
        return self.id(l, w, ng, temp, D, G, B)

    def terminal_charges(self):
        """Charge node per terminal; internal nodes (gate after Rg, HV bulk network) are lumped into
        the terminal they belong to, which is exact at low frequency."""
        if not hasattr(self, "_q"):
            g = self.model.graph
            out = {t: g.const(0.0) for t in "DGSB"}
            for (a, b), val in self.model.charges.items():
                ra, rb = self.find(a)[0], self.find(b)[0]
                if ra == rb:
                    continue
                out[ra] = g.op("add", out[ra], val)
                out[rb] = g.op("sub", out[rb], val)
            self._q = out
        return self._q

    def cmatrix(self, l, w, ng, temp, vd, vg, vb, h=1e-4):
        """C[i, j] = dQ_i/dV_j for i in (D, G, S, B), j in (D, G, B) with the source as reference,
        in device polarity; shape (4, 3, *bias). Y_ij = j*omega*C_ij at low frequency."""
        q = self.terminal_charges()
        roots = [q[t] for t in "DGSB"]
        vd, vg, vb = np.broadcast_arrays(np.asarray(vd, float), np.asarray(vg, float), np.asarray(vb, float))
        cols = []
        for k in range(3):
            pv = [vd.copy(), vg.copy(), vb.copy()]
            mv = [vd.copy(), vg.copy(), vb.copy()]
            pv[k] = pv[k] + h
            mv[k] = mv[k] - h
            qp = np.array(evaluate(roots, self.leaves(l, w, ng, temp, *pv)))
            qm = np.array(evaluate(roots, self.leaves(l, w, ng, temp, *mv)))
            cols.append((qp - qm) / (2 * h))
        return np.stack(cols, axis=1)
