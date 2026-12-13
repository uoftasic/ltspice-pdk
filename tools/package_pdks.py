"""Build the copy-in LTspice ZIPs from the existing converter outputs."""

from pathlib import Path, PurePosixPath
import posixpath
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = ROOT / "downloads"
FILE_REFERENCE = re.compile(
    r'^[ \t]*(?:\.(?:inc|include)[ \t]+("[^"\n]+"|[^;\s]+)'
    r'|\.lib[ \t]+("[^"\n]+"|[^;\s]+)[ \t]+[^;\s]+)',
    re.IGNORECASE | re.MULTILINE,
)


def package_files(project, name, libraries, model_dirs):
    out = ROOT / project / "out"
    models = f"lib/sub/{name}"
    files = {f"{models}/{library}": out / library for library in libraries}

    for directory in model_dirs:
        folder = out / directory
        for file in folder.rglob("*.lib"):
            relative = file.relative_to(folder)
            if not any(part.startswith(("_", ".")) for part in relative.parts):
                files[f"{models}/{directory}/{relative.as_posix()}"] = file

    for file in (out / "symbols").rglob("*.asy"):
        relative = file.relative_to(out / "symbols")
        files[f"lib/sym/{name}/{relative.as_posix()}"] = file

    for file in (out / "examples").iterdir():
        if project == "ihpsg13" and file.stem.startswith(("mos_qs_inverter", "mos_ac_", "mos_auto")):
            continue  # Separate research libraries and Python-driven examples.
        if file.suffix.lower() in (".net", ".cir"):
            files[f"{models}/examples/{file.name}"] = file

    files[f"{models}/LICENSE.txt"] = ROOT / "licenses" / "Apache-2.0.txt"
    files[f"{models}/NOTICE.txt"] = ROOT / "licenses" / f"{name}.txt"
    files["INSTALL.txt"] = ROOT / "tools" / "INSTALL.txt"
    if project == "ihpsg13":
        files["IHP-USAGE.md"] = ROOT / project / "USAGE.md"
        files["IHP-SYMBOLS.svg"] = out / "validation/stdcells/symbols.svg"
    return files


def check_references(files):
    for path, source in files.items():
        if source.suffix not in (".lib", ".net", ".cir"):
            continue
        for include, library in FILE_REFERENCE.findall(
            source.read_text(encoding="utf-8-sig", errors="replace")
        ):
            reference = (include or library).strip('"').replace("\\", "/")
            destination = posixpath.normpath(PurePosixPath(path).parent / reference)
            if destination not in files:
                raise ValueError(f"{path} references missing package file {reference}")


def write_package(archive, files):
    check_references(files)
    temp = archive.with_suffix(".tmp")
    try:
        with ZipFile(temp, "w") as zip_file:
            for path, source in sorted(files.items()):
                entry = ZipInfo(path)
                zip_file.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)
        temp.replace(archive)
    finally:
        temp.unlink(missing_ok=True)
    print(f"{archive.relative_to(ROOT)} ({len(files)} files)")


def main(only=None):
    packages = (
        ("sky130", "sky130", "sky130.zip", (
            "sky130_ltspice.lib", "sky130_passives.lib",
            "sky130_passives_fullnoise.lib", "sky130_passives_pdknoise.lib",
        ), ("models", "passives", "stdcells")),
        ("gf180", "gf180", "gf180.zip",
         ("gf180_ltspice.lib", "gf180_fullnoise.lib"),
         ("models", "stdcells")),
        ("ihpsg13", "ihp-sg13g2", "ihpsg13.zip", (
            "ihp_sg13g2.lib", "ihp_sg13g2_passives.lib", "ihp_sg13g2_moscaps.lib", "ihp_sg13g2_mos.lib",
            "ihp_sg13g2_mos_qs.lib",
        ), ("models", "stdcells")),
    )
    DOWNLOADS.mkdir(exist_ok=True)
    for project, name, archive, libraries, model_dirs in packages:
        if only and project != only:
            continue
        files = package_files(project, name, libraries, model_dirs)
        write_package(DOWNLOADS / archive, files)


if __name__ == "__main__":
    main()
