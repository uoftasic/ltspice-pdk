"""sky130A passives (R/C-corner family) -> separate LTspice library.

  python tools/convert_passives.py   -> out/sky130_passives.lib, out/passives/...

Unlike the MOSFET converter, the device subcircuits are *translated*, not baked: their
expressions depend on instance w/l, node voltages and temperature. Only the corner .params
(and Monte-Carlo terms, set to their nominal) become numbers, per R/C corner.

Translations (see README / memory notes; probed on LTspice 24.1.9):
  '...' / {"..."} / unbraced expressions  -> {...}
  temper -> temp;  ^ -> ** ;  AGAUSS(nom,..) -> (nom);  MC_MM_SWITCH / MC_PR_SWITCH -> 0
  every resistor with a model and/or tc1/tc2 -> one explicit expression
      R = value * (1 + tc1*(temp-T0) + tc2*(temp-T0)**2)
    value = r=... | model res | model rsh*(l*1e-6)/(w*1e-6 - 2*dw)   (sky130 uses .option scale=1u)
    T0    = model tnom if given, else 27 (circuit tnom)
    (LTspice rejects tc1/tc2 on behavioural resistors, so folding is needed there anyway)
  .model cards for R are inlined and dropped; R model params LTspice and ngspice both ignore
  (p2 q2 p3 q3 sw_et isnoisy) are dropped, logged and kept as comments.
Deterministic; never writes to ./pdk.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402
import convert_diodes  # noqa: E402
from spice_expr import Evaluator, ExprError  # noqa: E402

OUT = sp.ROOT / "out"
PDIR = OUT / "passives"
RC_CORNERS = {"typical": "tt", "ll": "ll", "hh": "hh", "hl": "hl", "lh": "lh"}  # lib section -> deck section
CIRCUIT_TNOM = 27.0
IGNORED_R_PARAMS = {"p2", "q2", "p3", "q3", "sw_et", "isnoisy"}   # ignored by ngspice-47 and LTspice
# Noise: LTspice's behavioural resistor (R={...}) is noiseless, its plain-value resistor ({...}) is not.
# ngspice gives .model and constant-expression resistors thermal noise and v()-dependent ones none
# (they become B sources), so the default library emits the plain form wherever the value has no
# v()/i(). The opt-in "PDK noise" variant (sky130_passives_pdknoise.lib) also honours the PDK's
# isnoisy=0 (res_high_po head/body resistors) with LTspice's `noiseless` flag.
# The opt-in "full noise" variant (sky130_passives_fullnoise.lib) gives every behavioural resistor the
# thermal noise of its 0 V resistance, without touching DC/AC/transient behaviour: a plain resistor
# R(v()->0) in a 0 V-shorted loop, its noise current mirrored across the behavioural R by an F source
#   Rnz_<r> nz_<r> 0 {R at 0 V}   Vnz_<r> nz_<r> 0 0   Fnz_<r> n1 n2 Vnz_<r> 1

# Devices of this step. Generic resistors are plain .model cards in the PDK: we give them a 2-pin
# subckt wrapper (p n; w, l in um; mult) under the PDK model name.
SUBCKTS = [
    "sky130_fd_pr__res_xhigh_po", "sky130_fd_pr__res_xhigh_po__base",
    *[f"sky130_fd_pr__res_xhigh_po_{s}" for s in ("0p35", "0p69", "1p41", "2p85", "5p73")],
    "sky130_fd_pr__res_high_po",
    *[f"sky130_fd_pr__res_high_po_{s}" for s in ("0p35", "0p69", "1p41", "2p85", "5p73")],
    "sky130_fd_pr__res_iso_pw",
    "sky130_fd_pr__model__parasitic__res_po",
    "sky130_fd_pr__res_generic_nd", "sky130_fd_pr__res_generic_nd__hv",
    "sky130_fd_pr__res_generic_pd", "sky130_fd_pr__res_generic_pd__hv",
]
# Junction diodes inside passives (res_generic_nd/pd) follow the MOSFET corners. The PDK's R/C corner
# sections (ll hh hl lh) all load the tt MOSFET corner, so these diodes are baked at tt under private
# names (no clash with the diode subckts of sky130_ltspice.lib when both libraries are loaded).
DIODE_SUFFIX = "__in_passives"
# MIM and VPP capacitors: every cap_mim_* / cap_vpp_* subckt of the deck except those in DEFERRED
CAP_PREFIXES = ("sky130_fd_pr__cap_mim", "sky130_fd_pr__cap_vpp")
GENERIC_R = ["po", "nw", "l1", "m1", "m2", "m3", "m4", "m5", "r1"]
DEFERRED: dict[str, str] = {}
# VPP caps with an embedded MOSFET (the _nhv cap's 5 V native nMOS varactor, a single-bin BSIM4 card
# derived from nfet_05v0_nvt). Like the junction diodes above, it follows the MOSFET corner, which is
# tt in every PDK R/C corner section, so its card is baked at tt (numbers) under its private name.
MOS_SUBCKTS = {"sky130_fd_pr__cap_vpp_11p3x11p8_l1m1m2m3m4_shieldm5_nhv__base"}


def device_list(deck) -> list[str]:
    caps = sorted(n for n in deck.subckts if n.startswith(CAP_PREFIXES) and n not in DEFERRED)
    return SUBCKTS + caps

FUNCS = {"sqrt", "exp", "log", "ln", "abs", "min", "max", "pow", "pwr", "cosh", "sinh", "tanh", "floor",
         "ceil", "if", "int", "v", "i", "temp"}


# ------------------------------------------------------------------ tokenising
def tokens(s: str) -> list[str]:
    """Whitespace split that respects (), {}, '' and "" nesting; then glue `a = b` into `a=b`."""
    out, cur, depth, q = [], "", 0, None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "'\"":
            q = ch
            cur += ch
        elif ch in "({":
            depth += 1
            cur += ch
        elif ch in ")}":
            depth -= 1
            cur += ch
        elif ch.isspace() and depth == 0:
            if cur:
                out.append(cur)
                cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    glued = []
    i = 0
    while i < len(out):
        t = out[i]
        if t == "=" and glued:
            glued[-1] += "=" + (out[i + 1] if i + 1 < len(out) else "")
            i += 2
            continue
        if t.endswith("=") and t.count("=") == 1 and i + 1 < len(out):
            glued.append(t + out[i + 1])
            i += 2
            continue
        if t.startswith("=") and glued:
            glued[-1] += t
            i += 1
            continue
        glued.append(t)
        i += 1
    return glued


def split_kv(tok: str):
    if "=" in tok and re.match(r"^[A-Za-z_]\w*=", tok):
        k, v = tok.split("=", 1)
        return k.lower(), v
    return None, tok


def _replace_func(expr: str, fname: str, repl) -> str:
    out, i = "", 0
    pat = re.compile(rf"\b{fname}\s*\(", re.I)
    while True:
        m = pat.search(expr, i)
        if not m:
            return out + expr[i:]
        out += expr[i:m.start()]
        j, depth, args, cur = m.end(), 1, [], ""
        while j < len(expr) and depth:
            ch = expr[j]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            if ch == "," and depth == 1:
                args.append(cur)
                cur = ""
            else:
                cur += ch
            j += 1
        args.append(cur)
        out += repl(args)
        i = j + 1


def tr(expr: str) -> str:
    """Translate one ngspice value/expression to LTspice expression text (no outer braces)."""
    e = expr.strip()
    while len(e) >= 2 and ((e[0] == "{" and e[-1] == "}") or (e[0] in "'\"" and e[-1] == e[0])):
        e = e[1:-1].strip()
    e = _replace_func(e, "agauss", lambda a: f"({a[0].strip()})")
    e = _replace_func(e, "gauss", lambda a: f"({a[0].strip()})")
    e = re.sub(r"\bmc_(mm|pr)_switch\b", "0", e, flags=re.I)
    e = re.sub(r"\btemper\b", "temp", e, flags=re.I)
    e = e.replace("^", "**")
    return e


def brace(e: str) -> str:
    return "{" + e + "}"


def idents(e: str) -> set[str]:
    e2 = re.sub(r"\b[vi]\s*\([^()]*\)", " ", e, flags=re.I)                 # node voltages
    e2 = re.sub(r"(?<![\w.])(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?[a-zA-Z]*", " ", e2)   # numbers w/ suffix
    names = set()
    for m in re.finditer(r"[A-Za-z_]\w*", e2):
        rest = e2[m.end():].lstrip()
        n = m.group(0).lower()
        if rest.startswith("(") and n in FUNCS | {"agauss"}:
            continue
        if n in FUNCS:
            continue
        names.add(n)
    return names


# ------------------------------------------------------------------ translation
class Ctx:
    def __init__(self, deck: sp.Deck, pdk_noise: bool = False, full_noise: bool = False):
        self.deck = deck
        self.pdk_noise = pdk_noise
        self.full_noise = full_noise
        self.log = defaultdict(Counter)
        self.notes: list[str] = []
        self.global_refs: set[str] = set()
        self.diodes: set[str] = set()
        self.models = {}
        for m in deck.models:
            self.models[(m.subckt, m.name)] = m


def model_lookup(ctx: Ctx, sub: str | None, name: str):
    return ctx.models.get((sub, name.lower())) or ctx.models.get((None, name.lower()))


def resistor(ctx: Ctx, sub, local, toks):
    name, n1, n2, rest = toks[0], toks[1], toks[2], toks[3:]
    kv, pos = {}, []
    for t in rest:
        k, v = split_kv(t)
        if k:
            kv[k] = v
        else:
            pos.append(v)
    model = None
    value = kv.pop("r", None) or kv.pop("res", None) or kv.pop("resistance", None)
    for p in pos:
        if re.fullmatch(r"[A-Za-z_]\w*", p) and model_lookup(ctx, sub, p):
            model = model_lookup(ctx, sub, p)
        elif value is None:
            value = p
    mp = {}
    noiseless = False
    if model:
        for k, v in model.params:
            if k == "isnoisy" and float(tr(v)) == 0 and ctx.pdk_noise:
                noiseless = True
                ctx.log["PDK noise variant: isnoisy=0 -> noiseless"][model.name] += 1
                continue
            if k in IGNORED_R_PARAMS:
                ctx.log["dropped R model param (ignored by ngspice and LTspice)"][k] += 1
                ctx.notes.append(f"{sub}: {model.name}: dropped {k} = {v}")
                continue
            mp[{"tc1r": "tc1", "tc2r": "tc2", "res": "r", "narrow": "dw"}.get(k, k)] = v
    tc1 = kv.pop("tc1", None) or kv.pop("tc1r", None) or mp.get("tc1")
    tc2 = kv.pop("tc2", None) or kv.pop("tc2r", None) or mp.get("tc2")
    t0 = float(tr(mp["tnom"])) if model and "tnom" in mp else CIRCUIT_TNOM
    mult = kv.pop("m", None)
    w, l = kv.pop("w", None), kv.pop("l", None)
    for k in list(kv):
        ctx.log["dropped R instance param"][k] += 1
    if value is None:
        if model and "r" in mp:
            value = mp["r"]
        elif model and "rsh" in mp:
            w = w if w is not None else mp.get("w") or mp.get("defw")
            if w is None or l is None:
                raise ValueError(f"{sub}/{name}: geometric resistor without w/l")
            dw = tr(mp.get("dw", "0"))
            value = f"({tr(mp['rsh'])})*(({tr(l)})*1e-6)/(({tr(w)})*1e-6-2*({dw}))"
        else:
            raise ValueError(f"{sub}/{name}: no resistance value")
    expr = f"({tr(value)})"
    if tc1 or tc2:
        a, b = tr(tc1 or "0"), tr(tc2 or "0")
        expr += f"*(1+({a})*(temp-{t0:g})+({b})*(temp-{t0:g})**2)"
        ctx.log["resistors with tc folded into expression"]["count"] += 1
    if mult:
        expr += f"/({tr(mult)})"
    if model:
        ctx.log["resistor .model inlined"][model.name] += 1
    if re.search(r"\b[vi]\s*\(", expr):   # node-voltage dependent: behavioural R
        ctx.log["behavioural resistors (v()-dependent, noiseless as in ngspice)"]["count"] += 1
        line = f"{name} {n1} {n2} R={brace(expr)}"
        if ctx.full_noise:
            if re.search(r"\bi\s*\(", expr):
                raise ValueError(f"{sub}/{name}: current-dependent resistor, no 0 V noise value")
            r0 = re.sub(r"\bv\s*\([^()]*\)", "0", expr)
            nz = f"nz_{name}"
            line += (f"\nR{nz} {nz} 0 {brace(r0)}\nV{nz} {nz} 0 0\nF{nz} {n1} {n2} V{nz} 1")
            ctx.log["full-noise variant: thermal noise added to behavioural R"]["count"] += 1
        return line
    return f"{name} {n1} {n2} {brace(expr)}" + (" noiseless" if noiseless else "")


def capacitor(ctx, sub, toks):
    name, n1, n2, rest = toks[0], toks[1], toks[2], toks[3:]
    kv, pos = {}, []
    for t in rest:
        k, v = split_kv(t)
        if k:
            kv[k] = v
        else:
            pos.append(v)
    if "q" in kv:   # charge-defined capacitor (varactors): LTspice C ... Q={expr}
        q = kv.pop("q")
        for k in kv:
            ctx.log["dropped C instance param"][k] += 1
        ctx.log["charge-defined capacitors"]["count"] += 1
        return f"{name} {n1} {n2} Q={brace(tr(q))}"
    value = kv.pop("c", None) or (pos[0] if pos else None)
    if value is None:
        raise ValueError(f"{sub}/{name}: capacitor without value (model caps not handled yet)")
    expr = f"({tr(value)})"
    tc1, tc2 = kv.pop("tc1", "0"), kv.pop("tc2", "0")
    if float(Evaluator({}).eval(tr(tc1)) if sp.is_number(tr(tc1)) else 1) != 0 or \
            float(Evaluator({}).eval(tr(tc2)) if sp.is_number(tr(tc2)) else 1) != 0:
        expr += f"*(1+({tr(tc1)})*(temp-{CIRCUIT_TNOM:g})+({tr(tc2)})*(temp-{CIRCUIT_TNOM:g})**2)"
        ctx.log["capacitors with tc folded"]["count"] += 1
    m = kv.pop("m", None)
    if m:
        expr += f"*({tr(m)})"
    for k in kv:
        ctx.log["dropped C instance param"][k] += 1
    return f"{name} {n1} {n2} {brace(expr)}"


def diode_inst(ctx, sub, toks):
    """D<name> a k <model> area=.. pj=.. [m=..] -> X<name> a k <model><suffix> area={..} pj={..}"""
    name, a, k, model, rest = toks[0], toks[1], toks[2], toks[3], toks[4:]
    kv = {}
    for t in rest:
        kk, v = split_kv(t)
        if not kk:
            raise ValueError(f"{sub}/{name}: positional diode parameter {t}")
        kv[kk] = v
    for kk in kv:
        if kk not in ("area", "pj", "m"):
            raise ValueError(f"{sub}/{name}: diode instance parameter {kk} not handled")
    ctx.diodes.add(model.lower())
    ctx.log["diodes inside passives (baked at tt, private name)"][model.lower()] += 1
    args = " ".join(f"{kk}={brace(tr(v))}" for kk, v in kv.items())
    return f"X{name} {a} {k} {model.lower()}{DIODE_SUFFIX} {args}"


def subinst(ctx, toks):
    out = []
    for t in toks:
        k, v = split_kv(t)
        out.append(f"{k}={brace(tr(v))}" if k else t)
    return " ".join(out)


def mos_subckt(ctx: Ctx, name: str) -> tuple[str, set[str]]:
    """PDK MOSFET wrapper subckt (d g s b; l w ad as pd ps in um, um^2) with its own single BSIM4 card.
    Card baked to numbers (MOSFET corner tt, mismatch off) with the MOSFET converter's rules
    (LTspice-unsupported parameters dropped); lmin/lmax/wmin/wmax dropped (one card, no binning).
    sky130's .option scale=1u is written out: l, w, sa, sb, sd [um] -> m, ad/as [um^2] -> m^2."""
    import convert as cv   # MOSFET converter: card evaluation and the LTspice-unsupported list
    lines = ctx.deck.subckts[name]
    head = tokens(lines[0].text)
    pins = [t for t in head[2:] if "=" not in t and t.lower() != "params:"]
    hp = {}
    for ll in [lines[0]] + [x for x in lines[1:] if x.text.lower().startswith(".param")]:
        src = ll.text if ll is lines[0] else ll.text[6:]
        for t in tokens(src):
            k, v = split_kv(t)
            if k:
                hp[k] = v
    cards = [m for m in ctx.deck.models if m.subckt == name]
    elems = [x for x in lines[1:] if x.text[:1].lower() == "m"]
    if len(cards) != 1 or len(elems) != 1:
        raise ValueError(f"{name}: expected one MOSFET and one model card")
    card = cards[0]
    log = {"dropped": Counter(), "translated": Counter(), "baked": Counter()}
    env, env2 = cv.make_env(ctx.deck), cv.make_env(ctx.deck, l=0.37, w=2.9, mult=3)
    params = [p for p in cv.convert_card(card, env, env2, cv.load_unsupported(), log)
              if p.split("=")[0] not in ("lmin", "lmax", "wmin", "wmax")]
    for (k, why), c in log["dropped"].items():
        ctx.log["embedded MOSFET: parameters dropped (unsupported by LTspice)"][f"{k} ({why})"] += c
    mtype = card.mtype.lower()
    mname = card.name.split(".")[0] if card.name.endswith(".0") else card.name
    scale = {"l": "1u", "w": "1u", "sa": "1u", "sb": "1u", "sd": "1u", "pd": "1u", "ps": "1u",
             "ad": "1p", "as": "1p"}
    inst = " ".join(f"{k}={{{k}*{scale[k]}}}" if k in scale else f"{k}={{{k}}}"
                    for k in ("l", "w", "nf", "ad", "as", "pd", "ps", "nrd", "nrs", "sa", "sb", "sd"))
    hdr = " ".join(f"{k}={v}" for k, v in hp.items() if sp.is_number(v))
    out = [f".subckt {name} {' '.join(pins)} {hdr} m=1",
           f"M0 {' '.join(pins)} {mname} {inst} m={{m}}",
           f".model {mname} {mtype}"]
    for i in range(0, len(params), 6):
        out.append("+ " + " ".join(params[i:i + 6]))
    out.append(f".ends {name}")
    ctx.log["embedded MOSFET cards (baked at MOSFET corner tt)"][name] += 1
    return "\n".join(out), set()


