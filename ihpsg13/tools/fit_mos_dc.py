"""Fit a single global BSIM4 card to the nominal PSP Id–Vgs reference.

This is a DC feasibility fit. The candidate and held-out scores are written
under validation/mos and are independent of the distributed libraries.
"""
from __future__ import annotations

import ctypes as ct
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import least_squares

PARAMETERS = {
    #            initial, lower, upper
    "vth0": (0.45, 0.15, 0.9),
    "nfactor": (1.3, 0.3, 3.0),
    "voff": (-0.08, -0.24, 0.06),
    "dvt0": (2.2, 0.0, 12.0),
    "dvt1": (0.5, 0.05, 1.5),
    "k3": (0.1, -10.0, 12.0),
    "w0": (1e-7, 2e-8, 1e-6),
    "eta0": (0.06, 0.0, 0.5),
    "dsub": (0.56, 0.05, 2.0),
    "u0": (0.04, 0.004, 0.15),
    "ua": (1e-9, 1e-11, 8e-9),
    "ub": (1e-19, 1e-21, 1e-17),
    "vsat": (8e4, 3e4, 2e5),
    "lint": (1e-8, -1.5e-8, 3.5e-8),
    "wint": (0.0, -3e-8, 4e-8),
    "rdsw": (120.0, 1.0, 600.0),
    "pclm": (1.3, 0.03, 4.0),
    "pdiblc1": (0.3, 0.001, 1.0),
    "pdiblc2": (0.008, 0.0001, 0.1),
}
WEAK_FLOOR = 1e-10

GEOMETRY_PARAMETERS = {
    "lvth0": (0.0, -0.08, 0.08),
    "wvth0": (0.0, -0.08, 0.08),
    "pvth0": (0.0, -0.015, 0.015),
    "lu0": (0.0, -0.004, 0.025),
    "wu0": (0.0, -0.004, 0.025),
    "pu0": (0.0, -0.0005, 0.005),
    "lnfactor": (0.0, -0.12, 0.20),
    "wnfactor": (0.0, -0.12, 0.20),
    "lvoff": (0.0, -0.035, 0.035),
    "wvoff": (0.0, -0.035, 0.035),
    "prwg": (1.0, 0.0, 10.0),
}


class VectorInfo(ct.Structure):
    _fields_ = [("name", ct.c_char_p), ("kind", ct.c_int), ("flags", ct.c_short),
                ("real", ct.POINTER(ct.c_double)), ("complex", ct.c_void_p), ("length", ct.c_int)]


class Spice:
    def __init__(self):
        self.lib = ct.CDLL("/foss/tools/ngspice/lib/libngspice.so")
        self.lib.ngSpice_Circ.argtypes = [ct.POINTER(ct.c_char_p)]
        self.lib.ngSpice_Command.argtypes = [ct.c_char_p]
        self.lib.ngGet_Vec_Info.argtypes = [ct.c_char_p]
        self.lib.ngGet_Vec_Info.restype = ct.POINTER(VectorInfo)
        self.messages = []
        callback = ct.CFUNCTYPE(ct.c_int, ct.c_char_p, ct.c_int, ct.c_void_p)
        self.output = callback(self.message)
        self.lib.ngSpice_Init(self.output, None, None, None, None, None, None)
        self.lib.ngSpice_Command(b"set num_threads=1")
        self.lib.ngSpice_Command(b"set noaskquit")

    def message(self, line, _ident, _data):
        self.messages.append(line.decode(errors="replace"))
        return 0

    def simulate(self, lines, names):
        self.lib.ngSpice_Command(b"destroy all")
        self.messages.clear()
        deck = (ct.c_char_p * (len(lines) + 1))(*(line.encode("ascii") for line in lines), None)
        self.lib.ngSpice_Circ(deck)
        self.lib.ngSpice_Command(b"run")
        result = []
        for name in names:
            vector = self.lib.ngGet_Vec_Info(name.encode("ascii"))
            if not vector or not vector.contents.real:
                raise RuntimeError("\n".join(self.messages[-20:]))
            data = vector.contents
            result.append(np.ctypeslib.as_array(data.real, (data.length,)).copy())
        return np.asarray(result)


