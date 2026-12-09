Version 4
SymbolType CELL
LINE Normal -16 -16 -16 16
LINE Normal -16 -16 16 0
LINE Normal -16 16 16 0
LINE Normal 24 0 32 0
LINE Normal -32 0 -16 0
CIRCLE Normal 16 -4 24 4
TEXT -28 -6 Left 1 A
TEXT 29 -6 Right 1 Y
WINDOW 0 2 17 Left 1
WINDOW 3 -6 -15 Left 1
SYMATTR Value sky130_fd_sc_hvl__inv_1_g
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hvl inv (global supplies), drive strengths: 1 2 4 8 16 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hvl_global.lib"; VGND=VNB=0, VPWR=VPB=$G_VPWR_HV
PIN -32 0 NONE 0
PINATTR PinName A
PINATTR SpiceOrder 1
PIN 32 0 NONE 0
PINATTR PinName Y
PINATTR SpiceOrder 2
