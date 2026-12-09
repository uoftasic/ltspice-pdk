"""Probe LTspice's parser by model type, level and version using GF180 parameter names."""
from __future__ import annotations

import re
from pathlib import Path

from simulators import run_lt
from spice_expr import Evaluator, ExprError
from spice_parse import ModelCard, is_number


def group(card: ModelCard) -> tuple[str, str, str]:
    return card.mtype, card.get("level", ""), card.get("version", "")


FIXTURE = {
    "nmos": ("Vd d 0 0.1\nVg g 0 1.2\nM1 d g 0 0 probe l=2u w=10u", {}),
    "pmos": ("Vd d 0 -0.1\nVg g 0 -1.2\nM1 d g 0 0 probe l=2u w=10u", {}),
    "npn": ("Vc c 0 1\nVb b 0 0.6\nQ1 c b 0 0 probe", {"bf": "10", "is": "1e-17"}),
    "pnp": ("Vc c 0 -1\nVb b 0 -0.6\nQ1 c b 0 probe", {"bf": "2", "is": "1e-17"}),
    "d": ("Vd d 0 0.1\nD1 d 0 probe", {"is": "1e-14", "rs": "1"}),
    "r": ("Vr r 0 0.1\nR1 r 0 probe l=2u w=1u", {"rsh": "100"}),
    "c": ("Vc c 0 0.1\nC1 c 0 probe l=2u w=1u", {"cj": "1e-4"}),
}
BOUNDS = {"lmin": "0", "wmin": "0", "lmax": "1", "wmax": "1"}
SENTINEL = "gf180_unknown_probe_sentinel"
DIAGNOSTIC = re.compile(r"\.net\((\d+)\): Ignoring unknown model parameter[^\n]*\n[^\n]*?###>(.*?)<###",
                        re.I | re.S)
ASSIGNMENT = re.compile(r"\+\s*([a-z_][\w.]*)\s*=", re.I)
SYNTAX_ERROR = re.compile(r"\.net\((\d+)\): Syntax error", re.I)


def probe(groups: dict, nominal: dict, exe: Path, directory: Path) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    reports = {}
    for key, cards in sorted(groups.items()):
        mtype, level, version = key
        fixture, fixture_values = FIXTURE[mtype]
        stem = "_".join(part for part in key if part).replace(".", "p")
        parameter_names = sorted({name for card in cards for name, _ in card.params})
        values = {}
        if key in nominal and mtype in {"nmos", "pmos"}:
            card, params = nominal[key]
            evaluator = Evaluator(params)
            for name, value in card.params:
                try:
                    values[name] = value if is_number(value) else f"{evaluator.eval(value):.16g}"
                except ExprError as exc:
                    raise ValueError(f"Cannot seed {stem} using {card.name}: {name}={value}") from exc
        for card in cards:
            for name, value in card.params:
                if is_number(value):
                    values.setdefault(name, value)
        values.update(BOUNDS)
        values.update(fixture_values)
        values.update(level=level, version=version)
        if not float(values.get("tnom", "25")):
            values["tnom"] = "25"

        def run(suffix: str, names: list[str]) -> dict:
            path = directory / f"{stem}{suffix}.net"
            lines = ["* GF180 model parameter recognition probe", *fixture.splitlines(), f".model probe {mtype}"]
            by_line = {}
            for name in [*names, SENTINEL]:
                by_line[len(lines) + 1] = name
                lines.append(f"+ {name}={values.get(name, '0')}")
            path.write_text("\n".join([*lines, ".op", ".end", ""]), encoding="ascii", newline="\n")
            status, log = run_lt(exe, path)
            flags = set()
            for _, highlighted in DIAGNOSTIC.findall(log):
                names = ASSIGNMENT.findall(highlighted)
                if not names:
                    raise RuntimeError(f"Could not read unknown parameter highlight in {path.with_suffix('.log')}")
                flags.update(names)
            version_match = re.search(r"LTspice ([\d.]+) for Windows", log)
            syntax = {by_line[int(match)] for match in SYNTAX_ERROR.findall(log) if int(match) in by_line}
            return {"deck": path.name, "exit_code": status, "version": version_match[1] if version_match else None,
                    "unknown": sorted(flags - {SENTINEL}), "sentinel_seen": SENTINEL in flags,
                    "syntax_rejected": sorted(syntax),
                    "invalid_level": "invalid level parameter" in log.lower(),
                    "operating_point": "point succeeded" in log.lower(),
                    "diagnostics": [line.rsplit(": ", 1)[-1] for line in log.splitlines()
                                    if re.search(r"\)[: ]", line) and
                                    "Ignoring unknown model parameter" not in line]}

        attempt = run("", parameter_names)
        report = {"model_type": mtype, "level": level, "version": version,
                  "parameters": parameter_names, "original_selector": attempt}
        excluded = set(attempt["syntax_rejected"])
        if attempt["invalid_level"] and "level" in parameter_names:
            excluded.add("level")
        confirmed = attempt
        if excluded:
            report["followups"] = []
            while True:
                suffix = f"_retry_{len(report['followups']) + 1}"
                confirmed = run(suffix, [name for name in parameter_names if name not in excluded])
                report["followups"].append(confirmed)
                remaining = set(confirmed["syntax_rejected"]) - excluded
                if not remaining:
                    break
                excluded.update(remaining)
        report["rejected"] = sorted(excluded)
        if not confirmed["version"] or not confirmed["sentinel_seen"] or not confirmed["operating_point"] or confirmed["exit_code"]:
            raise RuntimeError(f"Inconclusive probe for {stem}: {confirmed}; inspect the log")
        reports[stem] = report
    return reports
