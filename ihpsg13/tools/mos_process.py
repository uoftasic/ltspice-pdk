"""Generate repeatable shared process draws for the direct SG13G2 PSP deck."""

import argparse
import json
import re

import numpy as np
from common import MODELS, NOTICE, OUT, PDK_COMMIT, write
from convert_psp import subckt
from convergence import DIRECT_OPTIONS
from psp_card import CORNER_FILE, CARD
from spice_expr import Evaluator
from spice_parse import load

SECTION = "mos_tt_stat"


def distributions(kind):
    params = load(MODELS / CORNER_FILE[kind], lib_section=SECTION).params
    ev = Evaluator(params)
    values = {}
    for key, expr in sorted(params.items()):
        if not key.startswith("mc_"):
            continue
        match = re.fullmatch(r"gauss\(([^,]+),([^,]+),([^,]+)\)", expr.strip("' "), re.I)
        if not match:
            raise ValueError(f"Unsupported statistical expression {expr}")
        mean, relative, sigmas = (ev.eval(x.strip()) for x in match.groups())
        values[key] = (mean, abs(mean) * relative / sigmas)
    if not values:
        raise ValueError(f"No draws for {kind}")
    return values


def draw(seed, index):
    result = {}
    for stream, kind in enumerate(CORNER_FILE):
        rng = np.random.default_rng([seed, index, stream])
        result[kind] = {key: float(rng.normal(mean, sd)) for key, (mean, sd) in distributions(kind).items()}
    return result


def mismatch(seed, index, device, count):
    kind = device.split("_")[1]
    ev = Evaluator(load(MODELS / f"sg13g2_mos{kind}_mismatch.lib").params)
    rng = np.random.default_rng([seed, index, 2, list(CARD).index(device)])
    params = []
    draws = {}
    for key, name, nominal in [
        ("dw", "w", "w"),
        ("dl", "l", "l"),
        ("delvto", "vt", "0"),
        ("factuo", "u", "1"),
    ]:
        sigma = ev.value(device.replace("sg13_", "sg13g2_") + "_" + key + "_mm")
        draws[key] = rng.standard_normal(count).tolist()
        pairs = "".join(f",{i},{z:.17g}" for i, z in enumerate(draws[key], 1))
        scale = "/sqrt(m*l*w*1e12)" if name in ("vt", "u") else ""
        params.append(f".param mm_{name}={{{nominal}+{sigma:.17g}*table(mm_id,0,0{pairs}){scale}}}")
    return params, draws


def generate(seed, count, local=0):
    if seed < 0 or count < 1:
        raise ValueError("Use a nonnegative seed and a positive sample count")
    if local < 0:
        raise ValueError("Negative local sample count")
    folder = OUT / "process" / (f"{seed}_local{local}" if local else str(seed))
    for index in range(count):
        values = draw(seed, index)
        lines = [
            "* IHP PSP shared process sample. Load only one sample with .include.",
            *NOTICE,
            f"* Seed {seed}, sample {index}. Local draws per device type: {local}.",
            DIRECT_OPTIONS,
        ]
        offsets = {}
        for device in CARD:
            kind = device.split("_")[1]
            params = None
            if local:
                params, offsets[device] = mismatch(seed, index, device, local)
            lines.extend(
                subckt(
                    device,
                    SECTION,
                    direct=True,
                    charges=True,
                    gate=False,
                    clamp=None,
                    overrides=values[kind],
                    local_params=params,
                )
            )
        name = f"sample_{index:04d}"
        write(
            folder / f"{name}.json",
            [
                json.dumps(
                    dict(seed=seed, index=index, commit=PDK_COMMIT, draws=values, local_z=offsets),
                    indent=2,
                    allow_nan=False,
                )
            ],
        )
        print(write(folder / f"{name}.lib", lines), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument(
        "--local", type=int, default=0, help="Local draws per MOS type. Select with integer mm_id."
    )
    args = parser.parse_args()
    generate(args.seed, args.count, args.local)
