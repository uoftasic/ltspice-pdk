"""Run bias, device size, frequency and noise sweeps on the installed-style MOS library."""

import json
from subprocess import TimeoutExpired

import numpy as np

from build_mos import LIB
from common import MOS_SECTION, OUT, write
from reference_mos import DEVICES
from sim import ng_lib, read_raw, run_ltspice, run_ngspice

FOLDER = OUT / "validation" / "mos" / "direct"
LT_OUTPUT = {"dc": "ltstep", "ac": "lt", "noise": "ltnoise"}


def deck(d, mode, corner, temp, step=None, refine=None):
    sign, vdd, lmin, wmin = DEVICES[d]
    ng = step is not None
    lib = (
        ng_lib({"cornerMOSlv.lib" if vdd == 1.5 else "cornerMOShv.lib": MOS_SECTION[corner]})
        if ng
        else [f'.lib "{LIB}" {corner}']
    )
    lines = [f"* {d} {mode} sweep", *lib, f".temp {temp}", ".options reltol=1e-6 abstol=1e-15 vntol=1e-8"]
    if ng:
        lines.append(f".param k={step}")
    else:
        lines += (
            [".step param idx list 1 2 3 4 5 6", ".param k={ceil(idx/2)}"]
            if mode == "dc"
            else [".step param k list 1 2 3"]
        )
    vd = sign * vdd
    if mode == "dc":
        length = f"{{{lmin}u+(k-1)*0.5u}}"
        width = f"{{{wmin}u+(k-1)*1u}}"
        lines += [
            "VG g 0 0",
            "VD d 0 0",
            f"VB b 0 {{(k-1)*{-sign*0.1}}}",
            f"X1 d g 0 b {d} l={length} w={width}",
            f".dc VG 0 {vd} {vd/100:g} VD {sign*.05} {vd} {sign*(vdd-.05):g}",
        ]
    else:
        lines += [f"VG g 0 DC {{{vd}*(0.4+k*0.15)}} AC 1", f"VD d 0 {vd}", f"X1 d g 0 0 {d} l=1u w=1u"]
        if mode == "ac":
            lines += [".ac dec 10 1Meg 100G"]
        else:
            lines += ["Hout out 0 VD 1", ".noise V(out) VG dec 5 10 1G"]
    if mode == "dc" and not ng:
        lines[lines.index("VD d 0 0")] = f"VD d 0 {{if(idx==2*k,{vd},{sign*.05})}}"
        if refine:
            lines[4] = f".param idx={refine}"
        lines[-1] = f".dc VG 0 {vd} {vd/(1000 if refine else 100):g}"
    return "\n".join([*lines, ".end", ""])


def run(d, mode, corner, temp, engine):
    for k in ([1, 2, 3] if engine == "ng" else [None]):
        name = f"{d}_{mode}_{corner}_{temp}_{k or 'all'}"
        runner = run_ngspice if k else run_ltspice
        folder = "ng" if k else LT_OUTPUT[mode]
        try:
            r = runner(deck(d, mode, corner, temp, k), FOLDER / folder, name, timeout=1200)
        except TimeoutExpired:
            if mode != "dc" or k:
                raise
            r = read_raw((FOLDER / folder / f"{name}.raw").read_bytes())
            if len(r["i(vd)"]) >= 606:
                raise
        key = "i(vd)" if mode != "noise" else ("v(onoise_spectrum)" if k else "v(onoise)")
        a = r[key]
        print(name, len(a), np.isfinite(a).sum(), abs(a[0]), abs(a[-1]), flush=True)
        if mode == "dc" and not k:
            for idx in failed_curves(r):
                print("Repeating curve", idx, "at 10x resolution", flush=True)
                run_ltspice(
                    deck(d, mode, corner, temp, refine=idx),
                    FOLDER / "refined",
                    f"{d}_{mode}_{corner}_{temp}_{idx}",
                    timeout=1200,
                )
        elif not np.isfinite(a).all():
            raise ValueError(f"Invalid sweep {name}")


def failed_curves(plot):
    current = plot["i(vd)"]
    if len(current) > 606 or len(current) % 101:
        raise ValueError("Expected complete 101-point gate ramps")
    for idx in range(6):
        part = slice(101 * idx, 101 * (idx + 1))
        if (not len(current[part]) or not np.isfinite(current[part]).all()
                or not np.allclose(plot["v(g)"][part], plot["v(vg)"][part], rtol=1e-6, atol=1e-9)):
            yield idx + 1


