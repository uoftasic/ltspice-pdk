Version 4
SymbolType CELL
LINE Normal -56 -8 56 -8
LINE Normal -56 8 56 8
LINE Normal -56 -8 -56 8
LINE Normal 56 -8 56 8
LINE Normal -16 -32 -16 -8
LINE Normal 16 -32 16 -8
LINE Normal -16 32 -16 8
LINE Normal 16 32 16 8
TEXT -16 -40 Center 0 VPWR
TEXT 16 -40 Center 0 VPB
TEXT -16 40 Center 0 VGND
TEXT 16 40 Center 0 VNB
WINDOW 0 60 -13 Left 1
WINDOW 3 0 56 Center 1
SYMATTR Value sky130_fd_sc_hvl__fill_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hvl fill, drive strengths: 1 2 4 8 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hvl.lib"
PIN -16 32 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 1
PIN 16 32 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 2
PIN 16 -32 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 3
PIN -16 -32 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 4
