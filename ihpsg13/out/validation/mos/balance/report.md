# Terminal currents and convergence paths

LTspice Alternate, TT. Direct MOS library SHA-256 `8988592c40c5ef65d1499df7208c416cbec288e5648ca03640cf2d0156d2a4b2`. Reproduce from ihpsg13 with `python -B tools/audit_mos_balance.py`.

Checked 429 packaged subcircuit definitions for connections between external pins and node 0. The allowed returns are the 5-terminal HBT temperature placeholders and the grounded substrate of cap_cmomi (IHP cap_cmomi.lib connects Ncap PLUS MINUS 0). This per-definition connectivity check groups instance terminals and excludes control inputs. It cannot prove current conservation.

## Direct MOS terminal tests

1 um x 1 um, 27 C, source at 250 mV, 100 mV reverse body bias and full rated drain bias. DC sweeps the gate from zero to full drive. AC drives the gate with 1 V at 70% DC drive from 1 MHz to 100 GHz. Sum signed currents before taking magnitudes, including complex phase. Compare each IX trace with its independent voltage source. All residuals must be below 1 pA.

| Device | Test | Points | Peak pin A | Max pin sum A | Max source sum A | Max pin + source A |
|---|---|---:|---:|---:|---:|---:|
| sg13_lv_nmos | dc | 101 | 0.000215 | 6.25e-20 | 1.17e-19 | 3.1e-18 |
| sg13_lv_nmos | ac | 51 | 0.00604 | 4.89e-19 | 4.89e-19 | 3.39e-21 |
| sg13_lv_pmos | dc | 101 | 4.95e-05 | 3.43e-19 | 4.08e-19 | 2.61e-19 |
| sg13_lv_pmos | ac | 51 | 0.00574 | 2.71e-19 | 2.71e-19 | 5.4e-20 |
| sg13_hv_nmos | dc | 101 | 0.000296 | 7.5e-20 | 5.57e-20 | 9.62e-19 |
| sg13_hv_nmos | ac | 51 | 0.00251 | 1.27e-19 | 1.27e-19 | 8.34e-22 |
| sg13_hv_pmos | dc | 101 | 9.03e-05 | 4.88e-20 | 4.6e-20 | 6.78e-20 |
| sg13_hv_pmos | ac | 51 | 0.00226 | 1.52e-19 | 1.52e-19 | 1.66e-21 |

## Direct inverter

9 ns, 50 fF, 1 Gohm external load, Gear. Nodeset is the packaged example. The previous .ic baseline uses the same 1 POhm drain-source path. Shunt trials use that previous baseline. Compensated adds an equal and opposite behavioral current to the 1 Gohm path. Unloaded removes only the external resistor.

Without a starting estimate, stepping reported success but output voltage and supply current were NaN.
With .nodeset, the operating point solved at 1.499998763 V.

The node check includes both drains and all external loads. Report the initial constraint separately. Subsequent output, gate and supply residuals and both four-pin sums must stay below 1 pA. Compare interpolated half-supply crossings with the .ic baseline.

| Trial | Startup | Peak pin sum A | Output at t=0 A | Peak output after t=0 A | Final supply nA | Max edge shift ps |
|---|---|---:|---:|---:|---:|---:|
| nodeset | Direct | 5.77e-18 | 3.6e-22 | 5.44e-14 | 1.6074846 | 4.136e-13 |
| .ic baseline | Direct | 3.45e-18 | 3.01e-10 | 5.43e-14 | 1.6074847 | 0 |
| open | Singular matrix | - | - | - | - | - |
| 1G | Direct | 2.67e-18 | 1.8e-09 | 5.44e-14 | 3.1074794 | 0.00158 |
| 1T | Direct | 2.99e-18 | 3.03e-10 | 5.44e-14 | 1.6089831 | 1.578e-06 |
| unloaded | Direct | 3.32e-18 | 1.2e-09 | 5.44e-14 | 0.1074860 | 0.002127 |
| compensated | Direct | 5.38e-18 | 3.01e-10 | 5.44e-14 | 1.6074831 | 1.579e-09 |

## Native logic divider

Tuned adds itl1=500 to the tight settings.

Two sg13g2_dfrbp_1 cells, 34 ns. Every run must produce 32 clock, 16 half and 8 quarter transitions. Sum all seven terminal currents per cell, including both power pins. Stock uses 1 TOhm per MOS. Tight uses the stock model with reltol=1e-6, abstol=1e-15 and vntol=1e-8.

| Trial | Startup | Peak pin A | Peak cell sum A | Final supply nA | Max output edge shift ps |
|---|---|---:|---:|---:|---:|
| stock | Stepped | 0.000518 | 4.96e-08 | 4.210034 | 0 |
| open | Stepped | 0.000518 | 4.96e-08 | 4.168958 | 0.0003189 |
| 1G | Stepped | 0.000518 | 4.96e-08 | 45.243152 | 0.01049 |
| tight | Stepped | 0.000518 | 4.93e-11 | 4.207738 | 0.4801 |
| tuned | Direct | 0.000518 | 3.07e-11 | 4.207733 | 0.3299 |
