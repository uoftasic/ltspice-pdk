"""SG13G2 PSP 103.6 MOSFETs for LTspice: emit the compiled Verilog-A model as a subcircuit.

The model is compiled from the PDK's psp103.va (va_compile.py) with the device's
model card. This module turns the expression DAG into LTspice:

  * bias-independent nodes (instance geometry, temperature): .param lines
  * bias-dependent nodes: inlined into the branch-current B sources, except
    shared subexpressions whose inlined size is significant, which become
    helper nodes (B voltage source to ground) so that LTspice does not
    re-evaluate or re-differentiate them
  * each Verilog-A branch contribution I(a,b) <+ ...: a B current source
  * nodes merged by V(a,b) <+ 0: one LTspice node

The wrapper part reproduces the PDK subckt (sg13g2_moslv_mod.lib): the
diffusion area and perimeter formulas for as = 0 and the fixed ngcon = 2,
delvto = 0, factuo = 1.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from common import lt_expr
from convergence import DIRECT_PATH, HV_NMOS_LIMIT, IMPACT_FLOOR
from psp_card import compile_device
from va_compile import BIAS, CONST, INST, Model, Node, topo

T_SHARED, T_SIZE = 16, 500   # helper node: shared and inlined size > T_SHARED, or inlined size > T_SIZE

_INFIX = {"add": "+", "sub": "-", "mul": "*", "div": "/", "lt": "<", "le": "<=", "gt": ">", "ge": ">=",
          "eq": "==", "ne": "!=", "and": "&", "or": "|"}
_FUNC = {"exp": "exp", "ln": "log", "log": "log10", "sqrt": "sqrt", "abs": "abs", "min": "min", "max": "max",
         "floor": "floor", "ceil": "ceil", "tanh": "tanh", "atan": "atan", "sin": "sin", "cos": "cos",
         "sinh": "sinh", "cosh": "cosh", "atanh": "atanh", "pow": "pow", "if": "if"}
GUARD = {"sqrt": "sqrt(max({0},0))", "ln": "log(max({0},1e-300))", "log": "log10(max({0},1e-300))",
         "exp": "exp(min({0},700))"}

# PDK wrapper (rfmode = 0): leaf parameter -> LTspice expression in the subckt
LEAF = {"l": "l", "w": "w", "nf": "ng", "mult": "m", "dta": "trise", "$temperature": "(temp+273.15)",
        "as": "psp_as", "ad": "psp_ad", "ps": "psp_ps", "pd": "psp_pd"}
HEADER = ("w=0.35u l=0.34u ng=1 m=1 as=0 ad=0 pd=0 ps=0 trise=0 z1=0.34e-6 z2=0.38e-6 wmin=0.15e-6 "
          "pre_layout=1")
WRAPPER_PARAMS = [
    # odd/even finger count, exactly as the PDK wrapper decides it
    ".param psp_odd={floor(floor(ng/2+0.501)*2+0.001)!=ng}",
    ".param psp_wf={max(w/ng,wmin)}",
    ".param psp_as={if(as<=1e-50,if(psp_odd,psp_wf*(z1+((ng-1)/2)*z2),psp_wf*(2*z1+max(0,(ng-2)/2)*z2)),as)}",
    ".param psp_ad={if(as<=1e-50,if(psp_odd,psp_wf*(z1+((ng-1)/2)*z2),psp_wf*z2/2*ng),ad)}",
    ".param psp_ps={if(as<=1e-50,if(psp_odd,2*(psp_wf*((ng-1)/2+1)+z1+(ng-1)/2*z2),"
    "2*(psp_wf*(2+max(ng-2,0)/2)+2*z1+max(ng-2,0)/2*z2)),ps)}",
    ".param psp_pd={if(as<=1e-50,if(psp_odd,2*(psp_wf*((ng-1)/2+1)+z1+(ng-1)/2*z2),(psp_wf+z2)*ng),pd)}",
]


def num(v: float) -> str:
    if not math.isfinite(v):
        raise ValueError(f"non-finite constant {v} in an emitted expression")
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return repr(v)


class Emitter:
    def __init__(self, model: Model, wrapper: dict[str, str], thresholds=(T_SHARED, T_SIZE), gate=True,
                 clamp=1e150, imax=None):
        self.t_shared, self.t_size = thresholds
        self.imax = imax
        self.gate, self.clamp = gate, clamp
        self.m = model
        self.find = model.node_map()
        self.wrapper = wrapper
        self.leaves = LEAF
        self.impact_voltage = None
        self.impact_count = 0
        self.names: dict[int, str] = {}      # materialized node id -> param name or V(helper)
        self.params: list[str] = []
        self.helpers: list[str] = []
        self.cache: dict[int, str] = {}

    def node_name(self, n: str) -> str:
        if n == "__gnd__":
            return "0"
        return self.find(n).lower()

    def leaf(self, n: Node) -> str:
        if n.op == "v":
            return f"V({self.node_name(n.val)})"
        name = n.val
        if name.startswith("card_"):
            return name
        return self.leaves[name]

    def text(self, n: Node) -> str:
        if n.id in self.names:
            return self.names[n.id]
        if n.id in self.cache:
            return self.cache[n.id]
        if n.op == "c":
            s = num(n.val[0])
            if s.startswith("-"):
                s = f"({s})"
        elif n.op in ("v", "p"):
            s = self.leaf(n)
        else:
            a = [self.text(x) for x in n.args]
            # PSP evaluates the impact exponent only for positive delVsat.
            # A separately stamped helper is evaluated even on the inactive
            # branch. Its 1e-30 denominator can inject ~1e31 V into Newton.
            # At 100 uV the supported cards are already in the negligible
            # tail of expl(-A2_T / delVsat). Leave the current gate intact.
            if (self.impact_voltage is not None and n.op == "add" and n.args[0] is self.impact_voltage
                    and n.args[1].op == "c" and n.args[1].val[0] == 1e-30):
                self.impact_count += 1
                s = f"(max({a[0]},{IMPACT_FLOOR})+{a[1]})"
            elif n.op in _INFIX:
                s = f"({a[0]}{_INFIX[n.op]}{a[1]})"
            elif n.op == "neg":
                s = f"(-{a[0]})"
            elif n.op == "not":
                s = f"(!{a[0]})"
            elif n.op == "idiv":
                s = f"int({a[0]}/{a[1]})"
            elif n.op == "mod":
                s = f"({a[0]}-{a[1]}*int({a[0]}/{a[1]}))"
            elif n.level == BIAS and n.op in GUARD:
                # LTspice evaluates both sides of if() (values and derivatives): keep the side that
                # Verilog-A does not take finite. On the side it takes the clamp is inactive.
                s = GUARD[n.op].format(*a)
            else:
                s = f"{_FUNC[n.op]}({','.join(a)})"
        self.cache[n.id] = s
        return s

    def run(self, roots: list[Node]):
        order = topo(roots)
        refs = Counter(a.id for n in order for a in n.args)
        size: dict[int, int] = {}
        chosen: list[Node] = []
        for n in order:
            if n.op in ("c", "v", "p"):
                size[n.id] = 1
                continue
            s = 1 + sum(size[a.id] for a in n.args)
            if n.level == INST:
                # a bias-independent value: compute it once per instance
                if refs[n.id] > 1 or s > 50:
                    chosen.append(n)
                    s = 1
            elif n.level == BIAS:
                if (refs[n.id] > 1 and s > self.t_shared) or s > self.t_size:
                    chosen.append(n)
                    s = 1
            size[n.id] = s
        gates = self.need_conditions(order, roots, {n.id for n in chosen if n.level == BIAS}) if self.gate else {}
        # gate formulas share structure: materialize their large shared parts as (0/1) helpers
        chosen_ids = {n.id for n in chosen}
        gorder = topo(list(gates.values()))
        grefs = Counter(a.id for n in gorder for a in n.args)
        for n in gorder:
            if n.id in size or n.id in chosen_ids:
                s = 1 if n.id in chosen_ids else size.get(n.id, 1)
            else:
                s = 1 + sum(1 if a.id in chosen_ids else size.get(a.id, 1) for a in n.args)
                if n.level == BIAS and ((grefs[n.id] > 1 and s > self.t_shared) or s > self.t_size):
                    chosen.append(n)
                    chosen_ids.add(n.id)
                    s = 1
            size[n.id] = s
        # names first (gates may reference helpers emitted later in the file), then text
        for n in chosen:
            self.names[n.id] = f"q{n.id}" if n.level == INST else f"V(h{n.id})"
        for n in chosen:
            body = self.text_body(n)
            if n.level == INST:
                self.params.append(f".param q{n.id}={{{body}}}")
            else:
                gate = gates.get(n.id)
                if gate is not None:
                    # Verilog-A computes this value only under `gate`: elsewhere hold it at 0 so that
                    # a discarded branch (e.g. exp() of the accumulation branch in inversion) never
                    # puts an overflowing value into the Newton unknowns.
                    body = f"if({self.text(gate)},{body},0)"
                if self.clamp:
                    # LTspice arithmetic saturates (1/0 = 1e308) but products of saturated values
                    # overflow to inf and then NaN; min/max turn both into finite values. Needed
                    # values stay far inside the clamp.
                    body = f"max(min({body},{self.clamp!r}),{-self.clamp!r})"
                self.helpers.append(f"Bh{n.id} h{n.id} 0 V={{{body}}}")

    def text_body(self, n: Node) -> str:
        """Text of n's own expression even when n is materialized."""
        name = self.names.pop(n.id)
        self.cache.pop(n.id, None)
        try:
            return self.text(n)
        finally:
            self.names[n.id] = name
            self.cache.pop(n.id, None)

    def need_conditions(self, order: list[Node], roots: list[Node], helpers: set[int]) -> dict[int, Node]:
        """For each helper, the condition under which the Verilog-A code evaluates it (None: always).

        Propagated from the outputs: an if(c,a,b) needs a under c and b under !c; every other
        operation needs its arguments whenever it is needed itself. A conjunct that depends on the
        node it gates is dropped, so that a gate never makes the helper equations implicit."""
        g = self.m.graph
        true = g.const(1.0)
        index = {n.id: k for k, n in enumerate(order)}
        reach: dict[int, int] = {}
        for n in order:
            bits = 1 << index[n.id]
            for a in n.args:
                bits |= reach[a.id]
            reach[n.id] = bits

        def reach_of(x: Node) -> int:
            if x.id not in reach:
                for y in topo([x]):
                    if y.id not in reach:
                        bits = 0
                        for a in y.args:
                            bits |= reach[a.id]
                        reach[y.id] = bits
            return reach[x.id]

        height: dict[int, int] = {}

        def height_of(x: Node) -> int:
            if x.id not in height:
                for y in topo([x]):
                    if y.id not in height:
                        height[y.id] = 1 + max((height[a.id] for a in y.args), default=-1)
            return height[x.id]

        def depends(cond: Node, n: Node) -> bool:
            return bool(reach_of(cond) >> index[n.id] & 1)

        def conj(x, y):
            if x is true:
                return y
            if y is true or x is y:
                return x
            return g.op("and", x, y)

        def disj(x, y):
            if x is true or y is true:
                return true
            if x is None:
                return y
            if x is y:
                return x
            return g.op("or", x, y)

        need: dict[int, Node] = {r.id: true for r in roots}
        for n in reversed(order):
            nn = need.get(n.id)
            if nn is None or n.level != BIAS or not n.args:
                continue
            if n.op == "if":
                c, a, b = n.args
                need[c.id] = disj(need.get(c.id), nn)
                for arg, cond in ((a, c), (b, None)):
                    if arg.level != BIAS:
                        continue
                    k = c if cond is not None else g.op("not", c)
                    if depends(c, arg):
                        k = true
                    need[arg.id] = disj(need.get(arg.id), conj(nn, k))
            else:
                for a in n.args:
                    if a.level == BIAS:
                        need[a.id] = disj(need.get(a.id), nn)
        def relax(x: Node, n: Node, memo: dict) -> Node:
            """Replace each atom of the and/or formula x whose height (longest path from the leaves)
            is not below n's by true. Atoms occur only un-negated in x, so the result is implied
            by x: a sound, weaker gate. Every helper then depends only on strictly lower values
            (through its expression and its gate), so the helper equations stay explicit."""
            if x.id in memo:
                return memo[x.id]
            if x.op not in ("and", "or") and height_of(x) < height_of(n):
                r = x
            elif x.op == "and":
                r = conj(relax(x.args[0], n, memo), relax(x.args[1], n, memo))
            elif x.op == "or":
                r = disj(relax(x.args[0], n, memo), relax(x.args[1], n, memo))
            else:
                r = true
            memo[x.id] = r
            return r

        gates = {}
        byid = {n.id: n for n in order}
        self.gate_dropped = 0
        for h in helpers:
            gate = need.get(h)
            if gate is None or gate is true:
                continue
            gate = relax(gate, byid[h], {})
            if gate is true:
                self.gate_dropped += 1
                continue
            gates[h] = gate
        return gates


