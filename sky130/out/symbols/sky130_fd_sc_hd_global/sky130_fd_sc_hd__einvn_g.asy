Version 4
SymbolType CELL
LINE Normal -16 -16 -16 16
LINE Normal -16 -16 16 0
LINE Normal -16 16 16 0
LINE Normal -32 0 -16 0
LINE Normal -32 32 0 32
LINE Normal 0 17 0 32
LINE Normal 24 0 32 0
CIRCLE Normal -4 9 4 17
CIRCLE Normal 16 -4 24 4
TEXT -28 -6 Left 1 A
TEXT -28 26 Left 1 TE_B
TEXT 28 -6 Right 1 Z
WINDOW 0 6 17 Left 1
WINDOW 3 -6 -19 Left 1
SYMATTR Value sky130_fd_sc_hd__einvn_1_g
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd einvn (global supplies), drive strengths: 0 1 2 4 8 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd_global.lib"; VGND=VNB=0, VPWR=VPB=$G_VPWR
PIN -32 0 NONE 0
PINATTR PinName A
PINATTR SpiceOrder 1
PIN -32 32 NONE 0
PINATTR PinName TE_B
PINATTR SpiceOrder 2
PIN 32 0 NONE 0
PINATTR PinName Z
PINATTR SpiceOrder 3
