"""Exercise each standard cell in LTspice against PSP and independent logic vectors."""

import itertools
import json

import numpy as np
from common import CORNERS, OUT, MOS_SECTION, DIO_SECTION, write
from build_stdcells import LIB, SOURCE, OUTPUTS, cells, family
from fit_logic import VD
from sim import read_log, ng_lib, read_raw, run_ltspice, run_ngspice

PINS = cells()

TESTS = {"tt": (1.5, 27), "ss": (1.35, 125), "ff": (1.65, -40), "sf": (1.2, 27), "fs": (1.2, 27)}


def truth(kind, pins, v):
    a = [1 - x if p.endswith("_N") else x for p, x in zip(pins, v)]
    if kind.startswith(("buf", "dly")):
        return a[0]
    if kind == "inv":
        return 1 - a[0]
    if kind.startswith("mux"):
        return a[a[-1] if kind == "mux2" else a[-2] + 2 * a[-1]]
    if kind in ("xor2", "xnor2"):
        return a[0] ^ a[1] ^ (kind == "xnor2")
    if kind.startswith(("a21", "a22")):
        x = (a[0] & a[1]) | (a[2] if kind.startswith("a21") else a[2] & a[3])
        return (x | (a[4] if len(a) > 4 else 0)) ^ kind.endswith("i")
    if kind == "o21ai":
        return 1 - ((a[0] | a[1]) & a[2])
    if "and" in kind:
        return int(all(a)) ^ kind.startswith("n")
    if "or" in kind:
        return int(any(a)) ^ kind.startswith("n")
    raise ValueError(kind)


def vectors(name):
    kind = family(name)
    pins = [p for p in PINS[name][:-2] if p not in OUTPUTS]
    if kind.startswith(("df", "sdf")):
        # CLK D RESET_B SCD SCE SET_B Q
        seq = [
            "0000010",
            "0110010",
            "1110011",
            "1010011",
            "0010011",
            "1010010",
            "0011110",
            "1011111",
            "0110111",
            "1110110",
            "0100010",
            "0110010",
            "1110011",
            "1100010",
        ]
        if "SCE" not in pins:
            seq[7:10] = ["1011110", "0110110", "1110111"]
        if "SET_B" in pins:
            seq += ["0010001", "0010011", "1010010"]
        return [dict(zip("CLK D RESET_B SCD SCE SET_B OUT".split(), map(int, row))) for row in seq]
    if kind.startswith(("dlh", "dll")):
        rows = []
        for d, en, rst, q in [
            (0, 1, 0, 0),
            (0, 1, 1, 0),
            (1, 1, 1, 1),
            (1, 0, 1, 1),
            (0, 0, 1, 1),
            (0, 1, 1, 0),
            (0, 0, 1, 0),
            (1, 0, 1, 0),
            (1, 1, 1, 1),
            (1, 0, 1, 1),
            (1, 0, 0, 0),
        ]:
            if rst == 0 and "RESET_B" not in pins and not en:
                continue
            rows.append(dict(D=d, GATE=en, GATE_N=1 - en, RESET_B=rst, OUT=q))
        return rows
    if kind in ("lgcp", "slgcp"):
        return [
            dict(CLK=c, GATE=e, SCE=s, OUT=q)
            for c, e, s, q in [
                (0, 0, 0, 0),
                (1, 0, 0, 0),
                (1, 1, 0, 0),
                (0, 1, 0, 0),
                (1, 1, 0, 1),
                (1, 0, 0, 1),
                (0, 0, 0, 0),
                (1, 0, 0, 0),
                (0, 0, 1, 0),
                (1, 0, 1, int(kind == "slgcp")),
                (0, 0, 0, 0),
            ]
        ]
    if kind.startswith(("ebuf", "einv")):
        return [
            dict(A=a, TE_B=b, PULL=p, OUT=p if b else a ^ (kind == "einvn"))
            for a, b, p in itertools.product(range(2), repeat=3)
        ]
    if kind == "sighold":
        return [
            dict(DRIVE=d, EN=en, OUT=q)
            for d, en, q in [(0, 1, 0), (0, 0, 0), (1, 0, 0), (1, 1, 1), (1, 0, 1), (0, 0, 1), (0, 1, 0)]
        ]
    if kind in ("tiehi", "tielo"):
        return [{"OUT": int(kind == "tiehi")}] * 2
    if kind == "antennanp":
        return [{"A": a, "OUT": a} for a in (0, 1, 0)]
    if kind in ("decap", "fill"):
        return [{"OUT": 0}] * 3
    return [
        dict(zip(pins, v), OUT=truth(kind, pins, v)) for v in itertools.product(range(2), repeat=len(pins))
    ]


