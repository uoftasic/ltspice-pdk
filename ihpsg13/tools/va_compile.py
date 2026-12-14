"""Compile a Verilog-A compact model into an expression DAG.

This is a small compiler for the subset of Verilog-A that the CMC models in the
PDK use (PSP 103.6, JUNCAP200). It replaces hand transliteration:

  preprocess()  `include / `define (object- and function-like) / `ifdef family
  parse()       module items, parameter declarations, the analog block
  execute()     symbolic execution of the analog block into hash-consed nodes.
                Model parameters fold to constants. Instance parameters and
                $temperature stay symbolic ("instance" level, LTspice .param).
                Terminal voltages V(a,b) are the "bias" leaves. A condition that
                does not fold turns every assignment in its branches into if().
  Evaluator     numpy evaluation of the DAG for any leaf values (checks the
                compiler against the OSDI binary before any LTspice run).

The result of execute() is a Model: the static branch currents
(I(a,b) <+ ...), the charge contributions (I(a,b) <+ ddt(...)), and the
branches collapsed by V(a,b) <+ 0. Noise contributions and named blocks
listed in `skip_blocks` (operating-point output) are dropped.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

# ----------------------------------------------------------------------------------------------
# Preprocessor
# ----------------------------------------------------------------------------------------------


def _strip_comments(text: str) -> str:
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            seg = text[i:j + 2]
            out.append("\n" * seg.count("\n") if seg.count("\n") else " ")
            i = j + 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _split_args(s: str, start: int) -> tuple[list[str], int]:
    """s[start] == '('. Return the top-level comma-separated args and the index after ')'."""
    depth, i, cur, args = 0, start, [], []
    while i < len(s):
        c = s[i]
        if c == '"':
            j = s.index('"', i + 1)
            cur.append(s[i:j + 1])
            i = j + 1
            continue
        if c == "(":
            depth += 1
            if depth > 1:
                cur.append(c)
        elif c == ")":
            depth -= 1
            if depth == 0:
                args.append("".join(cur).strip())
                return args, i + 1
            cur.append(c)
        elif c == "," and depth == 1:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    raise ValueError("unbalanced macro arguments")


_MACRO_REF = re.compile(r"`([A-Za-z_]\w*)")


class Preprocessor:
    def __init__(self, defines: dict[str, str] | None = None):
        self.macros: dict[str, tuple[list[str] | None, str]] = {k: (None, v) for k, v in (defines or {}).items()}

    def expand(self, text: str) -> str:
        pos = 0
        for _ in range(1_000_000):
            m = _MACRO_REF.search(text, pos)
            if not m:
                return text
            pos = m.start()
            if len(text) > 50_000_000:
                break
            name = m.group(1)
            if name not in self.macros:
                raise KeyError(f"undefined macro `{name}")
            params, body = self.macros[name]
            end = m.end()
            if params is not None:
                j = end
                while j < len(text) and text[j] in " \t\n":
                    j += 1
                if j >= len(text) or text[j] != "(":
                    raise ValueError(f"macro `{name} needs arguments")
                args, end = _split_args(text, j)
                if len(args) != len(params):
                    raise ValueError(f"macro `{name}: {len(args)} args for {len(params)} params")
                sub = dict(zip(params, args))
                body = re.sub(r"\b(" + "|".join(map(re.escape, params)) + r")\b",
                              lambda mm: sub[mm.group(1)], body) if params else body
            text = text[:m.start()] + " " + body + " " + text[end:]
        raise RecursionError("macro expansion did not terminate")

    def run(self, path: Path) -> str:
        text = _strip_comments(path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n"))
        text = re.sub(r"\\\n", " ", text)   # join `define continuation lines
        out: list[str] = []
        active: list[bool] = []   # stack of "this branch is active"
        taken: list[bool] = []    # stack of "some branch already taken"
        pending = ""
        for line in text.split("\n"):
            s = line.strip()
            d = re.match(r"`(ifdef|ifndef|else|elsif|endif|define|undef|include)\b\s*(.*)$", s)
            if d:
                kw, rest = d.groups()
                on = all(active)
                if kw in ("ifdef", "ifndef"):
                    cond = (rest.split()[0] in self.macros) == (kw == "ifdef")
                    active.append(cond)
                    taken.append(cond)
                elif kw == "elsif":
                    cond = not taken[-1] and rest.split()[0] in self.macros
                    active[-1] = cond
                    taken[-1] = taken[-1] or cond
                elif kw == "else":
                    active[-1] = not taken[-1]
                    taken[-1] = True
                elif kw == "endif":
                    active.pop()
                    taken.pop()
                elif not on:
                    pass
                elif kw == "define":
                    m = re.match(r"([A-Za-z_]\w*)(\(([^)]*)\))?\s*(.*)$", rest)
                    params = [p.strip() for p in m.group(3).split(",")] if m.group(2) else None
                    if params == [""]:
                        params = []
                    self.macros[m.group(1)] = (params, m.group(4))
                elif kw == "undef":
                    self.macros.pop(rest.split()[0], None)
                elif kw == "include":
                    name = re.match(r'"([^"]+)"', rest).group(1)
                    inc = path.parent / name
                    if name == "discipline.h" or name == "constants.h" or not inc.exists():
                        continue
                    out.append(self.run(inc))
                continue
            if not all(active):
                continue
            pending += line + "\n"
            # keep accumulating while a macro call has unbalanced parentheses
            if pending.count("(") > pending.count(")"):
                continue
            out.append(self.expand(pending))
            pending = ""
        if pending.strip():
            out.append(self.expand(pending))
        return "\n".join(out)


# ----------------------------------------------------------------------------------------------
# Lexer and parser
# ----------------------------------------------------------------------------------------------

_TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<attr>\(\*.*?\*\))
  | (?P<num>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
  | (?P<str>"(?:\\.|[^"\\])*")
  | (?P<id>\$?[A-Za-z_]\w*)
  | (?P<op><\+|\*\*|==|!=|<=|>=|&&|\|\||<<|>>|[-+*/%<>!~?:()\[\]{},;=&|^@\#.])
""", re.S | re.X)


