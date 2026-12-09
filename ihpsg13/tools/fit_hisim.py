"""Fit LTspice's HiSIM-HV (level 73 = ngspice HiSIM-HV 1.24) to the exact PSP model of the PDK.

Targets come from the compiled PSP (psp_target.PSP): drain current on bias grids and the
low-frequency capacitance matrix. Candidate cards are evaluated in libngspice
(hisim_engine.Engine): the base point and all finite-difference perturbations of a Jacobian go
in one call. Cards are always written with every accepted parameter explicit, so LTspice
reproduces the ngspice result.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import least_squares

from common import OUT
from hisim_engine import Engine
from hisim_probe import FOLDER as PROBE
from psp_card import card as psp_card
from psp_card import wrapper_instance
from psp_target import PSP

FITS = OUT / "validation" / "mos" / "hisim_fit"

# name: (lower, upper, log scale)
SPACE = {
    "vfbc": (-1.2, -0.8, False), "nsubc": (1e16, 1e19, True), "nsubp": (1e16, 1e19, True),
    "lp": (0.0, 1.5e-7, False), "scp1": (0.0, 20.0, False), "scp2": (0.0, 2.0, False), "scp3": (0.0, 1e-7, False),
    "sc1": (0.0, 20.0, False), "sc2": (0.0, 2.0, False), "sc3": (0.0, 1e-7, False), "parl2": (0.0, 5e-8, False),
    "ndep": (0.0, 2.0, False), "ninv": (0.0, 2.0, False), "bb": (1.0, 2.0, False),
    "muecb0": (100.0, 1e5, True), "muecb1": (15.0, 1e4, True), "mueph0": (0.25, 0.35, False),
    "mueph1": (2e3, 3e4, True), "muesr0": (1.8, 2.2, False), "muesr1": (1e14, 1e16, True),
    "vmax": (1e6, 2e7, True), "vover": (0.0, 2.0, False), "voverp": (0.0, 2.0, False),
    "clm1": (0.01, 1.0, False), "clm2": (1.0, 2.0, False), "clm3": (1.0, 5.0, False),
    "qme1": (0.0, 3e-10, False), "qme2": (0.0, 3.0, False), "qme3": (0.0, 1e-9, False),
    "pgd1": (0.0, 0.1, False), "pgd2": (0.0, 1.5, False), "pgd3": (0.0, 1.0, False),
    "xld": (-2e-8, 5e-8, False), "xwd": (-5e-8, 5e-8, False), "rs": (0.0, 5e-4, False), "rd": (0.0, 5e-4, False),
    "muetmp": (0.5, 2.0, False), "vmaxt1": (-0.5, 0.5, False), "ninvd": (0.0, 2.0, False),
    "wfc": (-5e-15, 5e-15, False), "nsubcw": (-0.5, 0.5, False), "tox": (1.0e-9, 1e-8, True),
    "muephl": (0.0, 20.0, False), "mueplp": (0.0, 2.0, False), "muesrl": (0.0, 20.0, False),
    "mueslp": (0.0, 2.0, False), "ndepl": (0.0, 2.0, False),
    # capacitance
    "lover": (0.0, 1e-7, False), "lovers": (0.0, 1e-7, False), "nover": (1e16, 1e21, True),
    "novers": (1e16, 1e21, True), "vfbover": (-1.5, 1.0, False), "cgso": (0.0, 1e-9, False),
    "cgdo": (0.0, 1e-9, False), "cgbo": (0.0, 1e-9, False),
    "cj": (1e-5, 1e-2, True), "cjsw": (1e-13, 1e-9, True), "cjswg": (1e-13, 1e-9, True),
    "mj": (0.1, 0.9, False), "mjsw": (0.05, 0.9, False), "mjswg": (0.05, 0.9, False),
    "loverld": (0.0, 1e-7, False), "clm5": (0.0, 2.0, False), "clm6": (0.0, 20.0, False),
    "qdftvd": (0.0, 2.0, False),
    "pb": (0.3, 1.5, False), "pbsw": (0.3, 1.5, False), "pbswg": (0.3, 3.0, False),
}

# LTspice's level-73 range checks (warnings it prints when a value is outside): keep fits inside them.
# xqy is deliberately absent: any nonzero value breaks LTspice's AC charge Jacobian (122 pF Cdg at 1 um).
for _k, (_lo, _hi) in json.loads((PROBE / "lt_level73_ranges.json").read_text()).items():
    if _k in SPACE:
        SPACE[_k] = (max(SPACE[_k][0], _lo), min(SPACE[_k][1], _hi), SPACE[_k][2])
SPACE["pgd1"] = (0.0, 0.05, False)


def base_card(device: str) -> dict[str, float]:
    d = json.loads((PROBE / "ngspice_hv124_defaults.json").read_text())
    acc = json.loads((PROBE / "lt_level73_params.json").read_text())["accepted"]
    card = {k: d[k] for k in acc if k in d}
    lv = "_lv_" in device
    card.update(tox=2.2404e-9 if lv else 7.4256e-9, xldld=0.0, ldrift1=0.0, ldrift2=0.0, ldrift1s=0.0, ldrift2s=0.0,
                loverld=0.0, cosym=1.0, corsrd=0.0,
                coisub=0.0, cogidl=0.0, coiigs=0.0)
    # junctions: JUNCAP200 bottom/STI/gate-edge parameters as the BSIM-style starting point
    n, _, _ = psp_card(device)
    card.update(cj=n["cjorbot"], mj=n["pbot"], pb=n["vbirbot"], cjsw=n["cjorsti"], mjsw=n["psti"],
                pbsw=n["vbirsti"], cjswg=n["cjorgat"], mjswg=n["pgat"], pbswg=n["vbirgat"])
    return card


@dataclass
class Dataset:
    kind: str          # "dc" or "cv"
    l: float
    w: float
    ng: int
    temp: float
    vg: np.ndarray
    vd: np.ndarray
    vb: np.ndarray
    target: np.ndarray = field(default=None)   # dc [vb, vd, vg]; cv [vb, vd, vg, i(DGSB), j(DGB)]

    def instance(self) -> dict:
        i = wrapper_instance(self.l, self.w, self.ng)
        return {"l": self.l, "w": self.w, "nf": self.ng, "as": i["as"], "ad": i["ad"], "ps": i["ps"], "pd": i["pd"]}


class Fitter:
    def __init__(self, device: str):
        self.device = device
        self.psp = PSP(device)
        self.engine = Engine()
        self.polarity = self.psp.polarity

    def targets(self, sets: list[Dataset]):
        for s in sets:
            if s.target is not None:
                continue
            if s.kind in ("dc", "gds"):
                s.target = self.psp.grid(s.l, s.w, s.ng, s.temp, s.vg, s.vd, s.vb)
            else:
                B, D, G = np.meshgrid(s.vb, s.vd, s.vg, indexing="ij")
                s.target = np.moveaxis(self.psp.cmatrix(s.l, s.w, s.ng, s.temp, D, G, B), (0, 1), (3, 4))

    def _one(self, cards, s):
        if s.kind in ("dc", "gds"):
            return self.engine.run(cards, [s.instance()], s.vg, s.vd, s.vb, s.temp, self.polarity)[:, 0]
        return self.engine.ac(cards, s.instance(), s.vg, s.vd, s.vb, s.temp, self.polarity)

    def simulate(self, cards: list[dict], sets: list[Dataset]) -> list[np.ndarray]:
        """Results per dataset, [card, ...]. A card that does not converge gets NaN (a large residual)
        instead of failing the whole batch."""
        out = []
        for s in sets:
            try:
                r = self._one(cards, s)
            except RuntimeError:
                # libngspice does not recover from a failed analysis: restart it and go card by card
                self.engine.kill()
                self.engine = Engine()
                rows = []
                for c in cards:
                    try:
                        rows.append(self._one([c], s)[0])
                    except RuntimeError:
                        rows.append(None)
                        self.engine.kill()
                        self.engine = Engine()
                nan = np.full(s.target.shape, np.nan)
                r = np.array([x if x is not None else nan for x in rows])
            out.append(r)
        return out

    @staticmethod
    def residual(kind, model, target, floor=1e-12, cweight=20.0):
        if kind == "dc":
            # log error, with on-state points (above 5 % of the curve maximum) weighted 3x
            strong = target > 0.05 * target.max(axis=-1, keepdims=True)
            r = np.log((np.abs(model) + floor) / (np.abs(target) + floor)) * (1 + 2 * strong)
        elif kind == "gds":
            # output conductance on a dense drain sweep [vb, vd, vg]: log error of dId/dVd
            gt = np.diff(target, axis=-2)
            gm = np.diff(model, axis=-2)
            fl = 1e-4 * np.abs(gt).max()
            r = np.log((np.abs(gm) + fl) / (np.abs(gt) + fl)) * 2.0
        else:
            # capacitance error per matrix entry, relative to that entry's largest magnitude on the set
            # (floored at 5 % of max Cgg); the conducting region, which sets RF behaviour, weighs 3x
            cgg = np.abs(target[..., 1, 1])
            scale = np.maximum(np.abs(target).max(axis=(0, 1, 2), keepdims=True), 0.05 * cgg.max())
            on = (cgg > 0.5 * cgg.max(axis=-1, keepdims=True))[..., None, None]
            r = (model - target) / scale * (cweight / 4) * (1 + 2 * on)
        return r.ravel()

    def fit(self, card: dict, names: list[str], sets: list[Dataset], max_nfev=40, step=2e-3, verbose=False,
            cweight=20.0, prior: dict | None = None, prior_weight=0.0):
        """Least squares in normalized parameter space. prior/prior_weight add a penalty on the distance
        (in normalized units) from a reference card, which keeps neighbouring geometries' cards close
        so their parameters interpolate smoothly."""
        self.targets(sets)
        lo = np.array([SPACE[n][0] for n in names])
        hi = np.array([SPACE[n][1] for n in names])
        lg = np.array([SPACE[n][2] for n in names])

        def decode(x):
            v = lo + x * (hi - lo)
            v[lg] = np.exp(np.log(lo[lg]) + x[lg] * np.log(hi[lg] / lo[lg]))
            return v

        def encode(v):
            v = np.clip(v, lo, hi)
            x = (v - lo) / (hi - lo)
            x[lg] = np.log(v[lg] / lo[lg]) / np.log(hi[lg] / lo[lg])
            return np.clip(x, 0, 1)

        def cards_for(xs):
            return [{**card, **dict(zip(names, map(float, decode(x))))} for x in xs]

        cache = {}

        def evaluate(x):
            key = x.tobytes()
            if key not in cache:
                cache.clear()
                h = np.where(x + step <= 1, step, -step)
                xs = [x] + [x + h[i] * np.eye(len(x))[i] for i in range(len(x))]
                sims = self.simulate(cards_for(xs), sets)
                res = np.array([np.concatenate([self.residual(s.kind, sim[c], s.target, cweight=cweight)
                                                for sim, s in zip(sims, sets)]) for c in range(len(xs))])
                if prior_weight:
                    res = np.hstack([res, prior_weight * (np.array(xs) - x_prior)])
                res = np.nan_to_num(res, nan=30.0, posinf=30.0, neginf=-30.0)
                cache[key] = (res[0], ((res[1:] - res[0]) / h[:, None]).T)
                if verbose:
                    print(f"    cost {0.5 * np.sum(res[0] ** 2):.4g}", flush=True)
            return cache[key]

        x0 = encode(np.array([card[n] for n in names]))
        x_prior = encode(np.array([(prior or card)[n] for n in names]))
        sol = least_squares(lambda x: evaluate(x)[0], x0, jac=lambda x: evaluate(x)[1], bounds=(0, 1),
                            max_nfev=max_nfev, x_scale="jac", ftol=1e-10, xtol=1e-10, gtol=1e-10)
        self.last = sol
        return cards_for([sol.x])[0]

    def score(self, card: dict, sets: list[Dataset]) -> dict:
        """DC: worst and 95th-percentile on-state relative error, worst error above 1 nA.
        CV: worst Cgg relative error and worst matrix-entry error relative to max Cgg."""
        self.targets(sets)
        sims = self.simulate([card], sets)
        on, nA, cgg, cij = [], [], [], []
        out = out_gds = {}
        for sim, s in zip(sims, sets):
            t, m = s.target, sim[0]
            if s.kind == "gds":
                gt, gm = np.diff(t, axis=-2), np.diff(m, axis=-2)
                sel = gt > 0.01 * gt.max()
                out.setdefault("gds", []).append(np.abs(gm[sel] / gt[sel] - 1))
            elif s.kind == "dc":
                strong = t > 0.05 * t.max(axis=-1, keepdims=True)
                on.append(np.abs(m[strong] / t[strong] - 1))
                sel = t > 1e-9
                nA.append(np.abs(m[sel] / t[sel] - 1))
            else:
                cgg.append(np.abs(m[..., 1, 1] / t[..., 1, 1] - 1).ravel())
                cij.append((np.abs(m - t) / np.abs(t[..., 1, 1]).max()).ravel())
        out = {}
        if "gds" in out_gds:
            g = np.concatenate(out_gds["gds"])
            out.update(gds_max=float(g.max()), gds_p95=float(np.quantile(g, 0.95)))
        if on:
            on, nA = np.concatenate(on), np.concatenate(nA)
            out.update(on_max=float(on.max()), on_p95=float(np.quantile(on, 0.95)), above_1nA_max=float(nA.max()))
        if cgg:
            out.update(cgg_max=float(np.concatenate(cgg).max()), cij_max=float(np.concatenate(cij).max()))
        return out
