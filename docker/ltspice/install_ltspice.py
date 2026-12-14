"""Place an msiextract'ed LTspice into a Wine prefix (used by the Dockerfile).

  python3 install_ltspice.py <msiextract dir> <wine prefix>

Copies the directory holding LTspice.exe to C:\\LT, and puts the bundled
component library LTspiceLib.db where LTspice expects it,
C:\\users\\root\\AppData\\Local\\LTspice. If the database is missing there,
LTspice copies it in with CopyFile2 on first start, which Wine 8 does not
implement. LTspice unpacks its library from the database on first run.
"""
import shutil
import sys
from pathlib import Path

src, prefix = Path(sys.argv[1]), Path(sys.argv[2])
exes = sorted(src.rglob("LTspice.exe"))
if not exes:
    sys.exit("LTspice.exe not found in the installer")
shutil.copytree(exes[0].parent, prefix / "drive_c" / "LT", dirs_exist_ok=True)

dbs = sorted(src.rglob("LTspiceLib.db"), key=lambda p: "LocalAppData" not in str(p))
if not dbs:
    sys.exit("LTspiceLib.db not found in the installer")
local = prefix / "drive_c" / "users" / "root" / "AppData" / "Local" / "LTspice"
local.mkdir(parents=True, exist_ok=True)
shutil.copy2(dbs[0], local / "LTspiceLib.db")
(prefix / "drive_c" / "users" / "root" / "Documents" / "LTspice").mkdir(parents=True, exist_ok=True)
print(f"LTspice: {exes[0].relative_to(src)} -> C:\\LT; {dbs[0].relative_to(src)} -> {local}")