def tokenize(text: str) -> list[str]:
    toks, i = [], 0
    while i < len(text):
        m = _TOKEN.match(text, i)
        if not m:
            raise SyntaxError(f"bad character {text[i:i + 30]!r}")
        i = m.end()
        if m.lastgroup in ("ws", "attr"):
            continue
        toks.append(m.group())
    return toks


# AST: expressions are tuples
#   ("num", value, is_int) ("str", s) ("id", name) ("call", name, [args])
#   ("un", op, e) ("bin", op, a, b) ("tern", c, a, b)
# statements:
#   ("block", name, [stmts]) ("decl", type, [names]) ("assign", name, e)
#   ("if", c, then, else) ("while", c, body) ("contrib", kind, n1, n2, e) ("nop",)

_BINPREC = [("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!="), ("<", "<=", ">", ">="), ("<<", ">>"),
            ("+", "-"), ("*", "/", "%"), ("**",)]


class Parser:
    def __init__(self, toks: list[str]):
        self.t, self.i = toks, 0

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else None

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def expect(self, tok):
        got = self.next()
        if got != tok:
            ctx = " ".join(self.t[max(0, self.i - 12):self.i + 5])
            raise SyntaxError(f"expected {tok!r}, got {got!r} near: {ctx}")

    def skip_to(self, tok=";"):
        while self.next() != tok:
            pass

    # -- module level --
    def module(self):
        params, variables, analog = [], [], None
        while self.peek() is not None:
            tok = self.next()
            if tok == "parameter":
                ptype = self.next()
                if ptype not in ("real", "integer"):
                    raise SyntaxError(f"parameter type {ptype}")
                name = self.next()
                self.expect("=")
                default = self.expr()
                while self.peek() != ";":   # from [a:b) exclude ...
                    self.next()
                self.next()
                params.append((name, ptype, default))
            elif tok in ("real", "integer"):
                names = [self.next()]
                while self.peek() == ",":
                    self.next()
                    names.append(self.next())
                self.expect(";")
                variables += [(n, tok) for n in names]
            elif tok == "analog":
                analog = self.stmt()
            elif tok in ("module", "inout", "electrical", "thermal", "branch", "aliasparam", "input", "output"):
                self.skip_to(";")
            elif tok in ("endmodule", ";"):
                pass
            else:
                raise SyntaxError(f"unexpected module item {tok!r} near {' '.join(self.t[self.i - 5:self.i + 10])}")
        return params, variables, analog

    # -- statements --
    def stmt(self):
        tok = self.peek()
        if tok == "begin":
            self.next()
            name = None
            if self.peek() == ":":
                self.next()
                name = self.next()
            body = []
            while self.peek() != "end":
                body.append(self.stmt())
            self.next()
            return ("block", name, body)
        if tok in ("real", "integer"):
            self.next()
            names = [self.next()]
            while self.peek() == ",":
                self.next()
                names.append(self.next())
            self.expect(";")
            return ("decl", tok, names)
        if tok == "if":
            self.next()
            self.expect("(")
            c = self.expr()
            self.expect(")")
            then = self.stmt()
            other = None
            if self.peek() == "else":
                self.next()
                other = self.stmt()
            return ("if", c, then, other)
        if tok == "while":
            self.next()
            self.expect("(")
            c = self.expr()
            self.expect(")")
            return ("while", c, self.stmt())
        if tok == ";":
            self.next()
            return ("nop",)
        if tok == "@":
            self.next()
            self.expect("(")
            depth = 1
            while depth:
                t = self.next()
                depth += (t == "(") - (t == ")")
            return self.stmt()
        if tok.startswith("$"):
            self.next()
            if self.peek() == "(":
                self.expr_args()
            self.expect(";")
            return ("nop",)
        if self.peek(1) == "(" and tok in ("I", "V", "Pwr", "Temp"):
            # contribution
            self.next()
            args = self.expr_args()
            self.expect("<+")
            e = self.expr()
            self.expect(";")
            nodes = [a[1] for a in args]
            if len(nodes) == 1:
                nodes.append("__gnd__")
            return ("contrib", tok, nodes[0], nodes[1], e)
        name = self.next()
        self.expect("=")
        e = self.expr()
        self.expect(";")
        return ("assign", name, e)

    # -- expressions --
    def expr_args(self):
        self.expect("(")
        args = []
        if self.peek() != ")":
            args.append(self.expr())
            while self.peek() == ",":
                self.next()
                args.append(self.expr())
        self.expect(")")
        return args

    def expr(self):
        c = self.binary(0)
        if self.peek() == "?":
            self.next()
            a = self.expr()
            self.expect(":")
            b = self.expr()
            return ("tern", c, a, b)
        return c

    def binary(self, level):
        if level == len(_BINPREC):
            return self.unary()
        left = self.binary(level + 1)
        while self.peek() in _BINPREC[level]:
            op = self.next()
            right = self.binary(level + 1) if op != "**" else self.binary(level)   # ** is right-assoc
            left = ("bin", op, left, right)
        return left

    def unary(self):
        tok = self.peek()
        if tok in ("-", "+", "!", "~"):
            self.next()
            return ("un", tok, self.unary())
        return self.primary()

    def primary(self):
        tok = self.next()
        if tok == "(":
            e = self.expr()
            self.expect(")")
            return e
        if re.match(r"(\d|\.\d)", tok):
            is_int = re.fullmatch(r"\d+", tok) is not None
            return ("num", float(tok), is_int)
        if tok.startswith('"'):
            return ("str", tok[1:-1])
        if self.peek() == "(":
            return ("call", tok, self.expr_args())
        if tok == "inf":
            return ("num", math.inf, False)
        return ("id", tok)


