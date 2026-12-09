Version 4
SymbolType CELL
LINE Normal -16 -24 32 -24
LINE Normal -16 24 32 24
LINE Normal -16 -24 -16 24
LINE Normal 32 -24 32 24
LINE Normal 32 -16 48 -16
LINE Normal 32 16 48 16
LINE Normal -16 -48 -16 -24
LINE Normal 16 -48 16 -24
LINE Normal -16 48 -16 24
LINE Normal 16 48 16 24
TEXT 28 -14 Right 1 HI
TEXT 28 18 Right 1 LO
TEXT -16 -56 Center 0 VPWR
TEXT 16 -56 Center 0 VPB
TEXT -16 56 Center 0 VGND
TEXT 16 56 Center 0 VNB
WINDOW 0 36 -29 Left 1
WINDOW 3 0 72 Center 1
SYMATTR Value sky130_fd_sc_hvl__conb_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hvl conb, drive strengths: 1 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hvl.lib"
PIN -16 48 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 1
PIN 16 48 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 2
PIN 16 -48 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 3
PIN -16 -48 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 4
PIN 48 -16 NONE 0
PINATTR PinName HI
PINATTR SpiceOrder 5
PIN 48 16 NONE 0
PINATTR PinName LO
PINATTR SpiceOrder 6
