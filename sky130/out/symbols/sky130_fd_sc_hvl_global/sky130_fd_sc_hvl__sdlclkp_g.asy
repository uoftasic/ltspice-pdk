Version 4
SymbolType CELL
LINE Normal -48 -24 64 -24
LINE Normal -48 24 64 24
LINE Normal -48 -24 -48 24
LINE Normal 64 -24 64 24
LINE Normal -64 -16 -48 -16
LINE Normal -64 0 -48 0
LINE Normal -64 16 -48 16
LINE Normal 64 -16 80 -16
TEXT -44 -14 Left 1 CLK
TEXT -44 2 Left 1 GATE
TEXT -44 18 Left 1 SCE
TEXT 60 -14 Right 1 GCLK
WINDOW 0 68 -29 Left 1
WINDOW 3 8 2 Center 1
SYMATTR Value sky130_fd_sc_hvl__sdlclkp_1_g
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hvl sdlclkp (global supplies), drive strengths: 1 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hvl_global.lib"; VGND=VNB=0, VPWR=VPB=$G_VPWR_HV
PIN -64 -16 NONE 0
PINATTR PinName CLK
PINATTR SpiceOrder 1
PIN -64 0 NONE 0
PINATTR PinName GATE
PINATTR SpiceOrder 2
PIN -64 16 NONE 0
PINATTR PinName SCE
PINATTR SpiceOrder 3
PIN 80 -16 NONE 0
PINATTR PinName GCLK
PINATTR SpiceOrder 4