def fit(reference, saved=None, geometry_scaling=False, point_check=False):
    geometry = np.asarray(reference["geometry_um"])
    gate = np.asarray(reference["vgs_v"])
    drain = np.asarray(reference["vds_v"])
    currents = np.asarray(reference["id_a"])
    device = reference["device"]
    sign = 1 if device.endswith("_nmos") else -1
    spice = Spice()
    parameters = {**PARAMETERS, **GEOMETRY_PARAMETERS} if geometry_scaling else PARAMETERS

    def simulate(params, selected, step):
        if saved:
            card = saved["model_card"]
        else:
            card = [f".model fit {'nmos' if sign == 1 else 'pmos'} level=54 version=4.6.1",
                    "+ toxe=2.25n" if "_lv_" in device else "+ toxe=7.5n"]
            for key, value in zip(parameters, params):
                card.append(f"+ {key}={value * sign if key.endswith('vth0') else value:.12g}")
        lines = ["* BSIM4 nominal DC fit", *card, f".temp {reference['temperature_c']}",
                 ".options reltol=1e-6 abstol=1e-15", "VG g 0 0"]
        names = []
        for index in selected:
            l, w, nf = geometry[index]
            for bias, v in enumerate(drain):
                tag = f"{index}_{bias}"
                lines.extend((f"VD{tag} d{tag} 0 {sign * v}", f"M{tag} d{tag} g 0 0 fit l={l:.9g}u w={w:.9g}u nf={nf:g}",
                              f".save i(vd{tag})"))
                names.append(f"i(vd{tag})")
        lines.extend((f".dc VG 0 {sign * gate[-1]:.9g} {sign * step:.9g}", ".end"))
        current = -sign * spice.simulate(lines, names).reshape(len(selected), len(drain), -1)
        return current, card

    ng1 = np.flatnonzero(geometry[:, 2] == 1)
    train = ng1[::3]
    holdout = ng1 if point_check else np.setdiff1d(ng1, train)
    stride = 3
    target = currents[train, :, ::stride]
    above_floor = target > WEAK_FLOOR
    log_target = np.log(np.maximum(target, 1e-15))
    init, low, high = np.array(list(parameters.values())).T
    if sign < 0:
        init[list(parameters).index("u0")] = 0.016
    weight = np.ones_like(target)
    if geometry_scaling:
        # The weak-inversion log slope remains in the objective, while the on-state
        # fit gets more weight around the bias points used for drive current.
        weight += 2 * np.clip(target / np.maximum(target.max(axis=-1, keepdims=True) * 0.10, WEAK_FLOOR), 0, 1)

    def residual(fraction):
        try:
            values, _ = simulate(low + (high - low) * fraction, train, stride * (gate[1] - gate[0]))
            fit_values = np.log(np.maximum(values, 1e-15))
            if fit_values.shape == log_target.shape and np.isfinite(fit_values).all():
                return ((fit_values - log_target) * weight)[above_floor]
        except (RuntimeError, ValueError):
            pass
        return np.full(above_floor.sum(), 20.0)

    if saved:
        params, evaluations = None, saved["opt_evaluations"]
    else:
        opt = least_squares(residual, (init - low) / (high - low), bounds=(0, 1), diff_step=1e-3,
                            max_nfev=160 if geometry_scaling else 90,
                            loss="soft_l1", f_scale=0.035)
        params, evaluations = low + (high - low) * opt.x, opt.nfev
    prediction, card = simulate(params, holdout, gate[1] - gate[0])
    expected = currents[holdout]
    strong = expected > np.maximum(WEAK_FLOOR, expected.max(axis=-1, keepdims=True) * 0.05)
    if point_check:
        strong[..., ::stride] = False
    relative = np.abs(prediction[strong] / expected[strong] - 1)
    fails = np.zeros_like(strong)
    fails[strong] = relative > 0.03
    return {"device": device, "pdk_commit": reference["pdk_commit"], "reference_method": reference.get("method", "dc"),
            "opt_evaluations": evaluations,
            "training_geometries": len(train), "held_out_geometries": len(holdout),
            "held_out_geometries_over_3_pct": int(fails.any(axis=(1, 2)).sum()),
            "held_out_current_relative_p95": float(np.quantile(relative, 0.95)),
            "held_out_current_relative_max": float(np.max(relative)), "model_card": card}


