"""Generate symbols with the PDK's public terminal names and netlist order."""

from common import MODELS, OUT, write
from psp_card import CARD
import build_mos


def headers(paths):
    for path in paths:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            tokens = line.split()
            if tokens and tokens[0].lower() == ".subckt":
                pins = []
                for token in tokens[2:]:
                    if "=" in token or token.lower() == "params:":
                        break
                    pins.append(token)
                yield tokens[1], pins


def inventory():
    return dict(headers(sorted(MODELS.glob("*.lib"))))


def selection(name):
    if name.startswith("nmoscl_"):
        return "ihp_sg13g2_mos.lib tt"
    if name.startswith("sg13_moscap_"):
        return "ihp_sg13g2_moscaps.lib typ"
    if name.startswith("cap_") or name in {
        "rsil",
        "rhigh",
        "rppd",
        "ntap1",
        "ptap1",
        "Rparasitic",
        "cparasitic",
        "bondpad",
    }:
        return "ihp_sg13g2_passives.lib typ"
    return "ihp_sg13g2.lib tt"


def build():
    outputs = []
    for name, pins in inventory().items():
        if name in CARD:
            outputs.append(build_mos.symbol(name))
            continue
        height = 32 * len(pins)
        lines = [
            "Version 4",
            "SymbolType CELL",
            f"RECTANGLE Normal 0 0 112 {height}",
            "WINDOW 0 120 16 Left 2",
            "WINDOW 3 120 40 Left 2",
            "SYMATTR Prefix X",
            f"SYMATTR Value {name}",
            f"SYMATTR Description IHP SG13G2 {name} ({' '.join(pins)}). Use .lib ihp-sg13g2/{selection(name)}",
        ]
        if name in ("Rparasitic", "cparasitic"):
            lines.append("SYMATTR SpiceLine " + ("R=100" if name == "Rparasitic" else "C=1p"))
        for n, pin in enumerate(pins):
            lines += [f"PIN 0 {16 + 32*n} LEFT 8", f"PINATTR PinName {pin}", f"PINATTR SpiceOrder {n+1}"]
        outputs.append(write(OUT / "symbols" / (name + ".asy"), lines))
    return outputs


if __name__ == "__main__":
    print(len(build()), "symbols")
