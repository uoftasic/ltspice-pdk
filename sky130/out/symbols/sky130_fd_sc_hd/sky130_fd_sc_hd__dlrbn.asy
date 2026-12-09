Version 4
SymbolType CELL
LINE Normal -48 -24 64 -24
LINE Normal -48 24 64 24
LINE Normal -48 -24 -48 24
LINE Normal 64 -24 64 24
LINE Normal -64 -16 -48 -16
LINE Normal -64 0 -48 0
LINE Normal -64 16 -48 16
LINE Normal 64 -16 80 -16
LINE Normal 64 0 80 0
LINE Normal -16 -48 -16 -24
LINE Normal 16 -48 16 -24
LINE Normal -16 48 -16 24
LINE Normal 16 48 16 24
TEXT -44 -14 Left 1 D
TEXT -44 2 Left 1 GATE_N
TEXT -44 18 Left 1 RESET_B
TEXT 60 -14 Right 1 Q
TEXT 60 2 Right 1 Q_N
TEXT -16 -56 Center 0 VPWR
TEXT 16 -56 Center 0 VPB
TEXT -16 56 Center 0 VGND
TEXT 16 56 Center 0 VNB
WINDOW 0 68 -29 Left 1
WINDOW 3 0 72 Center 1
SYMATTR Value sky130_fd_sc_hd__dlrbn_1
SYMATTR Prefix X
SYMATTR Description sky130_fd_sc_hd dlrbn, drive strengths: 1 2 (edit the Value). Needs .lib "sky130_ltspice.lib" <corner> and .include "stdcells/sky130_fd_sc_hd.lib"
PIN -64 -16 NONE 0
PINATTR PinName D
PINATTR SpiceOrder 1
PIN -64 0 NONE 0
PINATTR PinName GATE_N
PINATTR SpiceOrder 2
PIN -64 16 NONE 0
PINATTR PinName RESET_B
PINATTR SpiceOrder 3
PIN -16 48 NONE 0
PINATTR PinName VGND
PINATTR SpiceOrder 4
PIN 16 48 NONE 0
PINATTR PinName VNB
PINATTR SpiceOrder 5
PIN 16 -48 NONE 0
PINATTR PinName VPB
PINATTR SpiceOrder 6
PIN -16 -48 NONE 0
PINATTR PinName VPWR
PINATTR SpiceOrder 7
PIN 80 -16 NONE 0
PINATTR PinName Q
PINATTR SpiceOrder 8
PIN 80 0 NONE 0
PINATTR PinName Q_N
PINATTR SpiceOrder 9
