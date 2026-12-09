import sys, time, json
sys.path.insert(0, r"C:/Users/Roshan/Documents/ihp-ltspice/tools")
import numpy as np
from fit_hisim import Fitter, Dataset
S = r"C:/Users/Roshan/AppData/Local/Temp/claude/s/055232380106/scratchpad/"
L = float(sys.argv[1]); W = float(sys.argv[2]); tag = sys.argv[3]; start = sys.argv[4]
f = Fitter("sg13_lv_nmos")
vg = np.round(np.arange(0, 1.501, 0.05), 6)
dc = Dataset("dc", L, W, 1, 27, vg, np.array([0.05, 0.3, 0.8, 1.5]), np.array([0.0, -0.4, -0.8]))
cv = Dataset("cv", L, W, 1, 27, np.round(np.arange(-0.5, 1.501, 0.125), 6), np.array([0.0, 0.4, 1.5]), np.array([0.0, -0.8]))
card = json.load(open(S + start)); card["xqy"] = 0.0; card["pgd1"] = min(card["pgd1"], 0.05)
card.update(cgso=5e-10, cgdo=5e-10)
dcn = ["tox", "qme1", "qme2", "qme3", "pgd1", "pgd2", "pgd3", "vfbc", "nsubc", "nsubp", "muecb0", "muecb1", "mueph0", "mueph1", "muesr0", "muesr1", "ndep", "ninv", "vmax", "vover", "voverp", "clm1", "clm2", "clm3", "xld", "bb", "scp1", "sc1", "parl2", "rs", "rd"]
cvn = ["cgso", "cgdo", "cgbo", "cj", "mj", "pb", "cjsw", "mjsw", "pbsw", "cjswg", "mjswg", "pbswg", "clm5", "clm6", "qdftvd"]
t = time.time()
print("start", f.score(card, [dc, cv]), flush=True)
card = f.fit(card, cvn, [cv], max_nfev=25)
print("cv:", f.score(card, [dc, cv]), f"{time.time()-t:.0f} s", flush=True)
for rnd in range(3):
    card = f.fit(card, dcn + cvn, [dc, cv], max_nfev=40)
    print(f"joint {rnd}:", f.score(card, [dc, cv]), f"{time.time()-t:.0f} s", flush=True)
    json.dump(card, open(S + f"card_{tag}.json", "w"))
