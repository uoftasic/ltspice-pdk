#!/usr/bin/env python3
"""Compare the IHP SG13G2 MOSFETs in LTspice with the PDK's PSP model in ngspice.

For each of the four devices this runs Id-Vg (Vd = 50 mV and Vd = supply) and
Id-Vd (Vg = 0.6 x supply and Vg = supply) on:
  * TT at 27 C for four sizes, including minimum L at minimum and 1 um width;
  * SS, FF, SF and FS at 27 C, minimum L, W = 1 um;
  * TT at -40 C and 125 C, minimum L and L = 1 um, W = 1 um.

ngspice (iic-osic-tools image, PDK OSDI models) gives the reference. LTspice
runs under Wine in the image built from docker/ltspice, with the IHP ZIP from
downloads/ installed the way the README describes and the library loaded by
its full path. Each deck is run on its own, because the translated PSP network
takes about 10 s to load.

LTspice settings follow what a user would get: default tolerances, the
library's own itl1/itl2. Two measured limits of the translated model shape the
decks (see ihpsg13/USAGE.md):
  * sweeps use steps of supply/500; coarser steps (supply/50) failed to
    converge on HV devices;
  * Id-Vd is swept from the supply down to 0 V. Swept upward from 0 V, 48 of
    the 96 Id-Vd curves stopped with "Source stepping failed".

    python3 tests/ihp_mos_sweeps.py [--work DIR] [--timeout S] [--limit PCT]

Writes DIR/report.md and DIR/summary.json and exits non-zero if a curve fails
or exceeds the limit. Needs Docker; the comparison itself is pure Python.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NG_IMAGE = os.environ.get(
    "LTSPICE_PDK_TEST_IMAGE",
    "hpretl/iic-osic-tools@sha256:bc8a36ad88a3c9a8edf24cb4fa97141aaa570e1243be50b28eb90f980498e380")
LT_IMAGE = os.environ.get("LTSPICE_PDK_LTSPICE_IMAGE", "ltspice-pdk-ltspice:local")
DEVICES = {"sg13_lv_nmos": (1, 1.5, 0.13, 0.15), "sg13_lv_pmos": (-1, 1.5, 0.13, 0.15),
           "sg13_hv_nmos": (1, 3.3, 0.45, 0.30), "sg13_hv_pmos": (-1, 3.3, 0.40, 0.30)}
NG_MODELS = "/foss/pdks/ihp-sg13g2/libs.tech/ngspice/models"
LT_LIB = r"C:\users\root\Documents\LTspice\lib\sub\ihp-sg13g2\ihp_sg13g2_mos.lib"
NG_POINTS, LT_POINTS = 50, 500

NG_SCRIPT = r"""
set -u
cd /work/ng
for f in psp103 psp103_nqs r3_cmc mosvar; do
  printf "osdi '%s/%s.osdi'\n" /foss/pdks/ihp-sg13g2/libs.tech/ngspice/osdi $f
done > .spiceinit
for c in *.cir; do
  timeout 300 /foss/tools/bin/ngspice -b -r "${c%.cir}.raw" "$c" > "${c%.cir}.log" 2>&1 || echo "ngspice failed: $c"
done
"""

LT_SCRIPT = r"""
set -u
python3 - <<'EOF'
import zipfile
z = zipfile.ZipFile('/repo/downloads/ihpsg13.zip')
for m in z.namelist():
    if m.startswith('lib/'):
        z.extract(m, '/root/LTspice')
EOF
Xvfb :9 >/dev/null 2>&1 & export DISPLAY=:9; sleep 2
cd /work/lt
for n in *.net; do
  timeout "$TMO" wine 'C:\LT\LTspice.exe' -b "$n" >/dev/null 2>&1 || echo "LTspice exit $? on $n"
