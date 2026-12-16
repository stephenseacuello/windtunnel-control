"""Per-step solver data from an OpenFOAM pimpleFoam log (log.pimpleFoam), streamed line by line.

    from logscan import scan
    s = scan("cfd/section2d/runs/<case>/log.pimpleFoam", cache_dir=None)   # dict of numpy arrays

One row per time step ("Time = " line); the "Courant Number" and "deltaT" lines printed just before
it belong to that step. Columns (NaN where a step lacks the entry):
  t, dt                  time (s) and step (s)
  co_mean, co_max        Courant number printed before the step (from the previous step's fluxes)
  n_p                    number of pressure solves in the step (outer x correctors x non-orth.)
  p_init, p_final, p_it  per pressure solve (up to MAXP per step): initial and final normalised
                         residual and GAMG iterations, in log order
  cont_local             'time step continuity errors : sum local' after each pressure corrector
  ux_init, uy_init       momentum predictor initial residuals, per outer iteration (up to 4)
  k_max, k_avg           from the 'bounding k' line (printed every step: min(k) includes the k = 0
                         wall value, cfd/section2d/README.md section 5)
  omega_bounded          1 if the step printed 'bounding omega'
  clock                  ExecutionTime (s)
Restarted logs (several sessions in one file) are read as written: a repeated time appears twice.
Read only; the cache (optional) is an .npz keyed on the log's path, size and mtime.
"""
import hashlib
import math
from pathlib import Path

import numpy as np

MAXP = 8     # pressure solves kept per step (2 outer x 2 correctors x 2 non-orthogonal = 8)
MAXU = 4
NAN = math.nan


def _new_row():
    return dict(co_mean=NAN, co_max=NAN, dt=NAN, t=NAN, p=[], cont=[], ux=[], uy=[], k_max=NAN, k_avg=NAN,
                ob=0, clock=NAN)


def _parse(path):
    rows = []
    cur = None
    pend_co = (NAN, NAN)
    pend_dt = NAN
    with open(path, "rb", buffering=1 << 24) as fh:
        for line in fh:
            c = line[:1]
            if c == b"G":
                if line.startswith(b"GAMG:  Solving for p,") and cur is not None:
                    w = line.split()
                    cur["p"].append((float(w[7][:-1]), float(w[11][:-1]), int(w[14])))
            elif c == b"t":
                if line.startswith(b"time step continuity errors") and cur is not None:
                    cur["cont"].append(float(line.split()[8][:-1]))
            elif c == b"s":
                if line.startswith(b"smoothSolver:  Solving for U") and cur is not None:
                    w = line.split()
                    if w[3] == b"Ux,":
                        cur["ux"].append(float(w[7][:-1]))
                    elif w[3] == b"Uy,":
                        cur["uy"].append(float(w[7][:-1]))
            elif c == b"b":
                if cur is not None:
                    if line.startswith(b"bounding k,"):
                        w = line.split()
                        cur["k_max"], cur["k_avg"] = float(w[5]), float(w[7])
                    elif line.startswith(b"bounding omega"):
                        cur["ob"] = 1
            elif c == b"C":
                if line.startswith(b"Courant Number mean:"):
                    w = line.split()
                    pend_co = (float(w[3]), float(w[5]))
            elif c == b"d":
                if line.startswith(b"deltaT = "):
                    pend_dt = float(line.split()[2])
            elif c == b"T":
                if line.startswith(b"Time = "):
                    if cur is not None:
                        rows.append(cur)
                    cur = _new_row()
                    cur["t"] = float(line.split()[2])
                    cur["dt"] = pend_dt
                    cur["co_mean"], cur["co_max"] = pend_co
                    pend_dt, pend_co = NAN, (NAN, NAN)
            elif c == b"E":
                if line.startswith(b"ExecutionTime = ") and cur is not None:
                    cur["clock"] = float(line.split()[2])
    if cur is not None:
        rows.append(cur)
    n = len(rows)
    out = dict(t=np.full(n, NAN), dt=np.full(n, NAN), co_mean=np.full(n, NAN), co_max=np.full(n, NAN),
               n_p=np.zeros(n, np.int16), p_init=np.full((n, MAXP), NAN), p_final=np.full((n, MAXP), NAN),
               p_it=np.full((n, MAXP), -1, np.int32), cont_local=np.full((n, MAXP), NAN),
               ux_init=np.full((n, MAXU), NAN), uy_init=np.full((n, MAXU), NAN), k_max=np.full(n, NAN),
               k_avg=np.full(n, NAN), omega_bounded=np.zeros(n, np.int8), clock=np.full(n, NAN))
    for i, r in enumerate(rows):
        out["t"][i], out["dt"][i] = r["t"], r["dt"]
        out["co_mean"][i], out["co_max"][i] = r["co_mean"], r["co_max"]
        out["n_p"][i] = len(r["p"])
        for j, (a, b, it) in enumerate(r["p"][:MAXP]):
            out["p_init"][i, j], out["p_final"][i, j], out["p_it"][i, j] = a, b, it
        for j, v in enumerate(r["cont"][:MAXP]):
            out["cont_local"][i, j] = v
        for j, v in enumerate(r["ux"][:MAXU]):
            out["ux_init"][i, j] = v
        for j, v in enumerate(r["uy"][:MAXU]):
            out["uy_init"][i, j] = v
        out["k_max"][i], out["k_avg"][i] = r["k_max"], r["k_avg"]
        out["omega_bounded"][i], out["clock"][i] = r["ob"], r["clock"]
    return out


def scan(path, cache_dir=None):
    """Per-step arrays of one log (module docstring). With cache_dir, reuse or write an .npz there."""
    path = Path(path)
    st = path.stat()
    key = hashlib.sha1(f"{path.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:16]
    if cache_dir:
        cf = Path(cache_dir) / f"{path.parent.name}.{key}.npz"
        if cf.exists():
            with np.load(cf) as z:
                return {k: z[k] for k in z.files}
    out = _parse(path)
    if cache_dir:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cf, **out)
    return out


if __name__ == "__main__":
    import sys
    import time
    for p in sys.argv[1:]:
        t0 = time.time()
        s = scan(p)
        print(f"{p}: {s['t'].size} steps in {time.time() - t0:.1f} s; p solves per step {np.unique(s['n_p'])}")
