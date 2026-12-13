"""Fresh full four-port and noise comparisons using the PDK OSDI model."""

import json

import numpy as np

from build_mos_ac import LIB, build
from common import MOS_SECTION, write
from report_mos_dynamic import admittance, sweep
from validate_mos_dynamic import DEVICES, ROOT, ng_lib, run_ltspice, run_ngspice

FOLDER = ROOT / "small_signal"
CASES = {
    "nominal": dict(length=1.0, width=1.0, ng=1, gate=0.75, drain=1.0, body=0.0, corner="tt", temp=27.0),
    "hot": dict(length=0.5, width=4.0, ng=2, gate=0.65, drain=0.55, body=0.2, corner="ff", temp=85.0),
}


def run(device, case, mode, library, ng):
    spec = CASES[case]
    p, vdd, _, _ = DEVICES[device]
    card = "cornerMOSlv.lib" if vdd == 1.5 else "cornerMOShv.lib"
    lib = ng_lib({card: MOS_SECTION[spec["corner"]]}) if ng else [f'.include "{library}"']
    model = f"{device} l={spec['length']}u w={spec['width']}u ng={spec['ng']}" if ng else device + "_ac"
    lines = [
        f"* {case} {device} {mode}",
        *lib,
        f".temp {spec['temp']}",
        ".options reltol=1e-6 abstol=1e-15 vntol=1e-8",
    ]
    bias = (p * vdd * spec["drain"], p * vdd * spec["gate"], 0, -p * spec["body"])
    for j in ("dgsb" if mode == "ac" else "g"):
        for pin, val in zip("dgsb", bias):
            lines.append(f"V{pin}{j} {pin}{j} 0 DC {val:g}" + (" AC 1" if j == pin else ""))
        lines.append(f"X{j} d{j} g{j} s{j} b{j} {model}")
    if mode == "ac":
        lines.append(".ac dec 10 1e6 1e11")
    else:
        lines += ["Hout out 0 Vdg 1", ".noise V(out) Vgg dec 5 10 1e9"]
    runner = run_ngspice if ng else run_ltspice
    return runner("\n".join(lines + [".end", ""]), FOLDER / ("ng" if ng else "lt"), f"{case}_{device}_{mode}")


def compare(device, case, library):
    def pair(mode):
        return [run(device, case, mode, library, ng) for ng in (True, False)]

    (f, y, c, ft), (fl, yl, cl, ftl) = map(admittance, pair("ac"))
    np.testing.assert_allclose(f, fl, rtol=1e-6)
    ng, lt = pair("noise")
    fn = sweep(ng, "frequency", 10, 1e9)
    np.testing.assert_allclose(fn, sweep(lt, "frequency", 10, 1e9), rtol=1e-6)
    a, b = abs(ng["v(onoise_spectrum)"]), abs(lt["v(onoise)"])
    if not (np.all(a > 0) and np.all(b > 0)):
        raise ValueError("Invalid noise spectrum")
    return dict(
        c_ng_ff=c.tolist(),
        c_lt_ff=cl.tolist(),
        ft_ng_ghz=ft,
        ft_lt_ghz=ftl,
        max_c_ff=float(abs(cl - c).max()),
        max_two_port_pct=float(100 * np.max(abs(yl[:2, :2] - y[:2, :2]) / np.maximum(abs(y[:2, :2]), 1e-15))),
        max_noise_pct=float(100 * abs(b / a - 1).max()),
        noise_hz=fn.tolist(),
        ng_a_sqrt_hz=a.tolist(),
        lt_a_sqrt_hz=b.tolist(),
    )


def save(rows):
    write(FOLDER / "results.json", [json.dumps(dict(cases=CASES, results=rows), indent=2, allow_nan=False)])
    lines = [
        "# Fixed-bias PSP model compared with ngspice OSDI",
        "",
        "Each device was generated directly from PSP at each bias. No fitting to these sweeps.",
        "The nominal case uses TT at 27 C, 1 um square, one finger, zero body bias,",
        "75% gate and 100% drain bias. The hot case uses FF at 85 C, L = 0.5 um,",
        "W = 4 um total, two fingers, 0.2 V reverse body bias, 65% gate and 55% drain bias.",
        "Percentages refer to 1.5 V (LV) or 3.3 V (HV), with signs reversed for pMOS.",
        "",
        "C is the maximum absolute error across all 16 signed entries of Im(Y)/(2 pi f)",
        "at 1 MHz. Y is the maximum relative complex error across the common-source",
        "drain/gate two-port from 1 MHz through 100 GHz (1 fS denominator floor).",
        "Noise is the worst relative drain current amplitude error from 10 Hz to 1 GHz.",
        "The drain is voltage-clamped and all other terminals are AC grounded for noise.",
        "",
        "| Case and device | C error (fF) | Y error (%) | Noise error (%) | ng fT (GHz) | LT fT (GHz) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, r in rows.items():
        lines.append(
            f"| {label} | {r['max_c_ff']:.4g} | {r['max_two_port_pct']:.4g} | "
            f"{r['max_noise_pct']:.5g} | {r['ft_ng_ghz']:.7g} | {r['ft_lt_ghz']:.7g} |"
        )
    lines += [
        "",
        "[Full capacitance matrices and spectra](results.json). These results apply",
        "to the linearized library only. The nonlinear QS library has separate limits.",
    ]
    write(FOLDER / "report.md", lines)
    if any(
        r["max_c_ff"] > 1e-4 or r["max_two_port_pct"] > 0.1 or r["max_noise_pct"] > 0.1 for r in rows.values()
    ):
        raise SystemExit("Small-signal regression exceeded tolerance")


if __name__ == "__main__":
    rows = {}
    for case, spec in CASES.items():
        lib = LIB if case == "nominal" else build(**spec, path=FOLDER / "hot.lib")
        for device in DEVICES:
            row = compare(device, case, lib)
            rows[case + " " + device] = row
            print(case, device, row["max_c_ff"], row["max_two_port_pct"], row["max_noise_pct"], flush=True)
    save(rows)
