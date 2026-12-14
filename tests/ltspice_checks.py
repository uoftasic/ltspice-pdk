"""Optional LTspice stage: install the download ZIPs and run their examples in LTspice.

Runs in the image built from docker/ltspice (LTspice under Wine), as root, with
the Wine prefix at $WINEPREFIX. For each ZIP it merges lib/ into the LTspice
User Files folder the way the README tells users to, runs every shipped
example in batch mode (-b), and checks that:

  * LTspice exits, writes a log, and the log reports no errors;
  * each .meas result in tests/example_reference.json is within 1 % of the
    ngspice reference. The two simulators use different time-step control, so
    0.1 % (the ngspice-to-ngspice limit) would be too tight.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

LT_REL_TOL = 1e-2
PACKAGES = {"sky130": "sky130.zip", "gf180": "gf180.zip", "ihpsg13": "ihpsg13.zip"}
PACKAGE_DIR = {"sky130": "sky130", "gf180": "gf180", "ihpsg13": "ihp-sg13g2"}


@dataclass
class Result:
    name: str
    passed: bool
    message: str
    data: dict = field(default_factory=dict)


def read_log(path: Path) -> str:
    data = path.read_bytes()
    if data.count(b"\0") > len(data) // 4:
        return data.decode("utf-16-le", errors="replace")
    return data.decode("utf-8", errors="replace")


def parse_meas(log: str) -> dict[str, float]:
    """LTspice writes 'name: <expr>=<value> FROM ... TO ...' or 'name=<value>'."""
    out = {}
    for line in log.splitlines():
        m = re.match(r"^(\w+)\s*:\s*.*?=\s*([-+]?[0-9.]+(?:e[-+]?\d+)?)", line.strip(), re.IGNORECASE) or \
            re.match(r"^(\w+)\s*=\s*([-+]?[0-9.]+(?:e[-+]?\d+)?)", line.strip(), re.IGNORECASE)
        if m:
            out[m.group(1).lower()] = float(m.group(2))
    return out


def run(repo: Path, results: Path) -> list[Result]:
    prefix = Path(os.environ.get("WINEPREFIX", "/opt/wine"))
    user_files = prefix / "drive_c" / "users" / "root" / "Documents" / "LTspice"
    reference = json.loads((repo / "tests" / "example_reference.json").read_text())
    exe = os.environ.get("LTSPICE_EXE", r"C:\LT\LTspice.exe")
    out = []
    installer = Path("/opt/ltspice/installer.sha256")
    version = installer.read_text().strip() if installer.exists() else "unknown"
    for project, archive in PACKAGES.items():
        with zipfile.ZipFile(repo / "downloads" / archive) as z:
            for member in z.namelist():
                if member.startswith("lib/"):
                    target = user_files / member
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(member))
        examples = sorted((user_files / "lib" / "sub" / PACKAGE_DIR[project] / "examples").glob("*"))
        for deck in [e for e in examples if e.suffix.lower() in (".net", ".cir")]:
            rel = f"{project}/out/examples/{deck.name}"
            log = deck.with_suffix(".log")
            log.unlink(missing_ok=True)
            r = subprocess.run(["xvfb-run", "-a", "wine", exe, "-b", deck.name], cwd=deck.parent,
                               capture_output=True, timeout=900)
            if not log.exists():
                out.append(Result(f"LTspice runs {rel}", False, f"no log (exit {r.returncode})"))
                continue
            text = read_log(log)
            shutil.copy(log, results / f"ltspice_{project}_{log.name}")
            errors = [l for l in text.splitlines() if re.search(r"\berror\b", l, re.IGNORECASE)]
            meas = parse_meas(text)
            want = {k: v for k, v in reference.get(rel, {}).items()}
            bad = [k for k, v in want.items() if k not in meas or abs(meas[k] - v) > LT_REL_TOL * abs(v)]
            msg = f"{len(errors)} error lines"
            if want:
                msg += "; " + "; ".join(f"{k} {meas.get(k, float('nan')) * 1e12:.2f} ps "
                                        f"(ngspice {v * 1e12:.2f} ps)" for k, v in want.items())
            out.append(Result(f"LTspice runs {rel}", not errors and not bad, msg,
                              {"measured": meas, "installer_sha256": version}))
    return out
