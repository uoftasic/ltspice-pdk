# Open PDK models for LTspice

Community LTspice ports of SKY130A, GF180MCU-D, and IHP SG13G2. Download the ZIP for the process you want and copy its `lib` folder into your LTspice User Files folder. The ZIPs contain simulation libraries, available symbols, examples, and license notices.

| PDK | Download | Coverage |
| --- | --- | --- |
| SKY130A | [Download ZIP](downloads/sky130.zip?raw=true) | Deterministic device corners, primitive symbols, and HD/HVL transistor-level standard cells. [Coverage and validation](sky130/README.md) |
| GF180MCU-D | [Download ZIP](downloads/gf180.zip?raw=true) | Deterministic device corners, primitive symbols, and 7-track and 9-track 5 V standard cells. [Coverage and validation](gf180/README.md) |
| IHP SG13G2 | [Download preview ZIP](downloads/ihpsg13.zip?raw=true) | 38 device subcircuits and 84 [standard cells](ihpsg13/README.md#standard-cells) with explicit supplies and a native logic approximation. [Coverage and validation](ihpsg13/README.md) |

## Install on Windows

1. In LTspice, open **Settings → Search Paths** and find **User Files**. The default is usually `Documents\LTspice`. [Analog Devices installation reference](https://ez.analog.com/design-tools-and-calculators/ltspice/a/faqs-docs/FD3270/create-a-symbol-from-adi-subcircuit-or-library-file)
2. Extract the ZIP and copy its `lib` folder into **User Files**. Merge it with the existing `lib` folder if prompted. Each PDK has its own subfolders, so you can install all three together.
3. Open and run an example from the corresponding folder below. Keep the example in place so its relative library paths resolve.

| PDK | First example, relative to User Files |
| --- | --- |
| SKY130A | `lib\sub\sky130\examples\inverter_tt.net` |
| GF180MCU-D | `lib\sub\gf180\examples\inverter_tt.net` |
| IHP SG13G2 | `lib\sub\ihp-sg13g2\examples\logic_divider.cir` |

**IHP users** can open `IHP-USAGE.md` in the ZIP or read the [usage and convergence guide](ihpsg13/USAGE.md). For logic, load only the standard-cell library. The direct MOS library supports DC, AC, noise and the [loaded inverter transient](ihpsg13/out/examples/mos_switching.cir). The simplified QS library remains available for switching. Select only one MOS library because both define the same four transistor names.

### Use in your own schematics

Add the full path to the installed `lib\sym` folder under **Settings → Search Paths → Symbol Search Paths**, then press **F2** and browse to the `sky130`, `gf180` or `ihp-sg13g2` component folder. In LTspice 26 the path is needed even when the folder appears under F2: without it, a schematic run in batch mode leaves the PDK transistors out of the netlist without an error.

Add a SPICE directive for each library your circuit uses, with one corner section per library. The following typical-corner directives use full paths. Substitute the path to your LTspice User Files folder.

```spice
* SKY130A
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\sky130\sky130_ltspice.lib" tt
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\sky130\sky130_passives.lib" typical

* GF180MCU-D
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\gf180\gf180_ltspice.lib" tt

* IHP SG13G2 preview
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\ihp-sg13g2\ihp_sg13g2.lib" tt
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\ihp-sg13g2\ihp_sg13g2_mos.lib" tt
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\ihp-sg13g2\ihp_sg13g2_passives.lib" typ
.lib "C:\Users\<you>\Documents\LTspice\lib\sub\ihp-sg13g2\ihp_sg13g2_moscaps.lib" typ
```

For SKY130 and GF180 standard cells, add an `.include` for the matching deck under the PDK's `stdcells` folder. IHP logic can run on its own with `.lib "ihp-sg13g2\stdcells\sg13g2_logic.lib" tt`. Try `logic_divider.cir` in the IHP examples. SKY130 uses numerical micrometres and square micrometres for geometry. GF180 and IHP use SI units.

## Repository and packaging

Each PDK directory (`sky130/`, `gf180/`, and `ihpsg13/`) keeps its converter in `tools/`, its input snapshot in `pdk/`, and its generated files and validation reports in `out/`. The individual PDK readmes document regeneration and supported device ranges. The separate IHP upstream checkout at `ihpsg13/pdk_main/` is ignored by this repo.

The input snapshots are verbatim PDK files, so they are not committed. Each `pdk.lock.json` lists the files, where they come from in an installed PDK and their SHA-256. Fill the snapshots before running a converter, either from a local install or from a running [iic-osic-tools](https://github.com/iic-jku/iic-osic-tools) container. The lock files match the 2026.11 image.

```powershell
python tools/fetch_pdks.py                        # PDKs under $PDK_ROOT, default /foss/pdks
python tools/fetch_pdks.py --container <name>     # or read them from a running container
```

The tools that run LTspice or the ngspice container read two environment variables:

| Variable | Default | Used for |
| --- | --- | --- |
| `LTSPICE_EXE` | `C:\Program Files\ADI\LTspice\LTspice.exe` | LTspice batch runs |
| `LTSPICE_PDK_CONTAINER` | `chipalooza-sky130` (`iic-osic-tools_xvnc` for gf180) | ngspice reference runs and `fetch_pdks.py --container` |

After refreshing the converter outputs, rebuild the linked downloads from the repo root with Python 3.10 or newer:

```powershell
python tools/package_pdks.py
```

Commit the refreshed ZIPs in `downloads/` alongside the generated library changes. [TESTING.md](TESTING.md) describes the test suite, which checks that the committed outputs and ZIPs match a fresh regeneration. The README links serve those archives directly on GitHub, and the same ZIPs can be attached to a release.

The PDK-derived files retain their upstream license terms. Each package includes the [Apache 2.0 license text](licenses/Apache-2.0.txt) and its [upstream notices](licenses/). The ports were developed against LTspice 24.1.9 on Windows. Use the original foundry models with a supported flow for sign-off.