def translate_subckt(ctx: Ctx, name: str) -> tuple[str, set[str]]:
    if name in MOS_SUBCKTS:
        return mos_subckt(ctx, name)
    lines = ctx.deck.subckts[name]
    head = tokens(lines[0].text)
    pins, params = [], []
    local = set()
    for t in head[2:]:
        k, v = split_kv(t)
        if k:
            if k == "params:":
                continue
            params.append(f"{k}={tr(v)}")
            local.add(k)
        elif t.lower() != "params:":
            pins.append(t)
    body = []
    refs = set()
    for ll in lines[1:]:
        t = ll.text
        low = t.lower()
        if low.startswith(".param"):
            for k, v in sp.split_assignments(t[6:]):
                e = tr(v)
                body.append(f".param {k}={brace(e)}")
                refs |= idents(e)
                local.add(k)
            continue
        if low.startswith(".model"):
            continue  # R/C models are inlined
        toks = tokens(t)
        c = low[0]
        if c == "r":
            line = resistor(ctx, name, local, toks)
        elif c == "c":
            line = capacitor(ctx, name, toks)
        elif c == "x":
            line = subinst(ctx, toks)
        elif c == "d":
            line = diode_inst(ctx, name, toks)
        else:
            raise ValueError(f"{name}: element {t[:40]} not supported in this step")
        if "m" in local:
            raise ValueError(f"{name}: has its own parameter m; cannot add the multiplier")
        body.extend(apply_m(x) for x in line.split("\n"))
        for e in re.findall(r"\{(.*?)\}(?=\s|$)", line):
            refs |= idents(e)
    pins_set = {p.lower() for p in pins}
    globals_ = {r for r in refs if r not in local and r not in pins_set}
    for p in params:
        refs |= idents(p.split("=", 1)[1])
    globals_ |= {r for r in refs if r not in local and r not in pins_set}
    params.append("m=1")
    hdr = f".subckt {name} {' '.join(pins)}" + (f" {' '.join(params)}" if params else "")
    return "\n".join([hdr, *body, f".ends {name}"]), globals_


