"""Build the LTspice translations and the verified typical MOS capacitor fit.

  out/ihp_sg13g2.lib            sections tt ss ff sf fs  (HBTs, pnpMPA, diodes/ESD/Schottky, varactor)
  out/ihp_sg13g2_passives.lib   sections typ bcs wcs     (resistors, MIM, MOM, taps, parasitics)
  out/ihp_sg13g2_moscaps.lib    section typ              (fitted nMOS and pMOS capacitors)
  out/ihp_sg13g2_mos.lib        sections tt ss ff sf fs  (PSP MOSFETs and clamps)
  out/ihp_sg13g2_mos_qs.lib     sections tt ss ff sf fs  (simplified switching alternative)
  out/stdcells/*.lib            native logic corners and original PSP cell connections
  out/models/*.lib              corner-independent device files
  out/models/MANIFEST.json      SHA-256 of every PDK source and output
  out/convert_log.md            every translation decision

Deterministic: same PDK -> byte-identical output.
"""
from __future__ import annotations

import re
import sys

from common import (CORNERS, DIO_SECTION, HBT_SECTION, LIBDIR, MODELS, MOS_SECTION, OUT, RC_CORNERS, VA,
                    Log, brace, header, lt_expr, manifest, write)
from spice_parse import logical_lines, split_assignments

def section_params(path, section: str, keep=None) -> list[tuple[str, str]]:
    """The .param assignments written directly in a corner section (includes are not followed)."""
    inside, out = False, []
    for ll in logical_lines(path):
        low = ll.text.lower().split()
        if low[:2] == [".lib", section.lower()]:
            inside = True
            continue
        if inside and low[0] == ".endl":
            break
        if inside and low[0] == ".param":
            for k, v in split_assignments(ll.text[6:]):
                if keep is None or keep(k):
                    out.append((k, v))
    if not inside:
        raise ValueError(f"{path.name}: no section {section}")
    return out


def param_lines(pairs) -> list[str]:
    return [f".param {k}={brace(lt_expr(v))}" for k, v in pairs]


def active_lib(families: list[str]) -> list[str]:
    lines = header("IHP SG13G2 device library for LTspice: active devices and varactor", "translation",
                   ["Sections: tt ss ff sf fs (MOS-corner names; see README for the PDK section mapping)."])
    for c in CORNERS:
        lines += ["", f".lib {c}",
                  f"* HBT corner: {HBT_SECTION[c]}  diode corner: {DIO_SECTION[c]}  HV varactor: {MOS_SECTION[c]}"]
        if "hbt" in families:
            lines += param_lines(section_params(MODELS / "cornerHBT.lib", HBT_SECTION[c],
                                                keep=lambda k: not k.endswith("_var_mm")))
        if "diodes" in families:
            lines += param_lines(section_params(MODELS / "cornerDIO.lib", DIO_SECTION[c]))
        if "varactor" in families:
            lines += param_lines(section_params(MODELS / "cornerMOShv.lib", MOS_SECTION[c],
                                                keep=lambda k: "svaricap" in k))
        for f in families:
            lines.append(f'.include "models/{f}.lib"')
        lines.append(f".endl {c}")
    return lines


def passive_lib(families: list[str]) -> list[str]:
    lines = header("IHP SG13G2 passives for LTspice: resistors and capacitors", "translation",
                   ["Sections: typ bcs wcs (PDK res_*/cap_*: bcs = low R / low C, wcs = high R / high C)."])
    for c in RC_CORNERS:
        lines += ["", f".lib {c}"]
        if "resistors" in families:
            lines += param_lines(section_params(MODELS / "cornerRES.lib", f"res_{c}",
                                                keep=lambda k: k.endswith("_par") or not re.search(r"(_mm|^nsig_|^drsh_|^d[lw]_r)", k)))
        if "capacitors" in families:
            lines += param_lines(section_params(MODELS / "cornerCAP.lib", f"cap_{c}"))
        for f in families:
            lines.append(f'.include "models/{f}.lib"')
        lines.append(f".endl {c}")
    return lines


def main(argv):
    import build_mos
    import build_psp
    import build_symbols
    import build_stdcells
    import symbol_gallery
    import convert_capacitors
    import convert_diodes
    import convert_hbt
    import convert_moscap
    import convert_resistors
    import convert_varactor

    active = {"hbt": convert_hbt, "diodes": convert_diodes, "varactor": convert_varactor}
    passive = {"resistors": convert_resistors, "capacitors": convert_capacitors}
    log = Log("IHP SG13G2 -> LTspice conversion log")
    outputs = []
    for mod in list(active.values()) + list(passive.values()):
        r = mod.main(log)
        outputs += r if isinstance(r, list) else [r]
    outputs.append(write(OUT / "ihp_sg13g2.lib", active_lib(list(active))))
    outputs.append(write(OUT / "ihp_sg13g2_passives.lib", passive_lib(list(passive))))
    outputs.append(convert_moscap.build(log))
    outputs.append(build_mos.build())
    outputs.append(build_psp.build())
    outputs.extend(build_symbols.build())
    outputs.extend(build_stdcells.build())
    symbol_gallery.main()
    log.add("Standard cells", "Original explicit-supply SPICE connectivity plus a native switching "
            "approximation fitted per geometry and corner. Select just one cell deck.")
    log.add("MOS", "Quasi-static PSP with terminal charges and uncorrelated noise. "
            "The MOS clamps short gate, source and bulk to VSS.")
    (OUT / "convert_log.md").write_text(log.render(), encoding="utf-8", newline="\n")
    sources = sorted(MODELS.glob("*.lib")) + sorted(VA.rglob("*.va")) + sorted(VA.rglob("*.include"))
    sources.append(convert_moscap.RELEASE_FIT)
    sources.extend([build_stdcells.SOURCE, build_stdcells.FIT])
    sources.extend(sorted(build_stdcells.SOURCE_DIR.glob("*.sym")))
    manifest(LIBDIR / "MANIFEST.json", sources, outputs + [OUT / "convert_log.md"])
    print("built:", ", ".join(str(p.relative_to(OUT)) for p in outputs))


if __name__ == "__main__":
    main(sys.argv[1:])
