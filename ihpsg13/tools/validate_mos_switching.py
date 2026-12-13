"""Loaded inverter switching, complementary to the terminal pulse test."""
import numpy as np

from build_psp import LIB
from common import OUT, write
from sim import ng_lib, run_ltspice, run_ngspice
from validate_mos_dynamic import ROOT


def run(engine):
    ng = engine == "ng"
    model = ng_lib({"cornerMOSlv.lib": "mos_tt"})[0] if ng else f'.lib "{LIB}" tt'
    lines = (OUT / "examples" / "mos_qs_switching.cir").read_text().splitlines()
    lines = [model if line.startswith(".lib ") else line for line in lines
             if not line.startswith(".options threads=") and not (ng and line == ".options plotwinsize=0")]
    simulate = run_ngspice if ng else run_ltspice
    raw = simulate("\n".join(lines) + "\n", ROOT / engine, "switch", timeout=400)
    t, out = raw["time"], raw["v(out)"]
    if not np.isfinite(out).all() or t[-1] < 8.999e-9 or not np.all(np.diff(t) > 0):
        raise ValueError(f"{engine}: incomplete or non-finite output")
    edges = np.flatnonzero(np.diff(out > 0.75))
    if len(edges) != 2 or out[0] < 1.4 or out[-1] < 1.4:
        raise ValueError(f"{engine}: expected one falling and one rising edge")
    crossing = [t[i] + (t[i+1]-t[i])*(0.75-out[i])/(out[i+1]-out[i]) for i in edges]
    delay = (np.array(crossing) - [2e-9, 6e-9]) * 1e12
    print(engine, delay, flush=True)
    return t, out, delay


if __name__ == "__main__":
    a, b, ref = run("ng")
    x, y, lt = run("lt")
    grid = np.linspace(0, 9e-9, 901)
    delta = np.max(abs(np.interp(grid, a, b) - np.interp(grid, x, y)))
    write(ROOT / "inverter.md", [
        "# LV inverter switching",
        "",
        "TT, 27 C, 1.5 V, 50 fF and 1 Gohm load. Both lengths are 0.13 um.",
        "Widths are 1 um (n) and 2 um (p). Both input edges take 2 ns.",
        "Delay uses the 0.75 V input and output crossings.",
        "",
        "| Output edge | ngspice (ps) | LTspice (ps) | Difference (ps) |",
        "| --- | ---: | ---: | ---: |",
        *[f"| {edge} | {r:.3f} | {l:.3f} | {l-r:+.3f} |" for edge, r, l in zip(("Fall", "Rise"), ref, lt)],
        "",
        f"Maximum output mismatch on a 10 ps grid was {delta*1000:.3f} mV.",
    ])
