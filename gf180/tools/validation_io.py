"""Run identical analysis fixtures against the installed PDK and the generated library."""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import numpy as np

from simulators import CONTAINER_MODELS, CONTAINER_NGSPICE, run_lt


def raw(data: bytes) -> dict[str, np.ndarray]:
    """Read a single ngspice or LTspice raw plot, adapted from the sky130 harness."""
    encoding = "utf-16-le" if data[1:2] == b"\0" else "latin-1"
    header, marker, body = data.partition("Binary:\n".encode(encoding))
    if not marker:
        raise ValueError("Simulator did not produce a binary raw plot")
    header = header.decode(encoding)
    nvar = int(re.search(r"No\. Variables:\s*(\d+)", header)[1])
    npts = int(re.search(r"No\. Points:\s*(\d+)", header)[1])
    flags = re.search(r"Flags:([^\n]*)", header)[1]
    names = [line.split()[1].lower() for line in header.rsplit("Variables:\n", 1)[-1].splitlines() if line.strip()]
    if len(names) != nvar or not npts:
        raise ValueError("Incomplete raw plot header")
    if "complex" in flags:
        values = np.frombuffer(body[:16 * npts * nvar], dtype="<c16").reshape(npts, nvar)
    elif len(body) >= 8 * npts * nvar:
        values = np.frombuffer(body[:8 * npts * nvar], dtype="<f8").reshape(npts, nvar)
    else:
        layout = np.dtype([("x", "<f8"), ("y", "<f4", (nvar - 1,))])
        series = np.frombuffer(body, dtype=layout)
        values = np.column_stack([series["x"], series["y"]])
    return dict(zip(names, values.T, strict=True))


def ng_libraries(corner: str, families: set[str]) -> list[str]:
    path = CONTAINER_MODELS
    mos = "typical" if corner == "tt" else corner
    active = corner if corner in {"ss", "ff"} else "typical"
    sections = {"mos": mos, "diode": f"diode_{active}", "bjt": f"bjt_{active}", "res": "res_typical",
                "mim": "mimcap_typical", "legacy": "cap_mim", "moscap": "moscap_typical"}
    lines = [f".include {path}/design.ngspice"]
    lines.extend(f".lib {path}/sm141064.ngspice {section}" for family, section in sections.items() if family in families)
    if "ldmos" in families:
        lines.append(f".lib {path}/smbb000149.ngspice {mos}")
    return lines


NG_SCRIPT = r'''
run=$(mktemp -d) || exit 1
trap 'rm -f "$run/reference.raw" "$run/reference.log"; rmdir "$run"' EXIT
cd "$run" || exit 1
"$1" -n -b -r reference.raw /dev/stdin >reference.log 2>&1
status=$?
cat reference.log >&2
if [ "$status" -ne 0 ] || [ ! -s reference.raw ]; then exit 1; fi
cat reference.raw
'''


class Runner:
    def __init__(self, exe: Path, container: str, library: Path, out: Path, reuse: bool = False,
                 gmin: str = "1e-12", abstol: str = "1e-16"):
        self.exe = exe
        self.container = container
        self.library = library.resolve()
        self.out = out
        self.reuse = reuse
        self.gmin = gmin
        self.abstol = abstol
        manifest = self.library.with_name("MANIFEST.json")
        self.library_hash = hashlib.sha256((manifest if manifest.exists() else self.library).read_bytes()).hexdigest()

    def comparison(self, name: str, title: str, corner: str, temperature: int, families: set[str],
                   ng_body: list[str], lt_body: list[str], probes: list[str], analysis: str,
                   require_equal_samples: bool = True) -> tuple[dict, dict]:
        common = [f".temp {temperature}", f".options reltol=1e-6 abstol={self.abstol} vntol=1e-9 gmin={self.gmin}"]
        saved = [".save " + " ".join(probes[i:i+20]) for i in range(0, len(probes), 20)]
        def deck(includes, body, extras=()):
            return "\n".join([f"* {title}", *includes, *common, *extras, *body, *saved, analysis, ".end", ""])
        reference = deck(ng_libraries(corner, families), ng_body)
        converted = deck([f'.lib "{self.library.as_posix()}" {corner}'], lt_body,
                         (f"* Library build SHA-256 {self.library_hash}", ".options numdgt=15 plotwinsize=0"))
        ng_dir, lt_dir = self.out / "ngspice", self.out / "ltspice"
        for folder in (ng_dir, lt_dir):
            folder.mkdir(parents=True, exist_ok=True)
        ng_net, lt_net = ng_dir / f"{name}.cir", lt_dir / f"{name}.net"
        ng_raw, lt_raw = ng_net.with_suffix(".raw"), lt_net.with_suffix(".raw")
        if self.reuse and self.has_fixture(ng_net, ng_raw, reference) and self.has_fixture(lt_net, lt_raw, converted):
            return raw(ng_raw.read_bytes()), raw(lt_raw.read_bytes())
        ng_net.write_text(reference, encoding="ascii", newline="\n")
        lt_net.write_text(converted, encoding="ascii", newline="\n")
        result = subprocess.run(["docker", "exec", "-i", self.container, "sh", "-c", NG_SCRIPT, "ngspice", CONTAINER_NGSPICE],
                                input=reference.encode("ascii"), capture_output=True, timeout=240)
        ng_net.with_suffix(".log").write_bytes(result.stderr)
        if result.returncode:
            raise RuntimeError(f"ngspice failed on {ng_net}: {result.stderr.decode('utf-8', errors='replace')[-700:]}")
        ng_raw.write_bytes(result.stdout)
        status, log = run_lt(self.exe, lt_net, timeout=240)
        if status or not lt_raw.is_file():
            raise RuntimeError(f"LTspice failed on {lt_net}: {log[-1300:]}")
        a, b = raw(result.stdout), raw(lt_raw.read_bytes())
        for probe in probes:
            key = probe.lower()
            if key not in a or key not in b:
                raise ValueError(f"{name}: missing measurement vector {probe}")
            if require_equal_samples and len(a[key]) != len(b[key]):
                raise ValueError(f"{name}: mismatched sample count for {probe}")
        return a, b

    @staticmethod
    def has_fixture(net: Path, output: Path, expected: str) -> bool:
        return output.is_file() and net.is_file() and net.read_text(encoding="ascii") == expected
