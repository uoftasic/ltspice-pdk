"""Score saved dynamic test runs. Require complete sweeps from both simulators."""
import json

import numpy as np

from validate_mos_dynamic import DEVICES, PINS, ROOT, simulate
from common import write


def sweep(raw, axis, start, end):
    x = raw[axis].real
    if (len(x) < 2 or not np.all(np.diff(x) > 0)
            or not np.allclose(x[[0, -1]], [start, end], atol=1e-16, rtol=1e-6)):
        raise ValueError(f"Incomplete {axis} sweep: {x[[0,-1]]}")
    return x


def admittance(raw):
    f = sweep(raw, "frequency", 1e6, 1e11)
    y = -np.array([[raw[f"i(v{i}{j})"] for j in PINS] for i in PINS])
    if not np.isfinite(y).all():
        raise ValueError("Invalid AC solution")
    c = y[:, :, 0].imag / (2 * np.pi * f[0]) * 1e15
    gain = np.abs(y[0, 1] / y[1, 1])
    crossings = np.flatnonzero((gain[:-1] >= 1) & (gain[1:] < 1))
    ft = None
    if len(crossings):
        i = crossings[0]
        ft = float(np.exp(np.interp(0, np.log(gain[i:i+2][::-1]), np.log(f[i:i+2][::-1]))) / 1e9)
    return f, y, c, ft


def score(device):
    def pair(mode):
        return [simulate(device, mode, e, reuse=True) for e in ("ng", "lt")]

    (f, y, c, ft), (fl, yl, cl, ftl) = map(admittance, pair("ac"))
    np.testing.assert_allclose(fl, f, rtol=1e-6)
    # Ignore relative ratios on effectively zero couplings, retain absolute errors everywhere.
    rel = 100 * np.abs(cl - c) / np.maximum(np.abs(c), 0.01)
    yerr = np.abs(yl[:2, :2] - y[:2, :2]) / np.maximum(np.abs(y[:2, :2]), 1e-15)
    ac = dict(c_ng_ff=c.tolist(), c_lt_ff=cl.tolist(), delta_ff=(cl-c).tolist(),
              gm_ms=[float(1e3*a[0, 1, 0].real) for a in (y, yl)],
              gds_us=[float(1e6*a[0, 0, 0].real) for a in (y, yl)],
              max_kcl_s=[float(np.abs(a.sum(axis=0)).max()) for a in (y, yl)],
              ft_ng_ghz=ft, ft_lt_ghz=ftl, max_delta_ff=float(np.max(np.abs(cl-c))),
              max_rel_pct=float(rel[np.abs(c) >= 0.01].max()),
              max_two_port_pct={str(int(hz)): float(100*yerr[:, :, f <= hz*1.00001].max())
                                for hz in (1e6, 1e9, 1e10, 1e11)})
    ref, test = pair("tran")
    t = np.linspace(0, 8e-9, 801)
    tr = {}
    for pin in ("d", "g"):
        a, b = [np.interp(t, sweep(raw, "time", 0, 8e-9), -raw[f"i(v{pin})"]) for raw in (ref, test)]
        if not np.isfinite([a,b]).all() or not np.max(np.abs(a)):
            raise ValueError("Invalid transient")
        tr[pin] = dict(peak_ng_a=float(np.max(abs(a))), peak_lt_a=float(np.max(abs(b))),
                       max_fs_pct=float(100*np.max(abs(a-b))/np.max(abs(a))))
        # Exclude the four ideal pulse corners for a second, less step-sensitive metric.
        interior = np.min(abs(t[:, None] - np.array([1, 3, 5, 7])*1e-9), axis=1) > 25e-12
        tr[pin]["interior_fs_pct"] = float(100*np.max(abs(a-b)[interior])/np.max(abs(a)))
    ref, test = pair("noise")
    freq = sweep(ref, "frequency", 10, 1e9)
    np.testing.assert_allclose(sweep(test, "frequency", 10, 1e9), freq, rtol=1e-6)
    noise = {}
    for label, arr in [("ng", ref["v(onoise_spectrum)"]), ("lt", test["v(onoise)"])]:
        if not np.isfinite(arr).all():
            raise ValueError("Invalid noise spectrum")
        noise[label] = {str(int(hz)): float(abs(arr[np.argmin(abs(freq-hz))])) for hz in (10, 1e3, 1e6, 1e9)}
    return dict(ac=ac, transient=tr, noise_a_per_sqrt_hz=noise)


