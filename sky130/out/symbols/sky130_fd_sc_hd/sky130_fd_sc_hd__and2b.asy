Version 4
SymbolType CELL
LINE Normal -48 16 -24 16
LINE Normal -24 -24 -24 24
LINE Normal -24 24 4 24
LINE Normal -24 -24 4 -24
LINE Normal 28 0 48 0
LINE Normal -48 -16 -32 -16
LINE Normal -32 -48 -32 -40
LINE Normal 0 -48 0 -24
LINE Normal -32 48 -32 40
LINE Normal 0 48 0 24
CIRCLE Normal -32 -20 -24 -12
ARC Normal -20 -24 28 24 4 24 4 -24
TEXT -48 -22 Left 1 A_N
TEXT -44 10 Left 1 B
TEXT 44 -6 Right 1 X
TEXT -32 -56 Center 0 VPWR
TEXT 0 -56 Center 0 VPB
TEXT -32 56 Center 0 VGND
TEXT 0 56 Center 0 VNB
WINDOW 0 -23 1 Left 1
WINDOW 3 -16 72 Center 1
SYMATTR Value sky130_fd_sc_hd__and2b_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd and2b, drive strengths: 1 2 4 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd.lib"
PIN -48 -16 NONE 0
PINATTR PinName A_N
PINATTR SpiceOrder 1
PIN -48 16 NONE 0
PINATTR PinName B
PINATTR SpiceOrder 2
PIN -32 48 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 3
PIN 0 48 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 4
PIN 0 -48 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 5
PIN -32 -48 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 6
PIN 48 0 NONE 0
PINATTR PinName X
PINATTR SpiceOrder 7