def apply_m(line: str) -> str:
    """Instance multiplier m (ngspice multiplies a whole subckt by m=; LTspice silently ignores m= on a
    subckt that does not declare it): R/m, C*m, Q*m, and m passed on to nested instances."""
    head = line.split()[0].lower()
    if head.startswith("r"):
        out = re.sub(r"(R=)?\{(.*)\}((?: noiseless)?)$", lambda mm: (mm.group(1) or "") + "{(" + mm.group(2) + ")/m}" + mm.group(3), line)
        if out == line:
            raise ValueError(f"multiplier: cannot apply to {line[:60]}")
        return out
    if head.startswith("c"):
        if " Q={" in line:
            return re.sub(r"Q=\{(.*)\}$", lambda mm: "Q={m*(" + mm.group(1) + ")}", line)
        return re.sub(r"\{(.*)\}$", lambda mm: "{(" + mm.group(1) + ")*m}", line)
    if head.startswith("x"):
        # an instance that already has m=K (PDK: "mult = 4 m = 4.0") becomes m={K*m}
        if re.search(r"\sm=\{", line):
            return re.sub(r"(\s)m=\{(.*?)\}(?=\s|$)", lambda mm: mm.group(1) + "m={(" + mm.group(2) + ")*m}", line)
        return line + " m={m}"
    if head.startswith(("v", "f")):   # full-noise mirror: 0 V sense source and unity F (scale-free)
        return line
    raise ValueError(f"multiplier: unexpected element {line[:40]}")


