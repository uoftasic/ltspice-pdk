"""Deterministic minimax high-injection fit adapted from the sky130 port."""

from functools import lru_cache

import numpy as np

NKF_FIT_IC = (1e-6, 1e-3)
NKF_FIT_T = range(-40, 126, 5)


def _qb(x: float, n: float) -> float:
    return 0.5 * (1.0 + (1.0 + 4.0 * x) ** n)


def _nkf_k(ikf: float, nkf: float) -> float:
    """k minimising max |qb(x, nkf) / qb(k x, 0.5) - 1| over the x (= If/ikf) for which the
    ngspice Ic = ikf x / qb(x, nkf) lies in NKF_FIT_IC."""
    grid = np.logspace(-9, 4, 4001)
    currents = ikf * grid / _qb(grid, nkf)
    xs = grid[(NKF_FIT_IC[0] <= currents) & (currents <= NKF_FIT_IC[1])]
    target = _qb(xs, nkf)

    def worst(lk):
        k = 10.0 ** lk
        return np.max(np.abs(target / _qb(k * xs, 0.5) - 1.0))
    lo, hi = -3.0, 1.0
    for _ in range(100):                        # ternary search on log10 k (unimodal)
        a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if worst(a) < worst(b):
            hi = b
        else:
            lo = a
    return 10.0 ** ((lo + hi) / 2)


def _lstsq3(ts: list[float], ks: list[float]) -> list[float]:
    """Least-squares c0 + c1 t + c2 t^2 via the 3x3 normal equations (Gauss-Jordan)."""
    s = [sum(t ** j for t in ts) for j in range(5)]
    a = [[s[0], s[1], s[2], sum(ks)],
         [s[1], s[2], s[3], sum(k * t for k, t in zip(ks, ts))],
         [s[2], s[3], s[4], sum(k * t * t for k, t in zip(ks, ts))]]
    for c in range(3):
        piv = a[c][c]
        a[c] = [v / piv for v in a[c]]
        for r in range(3):
            if r != c:
                f = a[r][c]
                a[r] = [vr - f * vc for vr, vc in zip(a[r], a[c])]
    return [a[r][3] for r in range(3)]


@lru_cache(maxsize=None)
def _fit_coefficients(nkf, ikf, a, b, tnom) -> tuple[float, ...]:
    ts, ks = [], []
    for T in NKF_FIT_T:
        dt = T - tnom
        ts.append(dt)
        ks.append(_nkf_k(ikf * (1 + a * dt + b * dt * dt), nkf))
    return tuple(float(f"{c:.6g}") for c in _lstsq3(ts, ks))


def nkf_fit(p: dict, tnom: float) -> tuple[float, ...] | None:
    """Fit c0 + c1*(T-tnom) + c2*(T-tnom)^2, or return None when it has no effect."""
    nkf, ikf = p.get("nkf", 0.5), p.get("ikf", 0.0)
    if nkf == 0.5 or ikf <= 0 or ikf > 1.0:
        return None
    return _fit_coefficients(nkf, ikf, p.get("tikf1", 0.0), p.get("tikf2", 0.0), tnom)


