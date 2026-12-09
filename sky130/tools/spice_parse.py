"""Minimal, deterministic SPICE reader for the sky130 ngspice model deck.

Shared by inventory.py and (later) the converter. Read-only on ./pdk.

Layout assumption (this checkout): ./pdk holds the contents of
libs.ref/sky130_fd_pr/spice flattened, and ./pdk/ngspice holds libs.tech/ngspice.
Include paths that point into ../libs.ref/sky130_fd_pr/spice/ are remapped to ./pdk, and
../libs.tech/ngspice/ to ./pdk/ngspice.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDK = ROOT / "pdk"
NGSPICE = PDK / "ngspice"

_LIBREF_RE = re.compile(r"(?:\.\./)+libs\.ref/sky130_fd_pr/spice/")
_LIBTECH_RE = re.compile(r"(?:\.\./)+libs\.tech/ngspice/")


def resolve_include(path: str, cur_dir: Path) -> Path:
    path = path.strip().strip('"').strip("'")
    m = _LIBREF_RE.match(path)
    if m:
        return PDK / path[m.end():]
    m = _LIBTECH_RE.match(path)
    if m:
        return NGSPICE / path[m.end():]
    return (cur_dir / path).resolve()


@dataclass
class LogicalLine:
    text: str
    file: Path
    lineno: int


def logical_lines(path: Path):
    """Yield continuation-joined, comment-stripped logical lines of one file."""
    cur: LogicalLine | None = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for i, raw in enumerate(fh, 1):
            line = raw.rstrip("\n").rstrip()
            s = line.lstrip()
            if not s or s.startswith("*"):
                continue  # ngspice allows comment lines inside continuations
            # inline comments ($ or ;) - only outside braces; sky130 rarely uses them
            s = _strip_inline_comment(s)
            if s.startswith("+"):
                if cur is not None:
                    cur.text += " " + s[1:].strip()
                continue
            if cur is not None:
                yield cur
            cur = LogicalLine(s, path, i)
    if cur is not None:
        yield cur


def _strip_inline_comment(s: str) -> str:
    depth = 0
    for i, ch in enumerate(s):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0 and ch in "$;" and (i == 0 or s[i - 1].isspace()):
            return s[:i].rstrip()
    return s


# ---------------------------------------------------------------- tokenising
_ASSIGN_RE = re.compile(r"([A-Za-z_][\w.]*)\s*=\s*")


def split_assignments(text: str) -> list[tuple[str, str]]:
    """Parse 'a = 1 b = {x+y} c=3' into [(a,'1'),(b,'{x+y}'),(c,'3')]."""
    out = []
    pos = 0
    n = len(text)
    while pos < n:
        while pos < n and text[pos].isspace():
            pos += 1
        m = _ASSIGN_RE.match(text, pos)
        if not m:
            # stray token (e.g. model type) -> skip a word
            while pos < n and not text[pos].isspace():
                pos += 1
            continue
        name = m.group(1)
        pos = m.end()
        if pos < n and text[pos] == "{":
            depth, j = 0, pos
            while j < n:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            val = text[pos:j + 1]
            pos = j + 1
        elif pos < n and text[pos] in "'\"":
            j = text.find(text[pos], pos + 1)
            j = n - 1 if j < 0 else j
            val = text[pos:j + 1]
            pos = j + 1
        else:
            j = pos
            while j < n and not text[j].isspace():
                j += 1
            val = text[pos:j]
            pos = j
        out.append((name.lower(), val))
    return out


@dataclass
class ModelCard:
    name: str           # e.g. sky130_fd_pr__nfet_01v8__model.12
    mtype: str          # nmos / pmos
    params: list[tuple[str, str]]
    file: Path
    lineno: int
    subckt: str | None

    def get(self, key, default=None):
        for k, v in self.params:
            if k == key:
                return v
        return default


@dataclass
class Deck:
    params: dict[str, str] = field(default_factory=dict)        # last definition wins
    param_defs: dict[str, list[tuple[str, Path]]] = field(default_factory=dict)
    models: list[ModelCard] = field(default_factory=list)
    subckts: dict[str, list[LogicalLine]] = field(default_factory=dict)
    options: list[str] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)
    other_dot: dict[str, int] = field(default_factory=dict)
    missing_includes: list[str] = field(default_factory=list)


def load(path: Path, deck: Deck | None = None, lib_section: str | None = None,
         subckt_param_scope: bool = False) -> Deck:
    """Load a file (and its includes) into a Deck, emulating .lib/.include."""
    deck = deck or Deck()
    path = Path(path)
    if not path.exists():
        deck.missing_includes.append(str(path))
        return deck
    deck.files.append(path)
    in_section = lib_section is None
    cur_sub: str | None = None
    for ll in logical_lines(path):
        t = ll.text
        low = t.lower()
        if lib_section is not None:
            if low.startswith(".lib ") and not in_section and low.split()[1] == lib_section.lower() \
                    and len(low.split()) == 2:
                in_section = True
                continue
            if low.startswith(".endl") and in_section:
                in_section = False
                continue
            if not in_section:
                continue
        if low.startswith(".include") or low.startswith(".inc "):
            inc = t.split(None, 1)[1]
            load(resolve_include(inc, path.parent), deck)
        elif low.startswith(".lib "):
            parts = t.split()
            if len(parts) >= 3:
                load(resolve_include(parts[1], path.parent), deck, lib_section=parts[2])
        elif low.startswith(".param"):
            if cur_sub is not None:
                deck.subckts[cur_sub].append(ll)
                continue
            for k, v in split_assignments(t[len(".param"):]):
                deck.params[k] = v
                deck.param_defs.setdefault(k, []).append((v, path))
        elif low.startswith(".model"):
            parts = t.split(None, 3)
            rest = parts[3] if len(parts) > 3 else ""
            deck.models.append(ModelCard(parts[1].lower(), parts[2].lower(),
                                         split_assignments(rest), path, ll.lineno, cur_sub))
        elif low.startswith(".subckt"):
            cur_sub = t.split()[1].lower()
            deck.subckts[cur_sub] = [ll]
        elif low.startswith(".ends"):
            cur_sub = None
        elif low.startswith(".option"):
            deck.options.append(t)
        elif low.startswith("."):
            key = low.split()[0]
            deck.other_dot[key] = deck.other_dot.get(key, 0) + 1
        elif cur_sub is not None:
            deck.subckts[cur_sub].append(ll)
    return deck


# ----------------------------------------------------------- expression scan
_IDENT_RE = re.compile(r"[A-Za-z_][\w.]*")
_NUM_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?([a-zA-Z]*)$")


def identifiers(expr: str) -> tuple[set[str], set[str]]:
    """Return (functions, variables) referenced in an expression string."""
    e = expr.strip("{}'\"")
    funcs, vars_ = set(), set()
    # strip numbers like 1.0e-9 so 'e' is not an identifier
    e2 = re.sub(r"(?<![\w.])(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", " ", e)
    for m in _IDENT_RE.finditer(e2):
        name = m.group(0).lower()
        rest = e2[m.end():].lstrip()
        (funcs if rest.startswith("(") else vars_).add(name)
    return funcs, vars_


def is_number(v: str) -> bool:
    return bool(_NUM_RE.match(v.strip()))
