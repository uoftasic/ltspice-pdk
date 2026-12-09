"""Print LTspice .log files (UTF-16 or latin-1) with the probe folder prefix stripped."""
import sys
from pathlib import Path

PREFIX = str(Path(__file__).resolve().parents[1] / "out" / "probe") + "\\"
for f in sys.argv[1:]:
    b = Path(f).read_bytes()
    t = b.decode("utf-16-le") if len(b) > 1 and b[1] == 0 else b.decode("latin-1")
    print("===", f)
    print(t.replace(PREFIX, ""))
