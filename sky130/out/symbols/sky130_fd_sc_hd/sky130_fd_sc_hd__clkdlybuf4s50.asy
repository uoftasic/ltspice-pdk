Version 4
SymbolType CELL
LINE Normal -16 -16 -16 16
LINE Normal -16 -16 16 0
LINE Normal -16 16 16 0
LINE Normal 16 0 32 0
LINE Normal -32 0 -16 0
LINE Normal -14 8 -8 8
LINE Normal -8 4 -8 8
LINE Normal -8 4 -2 4
LINE Normal -10 0 -4 0
LINE Normal -4 -4 -4 0
LINE Normal -4 -4 2 -4
LINE Normal -16 -32 -16 -24
LINE Normal 16 -32 16 -24
LINE Normal -16 32 -16 24
LINE Normal 16 32 16 24
TEXT -28 -6 Left 1 A
TEXT 28 -6 Right 1 X
TEXT -16 -40 Center 0 VPWR
TEXT 16 -40 Center 0 VPB
TEXT -16 40 Center 0 VGND
TEXT 16 40 Center 0 VNB
WINDOW 0 2 17 Left 1
WINDOW 3 0 56 Center 1
SYMATTR Value sky130_fd_sc_hd__clkdlybuf4s50_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd clkdlybuf4s50, drive strengths: 1 2 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd.lib"
PIN -32 0 NONE 0
PINATTR PinName A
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
PIN 32 0 NONE 0
PINATTR PinName X
PINATTR SpiceOrder 6