done
chown -R "$HOST_UID:$HOST_GID" /work
"""


def cases():
    for dev, (sign, vdd, lmin, wmin) in DEVICES.items():
        for l, w in [(lmin, wmin), (lmin, 1.0), (1.0, 1.0), (10.0, 10.0)]:
            yield dev, "tt", 27, l, w
        for corner in ("ss", "ff", "sf", "fs"):
            yield dev, corner, 27, lmin, 1.0
        for temp in (-40, 125):
            for l in (lmin, 1.0):
                yield dev, "tt", temp, l, 1.0


def write_decks(work: Path) -> list[dict]:
    (work / "ng").mkdir(parents=True, exist_ok=True)
    (work / "lt").mkdir(parents=True, exist_ok=True)
    curves = []
    for dev, corner, temp, l, w in cases():
        sign, vdd, _, _ = DEVICES[dev]
        vs = sign * vdd
        case = f"{dev}_{corner}_T{temp}_L{l:g}_W{w:g}".replace("-", "m")
        inst = f"X1 d g 0 0 {dev} l={l:g}u w={w:g}u ng=1 m=1"
        corner_lib = "cornerMOSlv.lib" if vdd == 1.5 else "cornerMOShv.lib"
        for kind, sweep, fixed in (("idvg", "VG", (sign * 0.05, vs)), ("idvd", "VD", (0.6 * vs, vs))):
            for i, bias in enumerate(fixed):
                name = f"{case}_{kind}{i}"
                vg = 0 if sweep == "VG" else bias
                vd = bias if sweep == "VG" else 0
                body = [f".temp {temp}", f"VG g 0 {vg:g}", f"VD d 0 {vd:g}", inst]
                ng_dc = f".dc {sweep} 0 {vs:g} {vs / NG_POINTS:g}"
                if kind == "idvd":
                    lt_dc = f".dc {sweep} {vs:g} 0 {-vs / LT_POINTS:g}"
                else:
                    lt_dc = f".dc {sweep} 0 {vs:g} {vs / LT_POINTS:g}"
                (work / "ng" / f"{name}.cir").write_text("\n".join(
                    [f"* {name}", f".lib {NG_MODELS}/{corner_lib} mos_{corner}", *body, ng_dc, ".end", ""]))
                (work / "lt" / f"{name}.net").write_text("\n".join(
                    [f"* {name}", f'.lib "{LT_LIB}" {corner}', *body, lt_dc, ".end", ""]))
                curves.append({"name": name, "device": dev, "corner": corner, "temp": temp, "l_um": l,
                               "w_um": w, "kind": kind, "bias": bias})
    return curves


def read_raw(path: Path) -> dict[str, list[float]]:
    """First plot of a binary ngspice or LTspice raw file (real data only)."""
    data = path.read_bytes()
    enc = "utf-16-le" if data[1:2] == b"\0" else "latin-1"
    header, marker, body = data.partition("Binary:\n".encode(enc))
    if not marker:
        raise ValueError("no binary plot")
    header = header.decode(enc)
    nvar = int(re.search(r"No\. Variables:\s*(\d+)", header)[1])
    npts = int(re.search(r"No\. Points:\s*(\d+)", header)[1])
    names = [ln.split()[1].lower() for ln in header.rsplit("Variables:\n", 1)[-1].splitlines() if ln.strip()]
    ltspice = "Command: ngspice" not in header and len(body) < 8 * npts * nvar
    cols = [[] for _ in range(nvar)]
    row = 8 + 4 * (nvar - 1) if ltspice else 8 * nvar
    if npts == 0 or len(body) < row * npts:
        raise ValueError(f"truncated plot ({npts} points)")
    for p in range(npts):
        chunk = body[p * row:(p + 1) * row]
        values = (struct.unpack("<d", chunk[:8]) + struct.unpack(f"<{nvar - 1}f", chunk[8:])) if ltspice \
            else struct.unpack(f"<{nvar}d", chunk)
        for c, v in zip(cols, values):
            c.append(v)
    out = {}
    for n, c in zip(names, cols):
        out[f"i({n[:-7]})" if n.endswith("#branch") else n] = c
    return out


def interp(x: float, xs: list[float], ys: list[float]) -> float:
    pts = sorted(zip(xs, ys))
    tol = 1e-9 * max(abs(pts[0][0]), abs(pts[-1][0]), 1.0)   # sweep ends differ by rounding
    x = min(max(x, pts[0][0]), pts[-1][0]) if pts[0][0] - tol <= x <= pts[-1][0] + tol else x
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    raise ValueError(f"{x} outside the LTspice sweep")


def compare(work: Path, curves: list[dict]) -> None:
    for c in curves:
        try:
            ng = read_raw(work / "ng" / f"{c['name']}.raw")
            lt = read_raw(work / "lt" / f"{c['name']}.raw")
        except (OSError, ValueError) as exc:
            c.update(ok=False, error=str(exc))
            continue
        xn, yn = next(iter(ng.values())), [abs(v) for v in ng["i(vd)"]]
        xl, yl = next(iter(lt.values())), [abs(v) for v in lt["i(vd)"]]
        peak = max(yn)
        try:
            ylt = [interp(x, xl, yl) for x in xn]
        except ValueError as exc:
            c.update(ok=False, error=str(exc))
            continue
        floor = max(1e-9, 1e-3 * peak)
        rel = max((abs(a / b - 1) for a, b in zip(ylt, yn) if b > floor), default=0.0)
        c.update(ok=True, rel_pct=100 * rel, norm_pct=100 * max(abs(a - b) for a, b in zip(ylt, yn)) / peak,
                 peak_a=peak)


def group_name(c: dict) -> str:
    if c["corner"] != "tt":
        return f"{c['corner'].upper()}, 27 C, Lmin, W = 1 um"
    if c["temp"] != 27:
        return f"TT, {c['temp']} C, Lmin and L = 1 um"
    return "TT, 27 C, four sizes"


def report(work: Path, curves: list[dict], limit: float) -> bool:
    groups: dict[tuple[str, str], list[dict]] = {}
    for c in curves:
        groups.setdefault((c["device"], group_name(c)), []).append(c)
    lines = ["# IHP SG13G2 MOSFETs: LTspice against ngspice PSP", "",
             f"Generated by `tests/ihp_mos_sweeps.py`. Relative error is taken where the ngspice |Id| is above "
             f"1 nA and above 0.1% of the curve's peak. The pass limit is {limit:g}%.", "",
             "| Device | Set | Curves | Failed | Max rel. error | Max error / peak |", "| --- | --- | --- | --- | --- | --- |"]
    ok_all = True
    for (dev, name), cs in groups.items():
        good = [c for c in cs if c["ok"]]
        bad = len(cs) - len(good)
        rel = max((c["rel_pct"] for c in good), default=float("nan"))
        norm = max((c["norm_pct"] for c in good), default=float("nan"))
        ok_all &= bad == 0 and rel <= limit
        lines.append(f"| {dev} | {name} | {len(cs)} | {bad} | {rel:.3f}% | {norm:.3f}% |")
    failed = [c for c in curves if not c["ok"]]
    if failed:
        lines += ["", "Failed curves:", ""] + [f"- `{c['name']}`: {c['error']}" for c in failed]
    (work / "report.md").write_text("\n".join(lines) + "\n")
    (work / "summary.json").write_text(json.dumps(curves, indent=1) + "\n")
    print("\n".join(lines))
    return ok_all


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--work", type=Path, default=ROOT / "test-results" / "ihp_mos_sweeps")
    ap.add_argument("--timeout", type=int, default=300, help="seconds per LTspice deck")
    ap.add_argument("--limit", type=float, default=0.5, help="pass limit on relative error, percent")
    ap.add_argument("--compare-only", action="store_true", help="reuse the simulation results in --work")
    args = ap.parse_args()
    work = args.work.resolve()
    if args.compare_only:
        curves = [dict(c) for c in json.loads((work / "summary.json").read_text())]
        for c in curves:
            for k in ("ok", "error", "rel_pct", "norm_pct", "peak_a"):
                c.pop(k, None)
        compare(work, curves)
        return 0 if report(work, curves, args.limit) else 1
    curves = write_decks(work)
    print(f"{len(curves)} curves; running ngspice", flush=True)
    uid = f"{os.getuid()}:{os.getgid()}"
    subprocess.run(["docker", "run", "--rm", "--user", uid, "-v", f"{work}:/work", NG_IMAGE, "--skip",
                    "bash", "-c", NG_SCRIPT], check=True, stdout=subprocess.DEVNULL)
    print("running LTspice (about 15 s per curve)", flush=True)
    subprocess.run(["docker", "run", "--rm", "-e", f"TMO={args.timeout}", "-e", f"HOST_UID={os.getuid()}",
                    "-e", f"HOST_GID={os.getgid()}", "-v", f"{work}:/work", "-v", f"{ROOT}:/repo:ro",
                    "--entrypoint", "bash", LT_IMAGE, "-c", LT_SCRIPT], check=True)
    compare(work, curves)
    return 0 if report(work, curves, args.limit) else 1


if __name__ == "__main__":
    sys.exit(main())
