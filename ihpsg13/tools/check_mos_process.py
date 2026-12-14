"""Replay fixed process draws through the original ngspice cards and LTspice."""

import json
import sys
import re
import numpy as np
from mos_process import OUT, CARD, draw, write
from sim import NG_MODELS, run_ltspice, run_ngspice, read_raw
from common import lt_test_deck, MODELS


def fixed_mismatch(kind, z, slot):
    # Replay the sampled standard normals in the pinned mismatch wrapper.
    source = (MODELS / f"sg13g2_mos{kind}_mod_mismatch.lib").read_text()
    source = source.replace(".include sg13g2_", f".include {NG_MODELS}/sg13g2_")

    def replace(match):
        mean, sd, key = match.groups()
        return f"({mean}+({sd})*({z[key][slot-1]:.17g}))"

    source, n = re.subn(
        r"agauss\(([^,]+),\s*(sg13g2_\w+?_(dw|dl|delvto|factuo)_mm[^,]*),[^']+\)", replace, source
    )
    if not n or "agauss(" in source.lower():
        raise ValueError("Review mismatch expressions")
    return [f".include {NG_MODELS}/sg13g2_mos{kind}_mismatch.lib", source]


def test(seed, index, device, slot=0):
    base = OUT / "process" / (f"{seed}_local2" if slot else str(seed)) / f"sample_{index:04d}"
    record = json.loads(base.with_suffix(".json").read_text())
    values = record["draws"]
    if draw(seed, index) != values:
        raise ValueError("Stale process sample")
    kind = device.split("_")[1]
    sign = -1 if device.endswith("pmos") else 1
    vdd = sign * (1.5 if kind == "lv" else 3.3)
    body = [
        ".temp 27",
        ".options reltol=1e-6 abstol=1e-15 vntol=1e-8",
        f"VD d 0 {vdd}",
        f"VG g 0 {0.7*vdd:g}",
        f"X1 d g 0 0 {device} l=1u w=1u",
        ".op",
        ".end",
        "",
    ]
    folder = (
        OUT / "validation/mos/process" / (f"{seed}_{index}_mm{slot}" if slot else f"{seed}_{index}") / device
    )
    ng = [f".param {k[3:]}={v:.17g}" for k, v in values[kind].items()]
    if slot:
        ng.extend(fixed_mismatch(kind, record["local_z"][device], slot))
    else:
        ng.append(f".include {NG_MODELS}/sg13g2_mos{kind}_mod.lib")
    results = []
    for runner, lib, tag in [
        (run_ngspice, ng, "ng"),
        (run_ltspice, [f'.include "{base.as_posix()}.lib"'], "lt"),
    ]:
        instance = body.copy()
        if slot and tag == "lt":
            instance[4] += f" mm_id={slot}"
        text = "\n".join(["* PDK process draw", *lib, *instance])
        if "--cached" in sys.argv:
            path = folder / ("lt.net" if tag == "lt" else "ng.cir")
            if path.read_text() != (lt_test_deck(text) if tag == "lt" else text):
                raise ValueError(f"Stale deck {path}")
            data = read_raw((folder / f"{tag}.raw").read_bytes())
        else:
            data = runner(text, folder, tag)
        np.testing.assert_allclose([data["v(g)"][0], data["v(d)"][0]], [0.7 * vdd, vdd], rtol=1e-6)
        results.append(-sign * float(data["i(vd)"][0]))
    a, b = results
    if not np.isfinite(results).all() or min(results) <= 0 or abs(b / a - 1) > 1e-4:
        raise ValueError((device, results))
    print(index, device, results, flush=True)
    return f"| {slot or index} | {device} | {a*1e6:.6g} | {b*1e6:.6g} | {100*abs(b/a-1):.3g} |"


if __name__ == "__main__":
    if "--local" in sys.argv:
        rows = [test(13, 0, d, slot) for slot in (1, 2) for d in CARD]
        write(
            OUT / "validation/mos/process/local.md",
            [
                "# Local MOS mismatch replay",
                "",
                "Seed 13, global draw 0, two independent local offsets per MOS type. The reference substitutes",
                "the same standard normal samples in the original IHP mismatch wrapper at 1 x 1 um and 27 C.",
                "These are fixed-draw current checks. They do not validate statistical yield.",
                "",
                "| mm_id | Device | PSP (uA) | LTspice (uA) | Relative error (%) |",
                "| ---: | --- | ---: | ---: | ---: |",
                *rows,
            ],
        )
        sys.exit()
    rows = [test(13, i, d) for i in range(2) for d in CARD]
    write(
        OUT / "validation/mos/process/report.md",
        [
            "# Shared MOS process draws",
            "",
            "Seed 13, two fixed draws from mos_tt_stat. The ngspice model receives the same sampled factors.",
            "Checks use 1 x 1 um at 27 C, full drain bias and 70% gate bias. Currents are magnitudes.",
            "This checks translation at fixed draws. It does not validate the distribution or local mismatch.",
            "",
            "| Draw | Device | PSP (uA) | LTspice (uA) | Relative error (%) |",
            "| ---: | --- | ---: | ---: | ---: |",
            *rows,
        ],
    )