def generic_wrapper(ctx: Ctx, suffix: str) -> tuple[str, set[str]]:
    mname = f"sky130_fd_pr__res_generic_{suffix}"
    m = model_lookup(ctx, None, mname)
    if m is None:
        raise ValueError(f"model {mname} not found")
    fake = ["R0", "p", "n", mname, "w={w}", "l={l}"]
    line = resistor(ctx, None, {"w", "l", "mult"}, fake)
    line = re.sub(r"\{(.*)\}((?: noiseless)?)$", lambda mm: "{(" + mm.group(1) + ")/(mult*m)}" + mm.group(2), line)
    refs = set()
    for e in re.findall(r"\{(.*)\}", line):
        refs |= idents(e)
    text = "\n".join([f"* generic resistor (PDK .model {mname}); pins p n; w, l in um",
                      f".subckt {mname} p n w=1 l=1 mult=1 m=1", line, f".ends {mname}"])
    return text, {r for r in refs if r not in {"w", "l", "mult", "m"}}


# ------------------------------------------------------------------ globals per corner
def resolve_globals(deck: sp.Deck, names: set[str]) -> dict[str, str]:
    """Return {name: ltspice value text} for the transitive closure of global params."""
    ev = Evaluator(deck.params, overrides={"mc_mm_switch": 0, "mc_pr_switch": 0})
    out, todo = {}, sorted(names)
    while todo:
        n = todo.pop()
        if n in out:
            continue
        if n not in deck.params:
            raise ExprError(f"global parameter {n!r} not defined in the deck")
        raw = deck.params[n]
        if re.search(r"\btemper\b", raw, re.I):
            e = tr(raw)
            out[n] = brace(e)
            todo += sorted(idents(e) - set(out))
            continue
        out[n] = repr(ev.value(n))
    return dict(sorted(out.items()))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def subckt_text(deck: sp.Deck, typical: sp.Deck, pdk_noise: bool = False, full_noise: bool = False):
    ctx = Ctx(deck, pdk_noise, full_noise)
    parts, refs = [], set()
    for s in device_list(deck):
        t, r = translate_subckt(ctx, s)
        parts.append(t)
        refs |= r
    for g in GENERIC_R:
        t, r = generic_wrapper(ctx, g)
        parts.append(t)
        refs |= r
    if ctx.diodes:
        parts.append("* junction diodes used above (MOSFET corner tt, as in the PDK R/C corner sections)\n"
                     + convert_diodes.convert(typical, None, only=ctx.diodes, suffix=DIODE_SUFFIX))
    return "\n\n".join(parts), refs, ctx


