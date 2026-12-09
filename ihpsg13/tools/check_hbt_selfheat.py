"""Check a voltage-shift thermal wrapper before adding it to the public library."""
from __future__ import annotations

import json
import sys

import numpy as np

from common import OUT, PDK_COMMIT
from hbt_crosscheck import card
from sim import ng_lib, read_raw, run_ltspice, run_ngspice

VD = OUT / "validation" / "hbt_selfheat"
DEVICES = (("npn13G2", 1), ("npn13G2", 10), ("npn13G2l", 1), ("npn13G2v", 1))
CASES = ((27, 1.0), (27, 1.6), (125, 1.6))


def deck(device, nx, temperature, vce, *, candidate, current_drive=False):
    lines = ["* SG13G2 HBT self-heating check", f".temp {temperature}", ".options reltol=1e-6 abstol=1e-14",
             f"VC c 0 {vce}"]
    if current_drive:
        lines += ["IS 0 b 0", f".dc IS {1e-6 * nx:.8g} {30e-6 * nx:.8g} {nx * 0.5e-6:.8g}"]
    else:
        lines += ["VB b 0 0.65", ".dc VB 0.65 0.88 0.001"]
    if candidate:
        model = OUT / "ihp_sg13g2.lib"
        p = card(device, nx, temperature, selft=1)
        lines += [f'.lib "{model.as_posix()}" tt', "VCS c ci 0", "VBS bi bx 0",
                  f"XQ ci bx 0 0 {device} Nx={nx}", f"RT dt 0 {p['rth']:.10g}", f"CT dt 0 {p['cth']:.10g}",
                  "BPOWER 0 dt I={max(V(c)*I(VCS)+V(b)*I(VBS),0)}",
                  ".param tk={temp+273.15}",
                  f"BTHERM bi b V={{({p['ea']:.10g}-V(b))*V(dt)/(tk+V(dt))"
                  f"+({p['nf'] * p['xis'] * 8.617333262e-5:.10g})*tk*log(1+V(dt)/tk)}}"]
    else:
        lines += [*ng_lib({"cornerHBT.lib": "hbt_typ"}), f"XQ c b 0 0 {device} Nx={nx} selft=1 mm_ok=0"]
    lines += [".end", ""]
    return "\n".join(lines)


def main(rescore=False):
    rows = []
    unscored = {}
    for device, nx in DEVICES:
        for temp, vce in CASES:
            for current_drive in (False, True):
                tag = f"{device}_nx{nx}_T{temp}_V{vce:g}_{'i' if current_drive else 'v'}"
                if rescore:
                    paths = [VD / side / f"{tag}.raw" for side in ("lt", "ng")]
                    if not all(path.exists() for path in paths):
                        unscored[tag] = "No paired simulation results"
                        continue
                    lt, ng = (read_raw(path.read_bytes()) for path in paths)
                else:
                    lt = run_ltspice(deck(device, nx, temp, vce, candidate=True, current_drive=current_drive), VD / "lt", tag)
                    try:
                        ng = run_ngspice(deck(device, nx, temp, vce, candidate=False, current_drive=current_drive), VD / "ng", tag)
                    except RuntimeError as error:
                        unscored[tag] = str(error).splitlines()[0]
                        continue
                if len(lt["i(vc)"]) != len(ng["i(vc)"]):
                    unscored[tag] = "Sweep grids have different lengths"
                    continue
                iref = -ng["i(vc)"]
                ilt = -lt["i(vc)"]
                sel = (iref > 1e-6 * nx) & (iref < 3e-3 * nx)
                if not sel.any():
                    raise ValueError(f"No points in the HBT model's current window for {tag}")
                if current_drive:
                    lo, hi = max(iref.min(), ilt.min(), 1e-6 * nx), min(iref.max(), ilt.max(), 3e-3 * nx)
                    volt = [np.interp(np.geomspace(lo, hi, 30), np.sort(i), raw["v(b)"][np.argsort(i)])
                            for i, raw in ((iref, ng), (ilt, lt))]
                    metric, error = "vbe_error_v", float(np.max(np.abs(volt[0] - volt[1])))
                else:
                    metric, error = "ic_error_relative", float(np.max(np.abs(ilt[sel] / iref[sel] - 1)))
                rows.append({"case": tag, "metric": metric, "error": error})
                print(f"{tag}: {metric}={error:.4g}", flush=True)
    limits = {"ic_error_relative": 0.03, "vbe_error_v": 5e-4}
    worst = {name: max(row["error"] for row in rows if row["metric"] == name)
             for name in limits if any(row["metric"] == name for row in rows)}
    (VD / "summary.json").write_text(json.dumps({"pdk_commit": PDK_COMMIT, "limits": limits, "worst": worst,
                                                "unscored": unscored, "rows": rows},
                                               indent=2, allow_nan=False) + "\n", encoding="ascii")
    print("limits:", limits, "worst:", worst, flush=True)


if __name__ == "__main__":
    main(rescore="--rescore" in sys.argv[1:])
