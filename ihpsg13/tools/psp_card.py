"""PSP 103.6 model cards and the compiled PSP model for the SG13G2 MOSFETs."""
from __future__ import annotations

import re

from common import MODELS, VA
from spice_expr import Evaluator
from spice_parse import load
from va_compile import compile_va

PSP_VA = VA / "psp103" / "psp103.va"
CORNER_FILE = {"lv": "cornerMOSlv.lib", "hv": "cornerMOShv.lib"}
# model card name for each wrapper subckt (rfmode = 0)
CARD = {"sg13_lv_nmos": "sg13g2_lv_nmos_psp", "sg13_lv_pmos": "sg13g2_lv_pmos_psp",
        "sg13_hv_nmos": "sg13g2_hv_nmos_psp", "sg13_hv_pmos": "sg13g2_hv_pmos_psp"}
# card entries that are not PSP parameters (ngspice wrapper bookkeeping)
NOT_PSP = {"level", "swsoa"}
# parameters of the PDK wrapper subckt that card expressions may reference
WRAPPER = {"w", "l", "ng", "m", "pre_layout", "trise", "z1", "z2", "wmin", "rfmode", "mm_ok"}
# instance parameters the wrapper passes to the PSP instance: symbolic in the compiled model
INSTANCE = ("l", "w", "nf", "mult", "as", "ad", "ps", "pd", "dta")
INSTANCE_FIXED = {"ngcon": 2.0, "delvto": 0.0, "factuo": 1.0}


def card(device: str, section: str = "mos_tt", *, overrides=None):
    """Return (numeric card entries, wrapper-dependent entries as expressions, deck params)."""
    kind = "lv" if "_lv_" in device or device == "nmoscl_psp" else "hv"
    deck = load(MODELS / CORNER_FILE[kind], lib_section=section)
    name = device if device == "nmoscl_psp" else CARD[device]
    model = next(m for m in deck.models if m.name == name)
    ev = Evaluator(deck.params, overrides)
    numeric, wrapper = {}, {}
    for k, v in model.params:
        k = k.lower()
        if k in NOT_PSP:
            continue
        expr = v.strip("'\"")
        names = {n.lower() for n in re.findall(r"[A-Za-z_]\w*", expr) if not re.fullmatch(r"e\d*", n.lower())}
        if names & WRAPPER:
            wrapper[k] = expr
        else:
            numeric[k] = ev.eval(expr)
    return numeric, wrapper, deck.params


def compile_device(device: str, section: str = "mos_tt", gmin: float = 1e-12, *, spectra=False, overrides=None,
                   mismatch=False):
    """Compile PSP for a device; instance parameters, wrapper-dependent card entries and
    $temperature stay symbolic (leaves p:<name>, p:card_<name>, p:$temperature)."""
    numeric, wrapper, deck_params = card(device, section, overrides=overrides)
    values = {**numeric, **{k: f"card_{k}" for k in wrapper}}
    instance = {**{k: k for k in INSTANCE}, **INSTANCE_FIXED}
    if mismatch:
        instance.update(delvto="mm_vt",factuo="mm_u")
    skip = ("OPinfo", "noise_stamps" if spectra else "noise")
    model = compile_va(PSP_VA, values, instance, simparams={"gmin": gmin}, skip_blocks=skip)
    return model, wrapper, deck_params


def wrapper_instance(l, w, ng=1, m=1, trise=0.0, z1=0.34e-6, z2=0.38e-6, wmin=0.15e-6):
    """Instance values the PDK wrapper passes to PSP (rfmode = 0, as = 0)."""
    wf = max(w / ng, wmin)
    if ng % 2:
        a = wf * (z1 + (ng - 1) / 2 * z2)
        p = 2 * (wf * ((ng - 1) / 2 + 1) + z1 + (ng - 1) / 2 * z2)
        geo = {"as": a, "ad": a, "ps": p, "pd": p}
    else:
        geo = {"as": wf * (2 * z1 + max(0, (ng - 2) / 2) * z2), "ad": wf * z2 / 2 * ng,
               "ps": 2 * (wf * (2 + max(ng - 2, 0) / 2) + 2 * z1 + max(ng - 2, 0) / 2 * z2),
               "pd": (wf + z2) * ng}
    return {"l": l, "w": w, "nf": ng, "mult": m, "dta": trise, **geo}
