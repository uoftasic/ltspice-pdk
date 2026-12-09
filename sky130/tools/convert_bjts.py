"""sky130A bipolar transistors -> LTspice subcircuits, per MOSFET corner.

Called from convert.py (the BJTs follow the tt/ff/ss/fs/sf corners through the dkis*/dkbf* and
*_junction_mult parameters, so they live in the MOSFET library). Can also be run alone:
python tools/convert_bjts.py

Devices (fixed layouts, one model each; ngspice's own subckt names and pin orders):
  npn_05v5_W1p00L1p00, npn_05v5_W1p00L2p00   C B E S   vertical npn
  npn_11v0_W1p00L1p00                        C B E S   npn + collector R + parasitic pnp + S-B diode
  pnp_05v5_W0p68L0p68, pnp_05v5_W3p40L3p40   C B E     vertical pnp (substrate = collector)

The PDK cards are SPICE Gummel-Poon (level 1, tlev=0, tlevc=0) plus ngspice's first/second-order
temperature coefficients, which LTspice does not have. ngspice bjttemp.c, with dt = T - tnom
(tnom = the card's tref):
  X(T) = X*(1 + tX1*dt + tX2*dt^2)  for  nf nr ne nc ns  ikf ikr irb itf  vaf var  rb rbm re rc
                                         tf tr  mje mjc mjs
  bf(T) = bf*(1 + tbf1*dt + tbf2*dt^2) if tbf1 or tbf2 is given, else bf*(T/tnom)^xtb  (br alike)
  is, ise, isc: the classic xti/eg formula with the UNtempered nf/ne/nc; ise and isc are divided
  by (T/tnom)^xtb even when tbf1/tbf2 replace the xtb term of beta.
  tis1/tis2/tise*/tisc*/tiss* are only used by tlev=3 (checked: tlev=0 everywhere).
LTspice's BJT applies the classic SPICE temperature model itself (is/ise/isc/bf/br with xti, eg,
xtb; caps and potentials). So every coefficient-tempered parameter above is written into a
per-instance .model as an expression of temp, and, where tbf1/tbf2 replace xtb, bf is divided by
the (T/tnom)^xtb that LTspice will apply, so ise/isc keep their xtb scaling.
tref -> tnom. subs (vertical/lateral) and dcap are dropped: subs only selects areab/areac
(all 1 here; LTspice's npn/pnp substrate junction is the vertical one), dcap is not an ngspice BJT
parameter (ignored there).

nkf (ngspice's high-injection exponent, qb = q1/2*(1 + (1+4*q2)^nkf)) does not exist in LTspice,
which always uses 0.5. For a card with nkf != 0.5 and a finite ikf, ikf and ikr are both divided by
a fitted factor k(T), i.e. q2 -> k*q2, so that LTspice's qb(k*q2, 0.5) tracks ngspice's qb(q2, nkf):
k minimises the worst relative Ic error (= qb ratio) over Ic = NKF_FIT_IC (1 uA .. 1 mA, m=1) at
each temperature from -40 to 125 C in 5 C steps, and k(T) = c0 + c1*dt + c2*dt^2 is the
least-squares quadratic through those optima (coefficients rounded to 6 digits). This is an
approximation: worst Ic error over the fit range ~4 % (W3p40) / ~7 % (npn_11v0), against 20-37 %
without it; < 1 % at 1-10 uA. Outside the fit range the error grows again.

Mismatch (MC_MM_SWITCH) is 0. Global parameters are baked to numbers per corner.
Instance multiplier m: Q m=, collector resistor R/m, diode m=; mult is accepted and ignored, as
in the PDK subckt (it only feeds the disabled mismatch terms).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import spice_parse as sp  # noqa: E402
from spice_expr import Evaluator  # noqa: E402

NAMES = ["sky130_fd_pr__npn_05v5_W1p00L1p00", "sky130_fd_pr__npn_05v5_W1p00L2p00",
         "sky130_fd_pr__npn_11v0_W1p00L1p00",
         "sky130_fd_pr__pnp_05v5_W0p68L0p68", "sky130_fd_pr__pnp_05v5_W3p40L3p40"]

# parameter -> its ngspice first/second-order temperature coefficients
TCOEF = {p: (f"t{p}1", f"t{p}2") for p in
         ("nf", "nr", "ne", "nc", "ns", "ikf", "ikr", "irb", "itf", "vaf", "var",
          "rb", "re", "rc", "tf", "tr", "mje", "mjc", "mjs")}
TCOEF["rbm"] = ("trm1", "trm2")
BETA = {"bf": ("tbf1", "tbf2"), "br": ("tbr1", "tbr2")}
TLEV3_ONLY = {"tis1", "tis2", "tise1", "tise2", "tisc1", "tisc2", "tiss1", "tiss2"}
CHECK = {"tlev": 0.0, "tlevc": 0.0}
DROP = {"subs": "vertical/lateral switch: only selects areab/areac (all 1); LTspice substrate junction is vertical",
        "dcap": "not an ngspice BJT parameter (ignored by ngspice)",
        "tlev": "0 (checked)", "tlevc": "0 (checked)", "level": "1 = Gummel-Poon",
        "gap1": "only used by tlev=1/2", "gap2": "only used by tlev=1/2",
        "ctc": "only used by tlevc=1", "cte": "only used by tlevc=1", "cts": "only used by tlevc=1",
        "nkf": "high-injection roll-off exponent, not in LTspice (standard Gummel-Poon = 0.5); "
               "cards with nkf != 0.5 differ above ikf",
        "tvjc": "only used by tlevc=1", "tvje": "only used by tlevc=1", "tvjs": "only used by tlevc=1",
        **{k: "only used by tlev=3" for k in TLEV3_ONLY}}


NKF_FIT_IC = (1e-6, 1e-3)
NKF_FIT_T = range(-40, 126, 5)


def _qb(x: float, n: float) -> float:
    return 0.5 * (1.0 + (1.0 + 4.0 * x) ** n)


def _nkf_k(ikf: float, nkf: float) -> float:
    """k minimising max |qb(x, nkf) / qb(k x, 0.5) - 1| over the x (= If/ikf) for which the
    ngspice Ic = ikf x / qb(x, nkf) lies in NKF_FIT_IC. Pure Python (deterministic)."""
    xs = []
    for i in range(4001):                       # x from 1e-9 to 1e4, log-spaced
        x = 10.0 ** (-9.0 + 13.0 * i / 4000)
        ic = ikf * x / _qb(x, nkf)
        if NKF_FIT_IC[0] <= ic <= NKF_FIT_IC[1]:
            xs.append(x)

    def worst(lk):
        k = 10.0 ** lk
        return max(abs(_qb(x, nkf) / _qb(k * x, 0.5) - 1.0) for x in xs)
    lo, hi = -3.0, 1.0
    for _ in range(100):                        # ternary search on log10 k (unimodal)
        a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if worst(a) < worst(b):
            hi = b
        else:
            lo = a
    return 10.0 ** ((lo + hi) / 2)


def _lstsq3(ts: list[float], ks: list[float]) -> list[float]:
    """Least-squares c0 + c1 t + c2 t^2 via the 3x3 normal equations (Gauss-Jordan)."""
    s = [sum(t ** j for t in ts) for j in range(5)]
    a = [[s[0], s[1], s[2], sum(ks)],
         [s[1], s[2], s[3], sum(k * t for k, t in zip(ks, ts))],
         [s[2], s[3], s[4], sum(k * t * t for k, t in zip(ks, ts))]]
    for c in range(3):
        piv = a[c][c]
        a[c] = [v / piv for v in a[c]]
        for r in range(3):
            if r != c:
                f = a[r][c]
                a[r] = [vr - f * vc for vr, vc in zip(a[r], a[c])]
    return [a[r][3] for r in range(3)]


def nkf_fit(p: dict, tnom: float) -> list[float] | None:
    """[c0, c1, c2] of k(T) = c0 + c1*(T-tnom) + c2*(T-tnom)^2, or None if nkf has no effect."""
    nkf, ikf = p.get("nkf", 0.5), p.get("ikf", 0.0)
    if nkf == 0.5 or ikf <= 0 or ikf > 1.0:     # ikf <= 0: infinite; > 1 A: never reached
        return None
    a, b = p.get("tikf1", 0.0), p.get("tikf2", 0.0)
    ts, ks = [], []
    for T in NKF_FIT_T:
        dt = T - tnom
        ts.append(dt)
        ks.append(_nkf_k(ikf * (1 + a * dt + b * dt * dt), nkf))
    return [float(f"{c:.6g}") for c in _lstsq3(ts, ks)]


def fmt(v: float) -> str:
    r = repr(float(v))
    return "0.0" if r == "-0.0" else r


def _kv_tokens(text: str) -> list[str]:
    return re.sub(r"\s*=\s*", "=", text).split()


def translate(deck: sp.Deck, name: str, log: dict) -> str:
    lname = name.lower()
    lines = deck.subckts[lname]
    head = _kv_tokens(lines[0].text)
    pins = [t for t in head[2:] if "=" not in t and t.lower() not in ("params:", "+")]
    over = {"mc_mm_switch": 0, "mc_pr_switch": 0}
    params_hdr = []
    for t in head[2:]:
        if "=" in t:
            k, v = t.split("=", 1)
            params_hdr.append((k.lower(), v))
    body_params = []
    for ll in lines[1:]:
        if ll.text.lower().startswith(".param"):
            body_params += [(k.lower(), v) for k, v in sp.split_assignments(ll.text[6:])]
    for k, v in params_hdr + body_params:
        over[k] = Evaluator(deck.params, overrides=dict(over)).eval(v) if not sp.is_number(v) else float(v)
    if over.get("mult", 1.0) != 1.0:
        raise SystemExit(f"{name}: mult default {over['mult']} != 1")
    env = Evaluator(deck.params, overrides=over)
    num = lambda v: float(v) if sp.is_number(v) else env.eval(v)  # noqa: E731

    models = {m.name.lower(): m for m in deck.models if m.subckt == lname}
    out = [f".subckt {name} {' '.join(pins)} mult=1 m=1"]
    for mname, m in models.items():
        p = {k.lower(): num(v) for k, v in m.params}
        for k, want in CHECK.items():
            if p.get(k, 0.0) != want:
                raise SystemExit(f"{name}/{mname}: {k}={p.get(k)} (converter handles {want} only)")
        for k in TLEV3_ONLY:
            p.pop(k, None)
        tnom = p.pop("tref", p.pop("tnom", 27.0))
        dt = f"(temp-{fmt(tnom)})"
        known = set(TCOEF) | {c for pair in TCOEF.values() for c in pair} | set(BETA) | \
            {c for pair in BETA.values() for c in pair} | set(DROP) | {
            "is", "ise", "isc", "iss", "xti", "xtb", "eg", "cje", "vje", "cjc", "vjc", "xcjc", "cjs", "vjs",
            "fc", "ptf", "xtf", "vtf", "af", "kf", "ibc", "ibe"}
        unknown = sorted(set(p) - known)
        if unknown:
            raise SystemExit(f"{name}/{mname}: unhandled parameters {unknown}")
        coefs = {c for pair in list(TCOEF.values()) + list(BETA.values()) for c in pair}
        items = []
        for k, v in p.items():
            if k in coefs or k in DROP:
                continue
            if k in ("ibe", "ibc") and v == 0:
                # ngspice: 0 means "use is"; LTspice takes 0 literally and switches the junction off
                log.setdefault("bjts: dropped", {})[k] = "0 = 'use is' in ngspice; LTspice would read 0 literally"
                continue
            if k in TCOEF:
                a, b = (p.get(c, 0.0) for c in TCOEF[k])
                if (a or b) and v != 0:
                    items.append(f"{k}={{{fmt(v)}*(1+{fmt(a)}*{dt}+{fmt(b)}*{dt}**2)}}")
                    log.setdefault("bjts: tempered by tX1/tX2 (expression of temp)", {}).setdefault(k, 0)
                    log["bjts: tempered by tX1/tX2 (expression of temp)"][k] += 1
                    continue
            if k in BETA:
                c1, c2 = BETA[k]
                a, b, xtb = p.get(c1, 0.0), p.get(c2, 0.0), p.get("xtb", 0.0)
                if (c1 in p or c2 in p) and (a or b or xtb):
                    undo = f"/((temp+273.15)/{fmt(tnom + 273.15)})**{fmt(xtb)}" if xtb else ""
                    items.append(f"{k}={{{fmt(v)}*(1+{fmt(a)}*{dt}+{fmt(b)}*{dt}**2){undo}}}")
                    log.setdefault("bjts: tempered by tX1/tX2 (expression of temp)", {}).setdefault(k, 0)
                    log["bjts: tempered by tX1/tX2 (expression of temp)"][k] += 1
                    continue
            items.append(f"{k}={fmt(v)}")
        kfit = nkf_fit(p, tnom)
        if kfit:
            kx = f"({fmt(kfit[0])}+{fmt(kfit[1])}*{dt}+{fmt(kfit[2])}*{dt}**2)"
            for i, it in enumerate(items):
                k, val = it.split("=", 1)
                if k in ("ikf", "ikr") and val not in ("0.0",):
                    inner = val[1:-1] if val.startswith("{") else val
                    items[i] = f"{k}={{{inner}/{kx}}}"
            log.setdefault("bjts: nkf != 0.5 -> ikf, ikr divided by fitted k(T) (see convert_bjts.py)",
                           {})[mname] = f"nkf={p['nkf']}, k(T)={kx}"
        items.append(f"tnom={fmt(tnom)}")
        for k in sorted(set(p) & set(DROP)):
            log.setdefault("bjts: dropped", {})[k] = DROP[k]
        if p.get("nkf", 0.5) != 0.5:
            log.setdefault("bjts: nkf != 0.5 (high-injection roll-off differs from ngspice)", {})[mname] = p["nkf"]
        mt = m.mtype.lower()
        out.append(f".model {mname} {mt}(")
        for i in range(0, len(items), 6):
            out.append("+ " + " ".join(items[i:i + 6]))
        out.append("+ )")

    for ll in lines[1:]:
        t = ll.text
        low = t.lower()
        if low.startswith((".param", ".model")):
            continue
        toks = _kv_tokens(t)
        c = low[0]
        if c == "q":
            nodes = [x for x in toks[1:] if "=" not in x]
            mdl = nodes[-1]
            if mdl.lower() not in models:
                raise SystemExit(f"{name}: Q model {mdl} not inside the subckt")
            if any("=" in x for x in toks[1:]):
                raise SystemExit(f"{name}: Q instance parameters not handled: {t}")
            out.append(f"{toks[0]} {' '.join(nodes[:-1])} {mdl.lower()} m={{m}}")
        elif c == "r":
            kv = dict(x.split("=", 1) for x in toks[3:] if "=" in x)
            pos = [x for x in toks[3:] if "=" not in x]
            r = num(kv.pop("r", pos[0] if pos else "nan"))
            tcs = " ".join(f"{k}={fmt(num(v))}" for k, v in kv.items() if k.lower() in ("tc1", "tc2"))
            if set(k.lower() for k in kv) - {"tc1", "tc2"}:
                raise SystemExit(f"{name}: resistor parameters not handled: {t}")
            out.append(f"{toks[0]} {toks[1]} {toks[2]} {{{fmt(r)}/m}} {tcs}".rstrip())
        elif c == "d":
            kv = dict(x.split("=", 1) for x in toks[4:] if "=" in x)
            if set(k.lower() for k in kv) - {"area", "pj"}:
                raise SystemExit(f"{name}: diode parameters not handled: {t}")
            area = fmt(num(kv.get("area", "1")))
            pj = fmt(num(kv.get("pj", "0")))   # ngspice D instance: pj defaults to 0
            out.append(f"X{toks[0]} {toks[1]} {toks[2]} {toks[3].lower()} area={area} pj={pj} m={{m}}")
        else:
            raise SystemExit(f"{name}: element not handled: {t[:50]}")
    out.append(f".ends {name}")
    return "\n".join(out)


def write(decks: dict[str, sp.Deck], models_dir: Path, log: dict | None = None) -> list[Path]:
    log = {} if log is None else log
    paths = []
    for corner, deck in decks.items():
        p = models_dir / corner / "sky130_fd_pr__bjts.lib"
        p.parent.mkdir(parents=True, exist_ok=True)
        head = [f"* sky130A bipolar transistors for LTspice, corner {corner}.",
                "* Generated by tools/convert_bjts.py from the SkyWater sky130A PDK (Apache-2.0). Do not edit.",
                "* Use: X1 c b e s sky130_fd_pr__npn_05v5_W1p00L1p00 [m=]    (npn: C B E S)",
                "*      X2 c b e   sky130_fd_pr__pnp_05v5_W0p68L0p68 [m=]    (pnp: C B E; substrate = collector)",
                "* Temperature coefficients tX1/tX2 of the PDK cards are written as expressions of temp.", ""]
        body = "\n\n".join(translate(deck, n, log) for n in NAMES)
        p.write_text("\n".join(head) + body + "\n", encoding="ascii", newline="\n")
        paths.append(p)
    return paths


if __name__ == "__main__":
    from devices import CORNERS
    ds = {c: sp.load(sp.NGSPICE / "sky130.lib.spice", lib_section=c) for c in CORNERS}
    lg = {}
    for q in write(ds, sp.ROOT / "out" / "models", lg):
        print(q)
    print(lg)