# ----------------------------------------------------------------------------------------------
# Expression DAG
# ----------------------------------------------------------------------------------------------

CONST, INST, BIAS = 0, 1, 2


class Node:
    __slots__ = ("op", "args", "val", "level", "is_int", "id", "__weakref__")

    def __repr__(self):
        if self.op == "c":
            return repr(self.val)
        if self.op in ("p", "v"):
            return f"{self.op}:{self.val}"
        return f"{self.op}#{self.id}"


_FOLD = {
    "add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
    "div": lambda a, b: a / b, "pow": np.power, "neg": lambda a: -a,
    "lt": lambda a, b: (a < b) * 1.0, "le": lambda a, b: (a <= b) * 1.0,
    "gt": lambda a, b: (a > b) * 1.0, "ge": lambda a, b: (a >= b) * 1.0,
    "eq": lambda a, b: (a == b) * 1.0, "ne": lambda a, b: (a != b) * 1.0,
    "and": lambda a, b: ((a != 0) & (b != 0)) * 1.0, "or": lambda a, b: ((a != 0) | (b != 0)) * 1.0,
    "not": lambda a: (a == 0) * 1.0,
    "exp": np.exp, "ln": np.log, "log": np.log10, "sqrt": np.sqrt, "abs": np.abs,
    "min": np.minimum, "max": np.maximum, "floor": np.floor, "ceil": np.ceil,
    "tanh": np.tanh, "atan": np.arctan, "sin": np.sin, "cos": np.cos, "sinh": np.sinh, "cosh": np.cosh,
    "atanh": np.arctanh,
    "if": lambda c, a, b: np.where(c != 0, a, b),
    "idiv": lambda a, b: np.trunc(a / b), "mod": np.fmod,
}
_COMMUTATIVE = {"add", "mul", "eq", "ne", "and", "or", "min", "max"}


