"""Run the same deck in ngspice (PDK reference, in the container) and LTspice (this library)."""
from __future__ import annotations

import os
import gzip
import re
import subprocess
from pathlib import Path

import numpy as np

from common import LTSPICE_TEST_THREADS, OUT, lt_test_deck

LTSPICE = Path(os.environ.get("LTSPICE_EXE", r"C:\Program Files\ADI\LTspice\LTspice.exe"))
CONTAINER = os.environ.get("LTSPICE_PDK_CONTAINER", "chipalooza-sky130")
NG_MODELS = "/foss/pdks/ihp-sg13g2/libs.tech/ngspice/models"
NG_OSDI = "/foss/pdks/ihp-sg13g2/libs.tech/ngspice/osdi"
OSDI = ("psp103", "psp103_nqs", "r3_cmc", "mosvar", "cap_cmomi", "cap_cmomf")


def read_log(path: Path) -> str:
    data = path.read_bytes() if path.exists() else b""
    if len(data) > 1 and data[1] == 0:
        return data.decode("utf-16-le", "replace")
    return data.decode("latin-1")


def read_raw(data: bytes) -> dict[str, np.ndarray]:
    """Read the first plot of a binary raw file (ngspice or LTspice)."""
    enc = "utf-16-le" if data[1:2] == b"\0" else "latin-1"
    header, marker, body = data.partition("Binary:\n".encode(enc))
    if not marker:
        raise ValueError("no binary plot")
    header = header.decode(enc)
    nvar = int(re.search(r"No\. Variables:\s*(\d+)", header)[1])
    npts = int(re.search(r"No\. Points:\s*(\d+)", header)[1])
    flags = re.search(r"Flags:([^\n]*)", header)[1]
    names = [ln.split()[1].lower() for ln in header.rsplit("Variables:\n", 1)[-1].splitlines() if ln.strip()]
    if "complex" in flags:
        v = np.frombuffer(body[:16 * npts * nvar], dtype="<c16").reshape(npts, nvar)
    elif "Command: ngspice" in header or len(body) >= 8 * npts * nvar:
        if len(body) < 8 * npts * nvar:
            raise ValueError(f"Truncated ngspice plot: {len(body)} bytes for {npts} points and {nvar} variables")
        v = np.frombuffer(body[:8 * npts * nvar], dtype="<f8").reshape(npts, nvar)
    else:  # LTspice: double scale, float values
        dt = np.dtype([("x", "<f8"), ("y", "<f4", (nvar - 1,))])
        s = np.frombuffer(body[:dt.itemsize * npts], dtype=dt)
        v = np.column_stack([s["x"], s["y"]])
    return dict(zip(map(_norm, names), v.T))


def _norm(n: str) -> str:
    """ngspice writes 'vx#branch' and bare node names; map to LTspice-style i(vx) / v(node)."""
    if n.endswith("#branch"):
        return f"i({n[:-7]})"
    if "(" in n or "-" in n or n in ("frequency", "time"):
        return n
    return f"v({n})"


NG_SCRIPT = r'''
set -e
export OMP_NUM_THREADS=1
run=$(mktemp -d); cd "$run"
trap 'cd /; rm -rf "$run"' EXIT
for f in {osdi}; do printf "osdi '%s/%s.osdi'\n" "{dir}" "$f"; done > .spiceinit
printf 'set num_threads=1\n' >> .spiceinit
cat > deck.cir
timeout --kill-after=5s {timeout}s /foss/tools/bin/ngspice -b -r ref.raw deck.cir > ref.log 2>&1 || {{
    result=$?
    cat ref.log >&2
    if [ "$result" -eq 124 ] || [ "$result" -eq 137 ]; then printf 'ngspice timed out\n' >&2; fi
    exit "$result"
}}
cat ref.log >&2
gzip -c ref.raw
'''


