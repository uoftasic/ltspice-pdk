"""Check public model coverage, schematic pins and evidence of validation."""

import json
import math
import re
from zipfile import ZipFile

import validate_capacitors
import validate_diodes
import validate_hbt
import validate_resistors
from build_symbols import headers, inventory
from common import CORNERS, MODELS, OUT, ROOT, write
from psp_card import CARD

VD = OUT / "validation"


def evidence():
    found = {}
    for family, suite in (
        ("hbt", validate_hbt),
        ("diodes", validate_diodes),
        ("capacitors", validate_capacitors),
        ("resistors", validate_resistors),
    ):
        cases = {case[0]: case[1] for case in suite.CASES}
        for row in json.loads((VD / family / "summary.json").read_text()):
            metrics = [x for k, x in row.items() if k not in ("case", "corner", "temp")]
            if metrics and all(map(math.isfinite, metrics)):
                found[cases[row["case"]]] = family

    for row in json.loads((VD / "varactor/summary.json").read_text()):
        if all(math.isfinite(row[k]) for k in ("dc", "c", "q", "y", "noise")):
            found["sg13_hv_svaricap"] = "varactor"
    if json.loads((VD / "moscap/ltspice.json").read_text())["passed"]:
        for name in ("sg13_moscap_n", "sg13_moscap_p"):
            if f"`{name}`" in (VD / "moscap/report.md").read_text(encoding="utf8"):
                found[name] = "moscap"
    clamps = (VD / "mos/clamps/report.md").read_text()
    for name in ("nmoscl_2", "nmoscl_4"):
        if all(f"| {name} | {mode} |" in clamps for mode in ("dc", "ac")):
            found[name] = "mos/clamps"
    direct = VD / "mos/direct/summary.json"
    if direct.exists():
        for name, row in json.loads(direct.read_text()).items():
            if all(math.isfinite(row[k]) for k in ("dc_fs", "dc_on", "ydg", "cgg", "noise")):
                found[name] = "mos/direct"
    for path in (MODELS / "sg13g2_bondpad.lib", OUT / "models/capacitors.lib"):
        body = re.search(r"(?ims)^\.subckt bondpad .*?\n(.*?)^\.ends bondpad", path.read_text())[1]
        if any(not line.lower().startswith((".param", "*")) for line in body.splitlines() if line.strip()):
            raise ValueError(f"Unexpected electrical elements in {path}")
    found["bondpad"] = "layout"
    return found


def main():
    source = inventory()
    checked = evidence()
    models = list((OUT / "models").glob("*.lib")) + [
        OUT / f"ihp_sg13g2{s}.lib" for s in ("", "_passives", "_mos_qs", "_mos", "_moscaps")
    ]
    present = {}
    rows = []
    with ZipFile(ROOT.parent / "downloads/ihpsg13.zip") as archive:
        for path in models:
            if archive.read("lib/sub/ihp-sg13g2/" + path.relative_to(OUT).as_posix()) != path.read_bytes():
                raise ValueError(f"Stale ZIP model {path}")
            if path.name in ("ihp_sg13g2_mos.lib", "ihp_sg13g2_mos_qs.lib"):
                text = path.read_text()
                devices = list(CARD)
                if path.name == "ihp_sg13g2_mos.lib":
                    devices.extend(("nmoscl_2", "nmoscl_4", "nmoscl_psp"))
                for corner in CORNERS:
                    section = text.split(f".lib {corner}\n", 1)[1].split(f".endl {corner}", 1)[0]
                    for device in devices:
                        if section.count(f".subckt {device} ") != 1 or section.count(f".ends {device}\n") != 1:
                            raise ValueError(f"Missing or duplicate {device} in {corner}")
            for name, pins in headers([path]):
                if name in source:
                    expected = source[name]
                    if name.startswith("sg13_moscap_"):
                        expected = ["g", "b"]  # Both capacitor wrappers rename their second pin.
                    if [p.lower() for p in pins] != [p.lower() for p in expected]:
                        raise ValueError(f"{name} model pins {pins} != {expected}")
                    present[name] = path.name
        for name, pins in sorted(source.items()):
            data = archive.read(f"lib/sym/ihp-sg13g2/{name}.asy")
            if data != (OUT / "symbols" / f"{name}.asy").read_bytes():
                raise ValueError(f"Stale ZIP symbol {name}")
            sym = data.decode("ascii").replace("\r\n", "\n")
            ordered = re.findall(r"PINATTR PinName (\S+)\s+PINATTR SpiceOrder (\d+)", sym)
            if (
                [(p.lower(), int(n)) for p, n in ordered] != [(p.lower(), i + 1) for i, p in enumerate(pins)]
                or f"SYMATTR Value {name}\n" not in sym
                or "SYMATTR Prefix X\n" not in sym
            ):
                raise ValueError(f"Incorrect symbol for {name}")
            family = checked.get(name)
            link = "Empty in both decks" if family == "layout" else f"[{family}]({family}/report.md)"
            rows.append(f"| `{name}` | {' '.join(pins)} | {present[name]} | {link} |")
    missing = source.keys() - checked.keys()
    if missing:
        raise ValueError(f"No validation evidence for {sorted(missing)}")
    write(
        VD / "coverage.md",
        [
            "# SG13G2 public subcircuit audit",
            "",
            f"All {len(source)} public subcircuits in the pinned ngspice model directory have a packaged model and an ordered X symbol.",
            "Checks establish coverage. See linked reports for individual targets, failures and exceptions.",
            "The bond pad is layout-only. Internal model cards, RF modes and statistical variants are outside this count.",
            "See the separate [standard-cell audit and logic tests](stdcells/report.md) for the 84 library cells.",
            "",
            "| Device | Pins | Model file | Check |",
            "| --- | --- | --- | --- |",
            *rows,
        ],
    )
    print(len(rows), "public subcircuits checked")


if __name__ == "__main__":
    main()
