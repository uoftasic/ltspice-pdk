"""Persistent HiSIM-HV 1.24 evaluator: libngspice in the container, driven over stdin/stdout.

LTspice's level 73 equals ngspice HiSIM-HV 1.24 to 5e-8 when every parameter is written
explicitly (hisim_probe.compare_versions), so fits run in ngspice and the final card is
checked in LTspice.

Each request is one JSON line:
  {"cards": [{param: value}, ...],           one model per candidate (polarity "type": 1 or -1)
   "devices": [{"l": m, "w": m, "nf": n}],    geometries
   "vg": [...], "vd": [...], "vb": [...],     gate sweep, drain and bulk biases (device polarity)
   "temp": C}
and the reply is {"id": array[card][device][vb][vd][vg]} with the drain current in device polarity.
"""
from __future__ import annotations

import json
import subprocess
import sys

import numpy as np

from sim import CONTAINER

WORKER = r'''
import ctypes as ct, json, sys
import numpy as np

class VectorInfo(ct.Structure):
    _fields_ = [("name", ct.c_char_p), ("kind", ct.c_int), ("flags", ct.c_short),
                ("real", ct.POINTER(ct.c_double)), ("complex", ct.c_void_p), ("length", ct.c_int)]

lib = ct.CDLL("/foss/tools/ngspice/lib/libngspice.so")
lib.ngSpice_Circ.argtypes = [ct.POINTER(ct.c_char_p)]
lib.ngSpice_Command.argtypes = [ct.c_char_p]
lib.ngGet_Vec_Info.argtypes = [ct.c_char_p]
lib.ngGet_Vec_Info.restype = ct.POINTER(VectorInfo)
messages = []
cb = ct.CFUNCTYPE(ct.c_int, ct.c_char_p, ct.c_int, ct.c_void_p)
def out(line, i, d):
    messages.append(line.decode(errors="replace")); return 0
outcb = cb(out)
lib.ngSpice_Init(outcb, None, None, None, None, None, None)
lib.ngSpice_Command(b"set num_threads=1")

def run(req):
    vg, vd, vb = req["vg"], req["vd"], req["vb"]
    pol = req.get("type", 1)
    lines = ["* fit", f".temp {req['temp']}", ".options reltol=1e-7 abstol=1e-16 gmin=1e-15", "VG g 0 0"]
    names = []
    for c, card in enumerate(req["cards"]):
        lines.append(f".model m{c} {'nmos' if pol > 0 else 'pmos'} level=73 version=1.24")
        lines += [f"+ {k}={v!r}" for k, v in card.items()]
        for k, dev in enumerate(req["devices"]):
            for b, vbv in enumerate(vb):
                for j, vdv in enumerate(vd):
                    t = f"{c}_{k}_{b}_{j}"
                    lines += [f"VD{t} d{t} 0 {pol * vdv!r}", f"VB{t} b{t} 0 {pol * vbv!r}",
                              f"M{t} d{t} g 0 b{t} m{c} l={dev['l']!r} w={dev['w']!r} nf={dev.get('nf', 1)}"]
                    names.append(f"i(vd{t})")
    lines += [f".dc VG {pol * vg[0]!r} {pol * vg[-1]!r} {pol * (vg[1] - vg[0])!r}", ".end"]
    lib.ngSpice_Command(b"destroy all")
    messages.clear()
    arr = (ct.c_char_p * (len(lines) + 1))(*(l.encode() for l in lines), None)
    lib.ngSpice_Circ(arr)
    lib.ngSpice_Command(b"run")
    res = []
    for n in names:
        v = lib.ngGet_Vec_Info(n.encode())
        if not v or not v.contents.real:
            return {"error": "\n".join(messages[-15:])}
        res.append(np.ctypeslib.as_array(v.contents.real, (v.contents.length,)).copy())
    shape = (len(req["cards"]), len(req["devices"]), len(vb), len(vd), -1)
    return {"id": (-pol * np.array(res)).reshape(shape).tolist()}

def run_ac(req):
    """C[card, vb, vd, vg, i, j] = Im(Y_ij)/omega, i in D,G,S,B (current into device), j in D,G,B."""
    vg, vd, vb = req["vg"], req["vd"], req["vb"]
    pol = req.get("type", 1)
    f = req.get("freq", 1e6)
    dev = req["devices"][0]
    geo = " ".join(f"{k}={v!r}" for k, v in dev.items())
    lines = ["* ac", f".temp {req['temp']}", ".options reltol=1e-7 abstol=1e-16 gmin=1e-15", f"VG g 0 {pol * vg[0]!r}"]
    tags = []
    for c, card in enumerate(req["cards"]):
        lines.append(f".model m{c} {'nmos' if pol > 0 else 'pmos'} level=73 version=1.24")
        lines += [f"+ {k}={v!r}" for k, v in card.items()]
        for b, vbv in enumerate(vb):
            for j, vdv in enumerate(vd):
                for k in range(3):
                    t = f"{c}_{b}_{j}_{k}"
                    ac = [" ac 1" if k == q else "" for q in range(3)]
                    lines += [f"VD{t} d{t} 0 dc {pol * vdv!r}{ac[0]}", f"VG{t} g{t} g dc 0{ac[1]}",
                              f"VB{t} b{t} 0 dc {pol * vbv!r}{ac[2]}", f"VS{t} s{t} 0 dc 0",
                              f"M{t} d{t} g{t} s{t} b{t} m{c} {geo}"]
                    tags.append(t)
    lines += [".end"]
    lib.ngSpice_Command(b"destroy all")
    messages.clear()
    arr = (ct.c_char_p * (len(lines) + 1))(*(l.encode() for l in lines), None)
    lib.ngSpice_Circ(arr)
    out = np.zeros((len(vg), len(tags), 4))
    for n, v in enumerate(vg):
        lib.ngSpice_Command(f"alter VG dc={pol * v!r}".encode())
        lib.ngSpice_Command(f"ac lin 1 {f!r} {f!r}".encode())
        for m, t in enumerate(tags):
            for i, src in enumerate("DGSB"):
                vec = lib.ngGet_Vec_Info(f"i(v{src.lower()}{t})".encode())
                if not vec or not vec.contents.complex:
                    return {"error": "\n".join(messages[-15:])}
                z = ct.cast(vec.contents.complex, ct.POINTER(ct.c_double))
                out[n, m, i] = -z[1] / (2 * np.pi * f)
        lib.ngSpice_Command(b"destroy all")
    shape = (len(req["cards"]), len(vb), len(vd), 3, 4, len(vg))
    C = out.transpose(1, 2, 0).reshape(shape)            # [card, vb, vd, j, i, vg]
    return {"c": C.transpose(0, 1, 2, 5, 4, 3).tolist()}  # [card, vb, vd, vg, i, j]

for line in sys.stdin:
    try:
        req = json.loads(line)
        reply = run_ac(req) if req.get("mode") == "ac" else run(req)
    except Exception as e:
        reply = {"error": repr(e)}
    sys.stdout.write(json.dumps(reply) + "\n"); sys.stdout.flush()
'''


