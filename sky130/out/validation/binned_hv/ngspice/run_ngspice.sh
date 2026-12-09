#!/bin/sh
# Run inside a container with the sky130A PDK at /tmp/sky130A (see tools/validate.py)
cp /tmp/sky130A/libs.tech/ngspice/spinit .spiceinit
for f in *.spice; do ngspice -b "$f" > "$f.log" 2>&1; done
