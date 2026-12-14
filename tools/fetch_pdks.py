"""Copy the pinned PDK input files into each converter's pdk/ snapshot.

The converters read their inputs from <project>/pdk/ (and sky130 also from
sky130/out/stdcells/_src/). Those files are verbatim copies of an installed
PDK, so they are not committed. Each <project>/pdk.lock.json lists every file,
the path it comes from in the installed PDK, and its SHA-256. This script
copies the files and refuses any whose bytes differ from the lock.

    python tools/fetch_pdks.py                       # PDKs installed under $PDK_ROOT or /foss/pdks
    python tools/fetch_pdks.py --pdk-root D:\\pdks    # another local install
    python tools/fetch_pdks.py --container NAME      # read them from a running iic-osic-tools container

--container defaults to $LTSPICE_PDK_CONTAINER when that is set. The lock files
were made from the iic-osic-tools 2026.11 image.
"""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ("sky130", "gf180", "ihpsg13")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_local(pdk_root, pdk, sources):
    base = Path(pdk_root) / pdk
    for source in sources:
        path = base / PurePosixPath(source)
        yield source, path.read_bytes() if path.is_file() else None


def read_container(container, pdk_root, pdk, sources):
    base = f"{pdk_root}/{pdk}"
    result = subprocess.run(
        ["docker", "exec", "-i", container, "tar", "-C", base, "-cf", "-", "-T", "-"],
        input="\n".join(sources).encode(), capture_output=True)
    if result.returncode != 0:
        sys.exit(f"docker exec {container}: {result.stderr.decode(errors='replace').strip()}")
    found = {}
    with tarfile.open(fileobj=io.BytesIO(result.stdout)) as tar:
        for member in tar:
            if member.isfile():
                found[member.name.removeprefix("./")] = tar.extractfile(member).read()
    for source in sources:
        yield source, found.get(source)


def fetch(project, args):
    lock = json.loads((ROOT / project / "pdk.lock.json").read_text(encoding="utf-8"))
    entries = lock["files"]
    by_source = {}
    for dest, entry in entries.items():
        by_source.setdefault(entry["source"], []).append((dest, entry["sha256"]))
    sources = sorted(by_source)
    if args.container:
        reader = read_container(args.container, args.pdk_root, lock["pdk"], sources)
    else:
        reader = read_local(args.pdk_root, lock["pdk"], sources)

    bad = []
    written = 0
    for source, data in reader:
        for dest, digest in by_source[source]:
            if data is None:
                bad.append(f"missing {source}")
                continue
            if sha256(data) != digest:
                bad.append(f"changed {source}")
                continue
            target = ROOT / project / PurePosixPath(dest)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.is_file() or target.read_bytes() != data:
                target.write_bytes(data)
            written += 1
    print(f"{project}: {written} of {len(entries)} files from {lock['pdk']}")
    return bad


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("projects", nargs="*", metavar="PROJECT",
                        help="sky130, gf180 or ihpsg13 (default: all three)")
    parser.add_argument("--pdk-root", default=os.environ.get("PDK_ROOT", "/foss/pdks"),
                        help="directory holding sky130A, gf180mcuD and ihp-sg13g2, on this machine or in "
                             "the container (default: $PDK_ROOT or /foss/pdks)")
    parser.add_argument("--container", default=os.environ.get("LTSPICE_PDK_CONTAINER"),
                        help="read the PDK from this running Docker container (default: $LTSPICE_PDK_CONTAINER)")
    args = parser.parse_args()
    unknown = set(args.projects) - set(PROJECTS)
    if unknown:
        parser.error(f"unknown project {', '.join(sorted(unknown))}; choose from {', '.join(PROJECTS)}")
    args.projects = args.projects or list(PROJECTS)

    problems = []
    for project in args.projects:
        problems += [f"{project}: {p}" for p in fetch(project, args)]
    if problems:
        print(f"{len(problems)} files do not match the lock; the installed PDK is a different version:",
              *problems[:20], sep="\n  ", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
