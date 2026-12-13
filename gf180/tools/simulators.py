"""Batch runner and log reader adapted from the sky130 validation harness."""
from __future__ import annotations

import os
import subprocess
import re
import struct
from pathlib import Path


LTSPICE = Path(os.environ.get("LTSPICE_EXE", r"C:\Program Files\ADI\LTspice\LTspice.exe"))
CONTAINER = os.environ.get("LTSPICE_PDK_CONTAINER", "iic-osic-tools_xvnc")
CONTAINER_NGSPICE = "/foss/tools/bin/ngspice"
CONTAINER_MODELS = "/foss/pdks/gf180mcuD/libs.tech/ngspice"


def read_log(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    if len(data) > 1 and data[1] == 0:
        return data.decode("utf-16-le")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def run_lt(exe: Path, net: Path, timeout: int = 90) -> tuple[int, str]:
    log = net.with_suffix(".log")
    for suffix in (".log", ".raw", ".op.raw"):
        net.with_suffix(suffix).unlink(missing_ok=True)
    result = subprocess.run([str(exe.resolve()), "-b", net.name], cwd=net.parent, timeout=timeout)
    if not log.exists():
        raise RuntimeError(f"LTspice exited {result.returncode} without producing {log}")
    return result.returncode, read_log(log)


def read_lt_single_point(path: Path) -> dict[str, complex | float]:
    """Read a one-point LTspice OP or AC binary plot, using the sky130 raw layout."""
    data = path.read_bytes()
    encoding = "utf-16-le" if data[1:2] == b"\0" else "latin-1"
    raw_header, marker, values = data.partition("Binary:\n".encode(encoding))
    header = raw_header.decode(encoding)
    names = re.findall(r"^\s*\d+\s+(\S+)\s+\S+\s*$", header.split("Variables:\n")[-1], re.M)
    count = len(names)
    if not marker or not count or not re.search(r"^No\. Points:\s+1\s*$", header, re.M):
        raise ValueError(f"Expected a single binary plot point in {path}")
    if re.search(r"^Flags:.*\bcomplex\b", header, re.M):
        parts = struct.unpack(f"<{count * 2}d", values)
        decoded = [complex(real, imag) for real, imag in zip(parts[::2], parts[1::2])]
    else:
        layout = f"<{count}d" if len(values) == count * 8 else f"<d{count - 1}f"
        decoded = struct.unpack(layout, values)
    return dict(zip((name.lower() for name in names), decoded, strict=True))


def docker_exec(container: str, *args: str, stdin: str | None = None) -> str:
    result = subprocess.run(["docker", "exec", "-i", container, *args], input=stdin,
                            capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise RuntimeError(f"docker exec failed ({result.returncode}):\n{result.stdout}{result.stderr}")
    return result.stdout + result.stderr