class Graph:
    """Hash-consed node store with constant folding and light algebraic simplification."""

    def __init__(self):
        self.table: dict[tuple, Node] = {}
        self.nodes: list[Node] = []

    def _make(self, op, args, val=None, level=CONST, is_int=False):
        key = (op, tuple(a.id for a in args), val)
        n = self.table.get(key)
        if n is None:
            n = Node()
            n.op, n.args, n.val, n.level, n.is_int, n.id = op, tuple(args), val, level, is_int, len(self.nodes)
            self.table[key] = n
            self.nodes.append(n)
        return n

    def const(self, v, is_int=False):
        v = float(v)
        key_v = ("nan" if v != v else v, is_int)
        return self._make("c", (), key_v, CONST, is_int)

    @staticmethod
    def value(n):
        return n.val[0] if n.op == "c" else None

    def leaf(self, kind, name, level):
        return self._make(kind, (), name, level)

    def op(self, op, *args):
        args = list(args)
        if all(a.op == "c" for a in args):
            with np.errstate(all="ignore"):
                v = _FOLD[op](*[np.float64(self.value(a)) for a in args])
            is_int = all(a.is_int for a in args) and op in ("add", "sub", "mul", "neg", "idiv", "mod")
            return self.const(float(v), is_int)
        # simplifications that do not change IEEE results for finite values
        cv = [self.value(a) if a.op == "c" else None for a in args]
        if op == "if":
            if cv[0] is not None:
                return args[1] if cv[0] != 0 else args[2]
            if args[1] is args[2]:
                return args[1]
        if op == "add":
            if cv[0] == 0:
                return args[1]
            if cv[1] == 0:
                return args[0]
        if op == "sub":
            if cv[1] == 0:
                return args[0]
            if cv[0] == 0:
                return self.op("neg", args[1])
        if op == "mul":
            if cv[0] == 1:
                return args[1]
            if cv[1] == 1:
                return args[0]
            # 0*x is 0 for every finite x; the VA code multiplies switched-off terms by 0
            if cv[0] == 0 or cv[1] == 0:
                return self.const(0.0)
        if op == "div" and cv[1] == 1:
            return args[0]
        if op == "neg" and args[0].op == "neg":
            return args[0].args[0]
        if op in _COMMUTATIVE and args[0].id > args[1].id:
            args = [args[1], args[0]]
        level = max(a.level for a in args)
        return self._make(op, args, None, level, False)


# ----------------------------------------------------------------------------------------------
# Symbolic execution
# ----------------------------------------------------------------------------------------------

_BIN = {"+": "add", "-": "sub", "*": "mul", "/": "div", "**": "pow", "<": "lt", "<=": "le", ">": "gt",
        ">=": "ge", "==": "eq", "!=": "ne", "&&": "and", "||": "or", "%": "mod"}
_FUNCS = {"exp": "exp", "limexp": "exp", "ln": "ln", "log": "log", "sqrt": "sqrt", "abs": "abs", "min": "min",
          "max": "max", "floor": "floor", "ceil": "ceil", "tanh": "tanh", "atan": "atan", "sin": "sin",
          "cos": "cos", "sinh": "sinh", "cosh": "cosh", "atanh": "atanh", "pow": "pow"}


