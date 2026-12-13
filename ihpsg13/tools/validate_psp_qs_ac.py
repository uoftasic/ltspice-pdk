"""Check the QS charge stamp against the compiler's numerical gate derivative."""
import numpy as np

from build_psp import LIB
from common import OUT, write
from psp_target import PSP
from reference_mos import DEVICES
from sim import run_ltspice

FOLDER = OUT / "validation" / "mos" / "qs"


def check(device):
    sign, supply, _, _ = DEVICES[device]
    deck = f"""* PSP QS AC gate excitation
.lib "{LIB}" tt
VG g 0 {sign*supply*0.75} AC 1
VD d 0 {sign*supply}
X1 d g 0 0 {device} l=1u w=1u
.temp 27
.ac lin 1 1Meg 1Meg
.end
"""
    raw = run_ltspice(deck, FOLDER, device + "_ac")
    omega = 2 * np.pi * 1e6
    measured = -raw["i(vg)"][0].imag / omega
    # cmatrix differentiates signed charge with respect to polarity-normalized
    # gate bias. The LTspice AC excitation is in physical volts.
    expected = sign * PSP(device).cmatrix(1e-6, 1e-6, 1, 27, supply, supply * 0.75, 0)[1, 1]
    error = abs(measured / expected - 1) * 100
    print(device, measured, expected, error, flush=True)
    return device, measured * 1e15, expected * 1e15, error


if __name__ == "__main__":
    rows = [check(d) for d in DEVICES]
    write(FOLDER / "ac.md", [
        "# Gate capacitance spot check",
        "",
        "TT, 27 C, 1 um square, bulk tied to source, |Vds| = supply, |Vgs| = 0.75 supply.",
        "LTspice gate susceptance at 1 MHz compared with a central difference of",
        "the same compiled PSP terminal charge (100 uV step). This checks the LTspice",
        "charge implementation only. An independent OSDI comparison is still needed.",
        "",
        "| Device | LTspice Cgg (fF) | Compiler Cgg (fF) | Error (%) |",
        "| --- | ---: | ---: | ---: |",
        *["| %s | %.8g | %.8g | %.6g |" % row for row in rows],
    ])
    if any(not np.isfinite(row[-1]) or row[-1] > 5 for row in rows):
        raise SystemExit("Gate capacitance screen failed")
