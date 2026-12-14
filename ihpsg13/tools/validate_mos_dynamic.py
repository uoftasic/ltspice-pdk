"""Compare identical four-terminal testbenches in LTspice and ngspice/OSDI."""
import sys

from build_psp import LIB
from common import OUT, lt_test_deck
from reference_mos import DEVICES
from sim import ng_lib, read_raw, run_ltspice, run_ngspice

ROOT = OUT / "validation" / "mos" / "dynamic"
PINS = "dgsb"
CASES = ("ac", "tran", "noise")


def deck(device, mode, engine):
    p, vdd, _, _ = DEVICES[device]
    vd = p * vdd
    vg = 0.75 * vd
    model = "cornerMOSlv.lib" if "_lv_" in device else "cornerMOShv.lib"
    lib = ng_lib({model: "mos_tt"}) if engine == "ng" else [f'.lib "{LIB}" tt']
    lines = [f"* {device} {mode}", *lib, ".temp 27",
             ".options reltol=1e-6 abstol=1e-15 vntol=1e-8"]
    if mode == "ac":
        for j in PINS:
            for pin, bias in zip(PINS, (vd, vg, 0, 0)):
                drive = " AC 1" if pin == j else ""
                lines.append(f"V{pin}{j} {pin}{j} 0 DC {bias:g}{drive}")
            lines.append(f"X{j} d{j} g{j} s{j} b{j} {device} l=1u w=1u")
        lines += [".ac dec 10 1e6 1e11"]
    else:
        lines += [f"VD d 0 {vd:g}", f"X1 d g 0 0 {device} l=1u w=1u"]
        if mode == "tran":
            if engine == "lt":
                lines.append(".options plotwinsize=0")
            lines += [f"VG g 0 PULSE(0 {vd:g} 1n 2n 2n 2n 10n)", ".tran 10p 8n 0 10p"]
        else:
            lines += [f"VG g 0 DC {vg:g} AC 1", "Hout out 0 VD 1", ".noise V(out) VG dec 5 10 1e9"]
    return "\n".join([*lines, ".end", ""])


def simulate(device, mode, engine, reuse=False):
    folder = ROOT / engine
    name = device + "_" + mode
    body = deck(device, mode, engine)
    if reuse:
        lt = engine == "lt"
        net = folder / (name + (".net" if lt else ".cir"))
        if net.read_text() != (lt_test_deck(body) if lt else body):
            raise ValueError(f"Stale deck {net}")
        return read_raw((folder / (name + ".raw")).read_bytes())
    run = run_ngspice if engine == "ng" else run_ltspice
    return run(body, folder, name, timeout=300)


def collect(engine):
    if engine not in ("lt", "ng"):
        raise ValueError("Use lt or ng")
    failed = []
    for mode in CASES:
        for device in DEVICES:
            try:
                raw = simulate(device, mode, engine)
                print(engine, device, mode, list(raw)[:8], flush=True)
            except Exception as exc:
                failed.append((device, mode))
                print(str(exc)[-600:], flush=True)
    if failed:
        raise SystemExit(str(failed))


if __name__ == "__main__":
    collect(sys.argv[1])
