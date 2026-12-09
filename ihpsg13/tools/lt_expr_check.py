"""Find operations in emitted LTspice B-source expressions whose value or derivative can be non-finite.

LTspice solves helper nodes as Newton unknowns, so at a non-converged iterate every
B source sees arbitrary (inconsistent) inputs. A non-finite value or Jacobian entry
then stops the solve ("Singular matrix", NaN). This parses the emitted expressions,
evaluates them with forward-mode derivatives on random inputs, and reports the
operation that first turns finite inputs into a non-finite value or derivative.

The semantics follow LTspice as measured: if() selects value and derivative,
min/max select the larger/smaller argument (ignoring NaN), sqrt of a negative
number is 0 and x/0 saturates at +-1e308.
"""
from __future__ import annotations

import re
from collections import Counter

import numpy as np

_TOK = re.compile(r"\s*(?:(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|(V\([^)]*\))|([A-Za-z_]\w*)|"
                  r"(<=|>=|==|!=|\*\*|[-+*/()<>,!&|]))")


def tokenize(s):
    out, i = [], 0
    while i < len(s):
        m = _TOK.match(s, i)
        if not m or m.end() == i:
            raise SyntaxError(s[i:i + 40])
        out.append(m.group(m.lastindex))
        i = m.end()
    return out


class Dual:
    __slots__ = ("v", "d")

    def __init__(self, v, d):
        self.v, self.d = v, d


BIG = 1e308


class Evaluator:
    """Evaluate on S samples with gradients over nvar variables."""

    def __init__(self, inputs: dict[str, np.ndarray], nvar_index: dict[str, int], params: dict[str, float]):
        self.inputs, self.index, self.params = inputs, nvar_index, params
        self.S = next(iter(inputs.values())).shape[0]
        self.n = len(nvar_index)
        self.bad = Counter()
        self.where: list = []

    def const(self, x):
        return Dual(np.full(self.S, float(x)), np.zeros((self.S, self.n)))

    def parse(self, text):
        self.t, self.i = tokenize(text), 0
        return self.ternary()

    # precedence: | & comparisons + - * / unary
    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self):
        self.i += 1
        return self.t[self.i - 1]

    def ternary(self):
        return self.lor()

    def lor(self):
        a = self.land()
        while self.peek() == "|":
            self.take()
            b = self.land()
            a = self.op("or", a, b)
        return a

    def land(self):
        a = self.cmp()
        while self.peek() == "&":
            self.take()
            b = self.cmp()
            a = self.op("and", a, b)
        return a

    def cmp(self):
        a = self.add()
        while self.peek() in ("<", ">", "<=", ">=", "==", "!="):
            o = self.take()
            b = self.add()
            a = self.op(o, a, b)
        return a

    def add(self):
        a = self.mul()
        while self.peek() in ("+", "-"):
            o = self.take()
            b = self.mul()
            a = self.op(o, a, b)
        return a

    def mul(self):
        a = self.unary()
        while self.peek() in ("*", "/"):
            o = self.take()
            b = self.unary()
            a = self.op(o, a, b)
        return a

    def unary(self):
        if self.peek() == "-":
            self.take()
            return self.op("neg", self.unary())
        if self.peek() == "!":
            self.take()
            return self.op("not", self.unary())
        return self.prim()

    def prim(self):
        tok = self.take()
        if tok == "(":
            e = self.ternary()
            assert self.take() == ")"
            return e
        if tok.startswith("V("):
            name = tok[2:-1].lower()
            if name in self.index:
                d = np.zeros((self.S, self.n))
                d[:, self.index[name]] = 1
                return Dual(self.inputs[name], d)
            return self.const(0.0)       # ground or fixed node
        if re.match(r"[\d.]", tok):
            return self.const(float(tok))
        if self.peek() == "(":
            self.take()
            args = [self.ternary()]
            while self.peek() == ",":
                self.take()
                args.append(self.ternary())
            assert self.take() == ")"
            return self.op(tok, *args)
        return self.const(self.params[tok.lower()])

    def op(self, o, *a):
        with np.errstate(all="ignore"):
            r = self._op(o, *a)
        fin_in = np.ones(self.S, bool)
        for x in a:
            fin_in &= np.isfinite(x.v) & np.isfinite(x.d).all(axis=1)
        fin_out = np.isfinite(r.v) & np.isfinite(r.d).all(axis=1)
        newly = fin_in & ~fin_out
        if newly.any():
            self.bad[o] += int(newly.sum())
        return r

    def _op(self, o, *a):
        v = [x.v for x in a]
        d = [x.d for x in a]
        S = self.S
        if o == "+":
            return Dual(v[0] + v[1], d[0] + d[1])
        if o == "-":
            return Dual(v[0] - v[1], d[0] - d[1])
        if o == "*":
            return Dual(v[0] * v[1], d[0] * v[1][:, None] + d[1] * v[0][:, None])
        if o == "/":
            q = np.where(v[1] == 0, np.copysign(BIG, v[0]), v[0] / np.where(v[1] == 0, 1, v[1]))
            return Dual(q, (d[0] - d[1] * q[:, None]) / v[1][:, None])
        if o == "neg":
            return Dual(-v[0], -d[0])
        if o in ("<", ">", "<=", ">=", "==", "!=", "and", "or", "not"):
            f = {"<": np.less, ">": np.greater, "<=": np.less_equal, ">=": np.greater_equal, "==": np.equal,
                 "!=": np.not_equal, "and": lambda x, y: (x != 0) & (y != 0),
                 "or": lambda x, y: (x != 0) | (y != 0), "not": lambda x: x == 0}[o]
            return Dual(f(*v).astype(float), np.zeros((S, self.n)))
        if o == "if":
            c = (v[0] != 0)
            return Dual(np.where(c, v[1], v[2]), np.where(c[:, None], d[1], d[2]))
        if o in ("min", "max"):
            pick0 = (v[0] <= v[1]) if o == "min" else (v[0] >= v[1])
            pick0 = pick0 | np.isnan(v[1])
            return Dual(np.where(pick0, v[0], v[1]), np.where(pick0[:, None], d[0], d[1]))
        if o == "exp":
            e = np.exp(v[0])
            return Dual(e, d[0] * e[:, None])
        if o == "log":
            return Dual(np.log(v[0]), d[0] / v[0][:, None])
        if o == "log10":
            return Dual(np.log10(v[0]), d[0] / (v[0] * np.log(10))[:, None])
        if o == "sqrt":
            s = np.sqrt(np.maximum(v[0], 0))
            return Dual(s, d[0] * (0.5 / s)[:, None])
        if o == "abs":
            return Dual(np.abs(v[0]), d[0] * np.sign(v[0])[:, None])
        if o == "pow":
            p = np.power(v[0], v[1])
            return Dual(p, d[0] * (v[1] * np.power(v[0], v[1] - 1))[:, None] + d[1] * (p * np.log(v[0]))[:, None])
        if o == "int" or o == "floor":
            return Dual(np.trunc(v[0]) if o == "int" else np.floor(v[0]), np.zeros((S, self.n)))
        if o == "tanh":
            t = np.tanh(v[0])
            return Dual(t, d[0] * (1 - t * t)[:, None])
        if o == "atan":
            return Dual(np.arctan(v[0]), d[0] / (1 + v[0] ** 2)[:, None])
        raise NameError(o)


