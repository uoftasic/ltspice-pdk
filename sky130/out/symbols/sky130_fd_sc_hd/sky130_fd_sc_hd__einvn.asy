Version 4
SymbolType CELL
LINE Normal -16 -16 -16 16
LINE Normal -16 -16 16 0
LINE Normal -16 16 16 0
LINE Normal -32 0 -16 0
LINE Normal -32 32 0 32
LINE Normal 0 17 0 32
LINE Normal 24 0 32 0
LINE Normal -16 -32 -16 -24
LINE Normal 16 -32 16 -24
LINE Normal -16 48 -16 40
LINE Normal 16 48 16 40
CIRCLE Normal -4 9 4 17
CIRCLE Normal 16 -4 24 4
TEXT -28 -6 Left 1 A
TEXT -28 26 Left 1 TE_B
TEXT 28 -6 Right 1 Z
TEXT -16 -40 Center 0 VPWR
TEXT 16 -40 Center 0 VPB
TEXT -16 56 Center 0 VGND
TEXT 16 56 Center 0 VNB
WINDOW 0 6 17 Left 1
WINDOW 3 0 72 Center 1
SYMATTR Value sky130_fd_sc_hd__einvn_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd einvn, drive strengths: 0 1 2 4 8 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd.lib"
PIN -32 0 NONE 0
PINATTR PinName A
PINATTR SpiceOrder 1
PIN -32 32 NONE 0
PINATTR PinName TE_B
PINATTR SpiceOrder 2
PIN -16 48 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 3
PIN 16 48 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 4
PIN 16 -32 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 5
PIN -16 -32 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 6
PIN 32 0 NONE 0
PINATTR PinName Z
PINATTR SpiceOrder 7
