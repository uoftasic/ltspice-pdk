"""Upstream licence and notice checks for the PDK-derived files and the download ZIPs."""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

PACKAGES = {"sky130.zip": "sky130", "gf180.zip": "gf180", "ihpsg13.zip": "ihp-sg13g2"}
NOTICES = {"sky130": "sky130.txt", "gf180": "gf180.txt", "ihp-sg13g2": "ihp-sg13g2.txt"}


@dataclass
class Result:
    name: str
    passed: bool
    message: str


def index_only(text: str) -> bool:
    """True for a file that only selects sections and includes other files."""
    for line in text.splitlines():
        t = line.strip().lower()
        if t and not t.startswith(("*", ".lib", ".endl", ".include", ".inc")):
            return False
    return True


def apache_text(text: str) -> bool:
    return "Apache License" in text and "Version 2.0, January 2004" in text and "END OF TERMS AND CONDITIONS" in text


def run(repo: Path) -> list[Result]:
    # The repository's own licence is not decided yet, so there is no check for a top-level LICENSE.
    results = []

    apache = repo / "licenses" / "Apache-2.0.txt"
    results.append(Result("licenses/Apache-2.0.txt is the Apache-2.0 text",
                          apache.is_file() and apache_text(apache.read_text(encoding="utf-8", errors="replace")), ""))

    for name, notice in NOTICES.items():
        path = repo / "licenses" / notice
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        refs = re.findall(r"[\w.-]+/README\.md", text)
        missing = [r for r in refs if not (repo / r).is_file()]
        ok = bool(text) and "Copyright" in text and not missing
        results.append(Result(f"NOTICE for {name} names its source and existing docs", ok,
                              f"licenses/{notice}; references {refs}" + (f"; missing {missing}" if missing else "")))

    for archive, name in PACKAGES.items():
        path = repo / "downloads" / archive
        if not path.is_file():
            results.append(Result(f"{archive} carries LICENSE and NOTICE", False, "ZIP missing"))
            continue
        with zipfile.ZipFile(path) as z:
            members = set(z.namelist())
            lic_ok = f"lib/sub/{name}/LICENSE.txt" in members and apache_text(
                z.read(f"lib/sub/{name}/LICENSE.txt").decode("utf-8", errors="replace"))
            notice_ok = (f"lib/sub/{name}/NOTICE.txt" in members and
                         z.read(f"lib/sub/{name}/NOTICE.txt") == (repo / "licenses" / NOTICES[name]).read_bytes())
            libs = [m for m in members if m.endswith(".lib")]
            unattributed = []
            for m in libs:
                text = z.read(m).decode("utf-8", errors="replace")
                if index_only(text):
                    continue
                if not re.search(r"Apache|Copyright|SkyWater|GlobalFoundries|IHP", text[:2000]):
                    unattributed.append(m)
        results.append(Result(f"{archive} carries LICENSE and NOTICE", lic_ok and notice_ok,
                              f"LICENSE.txt {'ok' if lic_ok else 'missing or wrong'}, "
                              f"NOTICE.txt {'matches licenses/' + NOTICES[name] if notice_ok else 'missing or stale'}"))
        results.append(Result(f"{archive}: every .lib with model data names its source or licence in its header",
                              not unattributed, f"{len(libs)} libraries" +
                              (f"; no attribution in {sorted(unattributed)[:8]}" if unattributed else "")))
    return results
