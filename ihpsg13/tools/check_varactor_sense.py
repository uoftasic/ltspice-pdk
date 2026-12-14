"""Isolate cancellation in the nominal PDK's 100 microohm voltage probes."""

import sys
import numpy as np
from convert_varactor import SRC
from validate_varactor import VD, VGW, ac_body, dc_body, deck, read_raw, run_ngspice, score_ac, score_dc
from common import write


def reference(body):
    # Copy the wrapper into the test circuit and give it a unique name.
    # Only change open-ended sense leads. Preserve the behavioral well branch.
    source = SRC.read_text()
    if source.count("v(2, 4)") != 3 or source.count("rdummy") != 2:
        raise ValueError("Review PDK sense nodes")
    source = "\n".join(s for s in source.splitlines() if not s.startswith("rdummy"))
    source = source.replace("v(2, 4)", "v(W, bn)")
    return deck([source, *body], True, "tt", 27).replace("sg13_hv_svaricap", "sense_check")


if __name__ == "__main__":
    folder = VD / "default"
    rows = []
    for mode, body, score in [("dc", dc_body, score_dc), ("ac", ac_body, score_ac)]:
        check = reference(body(""))
        if "--run" in sys.argv:
            run_ngspice(check, folder / "sense", mode)
            continue
        if (folder / "sense" / f"{mode}.cir").read_text() != check:
            raise ValueError("Stale control")
        control = read_raw((folder / "sense" / f"{mode}.raw").read_bytes())
        lt, ng = [read_raw((folder / side / f"{mode}_tt_T27.raw").read_bytes()) for side in ("lt", "ng")]
        raw = score(lt, ng)
        adjusted = score(lt, control)
        # Reconstruct only the driven terminal in the original reference.
        # All other terminals are measured independently with zero AC drive.
        reconstructed = ng.copy()
        if mode == "dc":
            reconstructed["i(vw)"] = -ng["i(vb)"]
        else:
            bands=[]
            for low in (1e-3,1,1e3,1e5,1e6,1e9):
                selected=ng["frequency"].real>=low*(1-1e-9)
                subset=[{key:v[selected] for key,v in data.items()} for data in (lt,ng)]
                error=score_ac(*subset)["y"]
                bands.append(f"| {low:g} | {selected.sum()} | {error:.4g} |")
            for i in range(len(VGW)):
                for k, pin in enumerate("gwhb"):
                    reconstructed[f"i(v{pin}_{i}_{k})"] = -sum(
                        ng[f"i(v{x}_{i}_{k})"] for x in "gwhb" if x != pin
                    )
        balanced = score(lt, reconstructed)
        for key in raw:
            rows.append(f"| {key} | {raw[key]:.4g} | {adjusted[key]:.4g} | {balanced[key]:.4g} |")
        if mode == "dc":
            kcl = [abs(data["i(vw)"][-1] + data["i(vb)"][-1]) for data in (ng, control, lt)]
    if rows:
        write(
            VD / "sense.md",
            [
                "# Varactor well-current control",
                "",
                "Default dimensions, TT, 27 C. The first column uses the unmodified PDK. For the second,",
                "a temporary ngspice wrapper reads W and bn directly in the behavioral resistor expression.",
                "This removes two open-ended 100 microohm probes. The pinned source and production library stay unchanged.",
                "The [original comparison](report.md) remains the acceptance test. Errors use the same definitions.",
                "The last column reconstructs the original reference's driven current from the negative sum",
                "of all other terminal currents by Kirchhoff's current law. LTspice values stay unchanged.",
                "This diagnostic tests whether the disagreement is concentrated in the driven terminal.",
                "",
                "| Metric | Original | Direct sensing | Reference by current balance |",
                "| --- | ---: | ---: | ---: |",
                *rows,
                "",
                "At 5 V the absolute sum of the two DC terminal currents was "
                f"{kcl[0]:.3g} A in the original, {kcl[1]:.3g} A with direct sensing and {kcl[2]:.3g} A in LTspice.",
                "",
                "## Raw admittance by frequency band",
                "",
                "Maximum normalized error across all 16 matrix entries and seven bias points,",
                "from each lower limit through 100 GHz. Both simulators use the original measurements.",
                "The target is 0.0001. These discrete samples do not define a continuous frequency limit.",
                "",
                "| Lower limit (Hz) | Frequencies | Worst error |",
                "| ---: | ---: | ---: |",
                *bands,
            ],
        )
