Version 4
SymbolType CELL
LINE Normal 14 0 32 0
LINE Normal -32 -16 -16 -16
LINE Normal -32 16 -16 16
LINE Normal -32 48 0 48
LINE Normal -16 -24 -16 24
LINE Normal -16 24 14 12
LINE Normal 14 -12 14 12
LINE Normal -16 -24 14 -12
LINE Normal 0 18 0 48
LINE Normal -32 -48 -32 -40
LINE Normal 0 -48 0 -40
LINE Normal -32 64 -32 56
LINE Normal 0 64 0 56
TEXT -28 -22 Left 1 A0
TEXT -28 10 Left 1 A1
TEXT 28 -6 Right 1 X
TEXT -28 42 Left 1 S
TEXT -32 -56 Center 0 VPWR
TEXT 0 -56 Center 0 VPB
TEXT -32 72 Center 0 VGND
TEXT 0 72 Center 0 VNB
WINDOW 0 -15 1 Left 1
WINDOW 3 -16 88 Center 1
SYMATTR Value sky130_fd_sc_hd__mux2_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd mux2, drive strengths: 1 2 4 8 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd.lib"
PIN -32 -16 NONE 0
PINATTR PinName A0
PINATTR SpiceOrder 1
PIN -32 16 NONE 0
PINATTR PinName A1
PINATTR SpiceOrder 2
PIN -32 48 NONE 0
PINATTR PinName S
PINATTR SpiceOrder 3
PIN -32 64 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 4
PIN 0 64 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 5
PIN 0 -48 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 6
PIN -32 -48 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 7
PIN 32 0 NONE 0
PINATTR PinName X
PINATTR SpiceOrder 8