def linear_conductance(v: Node, a: str, b: str, find):
    """If v is k*(V(a)-V(b)) with k bias-independent (optionally inside if(c,.,0) with c
    bias-independent, a collapse condition recorded as a compile assumption), return k."""
    if v.op == "if" and v.args[0].level != BIAS and v.args[2].op == "c" and v.args[2].val[0] == 0:
        v = v.args[1]
    if v.op != "mul":
        return None
    for k, d in (v.args, v.args[::-1]):
        if k.level != BIAS and d.op == "sub" and all(x.op == "v" for x in d.args):
            if (find(d.args[0].val), find(d.args[1].val)) == (find(a), find(b)):
                return k
    return None


NOISE_KEYS = "MULT_i sqid sqidedge Sfl Sfledge EF_i EFEDGE_i shot_igs shot_igd jnoise_s jnoise_d".split()


def noise_sources(em):
    """Convert bias-dependent PSP current spectra to gains on independent Johnson sources."""
    v = {k: em.text(em.m.noise_vars[k]) for k in NOISE_KEYS}
    lines = [".param nscale={1/sqrt(4*1.380649e-23*(temp+273.15)*1000)}"]
    mult = v["MULT_i"]
    for key, a, b in [("sqid","d","s"), ("sqidedge","d","s"), ("shot_igs","g","s"),
                      ("shot_igd","g","d"), ("jnoise_s","b","s"), ("jnoise_d","b","d")]:
        if v[key] == "0":
            continue
        gain = v[key] if key.startswith("sqid") else f"sqrt(max({v[key]},0))"
        # LTspice otherwise optimizes away an isolated resistor feeding only
        # a behavioral expression. The 16 PHz pole is outside the test band.
        lines += [f"Rn{key} n{key} 0 1k", f"Cn{key} n{key} 0 1e-20",
                  f"Bn{key} {a} {b} I={{V(n{key})*nscale*sqrt({mult})*{gain}}}"]
    # Log-spaced Lorentzians as in build_mos_ac.sources. The pole amplitudes
    # depend only on the exponent. PSP sets their combined gain at each bias.
    for tag,key,ef in [("nf","Sfl","EF_i"), ("ne","Sfledge","EFEDGE_i")]:
        if v[key] == "0":
            continue
        e = float(v[ef])
        scale = math.log(10)/3*2*math.sin(math.pi*e/2)/math.pi
        lines.append(f"R{tag}sum {tag}sum 0 1 noiseless")
        for i in range(55):
            pole = 10**(-4+i/3)
            n = f"{tag}{i}"
            lines += [f"R{n} {n} 0 1k", f"C{n} {n} 0 {1/(2*math.pi*1000*pole):.15g}",
                      f"G{n} 0 {tag}sum {n} 0 {math.sqrt(scale*pole**(-e)):.15g}"]
        lines.append(f"B{tag} d s I={{V({tag}sum)*nscale*sqrt(abs({mult}*{v[key]}))}}")
    return lines


