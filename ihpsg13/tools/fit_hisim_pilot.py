"""Screen fixed-size HiSIM-HV and BSIM4 cards in the installed LTspice."""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.optimize import least_squares

from common import OUT, lt_test_deck
from sim import ng_lib, read_log, run_ltspice, run_ngspice

HISIM = {
    # Initial value and extraction bounds in the HiSIM-HV SPICE units.
    "vfbc": (-1.0, -1.2, -0.8),
    "nsubc": (1.2e17, 3e16, 8e17),
    "muecb0": (300, 40, 1400),
    "mueph0": (0.3, 0.25, 0.35),
    "vmax": (8e6, 2e6, 3e7),
    "clm1": (0.02, 0.001, 0.24),
}
BSIM = {
    "vth0": (0.45, 0.1, 1.3), "nfactor": (1.3, 0.3, 4), "voff": (-0.08, -0.35, 0.1),
    "u0": (0.04, 0.003, 0.18), "ua": (1e-9, 0, 9e-9), "ub": (1e-19, 0, 1e-17),
    "vsat": (8e4, 1e4, 3e5), "eta0": (0.06, 0, 0.6), "rdsw": (120, 1, 650),
    "pclm": (1.3, 0.02, 5), "pdiblc2": (0.008, 0.0001, 0.1),
}
BENCHMARKS = (("sg13_lv_nmos", 0.13, 0.15, 2.2404e-9, "tt_T27.json"),
              ("sg13_hv_nmos", 0.45, 0.30, 7.4256e-9, "tt_T27_ramp.json"))


def benchmark(reference, size, tox, kind, directory):
    length, width = size
    index = reference["geometry_um"].index([length, width, 1])
    gate = np.asarray(reference["vgs_v"])
    drain = reference["vds_v"]
    target = np.asarray(reference["id_a"][index])
    sample = np.arange(gate.size) % 3 == 0
    strong = target > np.maximum(1e-10, target.max(axis=1, keepdims=True) * 0.05)
    train = sample & (target > 1e-10)
    holdout = ~sample & strong
    weight = 1 + 2 * strong[train]
    params = HISIM if kind == "hisim" else BSIM
    init, lower, upper = np.asarray(list(params.values())).T
    # Positive parameters spanning multiple decades are fitted in log coordinates.
    logarithmic = (lower > 0) & (upper > 100 * lower)

    def decode(x):
        value = lower + x * (upper - lower)
        value[logarithmic] = np.exp(np.log(lower[logarithmic]) + x[logarithmic] *
                                    np.log(upper[logarithmic] / lower[logarithmic]))
        return value

    start = (init - lower) / (upper - lower)
    start[logarithmic] = np.log(init[logarithmic] / lower[logarithmic]) / np.log(upper[logarithmic] / lower[logarithmic])

    def card(i, x):
        # Start with the intrinsic channel; drift and access resistances require
        # a separate extraction from output sweeps and independent bias data.
        base = (f"level=73 xldld=0 corsrd=0 tox={tox:g}" if kind == "hisim" else
                f"level=54 version=4.6.1 toxe={tox:g}")
        return [f".model c{i} nmos {base}", *[f"+ {k}={v:.11g}" for k, v in zip(params, decode(x), strict=True)]]

    def simulate(candidates, name):
        lines = ["* Fixed-geometry compact model screening", ".temp 27", ".options numdgt=12", "VG g 0 0"]
        for i, x in enumerate(candidates):
            lines += card(i, x)
            for j, vds in enumerate(drain):
                lines += [f"VD{i}_{j} d{i}_{j} 0 {vds:g}", f"M{i}_{j} d{i}_{j} g 0 0 c{i} l={length:g}u w={width:g}u",
                          f".save I(VD{i}_{j})"]
        lines += [f".dc VG 0 {gate[-1]:g} 0.01", ".end", ""]
        deck = "\n".join(lines)
        assert ".options threads=6\n.end" in lt_test_deck(deck)
        raw = run_ltspice(deck, directory, name, timeout=20)
        current = -np.array([[raw[f"i(vd{i}_{j})"] for j in range(len(drain))] for i in range(len(candidates))])
        if current.shape[-1] != len(gate) or not np.isfinite(current).all():
            raise ValueError(f"Incomplete sweep for {reference['device']} {kind}")
        return current

    def residual(currents):
        return np.log(np.maximum(currents[..., train], 1e-15) / target[train]) * weight

    # One LTspice invocation evaluates the current point and its finite differences.
    # Cache the Jacobian for the accepted point so the optimizer does not rerun it.
    last_x, last_values, last_jac = None, None, None

    def evaluate(x):
        nonlocal last_x, last_values, last_jac
        if last_x is None or not np.array_equal(last_x, x):
            step = np.where(x < 0.9999, 8e-5, -8e-5)
            points = np.vstack((x, x + np.diag(step)))
            values = residual(simulate(points, "iteration"))
            last_x, last_values = x.copy(), values[0]
            last_jac = ((values[1:] - values[0]) / step[:, None]).T
        return last_values, last_jac

    fit = least_squares(lambda x: evaluate(x)[0], start, jac=lambda x: evaluate(x)[1],
                        bounds=(0, 1), loss="soft_l1", f_scale=0.05, max_nfev=30)
    result = simulate([fit.x], "final")[0]
    errors = np.abs(result[holdout] / target[holdout] - 1)
    log = read_log(directory / "final.log").lower()
    return {"device": reference["device"], "geometry_um": size, "model": kind, "fit_evaluations": fit.nfev,
            "heldout_max_relative": float(errors.max()), "heldout_p95_relative": float(np.quantile(errors, .95)),
            "parameter_range_warning": "must be in the range" in log,
            "internal_iteration_warning": "went over iteration maximum" in log,
            "card": card(0, fit.x)}


