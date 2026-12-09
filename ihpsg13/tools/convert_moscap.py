"""Write an LTspice MOS capacitor candidate after it passes the PSP fit checks."""
from __future__ import annotations

import itertools

import numpy as np

from common import OUT, PDK_COMMIT, ROOT, header, write
from fit_moscap import DEGREES, VD, charge_spline, leakage_spline

RELEASE_FIT = ROOT / "tools" / "fits" / "moscap.npz"


def wrapped(first, tokens, last):
    lines = [first]
    for token in tokens:
        if len(lines[-1]) + len(token) > 115:
            lines.append("+ ")
        lines[-1] += token
    lines[-1] += last
    return lines


def spline_functions(name, voltage, basis, weight, charge):
    # Resolve the geometry-weighted coefficients once during elaboration.
    # The Horner evaluation then uses one lookup per polynomial coefficient.
    interpolate = charge_spline if charge else leakage_spline
    splines = [interpolate(voltage, values) for values in basis]
    knots = splines[0].x
    coefficients = np.array([spline.c for spline in splines])
    lines = []
    names = []
    for i, degree in enumerate(range(coefficients.shape[1] - 1, -1, -1)):
        table = f"{name}_{degree}"
        names.append(table)
        parameters = []
        for span, weights in enumerate(coefficients[:, i, :].T):
            parameter = f"{table}c{span}"
            terms = [f"{coefficient:+.12g}*{weight}{j}" for j, coefficient in enumerate(weights)
                     if abs(coefficient) > 1e-13]
            if not terms:
                parameters.append("0")
                continue
            parameters.append(parameter)
            lines += wrapped(f".param {parameter}={{0", terms, "}")
        tokens = [f"{index},{parameter}," for index, parameter in enumerate(parameters[:-1])]
        lines += wrapped(f".func {table}(i) {{table(i,", tokens, f"{len(parameters) - 1},{parameters[-1]})}}")
    horner = f"{names[0]}(i)"
    for coefficient in names[1:]:
        horner = f"{coefficient}(i)+x*({horner})"
    lines.append(f".func {name}(i,x) {{{horner}}}")
    index = [f"{v:.12g},{i}," for i, v in enumerate(knots[:-1])]
    origin = [f"{i},{v:.12g}," for i, v in enumerate(knots[:-2])]
    lines += wrapped(f".func {name}_index(v) {{table(v,", index, f"{knots[-1]:.12g},{len(knots) - 1})}}")
    lines += wrapped(f".func {name}_origin(i) {{table(i,", origin, f"{len(knots) - 2},{knots[-2]:.12g})}}")
    lines += [f".func {name}_clip(v) {{limit(v,{knots[0]:g},{knots[-1]:g})}}",
              f".func {name}_i(v) {{min(floor({name}_index(v)),{len(knots) - 2})}}",
              f".func {name}_x(v) {{{name}_clip(v)-{name}_origin({name}_i(v))}}",
              f".func {name}sum(v) {{{name}({name}_i(v),{name}_x(v))}}"]
    return lines


def fit_weights(name, coefficients):
    exponents = list(itertools.product(*(range(degree + 1) for degree in DEGREES)))
    result = []
    for index in range(coefficients.shape[-1]):
        terms = []
        for layout in range(2):
            terms.append([f"{weight:+.10g}*ct{i}*cl{j}*cw{k}"
                          for (i, j, k), weight in zip(exponents, coefficients[layout, :, index], strict=True)
                          if abs(weight) > 1e-9] or ["0"])
        result += wrapped(f".param {name}{index}={{if(pre_layout<0.5,", terms[0] + [","] + terms[1], ")}")
    return result


def convert(device, data):
    prefix = "mc_n" if device.endswith("_n") else "mc_p"
    c = data[f"{device}_c_basis"]
    g = data[f"{device}_g_basis"]
    body = ["", f".subckt {device} g b l=1u w=1u m=1 pre_layout=1 ng=1 rfmode=0 mm_ok=1",
            ".param areaum={l*w*1e12}", ".param ct0=1 cl0=1 cw0=1",
            ".param ct1={limit((temp+40)/82.5-1,-1,1)}",
            ".param cl1={limit(2*log(l/1u)/log(30)-1,-1,1)}",
            ".param cw1={limit(2*log(w/1u)/log(30)-1,-1,1)}"]
    for axis, degree in zip("tlw", DEGREES, strict=True):
        for i in range(2, degree + 1):
            body.append(f".param c{axis}{i}={{2*c{axis}1*c{axis}{i - 1}-c{axis}{i - 2}}}")
    body += fit_weights("capw", data[f"{device}_c_coefficients"])
    body += fit_weights("gleakw", data[f"{device}_g_coefficients"])
    body += fit_weights("vshift", data[f"{device}_c_centers"][..., None])
    for label, basis, axis, is_charge, weight in (("q", c, data["c_axis"], True, "capw"),
                                                  ("g", g, data["voltage"], False, "gleakw")):
        name = f"{prefix}_{label}"
        body += spline_functions(name, axis, basis, weight, is_charge)
    for suffix, endpoint in (("lo", 0), ("hi", -1)):
        terms = [f"{value:+.12g}*capw{i}" for i, value in enumerate(c[:, endpoint])]
        body += wrapped(f".param cap_{suffix}={{0", terms, "}")
    lo, hi = data["c_axis"][[0, -1]]
    body += ["BVSHIFT vgshift 0 V={V(g,b)-vshift0}",
             f"BQ q 0 V={{areaum*({prefix}_qsum(V(vgshift))+cap_lo*min(V(vgshift)-({lo:g}),0)"
             f"+cap_hi*max(V(vgshift)-({hi:g}),0))}}",
             "CQ q qc 1f", "VQ qc 0 0", "FQ g b VQ {m}",
             f"BLEAK g b I={{m*areaum*V(g,b)*exp({prefix}_gsum(V(g,b)))}}", f".ends {device}"]
    return body


def render(data, candidate):
    devices = data["accepted"]
    if str(data["pdk_commit"]) != PDK_COMMIT or not len(devices):
        raise ValueError("The fitted MOS capacitor data must pass the reference checks for this PDK revision")
    usage = "Candidate for simulator validation." if candidate else "Section typ selects the PDK's typical MOSCAP corner."
    lines = header("IHP SG13G2 typical MOS capacitor fit", "fit",
                   [usage + " Fits quasi-static charge and DC gate leakage.",
                    "Fitted window: +/-1.5 V, 1-30 um L/W, -40 to 125 C, ng=1 and rfmode=0."])
    if not candidate:
        lines += [".lib typ"]
    for device in devices:
        lines += convert(device, data)
    if not candidate:
        lines += ["", ".endl typ"]
    return lines


def build(log):
    with np.load(RELEASE_FIT) as data:
        lines = render(data, candidate=False)
    log.add("MOS capacitors", "`sg13_moscap_n` and `sg13_moscap_p` use charge and gate-leakage fits to the typical "
            "PSP reference. The independent `typ` library does not vary with the active or R/C corner.")
    return write(OUT / "ihp_sg13g2_moscaps.lib", lines)


def main():
    with np.load(VD / "candidate.npz") as data:
        print(write(VD / "moscap_candidate.lib", render(data, candidate=True)))


if __name__ == "__main__":
    main()
