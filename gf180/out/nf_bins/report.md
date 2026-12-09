# GF180 core MOS finger-count and bin verification

Reference is ngspice 47 using the original GF180D model wrappers. LTspice 24.1.9 runs
diagnostic decks with the same nominal cards. This check precedes library conversion.

Run `python tools/verify_nf_bins.py` to repeat the test. `results.json` records individual cases.

## Bin selection

Bin interiors and points near both limits cover every core rectangle. Every shared length and
width edge is measured at the edge and at ±0.5 and ±1.5 nm. Multi-finger cases keep total W fixed
at a bin centre and test `nf=2/4` where W/nf fits the minimum width. ngspice reports the model
name through `show`. For LTspice, a threshold-voltage marker distinguishes adjacent cards.
Unbounded references keep that marker and use the same geometry as the auto-binned device.

ngspice 47 in native mode selects by total W. Its parser accepts geometries within 1 nm of
either bound and uses the first matching entry in its model table. For these GF180 decks,
that table searches reverse source order. This gives the 3.3 V devices' upper bins priority
at shared edges and `nfet_06v0`'s lower bin priority at L=0.7 µm.
[ngspice 47 parser source](https://raw.githubusercontent.com/danchitnis/ngspice-sf-mirror/ngspice-47/src/spicelib/parser/inpgmod.c)

| Corner | Geometry cases | `nf>1` cases | Cases distinguishing W from W/nf | Raw LTspice mismatches | Nudge mismatches | Adjusted-bound mismatches |
|---|---:|---:|---:|---:|---:|---:|
| tt | 401 | 48 | 8 | 129 | 81 | 0 |
| ss | 401 | 48 | 8 | 129 | 81 | 0 |
| ff | 401 | 48 | 8 | 129 | 81 | 0 |
| sf | 401 | 48 | 8 | 129 | 81 | 0 |
| fs | 401 | 48 | 8 | 129 | 81 | 0 |

The nudge column applies `1+1e-9` to L and W only at exact shared edges. In the
adjusted-bound fixture, each shared boundary moves 1 nm toward the lower-priority bin
and each external bound extends 1 nm. The instance dimensions stay at the original values.

6 V NMOS length edge, `nfet_06v0`, L=0.7 µm and W=50.1505 µm. ngspice `nfet_06v0.1`, raw LTspice `nfet_06v0.0`, and LTspice with adjusted bounds `nfet_06v0.1`.

L edge above, `nfet_06v0`, L=0.7005 µm and W=50.1505 µm. ngspice `nfet_06v0.1`, raw LTspice `nfet_06v0.0`, and LTspice with adjusted bounds `nfet_06v0.1`.

L edge below, `nfet_03v3`, L=0.4995 µm and W=0.36 µm. ngspice `nfet_03v3.1`, raw LTspice `nfet_03v3.0`, and LTspice with adjusted bounds `nfet_03v3.1`.

L edge exact, `nfet_03v3`, L=0.5 µm and W=0.36 µm. ngspice `nfet_03v3.1`, raw LTspice `nfet_03v3.0`, and LTspice with adjusted bounds `nfet_03v3.1`.

W edge below, `nfet_03v3`, L=0.39 µm and W=0.4995 µm. ngspice `nfet_03v3.4`, raw LTspice `nfet_03v3.0`, and LTspice with adjusted bounds `nfet_03v3.4`.

W edge exact, `nfet_03v3`, L=0.39 µm and W=0.5 µm. ngspice `nfet_03v3.4`, raw LTspice `nfet_03v3.0`, and LTspice with adjusted bounds `nfet_03v3.4`.

near limits, `nfet_03v3`, L=0.49999978 µm and W=0.49999972 µm. ngspice `nfet_03v3.5`, raw LTspice `nfet_03v3.0`, and LTspice with adjusted bounds `nfet_03v3.5`.

### Outside the published width limit

Typical `nfet_03v3`, L=0.34 µm, `nf=4`. The selected bin's Wmax is 100.001 µm.
Both finger widths fit the original bin table.

| Total W (µm) | W/nf (µm) | ngspice | Raw LTspice | Adjusted LTspice |
|---:|---:|---|---|---|
| 100.0015 | 25.000375 | accepted | rejected | accepted |
| 100.0025 | 25.000625 | rejected | rejected | rejected |

## Electrical behavior with native `nf`

Corners tt, ss, ff, sf, fs, both widths (4 and 12 µm), and two gate/drain biases per device.
The test includes the PDK's 5 V aliases. It passes the installed xschem junction-geometry
formulas to both simulators and measures DC Id plus 1 MHz Cgg and Cdd at the same bias.

| Metric | Worst `nf=1` difference | Worst `nf=2/4`, `m=1` difference | Worst multi-finger case |
|---|---:|---:|---|
| Id | 0.1049% | 0.10452% | `nfet_05v0` ss, `nf=2`, W=12 µm, Vgs=2.5 V, Vds=0.1 V. LTspice 0.0002603677, ngspice 0.0002600959 |
| Cgg | 2.7426e-06% | 3.0719e-06% | `nfet_06v0` ff, `nf=4`, W=4 µm, Vgs=6 V, Vds=4.8 V. LTspice 7.199202e-15, ngspice 7.199201e-15 |
| Cdd | 4.1516e-05% | 3.9727e-05% | `nfet_05v0` ss, `nf=2`, W=12 µm, Vgs=2.5 V, Vds=0.1 V. LTspice 1.603406e-14, ngspice 1.603407e-14 |

Changing `nf` at fixed total width changes the device geometry. The table compares
each simulator's `nf=4` values with its own `nf=1` values at the same W and bias.

| Simulator | Id ratio range | Cgg ratio range | Cdd ratio range |
|---|---:|---:|---:|
| ngspice | 0.9183–1.1389× | 0.9095–1.0732× | 0.6904–0.9866× |
| ltspice | 0.9183–1.1389× | 0.9095–1.0732× | 0.6904–0.9866× |

At `nf=4`, doubling `m` should double all three measurements.

| Simulator | Worst departure from exactly 2× |
|---|---:|
| ngspice | 3.4568e-10% |
| ltspice | 0% |