def score(d, mode, folder, corner="tt", temp=27, retries=None):
    prefix = f"{d}_{mode}_{corner}_{temp}_"

    def load(path, step):
        return read_raw((FOLDER / path / f"{prefix}{step}.raw").read_bytes())

    ng = [load("ng", k) for k in (1, 2, 3)]
    lt = load(folder, "all")
    size = {"dc": 606, "ac": 153, "noise": 123}[mode]

    def pair(key, alt=None):
        a = np.concatenate([r[key] for r in ng])
        b = lt[alt or key]
        if a.shape != (size,) or b.shape != a.shape or not np.isfinite([a, b]).all():
            raise ValueError(f"{prefix}{key} incomplete or nonfinite sweep")
        return a, b

    def relative(a, b):
        return float(100 * np.max(abs(b / a - 1)))

    if mode == "dc":
        # Retain the failed raw file. Only replace a complete curve after
        # verifying the denser run, then check every original bias below.
        for idx in list(failed_curves(lt)):
            original = lt["i(vd)"][101*(idx-1):101*idx]
            reason = "a timeout" if not len(original) else (
                "nonfinite currents" if not np.isfinite(original).all() else "incorrect terminal bias"
            )
            fine = load("refined", idx)
            np.testing.assert_allclose(fine["v(g)"], fine["v(vg)"], rtol=1e-6, atol=1e-9)
            for key in ("v(d)", "v(b)"):
                np.testing.assert_allclose(fine[key], fine[key][0], rtol=1e-6, atol=1e-9)
            for key in ("v(g)", "v(d)", "v(b)", "i(vd)"):
                if len(fine[key]) != 1001 or not np.isfinite(fine[key]).all():
                    raise ValueError(f"Invalid refined {d} curve {idx}")
                lt[key] = np.concatenate((lt[key][:101*(idx-1)], fine[key][::10], lt[key][101*idx:]))
            if retries is not None:
                retries.append(
                    f"- {d} curve {idx} was repeated with 1001 gate points after {reason}. Every tenth point was compared."
                )
        for key in ("v(g)", "v(d)", "v(b)"):
            np.testing.assert_allclose(*pair(key), rtol=1e-6, atol=1e-9)
        a, b = (x.reshape(6, 101) for x in pair("i(vd)"))
        peak = np.max(abs(a), axis=1, keepdims=True)
        on = abs(a) >= 0.05 * peak
        return dict(dc_fs=float(100 * np.max(abs(b - a) / peak)), dc_on=relative(a[on], b[on]))
    f, g = pair("frequency")
    np.testing.assert_allclose(f, g, rtol=1e-6)
    if mode == "ac":
        a, b = pair("i(vg)")
        return dict(
            ydg=relative(*pair("i(vd)")),
            cgg=relative(-a.imag / (2 * np.pi * f.real), -b.imag / (2 * np.pi * g.real)),
        )
    return dict(noise=relative(*map(abs, pair("v(onoise_spectrum)", "v(onoise)"))))


def report():
    rows = {}
    retries = []
    for d in DEVICES:
        rows[d] = {}
        for mode in ("dc", "ac", "noise"):
            rows[d].update(score(d, mode, LT_OUTPUT[mode], retries=retries))
        print(d, rows[d])
    data = json.dumps(rows, indent=2, allow_nan=False)
    write(FOLDER / "summary.json", [data])
    write(
        FOLDER / "report.md",
        [
            "# Direct LTspice MOS sweeps against ngspice PSP",
            "",
            "TT at 27 C. Each cell gives the maximum error in percent.",
            "",
            "| Device | DC full scale | DC on | Ydg | Cgg | Drain noise density |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
            *[f"| {d} | " + " | ".join(f"{x:.5g}" for x in r.values()) + " |" for d, r in rows.items()],
            "",
            "Each device has six 101-point gate sweeps from zero to the supply at 50 mV and full drain bias (magnitudes).",
            "Lengths increase from minimum by 0, 0.5 and 1 um, widths by 0, 1 and 2 um, and reverse body bias by 0, 0.1 and 0.2 V together.",
            "Full scale uses the peak on each curve. On-current error is relative above 5% of that peak.",
            "AC and noise use L = W = 1 um, bulk tied to source, full drain bias and 55%, 70% and 85% gate bias.",
            "AC compares complex drain response and Cgg from Im(Ygg)/(2 pi f) at 51 frequencies from 1 MHz to 100 GHz.",
            "Noise compares drain current amplitude spectral density at 41 frequencies from 10 Hz to 1 GHz.",
            "",
            *retries,
        ],
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("ng", "lt", "report", "both"), default="both", nargs="?")
    args = parser.parse_args()
    for engine in ("ng", "lt"):
        if args.engine in ("both", engine):
            for mode in ("dc", "ac", "noise"):
                for d in DEVICES:
                    run(d, mode, "tt", 27, engine)
    if args.engine in ("report", "both"):
        report()