# lib file stem -> (subckt file, pdk_noise, full_noise, header note lines)
VARIANTS = {
    "sky130_passives": ("sky130_passives_subckts.lib", False, False, []),
    "sky130_passives_pdknoise": ("sky130_passives_subckts_pdknoise.lib", True, False, [
        "PDK-NOISE VARIANT: resistors the PDK marks isnoisy=0 (res_high_po head/body) are noiseless.",
        "The default sky130_passives.lib gives them thermal noise, like ngspice."]),
    "sky130_passives_fullnoise": ("sky130_passives_subckts_fullnoise.lib", False, True, [
        "FULL-NOISE VARIANT: voltage-dependent (behavioural) resistors, noiseless in ngspice and in the",
        "default library, get the thermal noise of their 0 V resistance (mirrored noise source, no DC/AC effect)."]),
}


def main():
    PDIR.mkdir(parents=True, exist_ok=True)
    decks = {lib: sp.load(sp.NGSPICE / "sky130.lib.spice", lib_section=sec) for lib, sec in RC_CORNERS.items()}
    texts = {}
    allrefs = set()
    ctxs = {}
    for lib, deck in decks.items():
        texts[lib], refs, ctxs[lib] = subckt_text(deck, decks["typical"])
        allrefs |= refs
    if len(set(texts.values())) != 1:
        raise SystemExit("translated subcircuits differ between R/C corners - per-corner subckts needed")
    ctx = ctxs["typical"]
    header = ["* sky130A passives for LTspice: translated subcircuits (corner independent).",
              "* Generated by tools/convert_passives.py from the SkyWater sky130A PDK (Apache-2.0). Do not edit.",
              "* Instance geometry w, l in microns (sky130 .option scale=1u convention).",
              "* Dropped R .model parameters (ignored by ngspice-47 and LTspice 24.1.9; kept here for reference):",
              *[f"*   {n}" for n in sorted(set(ctx.notes))], ""]
    manifest = {"outputs": {}, "deferred": DEFERRED}
    for stem_, (sfile, pdkn, fulln, note) in VARIANTS.items():
        if pdkn or fulln:
            vtext, vrefs, vctx = subckt_text(decks["typical"], decks["typical"], pdkn, fulln)
            if vrefs != allrefs:
                raise SystemExit(f"{stem_}: variant references different globals")
            for k, c in vctx.log.items():
                if k.startswith(("PDK noise", "full-noise")):
                    ctx.log[k] = c
        else:
            vtext = texts["typical"]
        vhead = header[:2] + [f"* {n}" for n in note] + header[2:]
        (PDIR / sfile).write_text("\n".join(vhead) + vtext + "\n", encoding="ascii", newline="\n")
    for lib, deck in decks.items():
        vals = resolve_globals(deck, allrefs)
        p = PDIR / lib / "params.lib"
        p.parent.mkdir(exist_ok=True)
        p.write_text("\n".join([f"* sky130A passives corner parameters: {lib} (deck section {RC_CORNERS[lib]})",
                                "* Generated by tools/convert_passives.py from the SkyWater sky130A PDK (Apache-2.0). Do not edit.",
                                *[f".param {k}={v}" for k, v in vals.items()]]) + "\n",
                     encoding="ascii", newline="\n")
        manifest["outputs"][p.relative_to(OUT).as_posix()] = sha(p)
    for stem_, (sfile, pdkn, fulln, note) in VARIANTS.items():
        lib_lines = ["* sky130A passives (resistors, MIM and VPP capacitors) for LTspice, R/C process corners.",
                     f"* Usage:  .lib \"{stem_}.lib\" typical     (corners: " + " ".join(RC_CORNERS) + ")",
                     "* Load next to the MOSFET library, e.g. .lib \"sky130_ltspice.lib\" tt",
                     *[f"* {n}" for n in note],
                     "* Generated by tools/convert_passives.py - do not edit.", ""]
        for lib in RC_CORNERS:
            lib_lines += [f".lib {lib}", f'.include "passives/{sfile}"',
                          f'.include "passives/{lib}/params.lib"', f".endl {lib}", ""]
        lp = OUT / f"{stem_}.lib"
        lp.write_text("\n".join(lib_lines), encoding="ascii", newline="\n")
        for p in (lp, PDIR / sfile):
            manifest["outputs"][p.relative_to(OUT).as_posix()] = sha(p)
    (PDIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    rep = ["# convert_passives.py log", "",
           f"Subcircuits: {len(device_list(decks['typical']))} translated + {len(GENERIC_R)} generic-resistor wrappers",
           f"Global corner parameters per corner: {len(resolve_globals(decks['typical'], allrefs))}", ""]
    for k, c in ctx.log.items():
        rep += [f"## {k}", *[f"- {n}: {v}" for n, v in sorted(c.items())], ""]
    rep += ["## deferred", *[f"- {k}: {v}" for k, v in DEFERRED.items()]]
    (OUT / "convert_passives_log.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))
    import symbols   # symbols for every device; reads the libs just written
    print(f"{symbols.write()} symbols -> {symbols.SYMS}")


if __name__ == "__main__":
    main()
