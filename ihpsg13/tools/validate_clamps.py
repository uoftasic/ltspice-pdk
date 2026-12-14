"""Compare both fixed IHP MOS clamps at safe small-signal and DC bias."""

from build_mos import LIB
from common import OUT, write
from sim import ng_lib, run_ngspice, run_ltspice
import numpy as np

FOLDER = OUT / "validation" / "mos" / "clamps"


def test(lib=LIB):
    rows = []
    for mode in ("dc", "ac"):

        def run(ng):
            header = ng_lib({"cornerMOSlv.lib": "mos_tt"}) if ng else [f'.lib "{lib}" tt']
            lines = [
                "* SG13 MOS clamp comparison",
                *header,
                ".temp 27",
                ".options reltol=1e-6 abstol=1e-16 vntol=1e-8",
            ]
            for n in (2, 4):
                lines += [f"V{n} d{n} 0 DC 1 AC 1", f"X{n} d{n} 0 nmoscl_{n}"]
            lines += [".dc V2 0 1.5 0.015" if mode == "dc" else ".ac dec 5 1Meg 10G", ".end", ""]
            if mode == "dc":
                lines[lines.index("V4 d4 0 DC 1 AC 1")] = "E4 d4 0 d2 0 1"
                lines[lines.index("X4 d4 0 nmoscl_4")] = "V4 d4 sense 0\nX4 sense 0 nmoscl_4"
            return (run_ngspice if ng else run_ltspice)(
                "\n".join(lines), FOLDER / ("ng" if ng else "lt"), mode
            )

        ng = run(True)
        lt = run(False)
        axis = "v(d2)" if mode == "dc" else "frequency"
        np.testing.assert_allclose(ng[axis], lt[axis], rtol=1e-6, atol=1e-10)
        for n in (2, 4):
            a, b = ng[f"i(v{n})"], lt[f"i(v{n})"]
            if not np.isfinite([a, b]).all() or not np.max(abs(a)):
                raise ValueError("Invalid clamp sweep")
            error = (
                100 * np.max(abs(a - b)) / np.max(abs(a)) if mode == "dc" else 100 * np.max(abs(b / a - 1))
            )
            rows.append(f"| nmoscl_{n} | {mode} | {len(a)} | {np.max(abs(a)):.6g} | {error:.6g} |")
            print(rows[-1], flush=True)
    write(
        FOLDER / "report.md",
        [
            "# IHP MOS clamps vs ngspice PSP",
            "",
            "TT, 27 C. DC current from 0 to 1.5 V, maximum error relative to peak current.",
            "AC admittance at 1 V from 1 MHz to 10 GHz, maximum relative complex error.",
            "These checks do not validate breakdown or ESD pulse behavior.",
            "",
            "| Device | Sweep | Points | Reference peak (A or S) | Error (%) |",
            "| --- | --- | ---: | ---: | ---: |",
            *rows,
        ],
    )


if __name__ == "__main__":
    test()