class Engine:
    def __init__(self):
        self.p = subprocess.Popen(["docker", "exec", "-i", "-e", "OMP_NUM_THREADS=1", CONTAINER, "python3", "-u", "-c",
                                   WORKER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def run(self, cards, devices, vg, vd, vb, temp=27.0, polarity=1) -> np.ndarray:
        req = {"cards": cards, "devices": devices, "vg": list(map(float, vg)), "vd": list(map(float, vd)),
               "vb": list(map(float, vb)), "temp": temp, "type": polarity}
        self.p.stdin.write(json.dumps(req) + "\n")
        reply = json.loads(self.p.stdout.readline())
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return np.asarray(reply["id"])

    def ac(self, cards, device, vg, vd, vb, temp=27.0, polarity=1, freq=1e6) -> np.ndarray:
        """C[card, vb, vd, vg, i, j] in device polarity, i in D,G,S,B and j in D,G,B."""
        req = {"mode": "ac", "cards": cards, "devices": [device], "vg": list(map(float, vg)),
               "vd": list(map(float, vd)), "vb": list(map(float, vb)), "temp": temp, "type": polarity, "freq": freq}
        self.p.stdin.write(json.dumps(req) + "\n")
        reply = json.loads(self.p.stdout.readline())
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return np.asarray(reply["c"])

    def kill(self):
        self.p.kill()
        self.p.wait(timeout=30)

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=30)


if __name__ == "__main__":
    import time
    from hisim_probe import FOLDER
    d = json.loads((FOLDER / "ngspice_hv124_defaults.json").read_text())
    acc = json.loads((FOLDER / "lt_level73_params.json").read_text())["accepted"]
    card = {k: d[k] for k in acc if k in d}
    card.update(tox=2.24e-9, xldld=0.0)
    e = Engine()
    t = time.time()
    i = e.run([card] * 20, [{"l": 1e-6, "w": 1e-6}], np.arange(0, 1.51, 0.05), [0.05, 1.5], [0.0])
    print(i.shape, i[0, 0, 0, 1, -1], f"{time.time() - t:.2f} s for 20 cards")
    e.close()
