"""LTspice terminal-current audit and isolated shunt experiments on the packaged MOS deck."""

import argparse
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from subprocess import CalledProcessError

import numpy as np
from common import OUT, write, sha256
from reference_mos import DEVICES
from convergence import DIRECT_PATH, LOGIC_PATH, LOGIC_STARTUP
from sim import read_log
from verify_package import EXAMPLES, prepare, simulate, example

LIB = EXAMPLES.parent / "ihp_sg13g2_mos.lib"
RESULT = OUT / "validation/mos/balance"
PINS = "dgsb"


def paths_to_ground(lines):
    """Check conducting endpoints, excluding voltage and current control inputs."""
    name = None
    count = 0
    for line in lines:
        fields = line.lower().split()
        if not fields or fields[0][0] in "*+":
            continue
        ref = fields[0]
        if ref == ".subckt":
            name = fields[1]
            pins = []
            graph = defaultdict(set)
            for word in fields[2:]:
                if "=" in word:
                    break
                pins.append(word)
        elif ref == ".ends":
            count += 1
            reached = {"0"}
            todo = ["0"]
            while todo:
                for node in graph[todo.pop()] - reached:
                    reached.add(node)
                    todo.append(node)
            expected = {"t"} if name.endswith("_5t") else set()
            if name == "cap_cmomi":
                expected = {"plus", "minus"}  # PDK's third substrate terminal is grounded.
            if reached.intersection(pins) != expected:
                raise ValueError(f"{name} unexpected ground path: {reached.intersection(pins)}")
            name = None
        elif name and not ref.startswith("."):
            if ref.startswith("x"):
                args = []
                for word in fields[1:]:
                    if "=" in word:
                        break
                    args.append(word)
                nodes = args[:-1]
            elif ref.startswith("m") or ref.startswith("qnpn"):
                nodes = fields[1:5]
            elif ref.startswith("q"):
                nodes = fields[1:4]
            elif ref[0] in "rclvbegfd":
                nodes = fields[1:3]
            else:
                raise ValueError(line)
            for node in nodes:
                graph[node].update(nodes)
    if name or not count:
        raise ValueError("Incomplete library")
    return count


def audit_paths():
    base = LIB.parent
    paths = [
        LIB,
        base / "ihp_sg13g2_mos_qs.lib",
        base / "ihp_sg13g2_moscaps.lib",
        *sorted((base / "models").glob("*.lib")),
        *sorted((base / "stdcells").glob("sg13g2_logic*.lib")),
    ]
    return sum(paths_to_ground(p.read_text().splitlines()) for p in paths)


def test_device(device, mode):
    sign, vdd, _, _ = DEVICES[device]
    origin = 0.25
    dc = mode == "dc"
    biases = [origin + sign * vdd, origin + sign * 0.7 * vdd, origin, origin - sign * 0.1]
    lines = [
        f"* {device} {mode} absolute current balance",
        f'.lib "{LIB.as_posix()}" tt',
        ".temp 27",
        ".options numdgt=15 plotwinsize=0 reltol=1e-6 abstol=1e-15 vntol=1e-8",
    ]
    for pin, bias in zip(PINS, biases):
        lines.append(f"V{pin} {pin} 0 {bias:g}" + (" AC 1" if pin == "g" else ""))
    lines.extend(
        [
            f"X1 d g s b {device} l=1u w=1u",
            f".dc VG {origin} {origin+sign*vdd:g} {sign*vdd/100:g}" if dc else ".ac dec 10 1Meg 100G",
            ".end",
            "",
        ]
    )
    return "\n".join(lines)


def inverter(folder, variant):
    # Preserve the library and all original branch equations. Vary only the
    # explicit D-S path in a private copy, or the inverter output load.
    text = (EXAMPLES / "mos_switching.cir").read_text()
    if variant != "nodeset":
        text = text.replace(".nodeset V(out)", ".ic V(out)")
    lib = LIB
    if variant in ("open", "1T", "1G", "compensated"):
        source = LIB.read_text()
        line = DIRECT_PATH
        if source.count(line) != 25:
            raise ValueError("Review MOS and clamp definitions")
        branch = "" if variant == "open" else f"Rdcpath d s {variant} noiseless"
        if variant == "compensated":
            branch = "Rdcpath d s 1G noiseless\nBcancel s d I={V(d,s)*1e-9}"
        lib = write(folder / f"trial_{variant}.lib", [source.replace(line, branch)])
    if variant == "unloaded":
        text = text.replace("Rload out 0 1G\n", "")
    if variant == "free":
        text = text.replace(".ic V(out)=1.499999\n", "")
    return text.replace("../ihp_sg13g2_mos.lib", lib.as_posix())