@dataclass
class Model:
    graph: Graph
    currents: dict[tuple[str, str], Node] = field(default_factory=dict)   # static I(a,b)
    charges: dict[tuple[str, str], Node] = field(default_factory=dict)    # I(a,b) <+ ddt(Q)
    shorts: list[tuple[str, str]] = field(default_factory=list)          # V(a,b) <+ 0
    variables: dict[str, Node] = field(default_factory=dict)             # final values of module vars
    noise_vars: dict[str, Node] = field(default_factory=dict)
    assumptions: list = field(default_factory=list)                      # (what, node) that must be nonzero

    def terminal_currents(self, terminals=("D", "G", "S", "B")) -> dict[str, Node]:
        """Static current flowing into each external terminal from the device, summed over branches
        whose end is merged (by shorts) into that terminal. Branches between two nodes of the same
        group cancel; branches to an internal node that is not merged (gate resistor) are counted."""
        find = self.node_map()
        g = self.graph
        out = {t: g.const(0.0) for t in terminals}
        for (a, b), val in self.currents.items():
            ra, rb = find(a), find(b)
            if ra == rb:
                continue
            if ra in out:
                out[ra] = g.op("add", out[ra], val)
            if rb in out:
                out[rb] = g.op("sub", out[rb], val)
        return out

    def node_map(self):
        """Union-find over shorted branches: internal node -> terminal it is merged into."""
        parent: dict[str, str] = {}

        def find(x):
            while parent.get(x, x) != x:
                x = parent[x]
            return x
        for a, b in self.shorts:
            ra, rb = find(a), find(b)
            if ra != rb:
                # prefer the external (upper-case single-letter) node as representative
                if len(rb) == 1:
                    parent[ra] = rb
                else:
                    parent[rb] = ra
        return find


class _Ddt(Exception):
    pass


