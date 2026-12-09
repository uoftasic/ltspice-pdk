"""Translate sg13g2_hbt_mod.lib (VBIC npn13G2/l/v, GP pnpMPA) to LTspice.

Translation, not a fit: LTspice level 9 is the same VBIC as ngspice's (out/feasibility.md 2.2).
Changes, all logged:
  * self-heating: LTspice's VBIC has no thermal node. The cards are isothermal, i.e. equal to
    the PDK with selft=0. The `_5t` temperature pin is held at 0 V (no temperature rise).
  * xrb -> xrbx, xrc -> xrcx (ngspice aliases, measured); vbe_max/vbc_max/vce_max (SOA warning
    limits) and rth/cth dropped.
  * dtemp -> instance temp={temp+dtemp} (LTspice Q instance temperature, probed).
  * mismatch (agauss, mm_ok) removed: the *_fac_mm factors are 1, as in the PDK with mm_ok=0.
  * m: npn13G2* declare m (mismatch scaling only); ngspice then treats an instance m as that
    parameter, so m has no electrical effect, here as in the PDK. pnpMPA has no m parameter, so
    ngspice multiplies the instance; LTspice does not, so m is applied to its transistor.
"""
from __future__ import annotations

import re

from common import MODELS, LIBDIR, Log, brace, header, lt_expr, write
from spice_parse import logical_lines, split_assignments

SRC = MODELS / "sg13g2_hbt_mod.lib"
DROP_MODEL = {"vbe_max", "vbc_max", "vce_max", "rth", "cth"}
RENAME = {"xrb": "xrbx", "xrc": "xrcx"}
# VBIC overlap capacitances that LTspice 24.1.9 accepts but ignores (measured: AC Y-parameters
# short by exactly cbeo / cbco). Moved to explicit capacitors between the transistor terminals.
OVERLAP_CAPS = {"cbeo": (1, 2), "cbco": (1, 0)}  # (node index, node index) in Q's c b e
MISMATCH_PARAM = re.compile(r"^\w+_(mm|fac_mm)$")


def strip_mm(expr: str) -> str:
    return re.sub(r"\*\s*\w+_fac_mm\b", "", expr)


def blocks():
    cur = None
    for ll in logical_lines(SRC):
        t = ll.text
        low = t.lower()
        if low.startswith(".subckt"):
            cur = {"header": t, "lines": []}
        elif low.startswith(".ends"):
            yield cur
            cur = None
        elif cur is not None:
            cur["lines"].append(t)
        elif low.startswith(".param"):
            yield {"global_param": t}


