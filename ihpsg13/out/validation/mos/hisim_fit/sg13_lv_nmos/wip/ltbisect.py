import sys, json
sys.path.insert(0, r"C:/Users/Roshan/Documents/ihp-ltspice/tools")
import numpy as np
from sim import run_ltspice
from hisim_probe import FOLDER
from fit_hisim import base_card
S = r"C:/Users/Roshan/AppData/Local/Temp/claude/s/055232380106/scratchpad/"
good = base_card("sg13_lv_nmos")
bad = json.load(open(S + "card_l1w1_cv0.json"))
geo = "l=1e-6 w=1e-6 nf=1 as=3.4e-13 ad=3.4e-13 ps=2.68e-6 pd=2.68e-6"

def cdg(card, tag="b"):
    lines = ["* ac", ".model hsm nmos level=73", *[f"+ {k}={v!r}" for k, v in card.items()],
             "VD d 0 dc 1", "VG g 0 dc 1 ac 1", "VB b 0 0", f"M1 d g 0 b hsm {geo}", ".ac list 1e6", ".end", ""]
    r = run_ltspice("\n".join(lines), FOLDER / "ac", "bis" + tag)
    return -r["i(vd)"][0].imag / (2 * np.pi * 1e6)

print("good", cdg(good), "bad", cdg(bad))
diff = [k for k in bad if bad[k] != good.get(k)]
print(len(diff), "differing")
while len(diff) > 1:
    half = diff[: len(diff) // 2]
    c = {**good, **{k: bad[k] for k in half}}
    v = cdg(c)
    print(len(half), v)
    diff = half if abs(v) > 1e-12 else diff[len(diff) // 2:]
print("culprit", diff, {k: (good.get(k), bad[k]) for k in diff})
