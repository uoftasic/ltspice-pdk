"""Extract logic MOS drive and charge targets from IHP's original PSP cards."""

import json
import numpy as np
from scipy.optimize import least_squares

from common import CORNERS, MOS_SECTION, OUT, PDK, ROOT, sha256
from sim import ng_lib, run_ngspice

SOURCE = PDK / "sg13g2_stdcell.spice"
FIT = ROOT / "tools/fits/logic.json"
VD = OUT / "validation/stdcells"
GEOS = sorted({" ".join(l.split()[5:]) for l in SOURCE.read_text().splitlines() if "sg13_lv_" in l})


def measure(corner, mode):
    lines = [
        "* IHP logic device characterization",
        *ng_lib({"cornerMOSlv.lib": MOS_SECTION[corner]}),
        ".temp 27",
        ".options reltol=1e-6 abstol=1e-15",
        "VG g 0 0.75 AC 1",
        "VD d 0 0.75",
    ]
    for i, geo in enumerate(GEOS):
        sign = 1 if "nmos" in geo else -1
        lines += [f"EG{i} g{i} 0 g 0 {sign}", f"ED{i} d{i} 0 d 0 {sign}", f"X{i} d{i} g{i} 0 0 {geo}"]
    lines += [
        ".save all",
        ".dc VG 0.3 1.5 0.1 VD 0.15 1.5 0.45" if mode == "dc" else ".ac lin 1 1Meg 1Meg",
        ".end",
    ]
    if mode == "drain":
        lines[4:6] = ["VG g 0 0.75", "VD d 0 0.75 AC 1"]
    return run_ngspice("\n".join(lines) + "\n", VD / "characterize", corner + "_" + mode)


def fit(ng, i):
    vg, vd = ng["v(g)"], ng["v(d)"]
    target = abs(ng[f"i(ed{i})"])
    scale = target.max()
    if len(target) != 52 or not np.isfinite(target).all() or scale <= 0:
        raise ValueError("Bad PSP characterization")

    # Level 1 with equal source and drain resistance. Solve the implicit
    # voltage drop for each bias using Newton with the analytic slope.
    def residual(params):
        vt, beta, lam, rs = params
        cur = np.zeros_like(vd)
        for _ in range(10):
            g = np.maximum(vg - vt - rs * cur, 0)
            d = vd - 2 * rs * cur
            x = np.minimum(g, d)
            base = beta * x * (g - 0.5 * x)
            slope = beta * (2 * g - x)
            cur += (base * (1 + lam * d) - cur) / (1 + rs * (slope * (1 + lam * d) + 2 * lam * base))
        return (cur - target / scale) / (0.06 + target / scale)

    vt, beta, lam, rs = least_squares(
        residual, [0.4, 3, 0.1, 0.15], bounds=([0.15, 0.1, 0, 0], [0.8, 50, 0.6, 0.55])
    ).x
    return [vt, beta * scale, lam, rs / scale]


def main():
    data = {"source": sha256(SOURCE), "corners": {}}
    for c in CORNERS:
        dc, g, d = (measure(c, mode) for mode in ("dc", "gate", "drain"))
        cards = {}
        for i, geo in enumerate(GEOS):

            def cap(a, port):
                return abs(a[f"i(e{port}{i})"][0].imag) / (2 * np.pi * 1e6)

            cgg, cgd, cdd = cap(g, "g"), cap(d, "g"), cap(d, "d")
            if not (cgg > cgd > 0 and cdd > cgd):
                raise ValueError((geo, cgg, cgd, cdd))
            cards[geo] = [float(f"{v:.9g}") for v in (*fit(dc, i), cgg - cgd, cgd, cdd - cgd)]
        print(c, len(cards), next(iter(cards.values())), flush=True)
        data["corners"][c] = cards
    FIT.write_text(json.dumps(data, indent=1, allow_nan=False) + "\n", newline="\n")


if __name__ == "__main__":
    main()