def divider(folder, variant):
    lib = LIB.parent / "stdcells/sg13g2_logic.lib"
    source = lib.read_text()
    line = LOGIC_PATH
    if source.count(line) != 230:
        raise ValueError("Review logic definitions")
    if variant == "tuned":
        return divider(folder, "tight").replace("numdgt=15", f"numdgt=15 {LOGIC_STARTUP}")
    if variant == "tight":
        return divider(folder, "stock").replace("numdgt=15", "numdgt=15 reltol=1e-6 abstol=1e-15 vntol=1e-8")
    if variant != "stock":
        cells = lib.with_name("sg13g2_logic_cells.lib")
        source = source.replace(line, "" if variant == "open" else line.replace("1T", "1G"))
        lib = write(folder / f"logic_{variant}.lib", [source.replace(cells.name, cells.as_posix())])
    return (
        (EXAMPLES / "logic_divider.cir")
        .read_text()
        .replace("../stdcells/sg13g2_logic.lib", lib.as_posix())
        .replace(".tran ", ".options numdgt=15 plotwinsize=0\n.tran ")
    )


def run(job):
    key, deck = job
    cached = args.cached or (args.resume and (folder / f"{key}.log").exists())
    try:
        data, recovery = simulate(folder, key, deck, "Alternate", cached)
    except (ValueError, CalledProcessError):
        log = read_log(folder / (key + ".log"))
        if key == "switch_open" and "Singular matrix" in log and "Total elapsed time: 0.000 seconds" in log:
            print(key, "singular matrix", flush=True)
            return key, None
        raise
    if key == "op_free" and np.isnan(data["v(out)"]).all() and np.isnan(data["i(vdd)"]).all():
        print(key, "invalid operating point", flush=True)
        return key, None
    if not all(np.isfinite(a).all() for a in data.values()):
        raise ValueError(f"Nonfinite data {key}")
    log = read_log(folder / (key + ".log"))
    seconds = float(re.search(r"Total elapsed time: ([\d.]+) seconds", log)[1])
    if key.startswith("switch_"):
        example("mos_switching", data)
    if key.startswith("divider_"):
        example("logic_divider", data)
    print(key, seconds, recovery, flush=True)
    return key, (data, seconds, recovery)


def peak(x):
    return np.max(np.abs(x))


def edges(a, node):
    t, y = a["time"], a[f"v({node})"]
    i = np.flatnonzero(np.diff(y > 0.75))
    return t[i] + (0.75 - y[i]) * np.diff(t)[i] / np.diff(y)[i]