def report(data):
    lines = [
        "# SG13G2 quasi-static MOSFETs compared with ngspice PSP",
        "",
        "LTspice 24.1.9 and ngspice OSDI, TT at 27 C. One finger, L = W = 1 um,",
        "source and bulk grounded. LV uses 1.5 V and HV uses 3.3 V, with negative",
        "biases for pMOS. AC and noise use full drain bias and 75% gate bias.",
        "These checks cover one operating point per device. They do not qualify RF use.",
        "",
        "## Terminal capacitance at 1 MHz",
        "",
        "Each terminal was driven in turn. Cij = Im(Yij)/(2 pi f), with current",
        "positive into the device. The signed entries include internal resistance effects.",
        "The table shows absolute error in fF and relative error for entries of at least",
        "0.01 fF in magnitude. All signed entries are in the matrices below.",
        "",
        "| Device | Max fF error | Max % | Cgg % | Cgs % | Cgd % | Cdd % | Csb % |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for device, row in data.items():
        a = row["ac"]
        pct = 100 * np.abs(np.array(a["delta_ff"]) / a["c_ng_ff"])
        lines.append(f"| {device} | {a['max_delta_ff']:.5g} | {a['max_rel_pct']:.4g} | "
                     + " | ".join(f"{pct[i,j]:.4g}" for i, j in [(1,1),(1,2),(1,0),(0,0),(2,3)]) + " |")
    lines += ["", "## Frequency response", "",
              "Unity short-circuit current gain uses the first downward crossing of |Ydg/Ygg| = 1",
              "with interpolation on log axes. The last columns show the worst relative complex",
              "error across the four common-source D/G admittances from 1 MHz through each limit.",
              "Spreading resistances and non-quasi-static effects are absent from the LTspice model.",
              "No maximum oscillation frequency is claimed.", "",
              "| Device | ng fT GHz | LT fT GHz | 1 MHz % | 1 GHz % | 10 GHz % | 100 GHz % |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for device, row in data.items():
        a = row["ac"]
        lines.append(f"| {device} | {a['ft_ng_ghz']:.6g} | {a['ft_lt_ghz']:.6g} | "
                     + " | ".join(f"{v:.4g}" for v in a["max_two_port_pct"].values()) + " |")
    lines += ["", "## Gate pulse", "",
              "Full-swing gate pulse with 2 ns edges and a 2 ns plateau, fixed drain bias.",
              "Maximum current error as a percentage of each reference peak on a 10 ps grid.",
              "Interior values exclude samples within 25 ps of slope changes. The full columns",
              "include these points, where the ideal input creates displacement current steps.", "",
              "| Device | Drain full % | Drain interior % | Gate full % | Gate interior % |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for device, row in data.items():
        tr = row["transient"]
        lines.append(f"| {device} | " + " | ".join(f"{tr[pin][key]:.5g}" for pin in "dg"
                     for key in ("max_fs_pct", "interior_fs_pct")) + " |")
    lines += ["", "## Drain noise", "",
              "An ideal 1 ohm transresistance converts drain current to voltage for noise analysis.",
              "Spectral amplitudes below are in pA per square root Hz. The behavioral model has",
              "no channel thermal or flicker noise sources. Do not use it for noise predictions.", "",
              "| Device | ng 10 Hz | LT 10 Hz | ng 1 GHz | LT 1 GHz |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for device, row in data.items():
        n = row["noise_a_per_sqrt_hz"]
        lines.append(f"| {device} | " + " | ".join(f"{1e12*n[e][hz]:.5g}"
                     for hz in ("10", "1000000000") for e in ("ng","lt")) + " |")
    lines += ["", "## Signed matrices in fF", "",
              "Rows are current terminals and columns are driven terminals. Each cell is ngspice / LTspice.",
              "See [machine-readable results](results.json) for full precision, gm, gds and current balance."]
    for device, row in data.items():
        a = row["ac"]
        lines += ["", "### " + device, "", "| | D | G | S | B |", "| --- | ---: | ---: | ---: | ---: |"]
        for i, pin in enumerate("DGSB"):
            lines.append(f"| {pin} | " + " | ".join(
                f"{a['c_ng_ff'][i][j]:.6f} / {a['c_lt_ff'][i][j]:.6f}" for j in range(4)) + " |")
    write(ROOT / "report.md", lines)


if __name__ == "__main__":
    data = {d: score(d) for d in DEVICES}
    write(ROOT / "results.json", [json.dumps(data, indent=2, allow_nan=False)])
    report(data)
