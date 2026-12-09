"""Probe LTspice's HiSIM-HV (level 73): accepted parameters and agreement with ngspice HiSIM-HV 1.24.

The ngspice parameter list and defaults come from `showmod` on a version 1.24 model. A card with
every accepted parameter written explicitly removes default differences between the simulators.
"""
from __future__ import annotations

import json
import re
import subprocess

from common import OUT
from sim import CONTAINER, read_log, run_ltspice

FOLDER = OUT / "validation" / "mos" / "hisim"
SKIP = {"info", "noise", "version", "show", "level", "model", "tnom"}


def ngspice_defaults(version="1.24"):
    deck = (f"* showmod\n.model n1 nmos level=73 version={version}\nM1 d g 0 0 n1 l=1u w=1u\nVD d 0 1\nVG g 0 1\n"
            ".control\nop\nshowmod m1 : all\n.endc\n.end\n")
    r = subprocess.run(["docker", "exec", "-i", CONTAINER, "bash", "-c",
                        "cd /tmp && cat > sm.cir && /foss/tools/bin/ngspice -b sm.cir 2>&1"],
                       input=deck.encode(), capture_output=True, timeout=60)
    txt = r.stdout.decode(errors="replace").split(" models (")[1]
    pairs = re.findall(r"^\s+([a-z_][a-z0-9_]*)\s+(\S+)\s*$", txt, re.M)
    return {k: float(v) for k, v in pairs if k not in SKIP and re.fullmatch(r"[-+0-9.eE]+", v)}


def lt_unknown(params: dict[str, float]) -> set[str]:
    """Parameters LTspice reports as unknown for level 73 (it reports the netlist line)."""
    unknown = set()
    names = list(params)
    for start in range(0, len(names), 60):
        chunk = names[start:start + 60]
        card = [".model n1 nmos level=73"] + [f"+ {k}={params[k]!r}" for k in chunk]
        deck = "\n".join(["* probe", *card, "M1 d g 0 0 n1 l=1u w=1u", "VD d 0 1", "VG g 0 1", ".op", ".end", ""])
        try:
            run_ltspice(deck, FOLDER / "probe", f"params{start:03d}")
        except (RuntimeError, ValueError):
            pass
        log = read_log(FOLDER / "probe" / f"params{start:03d}.log")
        for m in re.finditer(r"\.net\((\d+)\): Ignoring unknown model parameter", log):
            unknown.add(chunk[int(m.group(1)) - 3])   # line 1 title, line 2 .model, then one per line
        other = [ln for ln in log.splitlines() if re.search(r"error|invalid|must be", ln, re.I)]
        if other:
            print(start, other[:3])
    return unknown


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    defaults = ngspice_defaults()
    (FOLDER / "ngspice_hv124_defaults.json").write_text(json.dumps(defaults, indent=1) + "\n")
    print(len(defaults), "numeric ngspice parameters")
    unknown = lt_unknown(defaults)
    accepted = sorted(set(defaults) - unknown)
    (FOLDER / "lt_level73_params.json").write_text(
        json.dumps({"accepted": accepted, "unknown": sorted(unknown)}, indent=1) + "\n")
    print(len(accepted), "accepted,", len(unknown), "unknown:", sorted(unknown))


if __name__ == "__main__":
    main()


def compare_versions(overrides=None, l=1.0, w=1.0):
    """Gate sweeps with a fully explicit card: LTspice level 73 vs ngspice versions 1.24 and 2.20."""
    import numpy as np
    from sim import run_ngspice
    d = json.loads((FOLDER / "ngspice_hv124_defaults.json").read_text())
    acc = set(json.loads((FOLDER / "lt_level73_params.json").read_text())["accepted"])
    p = {k: v for k, v in d.items() if k in acc}
    p.update({"tox": 2.24e-9, "xldld": 0.0, "ldrift1": 0.0, "ldrift2": 0.0, **(overrides or {})})
    card = [f"+ {k}={v!r}" for k, v in sorted(p.items())]
    body = [*card, f"VG g 0 0", "VD1 d1 0 0.05", "VD2 d2 0 1.5",
            f"M1 d1 g 0 0 n1 l={l}u w={w}u", f"M2 d2 g 0 0 n1 l={l}u w={w}u", ".dc VG 0 1.5 0.05"]
    lt = run_ltspice("\n".join(["* cmp", ".model n1 nmos level=73", *body, ".end", ""]), FOLDER / "cmp", "lt")
    out = {"lt": -np.array([lt["i(vd1)"], lt["i(vd2)"]])}
    for ver in ("1.24", "2.20"):
        ng = run_ngspice("\n".join(["* cmp", f".model n1 nmos level=73 version={ver}", *body, ".save i(vd1) i(vd2)",
                                    ".end", ""]), FOLDER / "cmp", f"ng{ver}")
        out[ver] = -np.array([ng["i(vd1)"], ng["i(vd2)"]])
    for ver in ("1.24", "2.20"):
        sel = np.abs(out[ver]) > 1e-12
        print(f"LTspice vs ngspice {ver}: max |rel| {np.max(np.abs(out['lt'][sel] / out[ver][sel] - 1)):.3e}; "
              f"Id(1.5,1.5) LT {out['lt'][1, -1]:.6e} ng {out[ver][1, -1]:.6e}")
    return out