class Executor:
    def __init__(self, params, variables, analog, card: dict[str, float | str],
                 instance: dict[str, object], simparams: dict[str, float],
                 skip_blocks=("OPinfo", "noise")):
        """card: model parameter -> number (case-insensitive keys).
        instance: instance parameter -> number (folded) or a string (kept symbolic as an LTspice .param name).
        Any parameter not given takes the Verilog-A default."""
        self.g = Graph()
        self.analog = analog
        self.skip = set(skip_blocks)
        self.noise_vars = {}
        self.simparams = simparams
        self.scopes: list[dict[str, Node]] = [{}]
        self.int_vars: set[str] = {n for n, t in variables if t == "integer"}
        self.contribs: list[tuple[str, str, str, Node]] = []   # (kind, n1, n2, node), already conditioned
        self.cond_stack: list[Node] = []
        self.assumptions: list[tuple[str, Node]] = []   # (what, node that must evaluate nonzero)
        self.given: set[str] = set()
        card_l = {k.lower(): v for k, v in card.items()}
        inst_l = {k.lower(): v for k, v in instance.items()}
        self.param_names = {}
        for name, ptype, default in params:
            low = name.lower()
            self.param_names[low] = name
            if low in inst_l:
                v = inst_l[low]
                self.given.add(name)
            elif low in card_l:
                v = card_l[low]
                self.given.add(name)
            else:
                v = None
            if v is None:
                node = self.eval(default)
            elif isinstance(v, str):
                node = self.g.leaf("p", v, INST)
                node.is_int = ptype == "integer"
            else:
                node = self.g.const(round(v) if ptype == "integer" else v, ptype == "integer")
            self.scopes[0][name] = node
        unknown = set(card_l) - set(self.param_names)
        if unknown:
            raise KeyError(f"card parameters not in the model: {sorted(unknown)}")
        unknown = set(inst_l) - set(self.param_names)
        if unknown:
            raise KeyError(f"instance parameters not in the model: {sorted(unknown)}")
        for n, t in variables:
            self.scopes[0][n] = self.g.const(0.0, t == "integer")

    # -- environment --
    def lookup(self, name):
        for s in reversed(self.scopes):
            if name in s:
                return s[name]
        raise NameError(name)

    def assign(self, name, node):
        for s in reversed(self.scopes):
            if name in s:
                if name in self.int_vars and node.op == "c" and not node.is_int:
                    node = self.g.const(round(self.g.value(node)), True)
                s[name] = node
                return
        raise NameError(f"assignment to undeclared {name}")

    # -- expressions --
    def eval(self, e) -> Node:
        g = self.g
        k = e[0]
        if k == "num":
            return g.const(e[1], e[2])
        if k == "id":
            if e[1] == "$temperature":
                return g.leaf("p", "$temperature", INST)
            if e[1] == "$mfactor":
                return g.const(1.0)
            return self.lookup(e[1])
        if k == "un":
            a = self.eval(e[2])
            return {"-": lambda: g.op("neg", a), "+": lambda: a, "!": lambda: g.op("not", a)}[e[1]]()
        if k == "bin":
            op = e[1]
            if op in ("&&", "||"):   # short-circuit when the left side folds
                a = self.eval(e[2])
                av = g.value(a)
                if av is not None:
                    if op == "&&" and av == 0:
                        return g.const(0.0)
                    if op == "||" and av != 0:
                        return g.const(1.0)
                    return g.op("ne", self.eval(e[3]), g.const(0.0))
                return g.op(_BIN[op], a, self.eval(e[3]))
            a, b = self.eval(e[2]), self.eval(e[3])
            if op == "/" and a.is_int and b.is_int:
                return g.op("idiv", a, b)
            return g.op(_BIN[op], a, b)
        if k == "tern":
            c = self.eval(e[1])
            cv = g.value(c)
            if cv is not None:
                return self.eval(e[2] if cv != 0 else e[3])
            return g.op("if", c, self.eval(e[2]), self.eval(e[3]))
        if k == "call":
            name, args = e[1], e[2]
            if name in ("V",):
                n1 = args[0][1]
                n2 = args[1][1] if len(args) > 1 else None
                v = g.leaf("v", n1, BIAS)
                return g.op("sub", v, g.leaf("v", n2, BIAS)) if n2 else v
            if name == "$temperature":
                return g.leaf("p", "$temperature", INST)
            if name == "$simparam":
                return g.const(self.simparams.get(args[0][1], self.g.value(self.eval(args[1]))))
            if name == "$param_given":
                return g.const(1.0 if args[0][1] in self.given else 0.0)
            if name == "$mfactor":
                return g.const(1.0)
            if name == "ddt":
                raise _Ddt(self.eval(args[0]))
            if name in ("white_noise", "flicker_noise", "noise_table"):
                return None
            if name in _FUNCS:
                return g.op(_FUNCS[name], *[self.eval(a) for a in args])
            raise NameError(f"function {name}")
        if k == "str":
            return e[1]
        raise ValueError(e)

    # -- statements --
    def run(self):
        self.exec(self.analog)
        return self.result()

    def exec(self, s):
        k = s[0]
        if k == "block":
            if s[1] in self.skip:
                return
            self.scopes.append({})
            for x in s[2]:
                # Optional PSP noise extraction needs the bias-dependent spectra,
                # not the simulator-specific NOII/NOIR/NOIC branch stamps.
                if s[1] == "noise" and x[0] == "contrib" and "noise_stamps" in self.skip:
                    continue
                self.exec(x)
            if s[1] == "noise" and "noise_stamps" in self.skip:
                for scope in self.scopes:
                    self.noise_vars.update(scope)
            self.scopes.pop()
        elif k == "decl":
            for n in s[2]:
                self.scopes[-1][n] = self.g.const(0.0, s[1] == "integer")
                if s[1] == "integer":
                    self.int_vars.add(n)
        elif k == "assign":
            self.assign(s[1], self.eval(s[2]))
        elif k == "if":
            c = self.eval(s[1])
            cv = self.g.value(c)
            if cv is not None:
                branch = s[2] if cv != 0 else s[3]
                if branch is not None:
                    self.exec(branch)
                return
            self.exec_branches(c, s[2], s[3])
        elif k == "while":
            for _ in range(10000):
                c = self.eval(s[1])
                cv = self.g.value(c)
                if cv is None:
                    raise ValueError("while condition does not fold to a constant")
                if cv == 0:
                    return
                self.exec(s[2])
            raise RecursionError("while loop did not terminate")
        elif k == "contrib":
            kind, n1, n2, e = s[1], s[2], s[3], s[4]
            if kind not in ("I", "V"):
                raise ValueError(f"contribution {kind}")
            try:
                val = self.eval(e)
                dyn = False
            except _Ddt as d:
                if e[0] != "call" or e[1] != "ddt":
                    raise ValueError("ddt() must be the whole contribution")
                val, dyn = d.args[0], True
            if val is None:
                return   # noise
            if kind == "V":
                if self.g.value(val) != 0 or dyn:
                    raise ValueError(f"V({n1},{n2}) <+ nonzero is not supported")
                if self.cond_stack:
                    if any(c.level == BIAS for c in self.cond_stack):
                        raise ValueError(f"V({n1},{n2}) <+ 0 under a bias-dependent condition")
                    # Instance-dependent collapse (a series resistor that is > 0 for every valid
                    # geometry): keep the branch and record that the collapse condition must be false.
                    cond = self.g.const(1.0)
                    for c in self.cond_stack:
                        cond = self.g.op("and", cond, c)
                    self.assumptions.append((f"no collapse of V({n1},{n2})", self.g.op("not", cond)))
                    return
                self.contribs.append(("short", n1, n2, val))
                return
            for c in reversed(self.cond_stack):
                val = self.g.op("if", c, val, self.g.const(0.0))
            self.contribs.append(("q" if dyn else "i", n1, n2, val))
        elif k == "nop":
            pass
        else:
            raise ValueError(k)

    def exec_branches(self, c, then, other):
        g = self.g
        before = [dict(s) for s in self.scopes]
        self.cond_stack.append(c)
        if then is not None:
            self.exec(then)
        after_then = self.scopes
        self.cond_stack[-1] = g.op("not", c)
        self.scopes = [dict(s) for s in before]
        if other is not None:
            self.exec(other)
        after_else = self.scopes
        self.cond_stack.pop()
        merged = []
        for st, se in zip(after_then, after_else):
            m = {}
            for name in st:
                a, b = st[name], se[name]
                m[name] = a if a is b else g.op("if", c, a, b)
            merged.append(m)
        self.scopes = merged

    def result(self) -> Model:
        m = Model(self.g)
        g = self.g
        for kind, n1, n2, val in self.contribs:
            if kind == "short":
                m.shorts.append((n1, n2))
                continue
            target = m.currents if kind == "i" else m.charges
            if (n2, n1) in target:
                target[(n2, n1)] = g.op("sub", target[(n2, n1)], val)
            else:
                target[(n1, n2)] = g.op("add", target[(n1, n2)], val) if (n1, n2) in target else val
        m.variables = dict(self.scopes[0])
        m.noise_vars = self.noise_vars
        m.assumptions = list(self.assumptions)
        return m


