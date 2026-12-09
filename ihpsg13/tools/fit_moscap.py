"""Fit area-normalized MOS capacitor charge and leakage against the PSP reference."""
from __future__ import annotations

from numpy.polynomial.chebyshev import chebvander3d
import numpy as np
from scipy.interpolate import CubicSpline, PPoly

from common import OUT, PDK_COMMIT
from reference_moscap import DEVICES, LIMITS, REFERENCE

C_TOLERANCE = 0.02
LEAKAGE_FLOOR = 1e-12
DEGREES = (4, 6, 6)  # Temperature, log(length), log(width).
VD = OUT / "validation" / "moscap"
CHARGE_KNOTS = np.array([-2.5, -2, -1.5, -1.15, -.9, -.65, -.4, -.25, -.15, -.08, -.035, 0,
                         .035, .08, .15, .25, .4, .65, .9, 1.15, 1.5, 2, 2.5])
LEAKAGE_KNOTS = np.linspace(-1.5, 1.5, 49)
FIT_POINTS = np.linspace(0, 1, 19)
RESIDUAL_BASIS = (FIT_POINTS * (1 - FIT_POINTS))[:, None] * np.polynomial.polynomial.polyvander(FIT_POINTS, 3)


def inputs(data):
    axes = [(data["temperatures"] + 40) / 82.5 - 1]
    axes += [2 * np.log(data[key] / lo) / np.log(hi / lo) - 1
             for key, (lo, hi) in zip(("lengths", "widths"), LIMITS)]
    grid = np.meshgrid(*axes, indexing="ij")
    return chebvander3d(*[axis.ravel() for axis in grid], DEGREES)


def density(data, device):
    voltage = data["voltage"]
    area = np.outer(data["lengths"], data["widths"])[None, None, :, :, None]
    c = 1e15 * data["cgg"][:, :, device] / area
    current = data["ig"][:, :, device]
    nonzero = np.abs(voltage) > 1e-10
    conductance = np.empty_like(current)
    conductance[..., nonzero] = np.maximum(current[..., nonzero] / voltage[nonzero] / area, 1e-21)
    mid = len(voltage) // 2
    conductance[..., mid] = (conductance[..., mid - 1] + conductance[..., mid + 1]) / 2
    return c, np.log(conductance), area, current


def model(data, design, max_rank):
    # Separate bias from geometry so each instance evaluates a small set of voltage curves.
    _, _, basis = np.linalg.svd(data.reshape(-1, data.shape[-1]), full_matrices=False)
    basis = basis[:max_rank]
    coefficients = np.array([np.linalg.lstsq(design, layout.reshape(len(design), -1) @ basis.T,
                                            rcond=None)[0] for layout in data])
    return basis, coefficients


def evaluate(basis, coefficients, design, shape):
    return ((design @ coefficients) @ basis).reshape(shape)


def bias_center(curve, voltage, polarity, fraction):
    """Align the steep inversion transition before fitting geometric variation."""
    curve = curve[::polarity]
    minimum = curve.argmin()
    level = curve[minimum] + fraction * (curve[-1] - curve[minimum])
    i = minimum + np.flatnonzero(curve[minimum:] >= level)[0]
    return polarity * np.interp(level, curve[i - 1:i + 1], voltage[i - 1:i + 1])


def charge_spline(voltage, capacitance):
    # Fit capacitance within each interval while matching both endpoint values.
    # Integrate each polynomial to obtain continuous charge and capacitance.
    widths = np.diff(CHARGE_KNOTS)
    values = CubicSpline(voltage, capacitance)(CHARGE_KNOTS[:-1, None] + widths[:, None] * FIT_POINTS)
    left, right = values[:, 0], values[:, -1]
    linear = left[:, None] * (1 - FIT_POINTS) + right[:, None] * FIT_POINTS
    residual = np.linalg.lstsq(RESIDUAL_BASIS, (values - linear).T, rcond=None)[0]
    c = np.zeros((6, len(widths)))
    c[0], c[1] = left, right - left
    c[1:5] += residual
    c[2:6] -= residual
    q = widths * np.polynomial.polynomial.polyint(c, axis=0)
    q[0, 1:] = np.cumsum(q.sum(axis=0)[:-1])
    return PPoly((q / widths ** np.arange(len(q))[:, None])[::-1], CHARGE_KNOTS)


def leakage_spline(voltage, log_conductance):
    sampled = CubicSpline(voltage, log_conductance)(LEAKAGE_KNOTS)
    return CubicSpline(LEAKAGE_KNOTS, sampled)


