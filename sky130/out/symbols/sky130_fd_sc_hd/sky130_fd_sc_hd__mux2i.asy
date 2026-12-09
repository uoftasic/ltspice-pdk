Version 4
SymbolType CELL
LINE Normal -32 -16 -16 -16
LINE Normal -32 16 -16 16
LINE Normal -32 48 0 48
LINE Normal -16 -24 -16 24
LINE Normal -16 24 14 12
LINE Normal 14 -12 14 12
LINE Normal -16 -24 14 -12
LINE Normal 0 18 0 48
LINE Normal 22 0 32 0
LINE Normal -16 -48 -16 -40
LINE Normal 16 -48 16 -40
LINE Normal -16 64 -16 56
LINE Normal 16 64 16 56
CIRCLE Normal 14 -4 22 4
TEXT -28 -22 Left 1 A0
TEXT -28 10 Left 1 A1
TEXT 28 -6 Right 1 Y
TEXT -28 42 Left 1 S
TEXT -16 -56 Center 0 VPWR
TEXT 16 -56 Center 0 VPB
TEXT -16 72 Center 0 VGND
TEXT 16 72 Center 0 VNB
WINDOW 0 -15 1 Left 1
WINDOW 3 0 88 Center 1
SYMATTR Value sky130_fd_sc_hd__mux2i_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd mux2i, drive strengths: 1 2 4 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd.lib"
PIN -32 -16 NONE 0
PINATTR PinName A0
PINATTR SpiceOrder 1
PIN -32 16 NONE 0
PINATTR PinName A1
PINATTR SpiceOrder 2
PIN -32 48 NONE 0
PINATTR PinName S
PINATTR SpiceOrder 3
PIN -16 64 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 4
PIN 16 64 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 5
PIN 16 -48 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 6
PIN -16 -48 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 7
PIN 32 0 NONE 0
PINATTR PinName Y
PINATTR SpiceOrder 8
