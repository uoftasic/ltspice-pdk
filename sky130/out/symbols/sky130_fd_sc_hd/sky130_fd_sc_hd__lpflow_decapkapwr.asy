Version 4
SymbolType CELL
LINE Normal -48 -8 64 -8
LINE Normal -48 8 64 8
LINE Normal -48 -8 -48 8
LINE Normal 64 -8 64 8
LINE Normal -64 0 -48 0
LINE Normal -16 -32 -16 -8
LINE Normal 16 -32 16 -8
LINE Normal -16 32 -16 8
LINE Normal 16 32 16 8
TEXT -44 2 Left 1 KAPWR
TEXT -16 -40 Center 0 VPWR
TEXT 16 -40 Center 0 VPB
TEXT -16 40 Center 0 VGND
TEXT 16 40 Center 0 VNB
WINDOW 0 68 -13 Left 1
WINDOW 3 0 56 Center 1
SYMATTR Value sky130_fd_sc_hd__lpflow_decapkapwr_3
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd lpflow_decapkapwr, drive strengths: 3 4 6 8 12 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd.lib"
PIN -64 0 NONE 0
PINATTR PinName KAPWR
PINATTR SpiceOrder 1
PIN -16 32 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 2
PIN 16 32 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 3
PIN 16 -32 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 4
PIN -16 -32 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 5