def report(results):
    lines = [
        "# Terminal currents and convergence paths",
        "",
        f"LTspice Alternate, TT. Direct MOS library SHA-256 `{sha256(LIB)}`. Reproduce from ihpsg13 with `python -B tools/audit_mos_balance.py`.",
        "",
        f"Checked {audit_paths()} packaged subcircuit definitions for connections between external pins and node 0. The allowed returns are the 5-terminal HBT temperature placeholders and the grounded substrate of cap_cmomi (IHP cap_cmomi.lib connects Ncap PLUS MINUS 0). This per-definition connectivity check groups instance terminals and excludes control inputs. It cannot prove current conservation.",
        "",
        "## Direct MOS terminal tests",
        "",
        "1 um x 1 um, 27 C, source at 250 mV, 100 mV reverse body bias and full rated drain bias. DC sweeps the gate from zero to full drive. AC drives the gate with 1 V at 70% DC drive from 1 MHz to 100 GHz. Sum signed currents before taking magnitudes, including complex phase. Compare each IX trace with its independent voltage source. All residuals must be below 1 pA.",
        "",
        "| Device | Test | Points | Peak pin A | Max pin sum A | Max source sum A | Max pin + source A |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for device, (sign, vdd, *_) in DEVICES.items():
        for mode in ("dc", "ac"):
            a = results[device + "_" + mode][0]
            drive = sign * vdd
            if mode == "dc":
                expected = [0.25 + drive, np.linspace(0.25, 0.25 + drive, 101), 0.25, 0.25 - sign * 0.1]
            else:
                np.testing.assert_allclose(a["frequency"], np.logspace(6, 11, 51))
                expected = [0, 1, 0, 0]
            for k, v in zip(PINS, expected):
                np.testing.assert_allclose(a[f"v({k})"], v, atol=1e-9)
            x = np.array([a[f"ix(x1:{k})"] for k in PINS])
            y = np.array([a[f"i(v{k})"] for k in PINS])
            errors = [peak(x.sum(0)), peak(y.sum(0)), peak(x + y)]
            if max(errors) >= 1e-12 or peak(x) < 1e-7:
                raise ValueError((device, mode, errors))
            lines.append(
                f"| {device} | {mode} | {x.shape[1]} | {peak(x):.3g} | "
                + " | ".join(f"{e:.3g}" for e in errors)
                + " |"
            )
    lines.extend(
        [
            "",
            "## Direct inverter",
            "",
            "9 ns, 50 fF, 1 Gohm external load, Gear. Nodeset is the packaged example. The previous .ic baseline uses the same 1 POhm drain-source path. Shunt trials use that previous baseline. Compensated adds an equal and opposite behavioral current to the 1 Gohm path. Unloaded removes only the external resistor.",
            "",
            (
                "Without a starting estimate, stepping reported success but output voltage and supply current were NaN."
                if results["op_free"] is None
                else "The unassisted operating point was finite."
            ),
            f"With .nodeset, the operating point solved at {results['op_nodeset'][0]['v(out)'][0]:.10g} V.",
            "",
            "The node check includes both drains and all external loads. Report the initial constraint separately. Subsequent output, gate and supply residuals and both four-pin sums must stay below 1 pA. Compare interpolated half-supply crossings with the .ic baseline.",
            "",
            "| Trial | Startup | Peak pin sum A | Output at t=0 A | Peak output after t=0 A | Final supply nA | Max edge shift ps |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for key, result in results.items():
        if not key.startswith("switch_"):
            continue
        label = key[7:]
        if label == "stock":
            label = ".ic baseline"
        if result is None:
            lines.append(f"| {label} | Singular matrix | - | - | - | - | - |")
            continue
        a, _, stepped = result
        pin = max(peak(sum(a[f"ix({m}:{k})"] for k in PINS)) for m in ("xn", "xp"))
        out = a["ix(xn:d)"] + a["ix(xp:d)"] + a["i(cload)"]
        if label != "unloaded":
            out = out + a["i(rload)"]
        vin = a["ix(xn:g)"] + a["ix(xp:g)"] + a["i(vin)"]
        rail = a["ix(xp:s)"] + a["ix(xp:b)"] + a["i(vdd)"]
        if max(pin, peak(out[1:]), peak(vin), peak(rail)) >= 1e-12:
            raise ValueError((key, pin, peak(out[1:]), peak(vin), peak(rail)))
        dt = peak(edges(a, "out") - edges(results["switch_stock"][0], "out"))
        if label == "nodeset" and (abs(out[0]) >= 1e-12 or dt > 1e-12 or stepped):
            raise ValueError("Check inverter initialization")
        lines.append(
            f"| {label} | {'Stepped' if stepped else 'Direct'} | {pin:.3g} | {abs(out[0]):.3g} | {peak(out[1:]):.3g} | {-1e9*a['i(vdd)'][-1]:.7f} | {dt*1e12:.4g} |"
        )
    lines.extend(
        [
            "",
            "## Native logic divider",
            "",
            "Tuned adds itl1=500 to the tight settings.",
            "",
            "Two sg13g2_dfrbp_1 cells, 34 ns. Every run must produce 32 clock, 16 half and 8 quarter transitions. Sum all seven terminal currents per cell, including both power pins. Stock uses 1 TOhm per MOS. Tight uses the stock model with reltol=1e-6, abstol=1e-15 and vntol=1e-8.",
            "",
            "| Trial | Startup | Peak pin A | Peak cell sum A | Final supply nA | Max output edge shift ps |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for key, result in results.items():
        if not key.startswith("divider_"):
            continue
        a, _, stepped = result
        x = np.array(
            [
                [a[f"ix({m}:{k})"] for k in "q q_n clk d reset_b vdd vss".split()]
                for m in ("xfirst", "xsecond")
            ]
        )
        residual = peak(x.sum(1))
        dt = max(peak(edges(a, n) - edges(results["divider_stock"][0], n)) for n in ("half", "quarter"))
        if key == "divider_tuned" and stepped:
            raise ValueError("Tuned divider required recovery")
        if residual > peak(x) * (1e-5 if key in ("divider_tight", "divider_tuned") else 1e-3):
            raise ValueError((key, residual, peak(x)))
        lines.append(
            f"| {key[8:]} | {'Stepped' if stepped else 'Direct'} | {peak(x):.3g} | {residual:.3g} | {-1e9*a['i(vdd)'][-1]:.6f} | {dt*1e12:.4g} |"
        )
    write(RESULT / "report.md", lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--devices", action="store_true")
    parser.add_argument("--switches", action="store_true")
    parser.add_argument("--logic", action="store_true")
    parser.add_argument("--op", action="store_true")
    args = parser.parse_args()
    prepare(args.cached or args.resume)
    folder = OUT / ".build" / "balance" / sha256(LIB)[:16]
    jobs = (
        []
        if args.devices
        else [
            ("switch_" + v, inverter(folder, v))
            for v in ["nodeset", "stock", "open", "1G", "1T", "unloaded", "compensated"]
        ]
    )
    if not args.switches:
        jobs.extend(
            (f"{device}_{mode}", test_device(device, mode)) for mode in ["dc", "ac"] for device in DEVICES
        )
    if args.logic:
        jobs = []
    if not args.devices and not args.switches:
        jobs.extend(("divider_" + v, divider(folder, v)) for v in ["stock", "open", "1G", "tight", "tuned"])
    if args.op:
        jobs = []
    if not (args.devices or args.logic):
        jobs.extend(
            ("op_" + v, inverter(folder, v).replace(".tran 10p 9n 0 10p", ".op")) for v in ("free", "nodeset")
        )
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = dict(pool.map(run, jobs))
    if not (args.logic or args.devices or args.switches or args.op):
        report(results)
