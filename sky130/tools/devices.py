"""Device registry for the converter. Add a device by adding an entry here.

Fields
  polarity   'n' or 'p' (LTspice model type nmos/pmos)
  model      binned model base name in the PDK (cards are <model>.<i>)
  subckt     public subcircuit name (matches the sky130 device name)
  default_l, default_w   wrapper defaults in microns
  diff_ext   source/drain diffusion extension (um) used for auto ad/as/pd/ps (xschem convention)
  vg, vd     validation sweep limits |Vgs|, |Vds| in V (default 1.8)
  internal   no symbol (core of a composite device)
  delvto     wrapper accepts delvto (threshold shift, V) like the PDK subckt
"""

DEVICES = {
    "nfet_01v8": dict(polarity="n", default_l=0.15, default_w=1.0, diff_ext=0.29),
    "pfet_01v8": dict(polarity="p", default_l=0.15, default_w=1.0, diff_ext=0.29),
    "nfet_01v8_lvt": dict(polarity="n", default_l=0.15, default_w=1.0, diff_ext=0.29),
    "pfet_01v8_lvt": dict(polarity="p", default_l=0.35, default_w=1.0, diff_ext=0.29),
    "pfet_01v8_hvt": dict(polarity="p", default_l=0.15, default_w=1.0, diff_ext=0.29),
    # native (zero-Vt) devices: the PDK only characterises discrete W/L points (+-5 nm windows)
    "nfet_03v3_nvt": dict(polarity="n", default_l=0.5, default_w=1.0, diff_ext=0.29, vg=3.3, vd=3.3),
    "nfet_05v0_nvt": dict(polarity="n", default_l=0.9, default_w=1.0, diff_ext=0.29, vg=5.0, vd=5.0),
    # 5 V gate / 10.5 V drain devices
    "nfet_g5v0d10v5": dict(polarity="n", default_l=0.5, default_w=1.0, diff_ext=0.29, vg=5.0, vd=10.5),
    "pfet_g5v0d10v5": dict(polarity="p", default_l=0.5, default_w=1.0, diff_ext=0.29, vg=5.0, vd=10.5),
    # cores of the g5v0d16v0 composite devices (tools/convert_hv.py); internal = no symbol of their own
    "nfet_g5v0d16v0__base": dict(polarity="n", default_l=0.7, default_w=20.0, diff_ext=0.29, vg=5.0, vd=5.0,
                                 model="sky130_fd_pr__nfet_g5v0d16v0__model_base", internal=True, delvto=True),
    "pfet_g5v0d16v0__base": dict(polarity="p", default_l=0.66, default_w=20.0, diff_ext=0.29, vg=5.0, vd=5.0,
                                 model="sky130_fd_pr__pfet_g5v0d16v0__model_base", internal=True, delvto=True),
}

for _name, _d in DEVICES.items():
    _d.setdefault("subckt", f"sky130_fd_pr__{_name}")
    _d.setdefault("model", f"sky130_fd_pr__{_name}__model")

CORNERS = ["tt", "ff", "ss", "fs", "sf"]
