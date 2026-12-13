"""Convert expanded transfer reference to old format for fit_mos_dc.py."""
from __future__ import annotations

import json
import sys
import numpy as np
from pathlib import Path

REFERENCE = Path(__file__).resolve().parent.parent / "out" / "validation" / "mos" / "reference"


def convert(device: str, corner: str = "tt", temperature: int = 27, vbs: float = 0.0):
    src = REFERENCE / device / f"{corner}_T{temperature}_ramp_transfer.json"
    if not src.exists():
        src = REFERENCE / device / f"{corner}_T{temperature}_transfer.json"
    if not src.exists():
        print(f"Source not found: {src}")
        return

    ref = json.load(open(src))
    vbs_str = str(vbs)

    if vbs_str not in ref["id_a"]:
        print(f"Vbs={vbs} not found. Available: {list(ref['id_a'].keys())}")
        return

    # Build old-format reference with all Vds at the specified Vbs
    vds_keys = sorted(float(k) for k in ref["id_a"][vbs_str].keys())
    gate = np.array(ref["vgs_v"])
    geometry = np.array(ref["geometry_um"])
    
    # Build array manually: (n_vds, n_geom, n_gate) then transpose to (n_geom, n_vds, n_gate)
    n_vds = len(vds_keys)
    n_geom = len(geometry)
    n_gate = len(gate)
    current = np.zeros((n_vds, n_geom, n_gate))
    for i, vds in enumerate(vds_keys):
        vds_str = str(vds)
        current[i] = np.array(ref["id_a"][vbs_str][vds_str])
    # Transpose to match expected format: (n_geom, n_vds, n_gate)
    current = np.transpose(current, (1, 0, 2))

    out_ref = {
        "geometry_um": geometry.tolist(),
        "vgs_v": gate.tolist(),
        "vds_v": vds_keys,
        "id_a": current.tolist(),
        "device": ref["device"],
        "pdk_commit": ref["pdk_commit"],
        "temperature_c": ref["temperature_c"],
        "corner": ref["corner"],
        "method": "transfer",
    }

    dst = REFERENCE / device / f"{corner}_T{temperature}_fit.json"
    dst.write_text(json.dumps(out_ref, separators=(",", ":"), allow_nan=False) + "\n", encoding="ascii")
    print(f"Converted {src} -> {dst}")
    print(f"  Geometries: {len(geometry)}, Vgs: {len(gate)}, Vds: {len(vds_keys)}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python convert_transfer_ref.py <device> [corner] [temperature] [vbs]")
        sys.exit(1)
    convert(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "tt", int(sys.argv[3]) if len(sys.argv) > 3 else 27, float(sys.argv[4]) if len(sys.argv) > 4 else 0.0)