def fit_length_bins(reference, saved=None):
    # This is a fit experiment. The independent cards are not suitable for
    # release until continuity is demonstrated at both shared boundaries.
    lengths = [geometry[0] for geometry in reference["geometry_um"]]
    boundaries = np.geomspace(min(lengths) * 0.99999, max(lengths) * 1.00001, 4)
    bins = []
    for index, (lo, hi) in enumerate(zip(boundaries, boundaries[1:])):
        select = [i for i, (length, _, _) in enumerate(reference["geometry_um"]) if lo <= length < hi]
        subset = dict(reference)
        for key in ("geometry_um", "id_a"):
            subset[key] = [reference[key][i] for i in select]
        bins.append({"length_bounds_um": [lo, hi], **fit(subset, saved["bins"][index] if saved else None)})
    return {"device": reference["device"], "pdk_commit": reference["pdk_commit"], "bins": bins,
            "held_out_geometries_over_3_pct": sum(b["held_out_geometries_over_3_pct"] for b in bins),
            "held_out_current_relative_max": max(b["held_out_current_relative_max"] for b in bins)}


def main():
    if "--worker" in sys.argv:
        method = fit_length_bins if "--length-bins" in sys.argv else fit
        payload = json.load(sys.stdin)
        if "--geometry-scaling" in sys.argv:
            payload["geometry_scaling"] = True
        if "--point-check" in sys.argv:
            reference = payload["reference"]
            results = []
            for index in payload["indices"]:
                sample = {**reference, **{k: [reference[k][index]] for k in ("geometry_um", "id_a")}}
                results.append(fit(sample, point_check=True))
            print(json.dumps(results, allow_nan=False))
        else:
            print(json.dumps(method(**payload), allow_nan=False))
        return

    import subprocess
    from common import OUT
    from sim import CONTAINER

    bins = "--length-bins" in sys.argv
    geometry_scaling = "--geometry-scaling" in sys.argv
    ramp = "--ramp-reference" in sys.argv
    if bins and geometry_scaling:
        raise SystemExit("Choose either --length-bins or --geometry-scaling")
    for device in [arg for arg in sys.argv[1:] if not arg.startswith("--")] or ["sg13_lv_nmos"]:
        directory = OUT / "validation" / "mos"
        reference_name = "tt_T27_ramp.json" if ramp else "tt_T27.json"
        reference = json.loads((directory / "reference" / device / reference_name).read_text(encoding="ascii"))
        suffix = "_bins" if bins else "_geometry" if geometry_scaling else ""
        if ramp:
            suffix += "_ramp"
        path = directory / f"fit_{device}{suffix}.json"
        saved = json.loads(path.read_text(encoding="ascii")) if "--rescore" in sys.argv else None
        source = Path(__file__).read_text(encoding="utf-8")
        args = ["docker", "exec", "-e", "OMP_NUM_THREADS=1", "-e", "OPENBLAS_NUM_THREADS=1", "-i",
                CONTAINER, "python3", "-c", source, "--worker"]
        if bins:
            args.append("--length-bins")
        if geometry_scaling:
            args.append("--geometry-scaling")
        payload = json.dumps({"reference": reference, "saved": saved}, allow_nan=False).encode("ascii")
        result = subprocess.run(args, input=payload, capture_output=True, timeout=600)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace"))
        parsed = json.loads(result.stdout)
        path.write_text(json.dumps(parsed, indent=2) + "\n", encoding="ascii")
        print(device, f"worst held-out on-state Id error {parsed['held_out_current_relative_max']:.2%}", flush=True)


if __name__ == "__main__":
    main()
