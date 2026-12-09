import sys, json
sys.path.insert(0, r"C:/Users/Roshan/Documents/ihp-ltspice/tools")
import numpy as np, rf_check
from hisim_lib import subckt
S = r"C:/Users/Roshan/AppData/Local/Temp/claude/s/055232380106/scratchpad/"
card = json.load(open(S + sys.argv[1])); l = float(sys.argv[2])
lib = rf_check.FOLDER / "test_lv_nmos.lib"; lib.write_text("\n".join(subckt("sg13_lv_nmos", card)) + "\n")
b = [(0.5, 0.75, 0.0), (0.75, 0.75, 0.0), (1.0, 1.2, 0.0), (1.5, 1.5, 0.0), (0.75, 0.1, 0.0)]
r = rf_check.psp_y("sg13_lv_nmos", l, 1, 1, b, 1, fstop=1e12)
t = rf_check.lt_y("sg13_lv_nmos", lib, l, 1, 1, b, 1, fstop=1e12)
c = rf_check.compare(r, t)
np.set_printoptions(precision=3, suppress=True)
for n, bb in enumerate(b):
    e = c["y_err"][n]
    print(f"vg={bb[0]} vd={bb[1]}: |dY|/|Y| to 30 GHz  y11 {e[1,1]:.3f} y12 {e[1,0]:.3f} y21 {e[0,1]:.3f} y22 {e[0,0]:.3f}"
          f"   fT {c['ft_ref'][n]/1e9:.1f} GHz x{c['ft_ratio'][n]:.3f}  fmax {c['fmax_ref'][n]/1e9:.1f} GHz x{c['fmax_ratio'][n]:.3f}")
f = r[0]
for n in (1, 2):
    for k in (0, 20, 25, 30, 35):
        yr, yt = r[1][n, k], t[1][n, k]
        print(f"bias {b[n]} f={f[k]/1e9:7.2f} GHz  y22 PSP {yr[0,0]*1e6:.3f}  HSM {yt[0,0]*1e6:.3f} uS   y12 PSP {yr[1,0]*1e6:.3f} HSM {yt[1,0]*1e6:.3f}")
