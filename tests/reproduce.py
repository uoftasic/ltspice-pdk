"""Regenerate every converter output and compare it with the committed files.

Two properties are checked:

  * deterministic: running the generators twice gives the same bytes for every
    output file (ZIPs compared by their member contents, since a ZIP header
    records the host OS);
  * up to date: the regenerated files match what is committed, after
    normalising CRLF line endings (the committed files were written on
    Windows) and comparing ZIPs by member contents. A text file whose only
    differences are numbers within 1e-9 relative passes with a note: the IHP
    MOS-capacitor fit is evaluated with NumPy, and its last printed digit can
    differ between platforms.
"""
from __future__ import annotations

import hashlib
import io
import re
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

GENERATORS = (
    ("sky130", ["tools/inventory.py"]),
    ("sky130", ["tools/convert.py"]),
    ("sky130", ["tools/convert_passives.py"]),
    ("sky130", ["tools/convert_stdcells.py"]),
    ("sky130", ["tools/symbols.py"]),
    ("gf180", ["tools/convert.py"]),
    ("gf180", ["tools/convert_stdcells.py"]),
    ("ihpsg13", ["-B", "tools/build.py"]),
    (".", ["tools/package_pdks.py"]),
)
NUMBER = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")
NUMERIC_REL_TOL = 1e-9


@dataclass
class Result:
    name: str
    passed: bool
    message: str


def output_files(repo: Path) -> list[Path]:
    tracked = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", ":(glob)*/out/**", "downloads"],
                             capture_output=True, check=True).stdout.split(b"\0")
    return [repo / t.decode() for t in tracked if t]


def zip_members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {name: z.read(name) for name in z.namelist()}


def fingerprint(path: Path) -> str:
    data = path.read_bytes() if path.exists() else b"<missing>"
    if path.suffix == ".zip" and data != b"<missing>":
        h = hashlib.sha256()
        for name, member in sorted(zip_members(data).items()):
            h.update(name.encode() + b"\0" + hashlib.sha256(member).digest())
        return h.hexdigest()
    return hashlib.sha256(data).hexdigest()


def snapshot(files: list[Path]) -> dict[Path, bytes]:
    return {f: f.read_bytes() if f.exists() else b"" for f in files}


def numbers_close(a: str, b: str) -> bool:
    if NUMBER.sub("#", a) != NUMBER.sub("#", b):
        return False
    for x, y in zip(NUMBER.findall(a), NUMBER.findall(b)):
        fx, fy = float(x), float(y)
        if abs(fx - fy) > NUMERIC_REL_TOL * max(abs(fx), abs(fy)):
            return False
    return True


def compare(committed: bytes, regenerated: bytes, suffix: str) -> str | None:
    """None when equal, 'numeric' when equal within tolerance, else a reason."""
    if committed == regenerated:
        return None
    if suffix == ".zip":
        a, b = zip_members(committed), zip_members(regenerated)
        if a.keys() != b.keys():
            return f"members differ: {sorted(a.keys() ^ b.keys())[:5]}"
        worst = None
        for name in a:
            r = compare(a[name], b[name], Path(name).suffix)
            if r and r != "numeric":
                return f"{name}: {r}"
            worst = worst or r
        return worst
    a, b = committed.replace(b"\r\n", b"\n"), regenerated.replace(b"\r\n", b"\n")
    if a == b:
        return None
    try:
        ta, tb = a.decode("utf-8"), b.decode("utf-8")
    except UnicodeDecodeError:
        return "binary content differs"
    if numbers_close(ta, tb):
        return "numeric"
    for i, (la, lb) in enumerate(zip(ta.splitlines(), tb.splitlines()), 1):
        if la != lb and not numbers_close(la, lb):
            return f"line {i} differs"
    return "line count differs"


def manifest_diff_is_numeric(committed: bytes, regenerated: bytes, numeric_names: set[str]) -> bool:
    import json
    try:
        a, b = json.loads(committed), json.loads(regenerated)
    except ValueError:
        return False

    def leaves(d, prefix=()):
        if isinstance(d, dict):
            for k, v in d.items():
                yield from leaves(v, prefix + (k,))
        else:
            yield prefix, d

    la, lb = dict(leaves(a)), dict(leaves(b))
    if la.keys() != lb.keys():
        return False
    changed = [k for k in la if la[k] != lb[k]]
    return all(Path(k[-1]).name in numeric_names for k in changed)


def regenerate(repo: Path, log: Path) -> list[Result]:
    results = []
    with open(log, "a", encoding="utf-8") as fh:
        for project, args in GENERATORS:
            name = f"generate {project}/{args[-1]}"
            fh.write(f"\n===== {name}\n")
            fh.flush()
            r = subprocess.run([sys.executable, *args], cwd=repo / project, stdout=fh, stderr=subprocess.STDOUT)
            results.append(Result(name, r.returncode == 0, f"exit {r.returncode}; log in {log.name}"))
    return results


def run(repo: Path, results_dir: Path) -> list[Result]:
    files = output_files(repo)
    committed = snapshot(files)
    log = results_dir / "regenerate.log"
    log.write_text("")
    results = regenerate(repo, log)
    first = {f: fingerprint(f) for f in files}
    results += regenerate(repo, log)
    second = {f: fingerprint(f) for f in files}

    changed = [f.relative_to(repo).as_posix() for f in files if first[f] != second[f]]
    results.append(Result("deterministic: two runs give the same output", not changed,
                          f"{len(files)} files compared" + (f"; differ: {changed[:10]}" if changed else "")))

    for project in ("sky130", "gf180", "ihpsg13", "downloads"):
        subset = [f for f in files if f.relative_to(repo).parts[0] == project]
        failures, numeric = [], []
        for f in subset:
            r = compare(committed[f], f.read_bytes() if f.exists() else b"", f.suffix)
            if r == "numeric":
                numeric.append(f.relative_to(repo).as_posix())
            elif r:
                failures.append(f"{f.relative_to(repo).as_posix()}: {r}")
        # A MANIFEST.json records each output's SHA-256, so an output that differs only
        # within the numeric tolerance changes its manifest entry too. Accept a manifest
        # whose only differing entries belong to such outputs.
        numeric_names = {Path(n).name for n in numeric}
        for item in list(failures):
            path = item.split(":")[0]
            if Path(path).name == "MANIFEST.json":
                f = repo / path
                if manifest_diff_is_numeric(committed[f], f.read_bytes(), numeric_names):
                    failures.remove(item)
                    numeric.append(path)
        if not subset:
            failures.append("no committed files found to compare")
        msg = f"{len(subset)} committed files compared"
        if numeric:
            msg += f"; within {NUMERIC_REL_TOL:g} relative: {numeric}"
        if failures:
            msg += f"; out of date: {failures[:10]}"
        results.append(Result(f"up to date: {project}", not failures, msg))

    # Put the committed files back, so later stages test what is committed
    # rather than this run's regeneration.
    for f, data in committed.items():
        f.write_bytes(data)
    return results
