import sys, json
sys.path.insert(0, r"C:/Users/Roshan/Documents/ihp-ltspice/tools")
from fit_hisim import Fitter
from fit_hisim_geo import fit_geometry
S = r"C:/Users/Roshan/AppData/Local/Temp/claude/s/055232380106/scratchpad/"
start, l, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
f = Fitter("sg13_lv_nmos")
card = json.load(open(S + start)); card["xqy"] = 0.0
card, score = fit_geometry(f, card, dict(card), l, 1.0, lambda m: print(m, flush=True))
print(score)
json.dump(card, open(S + out, "w"))
