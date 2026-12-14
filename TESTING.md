# Testing

The test suite regenerates every converter output from the pinned PDK inputs and checks the result against the original PDK models in ngspice. It runs in Docker, so the results do not depend on what is installed on your machine.

## Running it

You need Docker and about 13 GB of disk for the image. From the repository root:

```sh
make test            # or: scripts/test-in-docker.sh
make test-quick      # 6 DC cases and 2 inverters instead of the full ngspice set
scripts/test-in-docker.sh --stages licenses symbols   # selected stages only
```

The script mounts the checkout read-only and copies its tracked files, plus untracked files that are not ignored, into the container. Uncommitted changes are tested, and nothing in your checkout is modified. Reports are written to `test-results/`, or to the directory named by `TEST_RESULTS`:

| File | Contents |
| --- | --- |
| `junit.xml` | one test case per check, grouped by stage |
| `results.tap` | the same in TAP 13 |
| `summary.json` | every check with its message and measured values |
| `regenerate.log` | output of the converters from the reproduce stage |

The exit status is non-zero when any check fails.

The image is `hpretl/iic-osic-tools` 2026.11, pinned by digest in `scripts/test-in-docker.sh`. Set `LTSPICE_PDK_TEST_IMAGE` to try another image. The PDK lock files are tied to the PDK versions in that image, so a different image will usually fail the fetch stage.

## Stages

**fetch.** `tools/fetch_pdks.py` copies the PDK input files from the image's `/foss/pdks` and checks each one against its SHA-256 in `<project>/pdk.lock.json`.

**reproduce.** Runs every converter twice (sky130 inventory, models, passives, standard cells and symbols; gf180 models and standard cells; the IHP build; the ZIP packager) and checks two things:

- The two runs produce the same bytes for every output file. ZIPs are compared by the contents of their members, because a ZIP header records the host OS.
- The regenerated files match the committed ones after CRLF line endings are normalised. The committed files were written on Windows. A text file whose only differences are numbers within 1e-9 relative also passes, and the message lists it. The IHP MOS-capacitor fit is evaluated with NumPy, and its last printed digit differs between Windows and Linux. A `MANIFEST.json` whose only changed entries are the hashes of such files also passes.

A failure here means a converter changed without its outputs being regenerated, or the outputs were edited by hand.

**licenses.** The upstream notices in `licenses/` exist and point at files that exist. Each download ZIP carries the Apache-2.0 text and the matching NOTICE. Every `.lib` in a ZIP that contains model data names its source PDK or licence in its header. Files that only select sections and include other files are skipped.

**symbols.** Every `.asy` under `sky130/out/symbols`, `gf180/out/symbols` and `ihpsg13/out/symbols` has `Prefix X`, names an existing `.subckt`, and lists its pins in the subcircuit's port order. Bipolar symbols may say `C B E` where the subcircuit says `collector base emitter`. sky130 diode symbols say `A K` where the subcircuits keep the PDK names `N P`; for those, the first diode element inside the subcircuit must run from port 1 to port 2, so pin 1 is the anode. IHP MOS capacitor symbols label the body pin `sub` or `nw` where the subcircuit says `b`.

**ngspice.** Each case simulates the same circuit twice in ngspice 47, once on the installed PDK and once on the generated LTspice library. The only change made to the generated library is turning LTspice's `if(c, a, b)` into a ternary.

- sky130 `nfet_01v8`/`pfet_01v8` and gf180 `nfet_03v3`/`pfet_03v3`: Id–Vgs at |Vds| = VDD, and Id–Vds at |Vgs| = VDD/2 and VDD, in 10 mV steps.
- Six geometries at tt and 27 °C, including a bin edge and devices with nf = 2 and 4. The default size is also run at ff, ss, fs and sf, and at −40 and 125 °C.
- A CMOS inverter at tt, ss and ff: the switching threshold from a DC sweep, and tpHL, tpLH and fall time with a 10 fF load.
- The shipped inverter examples, compared with the delays in `tests/example_reference.json`.

Pass limits are set in `tests/ngspice_compare.py`:

| Quantity | Limit | Why |
| --- | --- | --- |
| DC current, each point | \|ΔI\| ≤ 0.01 % of I + 100 pA | Parameters are written with 17 significant digits. The 100 pA term covers sky130 devices with nf > 1, which the wrapper builds as nf single-finger devices; that moves subthreshold leakage by about 10 pA. |
| Inverter delays | 0.1 % | |
| Inverter switching threshold | 1 mV | |
| Example delays | 0.1 % | |

## LTspice (optional)

LTspice cannot be redistributed, so this stage uses a separate image that downloads it from analog.com when the image is built:

```sh
make test-ltspice    # builds ltspice-pdk-ltspice:local on first use
```

`docker/ltspice/Dockerfile` installs Wine on a pinned Debian base, unpacks the LTspice installer with `msiextract`, and records the installer's SHA-256 in the image. Pass `--build-arg LTSPICE_SHA256=<hash>` to `docker build` to require a specific installer. Keep the image local. Do not push it to a registry or commit anything extracted from it.

The stage installs each download ZIP into the LTspice User Files folder as the README describes, runs every shipped example with `LTspice.exe -b`, and checks that the log has no errors. The example delays must be within 1 % of the ngspice reference. That limit is looser than the ngspice one because the two simulators control the time step differently.

### IHP MOSFET sweeps in LTspice

`tests/ihp_mos_sweeps.py` compares the four IHP MOSFETs in `ihp_sg13g2_mos.lib` with the PDK's PSP model in ngspice. It runs 192 DC curves: Id-Vg at two drain biases and Id-Vd at two gate biases, on TT at 27 °C for four sizes including minimum L, on SS, FF, SF and FS, and on TT at -40 °C and 125 °C. It needs both images and took 37 minutes on the test machine, so it is not part of `make test`:

```sh
make test-ihp-mos    # report in test-results/ihp_mos_sweeps/report.md
```

Each curve fails if LTspice does not finish it, or if its relative error exceeds 0.5% where the ngspice |Id| is above 1 nA and above 0.1% of the curve's peak. The LTspice decks use supply/500 steps and sweep Id-Vd from the supply down to 0 V. `ihpsg13/USAGE.md` explains why.

## Continuous integration

`.github/workflows/test.yml` runs `scripts/test-in-docker.sh` on pull requests and on pushes to `main`, and uploads `test-results/` as an artifact. The LTspice stage does not run in CI.

## Adding a check

Add a function that returns results to one of the modules in `tests/`, or add a new module and a `stage_<name>` function in `tests/run_all.py`. Put any limit in a named constant, with a comment saying why it has that value.
