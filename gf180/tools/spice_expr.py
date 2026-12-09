"""Safe evaluator for SPICE expressions used in PDK model cards.

Supports + - * / ** ^ unary ops, parentheses, numbers with SPICE suffixes, identifiers
resolved through a parameter environment (recursively), and a small function set.
AGAUSS/GAUSS/... evaluate to their mean (0 contribution when multiplied by a 0 switch),
which is the nominal (non-Monte-Carlo) value.
"""
from __future__ import annotations

import ast
import math
import operator
import re

SUFFIX = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "mil": 25.4e-6, "m": 1e-3,
          "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15, "a": 1e-18}

_NUM_RE = re.compile(r"(?<![\w.])((?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(meg|mil|[tgkmunpfa])?(?![\w(])",
                     re.IGNORECASE)


class ExprError(Exception):
    pass


def _agauss(nom, *_):
    return nom


FUNCS = {
    "sqrt": math.sqrt, "exp": math.exp, "log": math.log, "ln": math.log, "abs": abs,
    "min": min, "max": max, "pow": math.pow, "pwr": lambda a, b: math.copysign(abs(a) ** b, a),
    "agauss": _agauss, "gauss": _agauss, "aunif": _agauss, "unif": _agauss,
    "limit": _agauss,
}
COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
           ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}


def number(tok: str) -> float:
    m = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([a-zA-Z]*)", tok.strip())
    if not m:
        raise ExprError(f"not a number: {tok!r}")
    v = float(m.group(1))
    suf = m.group(2).lower()
    if suf:
        for s in ("meg", "mil", "t", "g", "k", "m", "u", "n", "p", "f", "a"):
            if suf.startswith(s):
                return v * SUFFIX[s]
    return v


def _to_python(expr: str) -> str:
    e = expr.strip()
    if e[:1] in "{'\"" and e[-1:] in "}'\"":
        e = e[1:-1]
    e = e.replace("^", "**")

    def rep(m):
        return repr(number(m.group(0)))
    return _NUM_RE.sub(rep, e).strip()


class Evaluator:
    def __init__(self, params: dict[str, str], overrides: dict[str, float] | None = None):
        self.params = {k.lower(): v for k, v in params.items()}
        self.cache: dict[str, float] = {k.lower(): float(v) for k, v in (overrides or {}).items()}
        self.used: set[str] = set()

    def value(self, name: str, _stack=()) -> float:
        name = name.lower()
        self.used.add(name)
        if name in self.cache:
            return self.cache[name]
        if name not in self.params:
            raise ExprError(f"undefined parameter {name!r}")
        if name in _stack:
            raise ExprError(f"recursive parameter {name!r}")
        v = self.eval(self.params[name], _stack + (name,))
        self.cache[name] = v
        return v

    def eval(self, expr: str, _stack=()) -> float:
        src = _to_python(expr)
        try:
            tree = ast.parse(src, mode="eval")
        except SyntaxError as e:
            raise ExprError(f"cannot parse {expr!r}: {e}") from None
        return self._ev(tree.body, _stack)

    def _ev(self, n, st):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.Name):
            return self.value(n.id, st)
        if isinstance(n, ast.Attribute):  # dotted names are not expected
            raise ExprError("dotted name in expression")
        if isinstance(n, ast.UnaryOp):
            v = self._ev(n.operand, st)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in COMPARE:
            return float(COMPARE[type(n.ops[0])](self._ev(n.left, st), self._ev(n.comparators[0], st)))
        if isinstance(n, ast.BinOp):
            a, b = self._ev(n.left, st), self._ev(n.right, st)
            op = type(n.op)
            if op is ast.Add:
                return a + b
            if op is ast.Sub:
                return a - b
            if op is ast.Mult:
                return a * b
            if op is ast.Div:
                return a / b
            if op is ast.Pow:
                return a ** b
            raise ExprError(f"operator {op.__name__}")
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            f = FUNCS.get(n.func.id.lower())
            if f is None:
                raise ExprError(f"unknown function {n.func.id}")
            args = [self._ev(a, st) for a in n.args]
            return float(f(*args))
        raise ExprError(f"unsupported syntax {ast.dump(n)[:60]}")
