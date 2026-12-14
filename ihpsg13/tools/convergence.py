"""Numerical aids shared by IHP generators. See validation/mos/balance/report.md."""

# Keep a passive Jacobian entry between the existing terminals. A path to
# ground would introduce an extra current return. These resistors are real
# DC loads, even though their thermal noise is disabled.
DIRECT_PATH = "Rdcpath d s 1e15 noiseless"
LOGIC_PATH = "Rpath d s 1T noiseless"
DIRECT_OPTIONS = ".options itl1=300 itl2=300"
LOGIC_STARTUP = "itl1=500"  # Optional schematic setting, never injected by the cell library.

# Only the impact exponent and HV NMOS helper voltages use these limits.
IMPACT_FLOOR = "1e-4"
HV_NMOS_LIMIT = 1e50


def resistor_core():
    """Stamp a passive conductance and subtract exactly that term from the nonlinear branch."""
    exponent = 9
    return [
        "Bb i2 i1 I={m*geff(V(i2,i1),V(bn,i1),V(bn,i2),V(dt))*V(i2,i1)"
        f"-V(i2,i1)*1e-{exponent}}}",
        f"Rk i2 i1 1e{exponent} noiseless",
    ]
