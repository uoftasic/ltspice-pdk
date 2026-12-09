Version 4
SymbolType CELL
LINE Normal -32 -40 32 -40
LINE Normal -32 40 32 40
LINE Normal -32 -40 -32 40
LINE Normal 32 -40 32 40
LINE Normal -48 -32 -32 -32
LINE Normal -48 0 -32 0
LINE Normal -48 32 -32 32
LINE Normal 32 0 48 0
LINE Normal -16 -64 -16 -40
LINE Normal 16 -64 16 -40
LINE Normal -16 64 -16 40
LINE Normal 16 64 16 40
TEXT -28 -30 Left 1 A
TEXT -28 2 Left 1 B
TEXT -28 34 Left 1 C
TEXT 28 2 Right 1 X
TEXT -8 2 Left 2 > 1
TEXT -16 -72 Center 0 VPWR
TEXT 16 -72 Center 0 VPB
TEXT -16 72 Center 0 VGND
TEXT 16 72 Center 0 VNB
WINDOW 0 36 -45 Left 1
WINDOW 3 0 88 Center 1
SYMATTR Value sky130_fd_sc_hd__maj3_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd maj3, drive strengths: 1 2 4 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd.lib"
PIN -48 -32 NONE 0
PINATTR PinName A
PINATTR SpiceOrder 1
PIN -48 0 NONE 0
PINATTR PinName B
PINATTR SpiceOrder 2
PIN -48 32 NONE 0
PINATTR PinName C
PINATTR SpiceOrder 3
PIN -16 64 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 4
PIN 16 64 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 5
PIN 16 -64 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 6
PIN -16 -64 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 7
PIN 48 0 NONE 0
PINATTR PinName X
PINATTR SpiceOrder 8
