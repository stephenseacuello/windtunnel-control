"""Readers for OpenFOAM binary mesh and field files (format binary, arch "LSB;label=32;scalar=64"), as written
by the v2606 runs of cfd/section2d and cfd/stage2. No OpenFOAM install is needed.

    mesh(case)                       -> dict(points, owner, neighbour, face_offsets, face_points, patches)
    geometry(m)                      -> dict(C cell centres, Cf face centres, Sf face area vectors, V cell volumes)
    internal(case, time, field)      -> internal values: (nCells,) or (nCells, 3); phi: (nInternalFaces,)
    patch_values(case, time, field, patch) -> boundary values of one patch (None when the patch has no value list)
Read only.
"""
import re
from pathlib import Path

import numpy as np


def _binary_list(b, pos, n, itemsize):
    i = b.index(b"(", pos)
    raw = b[i + 1:i + 1 + n * itemsize]
    if len(raw) != n * itemsize or b[i + 1 + n * itemsize:i + 2 + n * itemsize] != b")":
        raise ValueError("binary list length mismatch")
    return raw, i + 2 + n * itemsize


def _after_header(b):
    h = b.index(b"FoamFile")
    return b.index(b"}", h) + 1


def _read_list(path, dtype, width=1):
    b = Path(path).read_bytes()
    pos = _after_header(b)
    m = re.compile(rb"\s*(\d+)\s*\(").match(b, b.index(b"\n", b.index(b"// *", pos)))
    n = int(m.group(1))
    raw, _ = _binary_list(b, m.start(1), n * width, np.dtype(dtype).itemsize)
    a = np.frombuffer(raw, dtype=dtype)
    return a.reshape(n, width) if width > 1 else a


def mesh(case):
    pm = Path(case) / "constant" / "polyMesh"
    pts = _read_list(pm / "points", "<f8", 3)
    owner = _read_list(pm / "owner", "<i4")
    neigh = _read_list(pm / "neighbour", "<i4")
    b = (pm / "faces").read_bytes()
    pos = b.index(b"\n", b.index(b"// *", _after_header(b)))
    m = re.compile(rb"\s*(\d+)\s*\(").match(b, pos)
    n_off = int(m.group(1))
    raw, pos = _binary_list(b, m.start(1), n_off, 4)
    off = np.frombuffer(raw, "<i4")
    m = re.compile(rb"\s*(\d+)\s*\(").match(b, pos)
    n_lab = int(m.group(1))
    raw, _ = _binary_list(b, m.start(1), n_lab, 4)
    fp = np.frombuffer(raw, "<i4")
    txt = (pm / "boundary").read_text()
    patches = {}
    for name, body in re.findall(r"\n\s*(\w+)\s*\n\s*\{([^}]*)\}", txt[txt.index("(") + 1:]):
        nf = int(re.search(r"nFaces\s+(\d+);", body).group(1))
        sf = int(re.search(r"startFace\s+(\d+);", body).group(1))
        patches[name] = (sf, nf)
    return dict(points=pts, owner=owner, neighbour=neigh, face_offsets=off, face_points=fp, patches=patches)


def geometry(m):
    """Face centres and area vectors (triangle fan about the point average), cell volumes and centres
    (pyramid decomposition about the mean of the cell's face centres; OpenFOAM's primitiveMesh does the
    same about its own estimate, so centres agree to well within a cell)."""
    pts, off, fp = m["points"], m["face_offsets"], m["face_points"]
    nf = off.size - 1
    nper = np.diff(off)
    Cf = np.zeros((nf, 3))
    Sf = np.zeros((nf, 3))
    for k in np.unique(nper):
        idx = np.nonzero(nper == k)[0]
        P = pts[fp[off[idx][:, None] + np.arange(k)]]          # (n, k, 3)
        c0 = P.mean(axis=1)
        sa = np.zeros((idx.size, 3))
        sc = np.zeros((idx.size, 3))
        aw = np.zeros(idx.size)
        for j in range(k):
            a, b = P[:, j], P[:, (j + 1) % k]
            tri_s = 0.5 * np.cross(b - a, c0 - a)
            tri_c = (a + b + c0) / 3.0
            ma = np.linalg.norm(tri_s, axis=1)
            sa += tri_s
            sc += ma[:, None] * tri_c
            aw += ma
        Sf[idx] = sa
        Cf[idx] = sc / np.where(aw > 0, aw, 1.0)[:, None]
    owner, neigh = m["owner"], m["neighbour"]
    nc = int(max(owner.max(), neigh.max())) + 1
    nin = neigh.size
    # approximate cell centre: average of face centres, then pyramid volumes about it
    cnt = np.bincount(owner, minlength=nc) + np.bincount(neigh, minlength=nc)
    cest = np.zeros((nc, 3))
    for d in range(3):
        cest[:, d] = (np.bincount(owner, Cf[:, d], nc) + np.bincount(neigh, Cf[:nin, d], nc)) / cnt
    pyr_o = np.einsum("ij,ij->i", Sf, Cf - cest[owner]) / 3.0
    pyr_n = -np.einsum("ij,ij->i", Sf[:nin], Cf[:nin] - cest[neigh]) / 3.0
    V = np.bincount(owner, pyr_o, nc) + np.bincount(neigh, pyr_n, nc)
    C = np.zeros((nc, 3))
    for d in range(3):
        cc_o = 0.75 * Cf[:, d] + 0.25 * cest[owner, d]
        cc_n = 0.75 * Cf[:nin, d] + 0.25 * cest[neigh, d]
        C[:, d] = (np.bincount(owner, pyr_o * cc_o, nc) + np.bincount(neigh, pyr_n * cc_n, nc)) / V
    return dict(C=C, Cf=Cf, Sf=Sf, V=V, nCells=nc, nInternalFaces=nin)


def _field_bytes(case, time, field):
    return (Path(case) / str(time) / field).read_bytes()


def internal(case, time, field):
    b = _field_bytes(case, time, field)
    m = re.search(rb"internalField\s+nonuniform\s+List<(\w+)>\s*(\d+)\s*\(", b)
    if not m:
        raise ValueError(f"{field}: no nonuniform internalField")
    width = {b"scalar": 1, b"vector": 3, b"symmTensor": 6, b"tensor": 9}[m.group(1)]
    n = int(m.group(2))
    raw, _ = _binary_list(b, m.start(2), n * width, 8)
    a = np.frombuffer(raw, "<f8")
    return a.reshape(n, width) if width > 1 else a


def patch_values(case, time, field, patch):
    b = _field_bytes(case, time, field)
    bf = b.index(b"boundaryField")
    m = re.compile(rb"\n\s*" + re.escape(patch.encode()) + rb"\s*\n\s*\{").search(b, bf)
    if not m:
        raise KeyError(patch)
    end = b.find(b"\n    }", m.end())
    vm = re.compile(rb"\bvalue\s+(uniform|nonuniform)\s+").search(b, m.end())
    if not vm or vm.start() > end + 1:
        return None
    if vm.group(1) == b"uniform":
        tok = b[vm.end():b.index(b";", vm.end())].decode().strip("() ")
        return np.array(tok.split(), float)
    lm = re.compile(rb"List<(\w+)>\s*(\d+)\s*\(").match(b, vm.end())
    width = {b"scalar": 1, b"vector": 3, b"symmTensor": 6, b"tensor": 9}[lm.group(1)]
    n = int(lm.group(2))
    raw, _ = _binary_list(b, lm.start(2), n * width, 8)
    a = np.frombuffer(raw, "<f8")
    return a.reshape(n, width) if width > 1 else a