def groups():
    batches = {}
    for name in PINS:
        k = family(name)
        group = (
            "physical"
            if k in ("fill", "decap", "antennanp", "sighold", "tiehi", "tielo")
            else (
                "storage"
                if k.startswith(("df", "sdf", "dlh", "dll", "lgcp", "slgcp"))
                else f"comb{len(vectors(name))}"
            )
        )
        batches.setdefault(group, []).append(name)
    for group, names in batches.items():
        for i in range(0, len(names), 10):
            yield group + "_" + str(i // 10), names[i : i + 10]


def wave(values, vdd):
    prev = values[0]
    pts = [f"0 {prev*vdd:g}"]
    for i, val in enumerate(values[1:], 1):
        if val != prev:
            pts += [f"{i}n {prev*vdd:g}", f"{i}.05n {val*vdd:g}"]
            prev = val
    return "PWL(" + " ".join(pts) + ")" if len(pts) > 1 else f"{prev*vdd:g}"


def deck(names, corner, ng):
    vdd, temp = TESTS[corner]
    lines = ["* IHP SG13G2 logic transient"]
    if ng:
        lines += ng_lib({"cornerMOSlv.lib": MOS_SECTION[corner], "cornerDIO.lib": DIO_SECTION[corner]})
        lines += SOURCE.read_text().splitlines()
    else:
        lines += [f'.lib "{LIB.as_posix()}" {corner}', ".options plotwinsize=0"]
    lines += [
        f".temp {temp}",
        ".options method=gear reltol=1e-4 abstol=1e-13 vntol=1e-6",
        ".model keeper_sw sw(ron=50 roff=1e12 vt=0.6 vh=0.05)",
    ]
    length = max(len(vectors(n)) for n in names)
    for i, name in enumerate(names):
        rows = vectors(name)
        kind = family(name)

        def node(p):
            return f"n{i}_{p.lower()}"

        supply = wave([1, 0.8, 1], vdd) if kind in ("decap", "fill") else str(vdd)
        lines += [f"VP{i} p{i} 0 {supply}", f".save i(VP{i})"]
        for pin in PINS[name][:-2]:
            if pin in OUTPUTS:
                lines += [f"C{node(pin)} {node(pin)} 0 5f", f".save v({node(pin)})"]
        for pin in rows[0]:
            if pin == "OUT" or (pin not in PINS[name] and pin not in ("PULL", "DRIVE", "EN")):
                continue
            lines += [f"V{node(pin)} {node(pin)} 0 " + wave([r[pin] for r in rows], vdd)]
        if kind == "antennanp":
            lines += [f".save i(V{node('A')})"]
        if kind == "sighold":
            lines += [f"S{i} n{i}_sh n{i}_drive n{i}_en 0 keeper_sw"]
        if "PULL" in rows[0]:
            lines += [f"R{i} n{i}_z n{i}_pull 20k"]
        lines += [f"X{i} " + " ".join(node(p) for p in PINS[name][:-2]) + f" p{i} 0 {name}"]
    return "\n".join(lines + [f".tran 10p {length}n 0 20p", ".end", ""])


def score(plot, names, corner):
    t = plot["time"]
    vdd, _ = TESTS[corner]
    if (
        not np.all(np.diff(t) > 0)
        or t[-1] < max(len(vectors(n)) for n in names) * 1e-9 - 1e-15
        or not all(np.isfinite(x).all() for x in plot.values())
    ):
        raise ValueError("Incomplete or nonfinite transient")
    result = {}
    for i, name in enumerate(names):
        rows = vectors(name)
        times = (np.arange(len(rows)) + 0.9) * 1e-9
        current = plot[f"i(vp{i})"]
        kind = family(name)
        metric = {"vectors": len(rows), "peak_A": float(abs(current).max()), "worst_rail_error": 0.0}
        if kind == "decap" and metric["peak_A"] < 1e-7:
            raise ValueError(name)
        if kind == "fill" and metric["peak_A"] > 1e-12:
            raise ValueError(name)
        if kind == "antennanp" and max(abs(plot[f"i(vn{i}_a)"])) < 1e-9:
            raise ValueError(name)
        for pin in PINS[name][:-2]:
            if pin not in OUTPUTS:
                continue
            y = plot[f"v(n{i}_{pin.lower()})"]
            vals = np.interp(times, t, y) / vdd
            expected = np.array([row["OUT"] for row in rows]) ^ (pin == "Q_N")
            err = abs(vals - expected)
            metric["worst_rail_error"] = max(metric["worst_rail_error"], float(max(err)))
            if max(err) > 0.2:
                print("MISMATCH", name, pin, np.where(err > 0.2)[0], vals.round(3), expected, flush=True)
        result[name] = metric
    return result


def run(engine, corner, only=None, cached=False):
    runner = run_ngspice if engine == "ng" else run_ltspice
    folder = VD / ("native" if engine == "lt" else "ng")
    results = {}
    for group, names in groups():
        if only and group not in only:
            continue
        tag = corner + "_" + group
        print(engine, tag, flush=True)
        plot = (
            read_raw((folder / (tag + ".raw")).read_bytes())
            if cached
            else runner(deck(names, corner, engine == "ng"), folder, tag, timeout=240)
        )
        results.update(score(plot, names, corner))
    if not only:
        if set(results) != set(PINS):
            raise ValueError("Missing cells")
        write(folder / (corner + ".json"), [json.dumps(results, indent=1, allow_nan=False)])
    if any(r["worst_rail_error"] > 0.2 for r in results.values()):
        raise ValueError("Incorrect logic")


def divider(cached):
    path = OUT / "examples/logic_divider.cir"
    lines = path.read_text().splitlines()
    results = []
    for mode in ("ng", "native"):
        folder = VD / mode
        lib = (
            ng_lib({"cornerMOSlv.lib": "mos_tt", "cornerDIO.lib": "dio_tt"}) + [SOURCE.read_text()]
            if mode == "ng"
            else [f'.lib "{LIB.as_posix()}" tt']
        )
        deck = "\n".join([lines[0], *lib, *lines[2:], ""])
        runner = run_ngspice if mode == "ng" else run_ltspice
        raw = read_raw((folder / "divider.raw").read_bytes()) if cached else runner(deck, folder, "divider")
        t = raw["time"]
        if t[-1] < 33.999e-9 or not np.all(np.diff(t) > 0):
            raise ValueError("Incomplete divider")
        crossings = []
        for key, count in (("clk", 32), ("half", 16), ("quarter", 8)):
            y = raw[f"v({key})"]
            idx = np.flatnonzero(np.diff(y > 0.75))
            if len(idx) != count or not np.isfinite(y).all():
                raise ValueError(key)
            crossing = t[idx] + (0.75 - y[idx]) * np.diff(t)[idx] / np.diff(y)[idx]
            crossings.append(crossing)
            if key != "clk":
                expected = (np.arange(16) // (1 if key == "half" else 2) + 1) % 2
                samples = np.interp((np.arange(16) * 2 + 2.8) * 1e-9, t, y)
                np.testing.assert_allclose(samples, expected * 1.5, atol=0.3)
        delay = (crossings[1] - crossings[0][::2]) * 1e12
        power = -1.5 * np.sum(np.diff(t) * (raw["i(vdd)"][:-1] + raw["i(vdd)"][1:]) / 2) / (t[-1] - t[0])
        if not np.all(delay > 0) or not np.isfinite(power) or power <= 0:
            raise ValueError(mode)
        results.append((np.mean(delay[::2]), np.mean(delay[1::2]), power * 1e6))
    return results


def defaults(cached=False):
    folder = VD / "default"
    for group, names in groups():
        s = deck(names, "tt", False)
        s = "\n".join(l for l in s.splitlines() if not l.startswith(".options method")) + "\n"
        data = (
            read_raw((folder / (group + ".raw")).read_bytes())
            if cached
            else run_ltspice(s, folder, group, timeout=180)
        )
        rows = score(data, names, "tt")
        log = read_log(folder / (group + ".log")).lower()
        if (
            any(r["worst_rail_error"] > 0.2 for r in rows.values())
            or "tolerance relaxed" in log
            or "total elapsed time" not in log
        ):
            raise ValueError("Default transient settings failed on " + group)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "engine", nargs="?", choices=("lt", "ng", "both", "defaults", "divider"), default="both"
    )
    parser.add_argument("corner", nargs="?", choices=CORNERS)
    parser.add_argument("groups", nargs="*")
    args = parser.parse_args()
    if set(args.groups) - dict(groups()).keys():
        parser.error("Unknown cell batch")
    for engine in ("ng", "lt"):
        if args.engine in ("both", engine):
            for c in ([args.corner] if args.corner else CORNERS):
                run(engine, c, args.groups)
    if args.engine in ("both", "defaults"):
        defaults()
    if args.engine in ("both", "divider"):
        divider(False)
