"""Run the test suite and write JUnit XML, TAP and JSON summaries.

Normally started by scripts/test-in-docker.sh, which runs it on a copy of the
working tree inside the pinned iic-osic-tools image. Running it directly
regenerates files in the tree you point it at, so use a scratch copy.

    python3 tests/run_all.py --repo /tmp/work --results ./test-results [--stages ...]

Stages, in order: fetch, reproduce, licenses, symbols, ngspice, ltspice.
The default is every stage except ltspice, which needs the LTspice image.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

sys.path.insert(0, str(Path(__file__).resolve().parent))

STAGES = ("fetch", "reproduce", "licenses", "symbols", "ngspice", "ltspice")
DEFAULT_STAGES = STAGES[:-1]


@dataclass
class Test:
    stage: str
    name: str
    passed: bool
    message: str
    seconds: float = 0.0
    data: dict = field(default_factory=dict)


def stage_fetch(repo: Path, results: Path) -> list[Test]:
    t0 = time.time()
    r = subprocess.run([sys.executable, "tools/fetch_pdks.py"], cwd=repo, capture_output=True, text=True)
    msg = (r.stdout + r.stderr).strip().replace("\n", "; ")
    return [Test("fetch", "PDK inputs match the lock files", r.returncode == 0, msg, time.time() - t0)]


def stage_reproduce(repo: Path, results: Path) -> list[Test]:
    import reproduce
    t0 = time.time()
    out = reproduce.run(repo, results)
    dt = (time.time() - t0) / max(1, len(out))
    return [Test("reproduce", r.name, r.passed, r.message, dt) for r in out]


def stage_licenses(repo: Path, results: Path) -> list[Test]:
    import check_licenses
    return [Test("licenses", r.name, r.passed, r.message) for r in check_licenses.run(repo)]


def stage_symbols(repo: Path, results: Path) -> list[Test]:
    import check_symbols
    check_symbols.ROOT = repo
    tests = []
    for project in check_symbols.PROJECTS:
        rows = check_symbols.check(project)
        bad = [f"{rel}: {why}" for rel, why in rows if why]
        tests.append(Test("symbols", f"{project}: symbol pins match subcircuit ports", not bad,
                          f"{len(rows) - len(bad)} of {len(rows)} symbols match" + (f"; {bad[:10]}" if bad else "")))
    return tests


def stage_ngspice(repo: Path, results: Path, jobs: int, quick: bool) -> list[Test]:
    import ngspice_compare
    out = []
    for case in ngspice_compare.run(repo, Path("/tmp/ltspice-pdk-ngspice"), jobs, quick):
        out.append(Test("ngspice", case.name, case.passed, case.message, data=case.metrics))
    return out


def stage_ltspice(repo: Path, results: Path) -> list[Test]:
    import ltspice_checks
    return [Test("ltspice", r.name, r.passed, r.message, data=r.data) for r in ltspice_checks.run(repo, results)]


def write_reports(tests: list[Test], results: Path, elapsed: float) -> None:
    results.mkdir(parents=True, exist_ok=True)
    lines = ["TAP version 13", f"1..{len(tests)}"]
    for i, t in enumerate(tests, 1):
        lines.append(f"{'ok' if t.passed else 'not ok'} {i} - [{t.stage}] {t.name}")
        if t.message:
            lines += ["  ---", f"  message: {json.dumps(t.message)}", "  ..."]
    (results / "results.tap").write_text("\n".join(lines) + "\n")

    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           f'<testsuites name="ltspice-pdk" tests="{len(tests)}" failures="{sum(not t.passed for t in tests)}" '
           f'time="{elapsed:.1f}">']
    for stage in dict.fromkeys(t.stage for t in tests):
        group = [t for t in tests if t.stage == stage]
        xml.append(f'  <testsuite name={quoteattr(stage)} tests="{len(group)}" '
                   f'failures="{sum(not t.passed for t in group)}" time="{sum(t.seconds for t in group):.1f}">')
        for t in group:
            xml.append(f'    <testcase classname={quoteattr("ltspice-pdk." + stage)} name={quoteattr(t.name)} '
                       f'time="{t.seconds:.1f}">')
            if not t.passed:
                xml.append(f'      <failure message={quoteattr(t.message[:500])}>{escape(t.message)}</failure>')
            else:
                xml.append(f"      <system-out>{escape(t.message)}</system-out>")
            xml.append("    </testcase>")
        xml.append("  </testsuite>")
    xml.append("</testsuites>")
    (results / "junit.xml").write_text("\n".join(xml) + "\n")

    summary = {"tests": len(tests), "failed": sum(not t.passed for t in tests), "seconds": round(elapsed, 1),
               "results": [t.__dict__ for t in tests]}
    (results / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--results", type=Path, default=Path("test-results"))
    parser.add_argument("--stages", nargs="+", choices=STAGES, default=list(DEFAULT_STAGES))
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1),
                        help="parallel ngspice cases (default: CPU count - 1)")
    parser.add_argument("--quick", action="store_true", help="ngspice: 6 DC cases and 2 inverters only")
    args = parser.parse_args()
    repo, results = args.repo.resolve(), args.results.resolve()
    results.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    tests: list[Test] = []
    for stage in STAGES:
        if stage not in args.stages:
            continue
        print(f"== {stage}", flush=True)
        s0 = time.time()
        if stage == "ngspice":
            new = stage_ngspice(repo, results, args.jobs, args.quick)
        else:
            new = globals()[f"stage_{stage}"](repo, results)
        for t in new:
            print(f"{'ok    ' if t.passed else 'FAILED'} {t.name}: {t.message}", flush=True)
        print(f"   {stage}: {sum(t.passed for t in new)}/{len(new)} passed in {time.time() - s0:.0f} s", flush=True)
        tests += new
        if stage == "fetch" and not all(t.passed for t in new):
            print("PDK inputs could not be fetched; later stages need them, stopping.", flush=True)
            break
    write_reports(tests, results, time.time() - t0)
    failed = sum(not t.passed for t in tests)
    print(f"\n{len(tests) - failed} of {len(tests)} tests passed in {time.time() - t0:.0f} s; "
          f"reports in {results}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
