import sys; sys.path.insert(0,'tools')
import spice_parse as sp
from spice_expr import Evaluator
from bintest import baked_card
deck=sp.load(sp.NGSPICE/"sky130.lib.spice",lib_section="tt")
env=Evaluator(deck.params,overrides={"mc_mm_switch":0,"mc_pr_switch":0,"l":1,"w":1,"mult":1})
ms=[m for m in deck.models if m.name.startswith("sky130_fd_pr__nfet_01v8__model.") and float(m.get("lmin"))<=0.15e-6<float(m.get("lmax"))]
ms.sort(key=lambda m: float(m.get("wmin")))
sel=[m for m in ms if 1e-6<=float(m.get("wmin"))<2.5e-6]
cards="\n".join(baked_card(m,env,f"nw.{i+1}","54") for i,m in enumerate(sel))
for m in sel: print(m.name,m.get("wmin"),m.get("wmax"))
net="* nf binning\nVD d 0 1.8\nVG g 0 1.2\nV1 d d1 0\nM1 d1 g 0 0 nw l=0.15u w=2.2u nf=2\n"+cards+"\n.meas op i1 find I(V1)\n.op\n.end\n"
open("out/probe/nfbin.net","w").write(net)
refs="\n".join(baked_card(m,env,f"r{i+1}","54",False) for i,m in enumerate(sel))
inst="".join(f"VR{i+1} d dr{i+1} 0\nMR{i+1} dr{i+1} g 0 0 r{i+1} l=0.15u w=2.2u nf=2\n" for i in range(len(sel)))
meas="".join(f".meas op ir{i+1} find I(VR{i+1})\n" for i in range(len(sel)))
net="* nf binning\nVD d 0 1.8\nVG g 0 1.2\nV1 d d1 0\nM1 d1 g 0 0 nw l=0.15u w=2.2u nf=2\n"+inst+cards+"\n"+refs+"\n.meas op i1 find I(V1)\n"+meas+".op\n.end\n"
open("out/probe/nfbin.net","w").write(net)
open("out/probe/nfbin_ng.spice","w").write(net.replace(".op\n",".control\nop\nprint all\n.endc\n").replace("\n.meas","\n*.meas"))