def compile_va(path: Path, card, instance, simparams=None, defines=None, skip_blocks=("OPinfo", "noise")) -> Model:
    text = Preprocessor(defines).run(path)
    params, variables, analog = Parser(tokenize(text)).module()
    ex = Executor(params, variables, analog, card, instance, simparams or {}, skip_blocks)
    return ex.run()


# ----------------------------------------------------------------------------------------------
# numpy evaluation
# ----------------------------------------------------------------------------------------------


def topo(roots: list[Node]) -> list[Node]:
    seen, order = set(), []
    stack = [(r, False) for r in roots]
    while stack:
        n, done = stack.pop()
        if done:
            order.append(n)
            continue
        if n.id in seen:
            continue
        seen.add(n.id)
        stack.append((n, True))
        stack.extend((a, False) for a in n.args if a.id not in seen)
    return order


def evaluate(roots: list[Node], leaves: dict[str, object]) -> list[np.ndarray]:
    """leaves: 'v:<node>' -> voltage array/scalar, 'p:<name>' -> value."""
    vals: dict[int, object] = {}
    with np.errstate(all="ignore"):
        for n in topo(roots):
            if n.op == "c":
                vals[n.id] = np.float64(n.val[0])
            elif n.op in ("v", "p"):
                vals[n.id] = np.asarray(leaves[f"{n.op}:{n.val}"], dtype=float)
            else:
                vals[n.id] = _FOLD[n.op](*[vals[a.id] for a in n.args])
    return [vals[r.id] for r in roots]