def cap_model(c, c_ref, design, check, voltage, c_axis, device_index):
    polarity = 1 if device_index == 0 else -1
    curves = c.reshape(-1, len(voltage))
    center = np.array([bias_center(curve, voltage, polarity, 0.4) for curve in curves])
    shifted_voltage = np.clip(c_axis + center[:, None], voltage[0], voltage[-1])
    segments = np.clip(np.searchsorted(voltage, shifted_voltage) - 1, 0, len(voltage) - 2)
    spline = CubicSpline(voltage, curves, axis=-1)
    a, b, d, e = spline.c[:, segments, np.arange(len(curves))[:, None]]
    dx = shifted_voltage - voltage[segments]
    shifted = ((a * dx + b) * dx + d) * dx + e
    shifted = shifted.reshape((*c.shape[:-1], len(c_axis)))
    center_coefficients = np.array([np.linalg.lstsq(design, values, rcond=None)[0]
                                    for values in center.reshape(2, len(design))])
    basis, coeff = model(shifted, design, 16)
    predicted = evaluate(basis, coeff, check, (*c_ref.shape[:-1], len(c_axis)))
    offsets = (check @ center_coefficients.T).T.ravel()
    c_fit = np.array([charge_spline(c_axis, curve)(voltage - offset, 1)
                      for curve, offset in zip(predicted.reshape(-1, len(c_axis)), offsets, strict=True)])
    return basis, coeff, center_coefficients, c_fit.reshape(c_ref.shape)


def main() -> None:
    train, holdout = (np.load(REFERENCE / f"{name}.npz") for name in ("train", "holdout"))
    if any(str(data["pdk_commit"]) != PDK_COMMIT for data in (train, holdout)):
        raise ValueError("The MOSCAP reference was generated for a different PDK revision")
    design, check = inputs(train), inputs(holdout)
    lines = ["# MOS capacitor fit against PSP", "", f"PDK commit `{PDK_COMMIT}`.", "",
             "Train and holdout grids use different geometry and temperature points. Both include",
             "`pre_layout=0` and `pre_layout=1` and span the nominal 3 V gate-voltage window.", "",
             "| Device | Worst C(V) error | Worst Cmax/Cmin error | Worst leakage factor above 1 pA |",
             "| --- | ---: | ---: | ---: |"]
    candidates, accepted = {}, []
    voltage = train["voltage"]
    c_axis = np.linspace(-2.5, 2.5, 601)
    for index, device in enumerate(DEVICES):
        c, logg, _, _ = density(train, index)
        c_ref, g_ref, area, i_ref = density(holdout, index)
        cv, cp, centers, c_pred = cap_model(c, c_ref, design, check, voltage, c_axis, index)
        gv, gp = model(logg, design, 8)
        logg_fit = evaluate(gv, gp, check, g_ref.shape)
        i_pred = np.array([leakage_spline(voltage, curve)(voltage)
                           for curve in logg_fit.reshape(-1, len(voltage))]).reshape(g_ref.shape)
        i_pred = np.exp(i_pred) * area * holdout["voltage"]
        c_error = float(np.max(np.abs(c_pred / c_ref - 1)))
        ratio_error = float(np.max(np.abs((c_pred.max(-1) / c_pred.min(-1)) /
                                          (c_ref.max(-1) / c_ref.min(-1)) - 1)))
        big = np.abs(i_ref) >= LEAKAGE_FLOOR
        ratio = np.abs(i_pred[big] / i_ref[big])
        leakage_error = float(np.max(np.maximum(ratio, 1 / np.maximum(ratio, np.finfo(float).tiny))))
        lines.append(f"| `{device}` | {c_error:.3%} | {ratio_error:.3%} | {leakage_error:.4g} |")
        if c_error <= C_TOLERANCE and ratio_error <= C_TOLERANCE and leakage_error <= 2:
            accepted.append(device)
        candidates[f"{device}_c_basis"] = cv
        candidates[f"{device}_c_coefficients"] = cp
        candidates[f"{device}_c_centers"] = centers
        candidates[f"{device}_g_basis"] = gv
        candidates[f"{device}_g_coefficients"] = gp
    lines += ["", "The acceptance limits are 2% for capacitance and capacitance ratio, and a factor of 2 for leakage."]
    lines += ["", "Devices meeting the held-out targets require LTspice verification before release.",
              "Accepted on the PSP holdout grid: " + (", ".join(accepted) or "none") + "."]
    (VD / "report.md").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    print("\n".join(lines[-8:]), flush=True)
    np.savez_compressed(VD / "candidate.npz", **candidates, voltage=voltage, c_axis=c_axis,
                        accepted=np.array(accepted, dtype="U24"), pdk_commit=PDK_COMMIT)


if __name__ == "__main__":
    main()