def check(lines: list[str], params: dict[str, float], samples=2000, seed=1, vrange=5.0, hscale=None):
    """lines: the B-source lines of one subckt. params: numeric value of every .param (lower case).
    Helper inputs are drawn log-uniformly over +-[1e-30, 1e150] (and 0); node voltages over +-vrange."""
    rng = np.random.default_rng(seed)
    exprs = []
    for ln in lines:
        m = re.match(r"B(\S+)\s+(\S+)\s+(\S+)\s+([VI])=\{(.*)\}$", ln)
        if m:
            exprs.append((m.group(1), m.group(5)))
    names = sorted({x[2:-1].lower() for _, e in exprs for x in re.findall(r"V\([^)]*\)", e)} - {"0"})
    inputs = {}
    for n in names:
        if n.startswith("h"):
            mag = 10 ** rng.uniform(-30, 150, samples) if hscale is None else hscale * rng.standard_normal(samples)
            v = mag * rng.choice([-1, 1], samples)
            v[rng.random(samples) < 0.1] = 0
        else:
            v = rng.uniform(-vrange, vrange, samples)
        inputs[n] = v
    index = {n: k for k, n in enumerate(names)}
    report = {}
    for name, e in exprs:
        ev = Evaluator(inputs, index, params)
        r = ev.parse(e)
        nonfinite = int((~(np.isfinite(r.v) & np.isfinite(r.d).all(axis=1))).sum())
        if nonfinite:
            report[name] = (nonfinite, dict(ev.bad))
    return report