def convert(log: Log) -> list[str]:
    out = header("IHP SG13G2 HBTs (VBIC) and pnpMPA (Gummel-Poon) for LTspice", "translation",
                 ["Isothermal: equals the PDK with selft=0 (LTspice's VBIC has no self-heating).",
                  "Corner multipliers (vbic_*, sgp_mpa_*) are .params set by the corner section.",
                  "sg13_hbt_gmin (default 1e-12 = gmin): (m-1)*gmin compensation on pnpMPA junctions."])
    out.append(".param sg13_hbt_gmin=1e-12")
    for b in blocks():
        if "global_param" in b:
            out.append(".param " + " ".join(f"{k}={brace(lt_expr(v))}" for k, v in
                                            split_assignments(b["global_param"][6:])))
            continue
        hdr = b["header"].split()
        name, pins = hdr[1], [p for p in hdr[2:] if "=" not in p]
        params: list[tuple[str, str]] = []
        model_lines, elements = [], []
        model = None
        for t in b["lines"]:
            low = t.lower()
            if low.startswith(".param"):
                for k, v in split_assignments(t[6:]):
                    if MISMATCH_PARAM.match(k):
                        continue
                    params.append((k, v))
            elif low.startswith(".model"):
                parts = t.split(None, 3)
                model = (parts[1], parts[2], split_assignments(parts[3] if len(parts) > 3 else ""))
            else:
                elements.append(t)
        # header params (first .param block of the subckt) -> subckt header params
        hp = [(k, v) for k, v in params]
        mname, mtype, mparams = model
        mp, caps = [], []
        for k, v in mparams:
            if k in OVERLAP_CAPS:
                caps.append((k, strip_mm(v)))
                log.add("HBTs", f"`{k}` (VBIC overlap capacitance) is ignored by LTspice's VBIC; it is an "
                                "explicit capacitor between the transistor terminals instead (times `m`).")
                continue
            if k in DROP_MODEL:
                log.add("HBT model parameters dropped", f"`{name}`: `{k}={v}`")
                continue
            if k in RENAME:
                log.add("HBT model parameters renamed", f"`{k}` -> `{RENAME[k]}` (ngspice alias, measured)")
                k = RENAME[k]
            mp.append((k, strip_mm(v)))
        lt_params = []
        for k, v in hp:
            e = lt_expr(v)
            lt_params.append(f"{k}={e if re.fullmatch(r'[-+0-9.eE]+[a-zA-Z]*', e) else brace(e)}")
        out += ["", f".subckt {name} {' '.join(pins)} {' '.join(lt_params)}"]
        # ngspice: an X-line m sets a declared subckt parameter m instead of multiplying the instance
        # (measured). The npn subckts declare m (mismatch scaling only, Q has m=1), so m has no
        # electrical effect there; pnpMPA declares none, so ngspice multiplies it -> m on its elements.
        has_m = any(k == "m" for k, _ in hp)
        mult = "" if has_m else " m={m}"
        if not has_m:
            out[-1] += " m=1"
        else:
            log.add("HBTs", f"`{name}`: `m` is accepted but has no electrical effect, exactly as in the PDK "
                            "(the PDK subckt declares `m` for mismatch scaling only and its Q has `m=1`; ngspice "
                            "then treats an instance `m` as that parameter, measured). Use `Nx` or parallel instances.")
        for el in elements:
            toks = el.split()
            ref = toks[0]
            kind = ref[0].upper()
            if kind == "Q":
                # Q c b e s [t] model [area=..] [dtemp=..] [m=..]
                rest = [x for x in toks[1:] if "=" not in x]
                kv = dict(split_assignments(" ".join(x for x in toks[1:] if "=" in x)))
                nodes, mod = rest[:-1], rest[-1]
                if len(nodes) == 5:
                    nodes = nodes[:4]
                    log.add("HBTs", "The VBIC thermal node is dropped (no self-heating in LTspice); "
                                    "the `_5t` variants' `t` pin reads 0 V (no temperature rise).")
                inst = f"{ref} {' '.join(nodes)} {mod}"
                area = lt_expr(kv.pop("area")) if "area" in kv else "1"
                if mult:
                    # LTspice 24.1.9's BJT m scales the base-resistance thermal noise wrongly (m=3 vs three
                    # parallel devices: +3.9e-3 in output noise; ngspice's m equals the parallel devices). The
                    # Gummel-Poon area factor scales every current, resistance and capacitance like m and its
                    # noise matches the parallel devices exactly, except flicker (KF*Ib^AF is not per device):
                    # so m goes into area, which needs kf = 0.
                    kfv = dict(mp).get("kf", "0")
                    assert float(kfv) == 0.0, (name, "m folded into area needs kf = 0", kfv)
                    inst += f" {brace(f'({area})*m')}"
                    # the area factor does not multiply LTspice's junction gmin either: (m-1)*gmin, as ngspice
                    gmin_fix = [f"G{ref[1:]}gbc {nodes[1]} {nodes[0]} {nodes[1]} {nodes[0]} {{(m-1)*sg13_hbt_gmin}}",
                                f"G{ref[1:]}gbe {nodes[1]} {nodes[2]} {nodes[1]} {nodes[2]} {{(m-1)*sg13_hbt_gmin}}"]
                    log.add("HBTs", f"`{name}`: `m` is applied as a factor on the Q area, not as LTspice's Q `m`: "
                                    "LTspice 24.1.9 scales the base-resistance thermal noise of a BJT with m "
                                    "incorrectly (m=3 against three parallel devices: +3.9e-3 in output noise, "
                                    "measured; ngspice's m equals the parallel devices). The area factor is exact "
                                    "for this model (kf = 0): DC, AC and noise equal m parallel devices (measured).")
                elif "area" in kv or area != "1":
                    inst += f" {brace(area)}"
                if "dtemp" in kv:
                    kv.pop("dtemp")
                    inst += " temp={temp+dtemp}"
                kv.pop("m", None)
                assert not kv, (name, kv)
                out.append(inst)
                if mult:
                    out += gmin_fix
                for k, v in caps:
                    a, b_ = OVERLAP_CAPS[k]
                    out.append(f"C{k[1:]} {nodes[a]} {nodes[b_]} {brace(lt_expr(v))}{mult}")
            elif kind in "RC":
                # Rsub s1 bn R = 'expr'   /  Csub s1 bn C = 'expr'   / Rt t 0 R = 1e9
                m = re.match(r"(\S+)\s+(\S+)\s+(\S+)\s+[RCrc]\s*=\s*(.+)$", el)
                r, n1, n2, val = m.groups()
                val = lt_expr(val)
                if r.lower() == "rt":
                    if "t" not in [p.lower() for p in pins]:
                        continue  # 4-terminal: thermal node dropped with the Q thermal node
                    out.append(f"{r} {n1} {n2} 1e9")
                    continue
                out.append(f"{r} {n1} {n2} {brace(val)}{mult}")
            else:
                raise ValueError(f"{name}: unexpected element {el}")
        out.append(f".model {mname} {mtype}")
        for k, v in mp:
            e = lt_expr(v)
            out.append(f"+ {k}={e if re.fullmatch(r'[-+0-9.eE]+', e) else brace(e)}")
        out.append(f".ends {name}")
        if any(k == "selft" for k, _ in hp):
            log.add("HBTs", "`selft` is accepted and ignored: the library is isothermal (= PDK with `selft=0`).")
        if any(k == "sw_nqs" for k, _ in hp):
            log.add("HBTs", "`sw_nqs=1` (excess phase `td`) is passed to LTspice's VBIC unchanged; "
                            "LTspice's help says its VBIC has no excess-phase network. Default `sw_nqs=0` gives `td=0` in both.")
    log.add("HBTs", "Mismatch (`mm_ok`, `agauss`) removed; the `*_fac_mm` factors are 1 (PDK with `mm_ok=0`).")
    log.add("HBTs", "`pnpMPA`: `m` multiplies the transistor (ngspice multiplies a subcircuit instance without "
                    "an `m` parameter; LTspice does not, so it is applied inside).")
    log.add("HBTs", "`dtemp` becomes the LTspice instance temperature `temp={temp+dtemp}`.")
    return out


def main(log: Log):
    return write(LIBDIR / "hbt.lib", convert(log))


if __name__ == "__main__":
    lg = Log("HBT conversion log")
    print(main(lg))
    print(lg.render())