def main(refit_hisim=False):
    root = OUT / "validation" / "mos"
    summary = root / "hisim_pilot" / "summary.json"
    rows = json.loads(summary.read_text()) if refit_hisim else []
    for device, l, w, tox, name in BENCHMARKS:
        reference = json.loads((root / "reference" / device / name).read_text())
        for kind in (("hisim",) if refit_hisim else ("hisim", "bsim")):
            result_folder = "hisim_intrinsic" if kind == "hisim" else kind
            row = benchmark(reference, (l, w), tox, kind, summary.parent / device / result_folder)
            rows = [old for old in rows if not (old["device"] == device and old["model"] == kind)]
            rows.append(row)
            summary.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n", encoding="ascii")
            print(device, kind, f"worst {row['heldout_max_relative']:.2%}, P95 {row['heldout_p95_relative']:.2%}",
                  flush=True)


def check_unseen_drain_biases():
    folder = OUT / "validation" / "mos" / "hisim_pilot"
    fits = json.loads((folder / "summary.json").read_text())
    scores = []
    for device, length, width, _, _ in BENCHMARKS:
        low_voltage = "_lv_" in device
        lib = "cornerMOSlv.lib" if low_voltage else "cornerMOShv.lib"
        supply = 1.5 if low_voltage else 3.3
        drain = (0.25 * supply, 0.60 * supply)
        prefix = ["* Independent drain-bias MOSFET check", ".temp 27", ".options reltol=1e-6 numdgt=12", "VG g 0 0"]
        voltage_sources = [f"VD{j} d{j} 0 {v:g}" for j, v in enumerate(drain)]
        tail = [".save i(vd0) i(vd1)", f".dc VG 0 {supply:g} 0.01", ".end", ""]
        instances = [f"X{j} d{j} g 0 0 {device} l={length:g}u w={width:g}u ng=1 mm_ok=0" for j in range(2)]
        reference = run_ngspice("\n".join(prefix + ng_lib({lib: "mos_tt"}) + voltage_sources + instances + tail),
                                folder / device, "unseen_drain_psp", timeout=45)
        expected = -np.array([reference[f"i(vd{j})"] for j in range(2)])
        strong = expected > np.maximum(1e-10, expected.max(axis=1, keepdims=True) * 0.05)
        for fit in (row for row in fits if row["device"] == device):
            instances = [f"M{j} d{j} g 0 0 c0 l={length:g}u w={width:g}u" for j in range(2)]
            model = fit["model"]
            deck = "\n".join(prefix + fit["card"] + voltage_sources + instances + tail)
            assert ".options threads=6\n.end" in lt_test_deck(deck)
            test = run_ltspice(deck, folder / device / model, "unseen_drain", timeout=45)
            measured = -np.array([test[f"i(vd{j})"] for j in range(2)])
            error = np.abs(measured[strong] / expected[strong] - 1)
            result = {"device": device, "model": model, "vds_v": drain, "worst_relative": float(error.max()),
                      "p95_relative": float(np.quantile(error, .95))}
            scores.append(result)
            print(device, model, f"unseen drain bias worst {result['worst_relative']:.2%}", flush=True)
    (folder / "bias_holdout.json").write_text(json.dumps(scores, indent=2, allow_nan=False) + "\n", encoding="ascii")


if __name__ == "__main__":
    if "--verify-drain" in sys.argv:
        check_unseen_drain_biases()
    else:
        main(refit_hisim="--refit-hisim" in sys.argv[1:])