def initialize_helpers(lines):
    """Let the Newton solver establish helper inputs before enabling their consumers.

    The chain propagates a DC one through threshold expressions with zero slope.
    It has no time constants and stays enabled during AC and transient analysis.
    """
    depths = {}
    for index, line in enumerate(lines):
        if line.startswith("Bh"):
            inputs = re.findall(r"V\((h\d+)\)", line)
            level = max((depths[n] for n in inputs), default=0)
            depths[line.split()[1]] = level + 1
            kind = "V"
        elif line.startswith(("Bi", "Bq", "Bn")):
            level = max(depths.values())
            kind = "I"
        else:
            continue
        prefix, expr = line.split(kind + "={", 1)
        lines[index] = prefix + kind + "={" + f"if(V(st{level})>0.5,{expr[:-1]},0)" + "}"
    lines.append("Vstart st0 0 1")
    for i in range(1, max(depths.values()) + 1):
        lines.append(f"Bst{i} st{i} 0 V=if(V(st{i-1})>0.5,1,0)")


def subckt(device: str, section: str = "mos_tt", thresholds=(T_SHARED, T_SIZE),
           *, lumped=False, charges=False, direct=False, overrides=None, local_params=None, **options) -> list[str]:
    model, wrapper, _ = compile_device(device, section, spectra=direct, overrides=overrides,
                                       mismatch=bool(local_params))
    em = Emitter(model, wrapper, thresholds, **options)
    if direct:
        delta = model.variables["delVsat"]
        em.impact_voltage = delta.args[1] if delta.op == "if" else delta
        # The HV NMOS surface-potential iteration can overflow on an
        # intermediate Newton iterate even at a 33 mV gate increment.
        # Bound internal helper voltages only, never the terminal currents.
        if device == "sg13_hv_nmos" and em.clamp is None:
            em.clamp = HV_NMOS_LIMIT
    if local_params:
        em.leaves = dict(LEAF, w="mm_w", l="mm_l", mm_vt="mm_vt", mm_u="mm_u")
    if lumped:
        # Match PSP.terminal_charges(): neglect gate and bulk spreading resistance.
        find = em.find
        em.find = lambda name: find(name)[0] if name != "__gnd__" else name
    contribs = [(a, b, v) for (a, b), v in model.currents.items() if em.find(a) != em.find(b)]
    dynamic = [(a, b, v) for (a, b), v in model.charges.items()
               if charges and em.find(a) != em.find(b)]
    linear = {k: linear_conductance(v, a, b, em.find) for k, (a, b, v) in enumerate(contribs)}
    roots = [linear[k] or v for k, (_, _, v) in enumerate(contribs)] + [v for _, _, v in dynamic]
    if direct:
        roots.extend(model.noise_vars[key] for key in NOISE_KEYS)
    em.run(roots)
    if direct and em.impact_count != 1:
        raise ValueError(f"{device}: review PSP delVsat expression before emitting direct model")
    header = HEADER.replace("0.34u", "0.28u") if device.endswith("pmos") else HEADER
    if local_params:
        header += " mm_id=0"
    lines = [f".subckt {device} d g s b {header}", *WRAPPER_PARAMS, *(local_params or [])]
    for k, e in sorted(wrapper.items()):
        lines.append(f".param card_{k}={{{lt_expr(e)}}}")
    lines += em.params
    lines += em.helpers
    for k, (a, b, v) in enumerate(contribs):
        na, nb = em.node_name(a), em.node_name(b)
        if na == nb:
            continue
        if linear[k] is not None:
            lines.append(f"R{k} {na} {nb} {{1/({em.text(linear[k])})}}")
        else:
            body = em.text(v)
            if em.imax:
                # bound the branch current at non-converged iterates (zero derivative when bounded)
                body = f"max(min({body},{em.imax}),-{em.imax})"
            lines.append(f"Bi{k} {na} {nb} I={{{body}}}")
    for k, (a, b, v) in enumerate(dynamic):
        lines.append(f"Bq{k} {em.node_name(a)} {em.node_name(b)} I={{ddt({em.text(v)})}}")
    if direct:
        lines.extend(noise_sources(em))
        lines.append(DIRECT_PATH)
        initialize_helpers(lines)
    lines.append(f".ends {device}")
    return lines


if __name__ == "__main__":
    import sys
    from common import OUT, write
    device = sys.argv[1] if len(sys.argv) > 1 else "sg13_lv_nmos"
    lines = subckt(device)
    p = write(OUT / "validation" / "mos" / "psp_lt" / f"{device}_tt.lib", lines)
    print(p, len(lines), "lines", sum(map(len, lines)) // 1024, "KiB",
          sum(l.startswith("Bh") for l in lines), "helpers", sum(l.startswith(".param q") for l in lines), "params")
