Version 4
SymbolType CELL
LINE Normal 0 0 96 0
LINE Normal 96 0 96 64
LINE Normal 96 64 0 64
LINE Normal 0 64 0 0
LINE Normal -16 32 0 32
LINE Normal 96 32 112 32
LINE Normal 32 -16 32 0
LINE Normal 64 -16 64 0
LINE Normal 32 80 32 64
LINE Normal 64 80 64 64
TEXT 4 32 Left 1 A
TEXT 92 32 Right 1 X
TEXT 32 -24 Center 0 VPWR
TEXT 64 -24 Center 0 VPB
TEXT 32 88 Center 0 VGND
TEXT 64 88 Center 0 VNB
WINDOW 0 48 52 Center 1
WINDOW 3 48 104 Center 1
SYMATTR Value sky130_fd_sc_hvl__schmittbuf_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hvl schmittbuf, drive strengths: 1 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hvl.lib"
PIN -16 32 NONE 0
PINATTR PinName A
PINATTR SpiceOrder 1
PIN 32 80 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 2
PIN 64 80 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 3
PIN 64 -16 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 4
PIN 32 -16 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 5
PIN 112 32 NONE 0
PINATTR PinName X
PINATTR SpiceOrder 6
