"""Compare BSIM4 and ACM3 channel current at fixed LV nMOS geometries."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.special import lambertw

from common import OUT
from sim import CONTAINER


def acm3_current(parameters, gate, drain, supply, width_length):
    # DC channel equations from the ACM3 3.0.0 documentation, sections 5–10.
    # This experiment is at 27 C, with source and bulk at zero and Vds >= 0.
    vt0, log_ish, phi, gamma, theta, sigma_weak, sigma_strong, zeta = parameters
    thermal_voltage = 8.617333262e-5 * 300.15
    gate_shift = gate - vt0
    supply_shift = supply - vt0
    numerator = gate_shift + np.hypot(gate_shift, 4 * thermal_voltage)
    denominator = supply_shift + np.hypot(supply_shift, 4 * thermal_voltage)
    sigma = sigma_weak + (sigma_strong - sigma_weak) * numerator / denominator

    over_flat_band = gate_shift + phi + gamma * np.sqrt(phi)
    continued = (over_flat_band + np.hypot(over_flat_band, thermal_voltage)) / 2
    root = np.sqrt(continued + gamma**2 / 4) - gamma / 2
    slope = 1 + gamma / (2 * root)
    pinch_off = root**2 - phi + sigma * drain / slope
    qs = lambertw(np.exp(pinch_off / thermal_voltage + 1)).real
    delta_sat = 2 * qs / (1 + zeta + np.sqrt((1 + zeta)**2 + 2 * zeta * qs))
    delta = delta_sat - lambertw(delta_sat * np.exp(delta_sat - drain / thermal_voltage)).real
    qsum = 2 * qs - delta
    return np.exp(log_ish) * width_length * delta * (qsum + 2) / (
        (1 + theta * qsum / 2) * (1 + np.hypot(zeta * delta, 0.1))
    )


def compare_acm(reference, index):
    gate = np.array(reference["vgs_v"])[None, :]
    drain = np.array(reference["vds_v"])[:, None]
    current = np.array(reference["id_a"][index])
    length, width, _ = reference["geometry_um"][index]
    training = np.broadcast_to(np.arange(gate.size) % 3 == 0, current.shape)
    known = training & (current > 1e-10)
    strong = (current > np.maximum(1e-10, current.max(axis=-1, keepdims=True) * 0.05)) & ~training
    lower = np.array([0.10, -20, 0.25, 0.02, 0, -0.05, -0.05, 0])
    upper = np.array([0.85, -10, 1.5, 1.5, 1, 0.4, 0.4, 1])
    initial = np.array([0.45, -15, 0.8, 0.4, 0.03, 0.06, 0.06, 0.03])

    def predicted(params):
        return acm3_current(params, gate, drain, gate[0, -1], width / length)

    def residual(fraction):
        return np.log(np.maximum(predicted(lower + fraction * (upper - lower))[known], 1e-15) / current[known])

    fit = least_squares(residual, (initial - lower) / (upper - lower), bounds=(0, 1),
                        loss="soft_l1", f_scale=0.035, max_nfev=160)
    result = predicted(lower + fit.x * (upper - lower))
    error = np.abs(result[strong] / current[strong] - 1)
    return float(error.max())


def main():
    folder = OUT / "validation" / "mos"
    ref = json.loads((folder / "reference" / "sg13_lv_nmos" / "tt_T27.json").read_text())
    sizes = ((0.13, 0.15), (0.13, 10), (1, 1), (10, 10))
    indices = [next(i for i, pair in enumerate(ref["geometry_um"]) if pair == [l, w, 1]) for l, w in sizes]
    # The existing BSIM4 fitter runs inside ngspice; one worker is sufficient.
    worker = Path(__file__).with_name("fit_mos_dc.py").read_text()
    result = subprocess.run(["docker", "exec", "-e", "OMP_NUM_THREADS=1", "-e", "OPENBLAS_NUM_THREADS=1",
                             "-i", CONTAINER, "python3", "-c", worker, "--worker", "--point-check"],
                            input=json.dumps({"reference": ref, "indices": indices}), text=True,
                            capture_output=True, timeout=180)
    if result.returncode:
        raise RuntimeError(result.stderr)
    rows = [{"geometry_um": size, "bsim4": bsim["held_out_current_relative_max"], "acm3": compare_acm(ref, index)}
            for size, index, bsim in zip(sizes, indices, json.loads(result.stdout), strict=True)]
    path = folder / "point_model_comparison.json"
    path.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n", encoding="ascii")
    for row in rows:
        print(row["geometry_um"], f"BSIM4 {row['bsim4']:.2%}; ACM3 {row['acm3']:.2%}")


if __name__ == "__main__":
    main()