def run_ngspice(deck: str, out: Path, name: str, timeout: int = 600) -> dict[str, np.ndarray]:
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.cir").write_text(deck, encoding="ascii", newline="\n")
    script = NG_SCRIPT.format(osdi=" ".join(OSDI), dir=NG_OSDI, timeout=timeout)
    r = subprocess.run(["docker", "exec", "-i", CONTAINER, "bash", "-c", script],
                       input=deck.encode("ascii"), capture_output=True, timeout=timeout + 30)
    (out / f"{name}.log").write_bytes(r.stderr)
    if r.returncode or not r.stdout:
        raise RuntimeError(f"ngspice failed on {name}:\n{r.stderr.decode(errors='replace')[-1500:]}")
    log = r.stderr.decode(errors="replace")
    # ngspice reports a non-converged point and keeps going with the last iterate: never accept that as a reference
    fatal = re.search(r"Timestep too small|simulation\(s\) aborted|(?m:^Error:)", log, re.I)
    if not fatal:
        last_recovery = max(log.lower().rfind(message) for message in (
            "gmin stepping completed", "source stepping completed", "transient op finished successfully"))
        fatal = re.search(r"source stepping failed|singular matrix", log[last_recovery + 1:], re.I)
    if fatal:
        raise RuntimeError(f"ngspice did not converge on {name} (see {out / (name + '.log')}):" + chr(10) + log[-1500:])
    try:
        data = gzip.decompress(r.stdout)
        result = read_raw(data)
    except (EOFError, OSError, ValueError) as exc:
        raise RuntimeError(f"Invalid ngspice raw plot on {name}: {exc}") from exc
    (out / f"{name}.raw").write_bytes(data)
    return result


def run_ltspice(deck: str, out: Path, name: str, timeout: int = 600) -> dict[str, np.ndarray]:
    out.mkdir(parents=True, exist_ok=True)
    net = out / f"{name}.net"
    net.write_text(lt_test_deck(deck), encoding="ascii", newline="\n")
    for suf in (".log", ".raw", ".op.raw"):
        net.with_suffix(suf).unlink(missing_ok=True)
    subprocess.run([str(LTSPICE), "-b", net.name], cwd=out, timeout=timeout)
    log = read_log(net.with_suffix(".log"))
    raw = net.with_suffix(".raw")
    recovery = log.rfind("succeeded in finding the operating point")
    recovered_messages = re.compile(
        r"^\s*(?:Direct Newton iteration failed|(?:Gmin|Source) stepping failed|"
        r"Initial Gmin=.* failed|Singular matrix:)", re.I)
    bad = []
    offset = 0
    for line in log.splitlines(keepends=True):
        if (re.search(r"error|fatal|singular|failed|cannot|unknown|undefined", line, re.I)
                and not (offset < recovery and recovered_messages.match(line))):
            bad.append(line.strip())
        offset += len(line)
    if not raw.exists() or bad:
        raise RuntimeError(f"LTspice problem on {name}:\n" + "\n".join(bad[:20]) + "\n" + log[-800:])
    reported = re.search(r"Maximum thread count:\s*(\d+)", log)
    if not reported or int(reported[1]) > LTSPICE_TEST_THREADS:
        raise RuntimeError(f"LTspice did not confirm the {LTSPICE_TEST_THREADS}-thread limit on {name}")
    return read_raw(raw.read_bytes())


def lt_warnings(out: Path, name: str) -> list[str]:
    log = read_log(out / f"{name}.log")
    return [l.strip() for l in log.splitlines() if re.search(r"warning|ignor|reset|unknown", l, re.I)]


def ng_lib(section_by_file: dict[str, str]) -> list[str]:
    return [f".lib {NG_MODELS}/{f} {s}" for f, s in section_by_file.items()]


def rel_err(a, b, floor):
    a, b = np.asarray(a), np.asarray(b)
    sel = np.abs(b) > floor
    if not sel.any():
        return 0.0
    return float(np.max(np.abs(a[sel] / b[sel] - 1)))
