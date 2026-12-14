"""Circuit-level comparison of generated LTspice decks with independent ngspice PSP."""

import re
import numpy as np
from common import OUT, write
from mos_auto import generate
from sim import ng_lib, run_ngspice, run_ltspice

FOLDER = OUT / "validation" / "mos" / "auto"


def compare(stem, section, model, nodes, rebuild=True):
    source = OUT / "examples" / (stem + ".cir")
    generated = generate(source) if rebuild else source.with_name(stem + "_linear.cir")
    ng = re.sub(r"(?im)^\.lib .*?$", ng_lib({model: section})[0], source.read_text())
    lt = generated.read_text().replace(".options threads=6\n", "")

    errors = {}
    for analysis, command in {"op": ".op", "ac": ".ac dec 10 1Meg 100G", "noise": ".noise V(out) Vin dec 5 10 1G"}.items():
        def deck(body):
            return re.sub(r"(?im)^\.(ac|noise) .*?$", command, body)

        name = stem + "_" + analysis
        ref = run_ngspice(deck(ng), FOLDER / "ng", name)
        test = run_ltspice(deck(lt), FOLDER / "lt", name)
        if analysis == "op":
            errors[analysis] = max(float(abs(test[f"v({n})"][0] - ref[f"v({n})"][0])) for n in nodes)
        else:
            np.testing.assert_allclose(ref["frequency"], test["frequency"], rtol=1e-6)
            pairs = (
                [(ref["v(onoise_spectrum)"], test["v(onoise)"])]
                if analysis == "noise"
                else [(ref[f"v({n})"], test[f"v({n})"]) for n in nodes]
            )
            errors[analysis] = max(float(100 * np.max(abs(b / a - 1))) for a, b in pairs)
        print(name, errors[analysis], flush=True)
    return errors


def main(rebuild=True):
    results = [
        compare("mos_auto", "mos_tt", "cornerMOSlv.lib", ["out", "other"], rebuild),
        compare("mos_auto_noise", "mos_ff", "cornerMOShv.lib", ["out", "ref", "src"], rebuild),
    ]
    write(
        FOLDER / "report.md",
        [
            "# Automatic MOS bias extraction compared with ngspice PSP",
            "",
            "Worst DC node difference, complex voltage gain error from 1 MHz to 100 GHz,",
            "and output noise amplitude error from 10 Hz to 1 GHz. AC excitation is 1 V.",
            "The LV check covers out and other. The HV check covers out, ref and src.",
            "Both noise checks use out.",
            "",
            "| Circuit | DC (uV) | AC (%) | Noise (%) |",
            "| --- | ---: | ---: | ---: |",
            *[
                f"| {label} | {r['op']*1e6:.5g} | {r['ac']:.5g} | {r['noise']:.5g} |"
                for label, r in zip(("LV stages, TT 27 C", "HV mirror amplifier, FF 85 C"), results)
            ],
        ],
    )
    for r in results:
        if not (r["op"] < 1e-4 and r["ac"] < 0.1 and r["noise"] < 0.1):
            raise SystemExit(f"Circuit regression failed: {r}")


if __name__ == "__main__":
    main()
