"""Check that LTspice reproduces the fitted MOS capacitor's held-out C and I."""
from __future__ import annotations

import json

import numpy as np

from fit_moscap import C_TOLERANCE, LEAKAGE_FLOOR, VD
from reference_moscap import DEVICES, VOLTAGE, sample
from sim import run_ltspice


def main():
    candidate = np.load(VD / "candidate.npz")
    accepted = set(candidate["accepted"])
    lib = VD / "moscap_candidate.lib"
    bias_points = (30, 89, 135, 187, 225)
    rows = []
    for layout, temp, length, width, multiplier in ((0, -33, 1.07, 22.5, 1),
                                                      (1, 19, 7.1, 5.4, 2),
                                                      (1, 113, 25.3, 1.34, 1)):
        c_ref, i_ref = sample(temp, layout, np.array([length]), np.array([width]), "ltspice_check", resume=True)
        prefix = ["* Fitted SG13G2 MOS capacitor holdout", f'.include "{lib.as_posix()}"', f".temp {temp:g}"]
        freq = 1e4
        lines, expected = [], []
        for device_idx, device in enumerate(DEVICES):
            if device not in accepted:
                continue
            for bias in bias_points:
                index = len(expected)
                lines += [f"VS{index} g{index} 0 {VOLTAGE[bias]:.8g} ac 1",
                          f"X{index} g{index} 0 {device} l={length:g}u w={width:g}u m={multiplier} pre_layout={layout}",
                          f".save I(VS{index})"]
                key = (device_idx, 0, 0, bias)
                expected.append((c_ref[key] * multiplier, i_ref[key] * multiplier))
        ac = "\n".join(prefix + lines + [f".ac lin 1 {freq:g} {freq:g}", ".end", ""])
        dc = "\n".join(prefix + lines + [".op", ".end", ""])
        tag = f"p{layout}_T{temp:g}"
        y = run_ltspice(ac, VD / "lt", f"ac_{tag}")
        op = run_ltspice(dc, VD / "lt", f"op_{tag}")
        c, leakage = [], []
        for i, (cx, ix) in enumerate(expected):
            key = f"i(vs{i})"
            c.append(abs(-y[key][0].imag / (2 * np.pi * freq * cx) - 1))
            if abs(ix) >= LEAKAGE_FLOOR:
                ratio = abs(-op[key][0] / ix)
                leakage.append(max(ratio, 1 / max(ratio, 1e-30)))
        row = {"temperature_c": int(temp), "pre_layout": layout, "cases": len(expected),
               "c_error_relative": float(max(c)), "leakage_factor": float(max(leakage))}
        rows.append(row)
        print(row, flush=True)
    passed = all(row["c_error_relative"] <= C_TOLERANCE and row["leakage_factor"] <= 2 for row in rows)
    (VD / "ltspice.json").write_text(json.dumps({"passed": passed, "rows": rows}, indent=2, allow_nan=False) + "\n")
    if not passed:
        raise SystemExit("The LTspice candidate missed at least one held-out target")


if __name__ == "__main__":
    main()
