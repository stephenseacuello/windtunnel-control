#!/usr/bin/env python3
"""NACA 4- and 5-digit profiles as point files for SolidWorks, XFOIL and CFD, and a least-squares
NACA 4-digit fit to a measured blade section.

Profiles
    python3 cfd/geometry/naca.py 4412 --chord 100 --n 121 --closed-te --out DIR
    python3 cfd/geometry/naca.py 23012 --chord 48 --angle -10 --pivot 0.25 --offset 0 5 --plot --out DIR

  For NACA 4412, chord 100 mm, 121 points per surface and a closed trailing edge, DIR receives
    naca4412_c100mm_n121_closedte_solidworks.txt  X Y Z in mm, tab separated, CRLF; one closed loop
                                                  for Insert > Curve > Curve Through XYZ Points
    naca4412_n121_closedte.dat                    Selig format, unit chord, unrotated, for XFOIL
    naca4412_c100mm_n121_closedte.csv             every point: surface, station, unit-chord and mm
    naca4412_c100mm_n121_closedte.png             with --plot only
  Loop order in all three: trailing edge, upper surface, leading edge (once), lower surface, trailing
  edge. The SolidWorks file repeats its first point at the end so the loop closes; that is its only
  repeated point (with a closed trailing edge the last surface point already is the first point).

Fit (the section measured from blades/v1.stl by cfd/geometry/make_section.py)
    python3 cfd/geometry/naca.py --fit cfd/geometry/section_v1.json --out cfd/geometry/naca_out
  rebuilds the section from its JSON (outer B-spline and constant wall), derives its chord line,
  mean line and thickness, fits the 4-digit (m, p, t) by least squares from either end, and writes
  fit_section_v1.json and fit_section_v1.png.

Equations (fractions of chord; x from the leading edge):
  half-thickness  y_t = 5 t (0.2969 sqrt(x) - 0.1260 x - 0.3516 x^2 + 0.2843 x^3 + a4 x^4),
                  a4 = -0.1015 (standard, open trailing edge 0.021 t thick) or -0.1036 (closed)
  4-digit MPXX    m = M/100, p = P/10, t = XX/100
                  y_c = m/p^2 (2 p x - x^2)                        for x < p
                  y_c = m/(1-p)^2 ((1 - 2 p) + 2 p x - x^2)        for x >= p
  5-digit LPQXX   design lift coefficient 0.15 L, max camber at p = P/20, Q = 0 standard, 1 reflex
                  standard  y_c = k1/6 (x^3 - 3 r x^2 + r^2 (3 - r) x)   for x < r
                            y_c = k1 r^3/6 (1 - x)                       for x >= r
                  reflex    y_c = k1/6 ((x - r)^3 - k21 (1 - r)^3 x - r^3 x + r^3)        for x < r
                            y_c = k1/6 (k21 (x - r)^3 - k21 (1 - r)^3 x - r^3 x + r^3)    for x >= r
                  r, k1, k21 = k2/k1 tabulated for L = 2 (design lift coefficient 0.3); other L
                  scale the mean line by L/2.
  surfaces        x_u = x - y_t sin(theta), y_u = y_c + y_t cos(theta)
                  x_l = x + y_t sin(theta), y_l = y_c - y_t cos(theta),  theta = atan(dy_c/dx)
                  (thickness applied perpendicular to the mean line)
  Sources: Abbott and von Doenhoff, Theory of Wing Sections (1959); Abbott, von Doenhoff and
  Stivers, NACA Report 824 (1945); Ladson et al., NASA TM-4741 (1996) for the 5-digit constants.
  test_naca.py in this folder checks each tabulated mean line against its definition.

numpy only; matplotlib only for --plot and the fit figure.
"""
import argparse
import datetime
import hashlib
import json
import platform
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SECTION_DEFAULT = HERE / "section_v1.json"
FIT_OUT_DEFAULT = HERE / "naca_out"

# ----------------------------------------------------------------------------- equations
THICKNESS_COEFFS = (0.2969, -0.1260, -0.3516, 0.2843)
A4_OPEN = -0.1015       # the standard definition: trailing edge 0.021 t thick
A4_CLOSED = -0.1036     # the five coefficients sum to zero: trailing edge closed
LE_RADIUS_COEFF = 1.1019    # leading-edge radius = 1.1019 t^2 (= (5 t 0.2969)^2 / 2)

# 5-digit mean lines for design lift coefficient 0.3 (L = 2): code -> (p, r, k1, k2/k1).
# k2/k1 None marks a standard line; a number marks a reflex line (zero quarter-chord moment).
FIVE_DIGIT_MEAN_LINES = {
    "210": (0.05, 0.0580, 361.400, None),
    "220": (0.10, 0.1260, 51.640, None),
    "230": (0.15, 0.2025, 15.957, None),
    "240": (0.20, 0.2900, 6.643, None),
    "250": (0.25, 0.3910, 3.230, None),
    "221": (0.10, 0.1300, 51.990, 0.000764),
    "231": (0.15, 0.2170, 15.793, 0.00677),
    "241": (0.20, 0.3180, 6.520, 0.0303),
    "251": (0.25, 0.4410, 3.191, 0.1355),
}


@dataclass(frozen=True)
class Naca:
    """A parsed designation (or a continuous 4-digit parameter set, as used by the fit)."""
    designation: str
    family: int                 # 4 or 5
    t: float                    # max thickness / chord
    m: float = 0.0              # 4-digit: max camber / chord
    p: float = 0.0              # position of max camber / chord (both families)
    cl: float = 0.0             # 5-digit: design lift coefficient, 0.15 L
    r: float = 0.0              # 5-digit: end of the cubic part of the mean line
    k1: float = 0.0             # 5-digit: k1, scaled to cl
    k2_k1: float | None = None  # 5-digit reflex: k2/k1

    @property
    def reflex(self):
        return self.k2_k1 is not None

    @property
    def symmetric(self):
        return self.family == 4 and self.m == 0.0

    def describe(self):
        if self.family == 4:
            if self.symmetric:
                return f"NACA {self.designation}: 4-digit, symmetric, t {self.t:.2f}"
            return (f"NACA {self.designation}: 4-digit, max camber m {self.m:.3f} at p {self.p:.2f}, "
                    f"t {self.t:.2f}")
        kind = "reflex" if self.reflex else "standard"
        k21 = f", k2/k1 {self.k2_k1:g}" if self.reflex else ""
        return (f"NACA {self.designation}: 5-digit, {kind} mean line, design lift coefficient "
                f"{self.cl:.2f}, max camber at p {self.p:.2f} (r {self.r:.4f}, k1 {self.k1:.4g}{k21}), "
                f"t {self.t:.2f}")


def parse(designation):
    """'4412', 'NACA 23012', 'naca0012' -> Naca. Raises ValueError for anything else."""
    s = re.sub(r"[\s_]", "", str(designation)).upper()
    if s.startswith("NACA"):
        s = s[4:]
    if not re.fullmatch(r"\d{4}|\d{5}", s):
        raise ValueError(f"{designation!r}: expected a NACA 4-digit (e.g. 2412) or 5-digit "
                         f"(e.g. 23012) designation")
    t = int(s[-2:]) / 100.0
    if t == 0.0:
        raise ValueError(f"NACA {s}: thickness 00")
    if len(s) == 4:
        M, P = int(s[0]), int(s[1])
        if M and not P:
            raise ValueError(f"NACA {s}: camber {M}% needs a position digit 1-9")
        if P and not M:
            raise ValueError(f"NACA {s}: a symmetric section is written 00{s[2:]}")
        return Naca(s, 4, t, m=M / 100.0, p=P / 10.0)
    L, P, Q = int(s[0]), int(s[1]), int(s[2])
    code = f"2{P}{Q}"
    if L == 0 or code not in FIVE_DIGIT_MEAN_LINES:
        raise ValueError(f"NACA {s}: 5-digit mean lines are {L or 'L'}10-{L or 'L'}50 (standard) and "
                         f"{L or 'L'}21-{L or 'L'}51 (reflex), L 1-9")
    p, r, k1, k21 = FIVE_DIGIT_MEAN_LINES[code]
    cl = 0.15 * L
    return Naca(s, 5, t, p=p, cl=cl, r=r, k1=k1 * cl / 0.3, k2_k1=k21)


def _spec(designation):
    return designation if isinstance(designation, Naca) else parse(designation)


def mean_line(x, spec):
    """Mean line y_c, dy_c/dx and d2y_c/dx2 at chord fractions x."""
    x = np.asarray(x, float)
    zero = np.zeros_like(x)
    if spec.family == 4:
        m, p = spec.m, spec.p
        if m == 0.0:
            return zero, zero.copy(), zero.copy()
        front = x < p
        yc = np.where(front, m / p**2 * (2 * p * x - x**2),
                      m / (1 - p)**2 * ((1 - 2 * p) + 2 * p * x - x**2))
        dy = np.where(front, 2 * m / p**2 * (p - x), 2 * m / (1 - p)**2 * (p - x))
        d2 = np.where(front, -2 * m / p**2, -2 * m / (1 - p)**2)
        return yc, dy, d2
    r, k1, k21 = spec.r, spec.k1, spec.k2_k1
    front = x < r
    if k21 is None:
        yc = np.where(front, k1 / 6 * (x**3 - 3 * r * x**2 + r**2 * (3 - r) * x), k1 * r**3 / 6 * (1 - x))
        dy = np.where(front, k1 / 6 * (3 * x**2 - 6 * r * x + r**2 * (3 - r)), -k1 * r**3 / 6 + zero)
        d2 = np.where(front, k1 * (x - r), zero)
        return yc, dy, d2
    c3 = k21 * (1 - r)**3 + r**3
    yc = np.where(front, k1 / 6 * ((x - r)**3 - c3 * x + r**3),
                  k1 / 6 * (k21 * (x - r)**3 - c3 * x + r**3))
    dy = np.where(front, k1 / 6 * (3 * (x - r)**2 - c3), k1 / 6 * (3 * k21 * (x - r)**2 - c3))
    d2 = np.where(front, k1 * (x - r), k1 * k21 * (x - r))
    return yc, dy, d2


def half_thickness(x, t, closed_te=False):
    """4-digit thickness distribution (also used by the 5-digit sections): half-thickness / chord."""
    a0, a1, a2, a3 = THICKNESS_COEFFS
    a4 = A4_CLOSED if closed_te else A4_OPEN
    x = np.clip(np.asarray(x, float), 0.0, 1.0)
    return 5.0 * t * (a0 * np.sqrt(x) + a1 * x + a2 * x**2 + a3 * x**3 + a4 * x**4)


def cosine_spacing(n):
    """n stations from 0 to 1, clustered at both ends: x = (1 - cos(beta)) / 2, beta uniform."""
    if n < 3:
        raise ValueError("need at least 3 points per surface")
    x = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, n)))
    x[0], x[-1] = 0.0, 1.0
    return x


def fold_ratio(spec, closed_te=False, n=20001):
    """max over x of y_t |kappa| (kappa = mean-line curvature). At 1 or above, the surface on the
    concave side of the mean line runs backwards there (it folds): not a valid profile. The ratio is
    proportional to t. The grid includes p and r, where the curvature jumps or peaks."""
    x = np.union1d(np.linspace(0.0, 1.0, n), [v for v in (spec.p, spec.r) if 0.0 < v < 1.0])
    _, dy, d2 = mean_line(x, spec)
    yt = half_thickness(x, spec.t, closed_te)
    return float(np.max(yt * np.abs(d2) / (1.0 + dy**2) ** 1.5))


@dataclass
class Profile:
    spec: Naca
    closed_te: bool
    x: np.ndarray       # stations, 0..1
    yc: np.ndarray
    yt: np.ndarray
    upper: np.ndarray   # (n, 2), leading edge to trailing edge
    lower: np.ndarray   # (n, 2), leading edge to trailing edge

    def loop(self):
        """Trailing edge, upper surface, leading edge (once), lower surface, trailing edge: 2n - 1
        points, unit chord. With a closed trailing edge the first and last points are identical."""
        return np.vstack([self.upper[::-1], self.lower[1:]])

    def labels(self):
        n = len(self.x)
        return ["upper"] * (n - 1) + ["le"] + ["lower"] * (n - 1)

    def stations(self):
        return np.r_[self.x[::-1], self.x[1:]]


def profile(designation, n=121, closed_te=False):
    """Profile coordinates (unit chord) with n cosine-spaced stations per surface."""
    spec = _spec(designation)
    x = cosine_spacing(n)
    yc, dy, _ = mean_line(x, spec)
    yt = half_thickness(x, spec.t, closed_te)
    yc[0] = yc[-1] = 0.0        # exact: the mean line ends on the chord
    yt[0] = 0.0
    if closed_te:
        yt[-1] = 0.0            # the coefficients sum to zero; remove the rounding residue
    th = np.arctan(dy)
    s, c = np.sin(th), np.cos(th)
    upper = np.c_[x - yt * s, yc + yt * c]
    lower = np.c_[x + yt * s, yc - yt * c]
    return Profile(spec, closed_te, x, yc, yt, upper, lower)


def properties(prof, chord=1.0, n=20001):
    """Numbers for the summary, from the equations on a dense grid (lengths in chord units x chord)."""
    spec = prof.spec
    x = np.linspace(0.0, 1.0, n)
    yt = half_thickness(x, spec.t, prof.closed_te)
    yc, dy, _ = mean_line(x, spec)
    it, ic = int(np.argmax(yt)), int(np.argmax(yc))
    ang = np.degrees(np.arctan(dy))
    return {"max_thickness": float(2 * yt[it] * chord), "x_max_thickness": float(x[it]),
            "max_camber": float(yc[ic] * chord), "x_max_camber": float(x[ic]) if yc[ic] > 0 else None,
            "le_radius": float(LE_RADIUS_COEFF * spec.t**2 * chord),
            "te_thickness": float(0.0 if prof.closed_te else 2 * half_thickness(1.0, spec.t) * chord),
            "mean_line_turning_deg": float(ang[0] - ang[-1]),
            "fold_ratio": fold_ratio(spec, prof.closed_te)}


# ----------------------------------------------------------------------------- placement and files
def place(xy, chord, angle_deg=0.0, pivot=0.0, offset=(0.0, 0.0, 0.0)):
    """Unit-chord (x, y) -> (X, Y, Z) in mm: scale by the chord, rotate counter-clockwise (from +X
    towards +Y) by angle_deg about the chord point at x/c = pivot, then add the offset."""
    xy = np.asarray(xy, float)
    off = (list(offset) + [0.0, 0.0, 0.0])[:3]
    a = np.radians(angle_deg)
    ca, sa = np.cos(a), np.sin(a)
    q = (xy - np.array([pivot, 0.0])) * chord
    X = q[:, 0] * ca - q[:, 1] * sa + pivot * chord + off[0]
    Y = q[:, 0] * sa + q[:, 1] * ca + off[1]
    return np.c_[X, Y, np.full(len(q), float(off[2]))]


def _clean(a, nd=6):
    """Round to the printed precision; + 0.0 turns -0.0 into 0.0."""
    return np.round(np.asarray(a, float), nd) + 0.0


def solidworks_loop(pts):
    """The SolidWorks point list: the loop, closed by repeating its first point unless the last
    point already is the first (closed trailing edge)."""
    pts = np.asarray(pts, float)
    return pts if np.array_equal(pts[0], pts[-1]) else np.vstack([pts, pts[:1]])


def _check_points(pts, what):
    """No two consecutive points may coincide after rounding, and only the last may repeat the first."""
    d = np.abs(np.diff(pts, axis=0)).max(axis=1)
    if np.any(d == 0.0):
        raise ValueError(f"{what}: consecutive points coincide at the printed precision; use fewer points "
                         f"or a longer chord")
    inner = pts[1:-1]
    if len(np.unique(inner, axis=0)) != len(inner) or any(np.array_equal(pts[0], q) for q in inner):
        raise ValueError(f"{what}: repeated point inside the loop")


def write_solidworks(path, pts_mm):
    pts = _clean(pts_mm)
    _check_points(pts, path.name)
    with open(path, "w", newline="\r\n") as f:
        for X, Y, Z in pts:
            f.write(f"{X:.6f}\t{Y:.6f}\t{Z:.6f}\n")
    return len(pts)


def write_selig(path, name, loop):
    pts = _clean(loop)
    with open(path, "w", newline="\n") as f:
        f.write(name + "\n")
        for x, y in pts:
            f.write(f"{x:10.6f} {y:10.6f}\n")
    return len(pts)


CSV_COLUMNS = ("i", "surface", "x_station", "x_over_c", "y_over_c", "x_mm", "y_mm", "z_mm")


def write_csv(path, prof, pts_mm):
    loop, xs, lab = _clean(prof.loop(), 9), _clean(prof.stations(), 9), prof.labels()
    pts = _clean(pts_mm)
    with open(path, "w", newline="\n") as f:
        f.write(",".join(CSV_COLUMNS) + "\n")
        for i, (L, s, (x, y), (X, Y, Z)) in enumerate(zip(lab, xs, loop, pts)):
            f.write(f"{i},{L},{s:.9f},{x:.9f},{y:.9f},{X:.6f},{Y:.6f},{Z:.6f}\n")
    return len(pts)


def read_solidworks(path):
    rows = [line.split("\t") for line in Path(path).read_text().splitlines() if line.strip()]
    if any(len(r) != 3 for r in rows):
        raise ValueError(f"{path}: every line must be X<tab>Y<tab>Z")
    return np.array(rows, float)


def read_selig(path):
    lines = [line for line in Path(path).read_text().splitlines() if line.strip()]
    return lines[0].strip(), np.array([line.split() for line in lines[1:]], float)


def read_csv(path):
    lines = Path(path).read_text().splitlines()
    head = lines[0].split(",")
    rows = [line.split(",") for line in lines[1:] if line.strip()]
    cols = {h: [r[j] for r in rows] for j, h in enumerate(head)}
    return {h: (v if h == "surface" else np.array(v, float)) for h, v in cols.items()}


def _g(v):
    return f"{v:g}".replace(".", "p")


def stems(spec, chord, n, closed_te, angle=0.0, pivot=0.0, offset=(0.0, 0.0, 0.0)):
    te = "closedte" if closed_te else "opente"
    stem = f"naca{spec.designation}_c{_g(chord)}mm_n{n}_{te}"
    if angle:
        stem += f"_a{_g(angle)}deg" + (f"_pivot{_g(pivot)}" if pivot else "")
    off = (list(offset) + [0.0, 0.0, 0.0])[:3]
    if any(off):
        stem += "_off" + "_".join(_g(v) for v in off)
    return stem, f"naca{spec.designation}_n{n}_{te}"


def generate(designation, chord=100.0, n=121, closed_te=False, angle=0.0, pivot=0.0,
             offset=(0.0, 0.0, 0.0), out=".", plot=False):
    """Write the SolidWorks, Selig and CSV files (and optionally a PNG). Returns a summary dict."""
    if chord <= 0:
        raise ValueError("chord must be positive")
    prof = profile(designation, n, closed_te)
    spec = prof.spec
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stem, dat_stem = stems(spec, chord, n, closed_te, angle, pivot, offset)
    loop = prof.loop()
    pts = place(loop, chord, angle, pivot, offset)
    te = "closed" if closed_te else "open"
    name = f"NACA {spec.designation} {te} TE, {n} points per surface, cosine spacing"
    paths = {"solidworks": out / f"{stem}_solidworks.txt", "selig": out / f"{dat_stem}.dat",
             "csv": out / f"{stem}.csv"}
    sw = solidworks_loop(pts)
    n_sw = write_solidworks(paths["solidworks"], sw)
    write_selig(paths["selig"], name, loop)
    write_csv(paths["csv"], prof, pts)
    # read every file back and compare with what was meant
    if np.abs(read_solidworks(paths["solidworks"]) - sw).max() > 1e-6:
        raise RuntimeError("SolidWorks file does not read back")
    if np.abs(read_selig(paths["selig"])[1] - loop).max() > 1e-6:
        raise RuntimeError("Selig file does not read back")
    back = read_csv(paths["csv"])
    if np.abs(np.c_[back["x_mm"], back["y_mm"], back["z_mm"]] - pts).max() > 1e-6:
        raise RuntimeError("CSV does not read back")
    if plot:
        paths["png"] = out / f"{stem}.png"
        _plot_profile(paths["png"], prof, pts, chord, angle, pivot, offset)
    props = properties(prof, chord)
    return {"spec": spec, "profile": prof, "points_mm": pts, "n_solidworks": n_sw, "paths": paths,
            "properties": props, "chord": chord, "angle": angle, "pivot": pivot, "offset": offset}


# ----------------------------------------------------------------------------- figure style
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"      # as cfd/geometry/make_section.py
INK, INK2, GRID, SURF, STONE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#9a9890"


def _mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
                         "grid.color": GRID, "grid.linewidth": 0.6, "figure.facecolor": SURF,
                         "axes.facecolor": SURF, "legend.frameon": False})
    return plt


def _plot_profile(path, prof, pts, chord, angle, pivot, offset):
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(10, 4.2))
    loop = np.vstack([pts, pts[:1]])
    ax.plot(loop[:, 0], loop[:, 1], color=BLUE, lw=1.4, label="profile (SolidWorks loop)")
    ax.plot(pts[:, 0], pts[:, 1], ".", ms=2.2, color=BLUE)
    ml = place(np.c_[prof.x, prof.yc], chord, angle, pivot, offset)
    ax.plot(ml[:, 0], ml[:, 1], color=INK2, lw=0.9, label="mean line")
    cl = place(np.array([[0.0, 0.0], [1.0, 0.0]]), chord, angle, pivot, offset)
    ax.plot(cl[:, 0], cl[:, 1], color=STONE, lw=0.8, label="chord line")
    ax.plot(*pts[len(pts) // 2, :2], "o", ms=4, color=INK)
    ax.plot(*pts[0, :2], "o", ms=4, color=INK)
    lead = {"arrowstyle": "-", "color": INK2, "lw": 0.6}
    ax.annotate("leading edge", pts[len(pts) // 2, :2], textcoords="offset points", xytext=(14, -30),
                ha="left", va="top", fontsize=8, color=INK2, arrowprops=lead)
    ax.annotate("trailing edge: first point", pts[0, :2], textcoords="offset points", xytext=(-14, -30),
                ha="right", va="top", fontsize=8, color=INK2, arrowprops=lead)
    ax.set_aspect("equal")
    ax.margins(x=0.05, y=0.45)
    ax.set_xlabel("X, mm")
    ax.set_ylabel("Y, mm")
    te = "closed" if prof.closed_te else "open"
    ax.set_title(f"NACA {prof.spec.designation}, chord {chord:g} mm, {len(prof.x)} points per surface, "
                 f"{te} trailing edge, angle {angle:g} deg", loc="left", fontsize=10, color=INK)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=3, fontsize=8)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------------------- section fit: geometry
def _bspline_basis(t, k, u):
    """Cox-de Boor basis matrix (len(u) x n_ctrl) of a clamped B-spline; u = t[-1] maps to the end."""
    u = np.atleast_1d(np.asarray(u, float))
    m = len(t) - 1
    B = np.zeros((len(u), m))
    for i in range(m):
        B[:, i] = (t[i] <= u) & (u < t[i + 1])
    last = int(np.nonzero(t[:-1] < t[1:])[0].max())
    at_end = u >= t[-1]
    B[at_end] = 0.0
    B[at_end, last] = 1.0
    for deg in range(1, k + 1):
        Bn = np.zeros((len(u), m - deg))
        for i in range(m - deg):
            d1, d2 = t[i + deg] - t[i], t[i + deg + 1] - t[i + 1]
            a = (u - t[i]) / d1 * B[:, i] if d1 > 0 else 0.0
            b = (t[i + deg + 1] - u) / d2 * B[:, i + 1] if d2 > 0 else 0.0
            Bn[:, i] = a + b
        B = Bn
    return B


def bspline(knots, ctrl, u, k=3, der=0):
    """Point (der 0) or derivative (der 1, 2) of a B-spline curve at parameters u."""
    t, P = np.asarray(knots, float), np.asarray(ctrl, float)
    for _ in range(der):
        den = t[k + 1:-1] - t[1:-k - 1]
        P = k * (P[1:] - P[:-1]) / np.where(den > 0, den, np.inf)[:, None]
        t, k = t[1:-1], k - 1
    return _bspline_basis(t, k, u) @ P


def _resample(poly, n):
    """n points evenly spaced in arc length along a polyline."""
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(poly, axis=0), axis=1))]
    q = np.linspace(0.0, s[-1], n)
    return np.c_[np.interp(q, s, poly[:, 0]), np.interp(q, s, poly[:, 1])]


def dist_to_polyline(poly, pts, chunk=1_000_000):
    """Distance from each point to an open polyline (zero-length segments allowed)."""
    poly, pts = np.asarray(poly, float), np.asarray(pts, float)
    ax, ay = poly[:-1, 0], poly[:-1, 1]
    bx, by = poly[1:, 0] - ax, poly[1:, 1] - ay
    L2 = bx * bx + by * by
    inv = np.divide(1.0, L2, out=np.zeros_like(L2), where=L2 > 0)
    out = np.empty(len(pts))
    step = max(1, chunk // max(1, len(ax)))
    for s in range(0, len(pts), step):
        wx, wy = pts[s:s + step, 0:1] - ax, pts[s:s + step, 1:2] - ay
        tt = np.clip((wx * bx + wy * by) * inv, 0.0, 1.0)
        dx, dy = wx - tt * bx, wy - tt * by
        out[s:s + step] = np.sqrt((dx * dx + dy * dy).min(axis=1))
    return out


def load_section(path, n=20001):
    """Rebuild a section written by make_section.py: outer cubic B-spline, inner = outer offset by
    the wall along the inward normal, mean line = offset by half the wall. Arrays run from end A
    (the outer tip with the lower CAD y) to end B. Metres, CAD frame."""
    path = Path(path)
    d = json.loads(path.read_text())
    o = d["model"]["outer_surface"]
    knots, ctrl = np.array(o["knots"], float), np.array(o["ctrl_xy_m"], float)
    wall = float(d["model"]["wall_m"])
    u = np.linspace(knots[0], knots[-1], n)
    C, D1, D2 = (bspline(knots, ctrl, u, der=k) for k in (0, 1, 2))
    sp = np.linalg.norm(D1, axis=1)
    kappa = (D1[:, 0] * D2[:, 1] - D1[:, 1] * D2[:, 0]) / sp**3
    T = D1 / sp[:, None]
    # inward = towards the centre of curvature at mid-length, one sign for the whole curve (as
    # make_section.py does); v1 has no inflection, so this is the concave side everywhere
    sgn = np.sign(kappa[n // 2])
    n_in = sgn * np.c_[-T[:, 1], T[:, 0]]
    CO, CI, CM = C, C + wall * n_in, C + 0.5 * wall * n_in
    if CO[0, 1] > CO[-1, 1]:
        CO, CI, CM, T = CO[::-1], CI[::-1], CM[::-1], -T[::-1]
    sec = {"json": d, "path": path, "wall": wall, "outer": CO, "inner": CI, "mean": CM, "tangent": T,
           "inflections": int(np.sum(np.diff(np.sign(kappa)) != 0))}
    ring = np.vstack([CO, CI[::-1], CO[:1]])
    csv_name = d.get("outline_csv", {}).get("file")
    if csv_name and (path.parent / csv_name).exists():
        P = np.loadtxt(path.parent / csv_name, delimiter=",", skiprows=1)
        sec["csv_check"] = {"file": csv_name, "n_points": int(len(P)),
                            "max_distance_m": float(dist_to_polyline(ring, P).max())}
    return sec


def chord_frame(sec, le="B"):
    """Normalised NACA frame: origin at the mean-line end `le`, x along the chord to the other end,
    y towards the convex (outer) side, lengths / chord. Arrays run leading edge -> trailing edge."""
    CM, CO = sec["mean"], sec["outer"]
    if le == "B":
        LE, TE, order = CM[-1], CM[0], slice(None, None, -1)
    else:
        LE, TE, order = CM[0], CM[-1], slice(None)
    c = float(np.linalg.norm(TE - LE))
    xh = (TE - LE) / c
    yh = np.array([-xh[1], xh[0]])
    mirrored = bool((CO[len(CO) // 2] - LE) @ yh < 0)
    if mirrored:
        yh = -yh

    def to(Q):
        return np.c_[(Q - LE) @ xh, (Q - LE) @ yh] / c

    outer, inner, mean = to(CO[order]), to(sec["inner"][order]), to(CM[order])
    T = sec["tangent"][order] * (-1.0 if le == "B" else 1.0)
    tang = np.c_[T @ xh, T @ yh]
    return {"le": le, "c": c, "origin": LE, "x_axis": xh, "y_axis": yh, "mirrored": mirrored,
            "outer": outer, "inner": inner, "mean": mean, "mean_tangent": tang,
            "ring": np.vstack([outer, inner[::-1], outer[:1]])}


def describe_mean_line(fr):
    M, T = fr["mean"], fr["mean_tangent"]
    i = int(np.argmax(M[:, 1]))
    ang = np.degrees(np.unwrap(np.arctan2(T[:, 1], T[:, 0])))
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(M, axis=0), axis=1))]
    outside = (M[:, 0] < 0) | (M[:, 0] > 1)
    seg_out = 0.5 * (outside[1:] + outside[:-1]) * np.diff(s)
    return {"max_camber_over_c": float(M[i, 1]), "x_at_max_camber_over_c": float(M[i, 0]),
            "angle_at_le_deg": float(ang[0]), "angle_at_te_deg": float(ang[-1]),
            "turning_deg": float(ang[0] - ang[-1]),
            "x_range_over_c": [float(M[:, 0].min()), float(M[:, 0].max())],
            "length_over_c": float(s[-1]),
            "length_fraction_outside_0_to_1": float(seg_out.sum() / s[-1])}


# ----------------------------------------------------------------------------- section fit: fitting
def nelder_mead(f, x0, step, maxiter=1500, xtol=1e-7, ftol=1e-15):
    """Minimise f from x0 (numpy only). Returns (x, f(x), iterations)."""
    x0 = np.asarray(x0, float)
    sim = np.vstack([x0] + [x0 + np.eye(len(x0))[i] * step[i] for i in range(len(x0))])
    fs = np.array([f(x) for x in sim])
    it = 0
    for it in range(maxiter):
        o = np.argsort(fs)
        sim, fs = sim[o], fs[o]
        if np.max(np.abs(sim[1:] - sim[0])) < xtol and np.max(np.abs(fs[1:] - fs[0])) < ftol:
            break
        cen = sim[:-1].mean(0)
        xr = cen + (cen - sim[-1])
        fr = f(xr)
        if fr < fs[0]:
            xe = cen + 2.0 * (cen - sim[-1])
            fe = f(xe)
            sim[-1], fs[-1] = (xe, fe) if fe < fr else (xr, fr)
            continue
        if fr < fs[-2]:
            sim[-1], fs[-1] = xr, fr
            continue
        xc = cen + 0.5 * ((xr if fr < fs[-1] else sim[-1]) - cen)
        fc = f(xc)
        if fc < min(fr, fs[-1]):
            sim[-1], fs[-1] = xc, fc
            continue
        sim[1:] = sim[0] + 0.5 * (sim[1:] - sim[0])
        fs[1:] = [f(x) for x in sim[1:]]
    o = np.argsort(fs)
    return sim[o][0], float(fs[o][0]), it


BIG = 1e9
FIT_BOUNDS = {"m": (0.0, 1.5), "p": (0.02, 0.98), "t": (0.002, 0.6)}


def naca4_ring(m, p, t, n=151):
    """Closed outline of a continuous-parameter 4-digit profile (standard open trailing edge)."""
    loop = profile(Naca("fit", 4, t, m=m, p=p), n, False).loop()
    return np.vstack([loop, loop[:1]])


def naca4_line(m, p, n=301):
    x = cosine_spacing(n)
    return np.c_[x, mean_line(x, Naca("fit", 4, 0.1, m=m, p=p))[0]]


class TwoSided:
    """Least-squares measure between a target curve and a candidate curve: the mean of the squared
    distances from points evenly spaced along each curve to the other curve, averaged over the
    two directions (so neither curve can leave part of the other unmatched)."""

    def __init__(self, target, n_pts=400, n_poly=800):
        self.pts = _resample(target, n_pts)
        self.poly = _resample(target, n_poly)
        self.n_pts = n_pts

    def parts(self, cand):
        return dist_to_polyline(cand, self.pts), dist_to_polyline(self.poly, _resample(cand, self.n_pts))

    def __call__(self, cand):
        d1, d2 = self.parts(cand)
        return 0.5 * (np.mean(d1**2) + np.mean(d2**2))

    def report(self, cand):
        d1, d2 = self.parts(cand)
        return {"rms_over_c": float(np.sqrt(0.5 * (np.mean(d1**2) + np.mean(d2**2)))),
                "max_over_c": float(max(d1.max(), d2.max())),
                "rms_section_to_profile_over_c": float(np.sqrt(np.mean(d1**2))),
                "rms_profile_to_section_over_c": float(np.sqrt(np.mean(d2**2)))}


def _inside(v, names):
    return all(FIT_BOUNDS[k][0] <= x <= FIT_BOUNDS[k][1] for k, x in zip(names, v))


def fit_mean_line(mean):
    """4-digit (m, p) by least squares to a mean line given in its chord frame (open curve)."""
    meas = TwoSided(mean)

    def f(v):
        return meas(naca4_line(*v)) if _inside(v, "mp") else BIG

    grid = sorted((f((m, p)), m, p) for m in np.linspace(0.02, 1.0, 25) for p in np.linspace(0.04, 0.96, 24))
    best = min((nelder_mead(f, [m, p], [0.02, 0.02]) for _, m, p in grid[:3]), key=lambda r: r[1])
    (m, p), _, _ = best
    fine = TwoSided(mean, 2000, 4000)
    return {"m": float(m), "p": float(p), **fine.report(naca4_line(m, p, 801))}


def fit_thickness(h_over_c, n=10001):
    """4-digit t by linear least squares of y_t(x) to a constant half-thickness h, x uniform 0..1."""
    f = half_thickness(np.linspace(0.0, 1.0, n), 1.0)
    return float(h_over_c * f.sum() / (f**2).sum())


def fit_outline(ring, starts, valid_only=False):
    """4-digit (m, p, t) by least squares to a closed section outline in its chord frame."""
    meas = TwoSided(ring)

    def f(v):
        if not _inside(v, "mpt"):
            return BIG
        if valid_only and fold_ratio(Naca("fit", 4, v[2], m=v[0], p=v[1])) >= 1.0:
            return BIG
        return meas(naca4_ring(*v))

    scored = sorted((f(s), tuple(s)) for s in starts)
    scored = [s for s in scored if s[0] < BIG][:3]
    best = min((nelder_mead(f, list(s), [0.02, 0.02, 0.005]) for _, s in scored), key=lambda r: r[1])
    return [float(v) for v in best[0]]


def closest_designation(ring, tmax=99):
    """The valid 4-digit designation (m 0-9 %, p 0.1-0.9, t 1-99 %, no fold) nearest the outline."""
    meas = TwoSided(ring, 300, 600)
    cands = [(0, 0)] + [(M, P) for M in range(1, 10) for P in range(1, 10)]
    scored = []
    for M, P in cands:
        per_t = fold_ratio(Naca("fit", 4, 1.0, m=M / 100, p=P / 10))     # fold ratio is proportional to t
        ok = [T for T in range(1, tmax + 1) if T / 100 * per_t < 1.0]
        if not ok:
            continue
        lo, hi = ok[0], ok[-1]
        g = (np.sqrt(5.0) - 1) / 2
        a, b = float(lo), float(hi)

        def f(T):
            return meas(naca4_ring(M / 100, P / 10, T / 100, 101))

        c_, d_ = b - g * (b - a), a + g * (b - a)
        fc, fd = f(c_), f(d_)
        while b - a > 0.5:
            if fc < fd:
                b, d_, fd = d_, c_, fc
                c_ = b - g * (b - a)
                fc = f(c_)
            else:
                a, c_, fc = c_, d_, fd
                d_ = a + g * (b - a)
                fd = f(d_)
        for T in {int(np.floor(a)), int(np.ceil(b)), int(round(0.5 * (a + b)))}:
            if lo <= T <= hi and T in ok:
                scored.append((f(T), M, P, T))
    scored.sort()
    fine = TwoSided(ring, 2000, 4000)
    top = sorted((float(np.sqrt(fine(naca4_ring(M / 100, P / 10, T / 100, 201)))), M, P, T)
                 for _, M, P, T in scored[:8])
    rms0, M, P, T = top[0]
    ties = [f"{m_}{p_}{t_:02d}" for r_, m_, p_, t_ in top[1:] if r_ - rms0 < 0.001]
    return f"{M}{P}{T:02d}", M / 100, P / 10, T / 100, ties


def _fit_one(fr, h_over_c):
    """All fits in one chord frame."""
    desc = describe_mean_line(fr)
    ml = fit_mean_line(fr["mean"])
    t_lin = fit_thickness(h_over_c)
    starts = [(m, p, t) for m in (0.1, 0.25, 0.4, 0.55) for p in np.linspace(0.05, 0.95, 10)
              for t in (0.03, 0.06, 0.12)] + [(ml["m"], ml["p"], t_lin)]
    fine = TwoSided(fr["ring"], 2000, 4000)

    def summary(m, p, t):
        spec = Naca("fit", 4, t, m=m, p=p)
        fold = fold_ratio(spec)
        return {"m": m, "p": p, "t": t, **fine.report(naca4_ring(m, p, t, 201)),
                "fold_ratio": float(np.floor(fold * 1e4) / 1e4),    # floored: 0.99999 must not print as 1
                "valid_profile": bool(fold < 1.0)}

    joint = summary(*fit_outline(fr["ring"], starts))
    no_fold = summary(*fit_outline(fr["ring"], starts, valid_only=True))
    des, M, P, T, ties = closest_designation(fr["ring"])
    closest = {"designation": des, **summary(M, P, T), "within_0.001_c_rms": ties}
    return {"mean_line": desc, "fit_mean_line": ml,
            "fit_thickness": {"t": t_lin, "outline_with_fitted_mean_line": summary(ml["m"], ml["p"], t_lin)},
            "fit_outline": joint, "fit_outline_no_fold": no_fold, "closest_valid_designation": closest}


def _r(o, nd=7):
    """Round floats in a nested structure to nd significant digits for the JSON."""
    if isinstance(o, (float, np.floating)):
        return float(f"{float(o):.{nd}g}")
    if isinstance(o, dict):
        return {k: _r(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_r(v, nd) for v in o]
    if isinstance(o, np.ndarray):
        return _r(o.tolist(), nd)
    return o


def _rel(p):
    p = Path(p).resolve()
    return str(p.relative_to(REPO)) if p.is_relative_to(REPO) else str(p)


def fit_section(section_path=SECTION_DEFAULT, out=FIT_OUT_DEFAULT, plot=True):
    """Derive chord line, mean line and thickness of a section and fit NACA 4-digit (m, p, t)."""
    section_path = Path(section_path)
    sec = load_section(section_path)
    d = sec["json"]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    name = section_path.stem
    frames = {le: chord_frame(sec, le) for le in ("B", "A")}
    c = frames["B"]["c"]
    h = 0.5 * sec["wall"] / c
    fits = {le: _fit_one(frames[le], h) for le in ("B", "A")}
    best_le = min(fits, key=lambda le: fits[le]["fit_outline"]["rms_over_c"])
    bf = fits[best_le]
    best = bf["fit_outline"]
    desc = bf["mean_line"]
    lim_turn = float(np.degrees(np.arctan(2 * 0.09 / 0.1) + np.arctan(2 * 0.09 / 0.9)))
    reasons = []
    if desc["max_camber_over_c"] > 0.095:
        reasons.append(f"max camber {desc['max_camber_over_c']:.3f} c, above the 0.095 c that the single "
                       f"camber digit (at most 9 %) can stand for")
    if desc["turning_deg"] >= 180.0:
        reasons.append(f"the mean line turns {desc['turning_deg']:.1f} deg end to end and runs "
                       f"{-desc['x_range_over_c'][0] if best_le == 'B' else desc['x_range_over_c'][1] - 1:.3f} c "
                       f"past one chord end; a mean line y_c(x) turns less than 180 deg, a valid 4-digit "
                       f"one at most {lim_turn:.1f} deg")
    reasons.append(f"the thickness is a constant {sec['wall'] / c:.4f} c wall with square ends; the "
                   f"4-digit thickness is zero at a round leading edge, peaks at x 0.30 and falls to 0.021 t "
                   f"(open) or 0 (closed) at the trailing edge")
    if not best["valid_profile"]:
        reasons.append(f"the unconstrained least-squares profile folds on its concave side "
                       f"(fold ratio {best['fold_ratio']:.2f}), so it is not a valid profile")
    representable = bool(desc["max_camber_over_c"] <= 0.095 and desc["turning_deg"] < 180.0
                         and best["valid_profile"])
    end = {"A": {"outer_xy_m": sec["outer"][0], "inner_xy_m": sec["inner"][0], "mean_line_end_xy_m": sec["mean"][0]},
           "B": {"outer_xy_m": sec["outer"][-1], "inner_xy_m": sec["inner"][-1], "mean_line_end_xy_m": sec["mean"][-1]}}
    vAB = sec["mean"][-1] - sec["mean"][0]
    res = {
        "_what": ("Least-squares NACA 4-digit fit to a measured blade section. Fractions of chord unless "
                  "stated. Generated by cfd/geometry/naca.py --fit; do not edit."),
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "source": {"file": _rel(section_path), "sha256": hashlib.sha256(section_path.read_bytes()).hexdigest(),
                   "section_generated": d.get("generated"), "stl": d.get("source", {}).get("stl"),
                   "stl_sha256": d.get("source", {}).get("stl_sha256")},
        "versions": {"python": platform.python_version(), "numpy": np.__version__},
        "rebuild_check": {**sec.get("csv_check", {}),
                          "note": "distance from the section's outline CSV points to the outline rebuilt here "
                                  "(outer B-spline evaluated with numpy, inner = offset by the wall)"},
        "section": {
            "label": "measured (make_section.py from the STL); the lines below are derived from it",
            "ends": {"A": "outer tip with the lower CAD y (section_v1.json A_lower)",
                     "B": "outer tip with the higher CAD y (B_upper); the tighter bend of the outer surface is near B",
                     **{k: _r(v, 9) for k, v in end.items()}},
            "chord_line": {"definition": "straight line through the two mean-line ends (end-face midpoints); "
                                         "NACA chord: the mean line starts and ends on it",
                           "chord_m": c, "chord_mm": c * 1e3,
                           "direction_deg_from_cad_x_A_to_B": float(np.degrees(np.arctan2(vAB[1], vAB[0])))},
            "mean_line": {"definition": "outer surface offset by half the wall along its inward normal "
                                        "(midway between outer and inner surfaces)",
                          "length_m": desc["length_over_c"] * c},
            "thickness": {"definition": "outer-to-inner distance perpendicular to the mean line",
                          "wall_m": sec["wall"], "t_over_c": sec["wall"] / c, "half_thickness_over_c": h,
                          "distribution": "constant from end to end; square ends (no leading-edge radius)"},
            "outer_surface_inflections": sec["inflections"],
        },
        "family_limits": {"max_camber_digit_9_over_c": 0.09, "position_digits_over_c": [0.1, 0.9],
                          "max_turning_valid_designations_deg": lim_turn,
                          "max_turning_any_y_of_x_mean_line_deg": 180.0},
        "method": {
            "frame": "origin at the leading-edge end's mean-line point, x along the chord, y towards the convex "
                     "(outer) side; both ends tried as the leading edge",
            "fit_mean_line": "4-digit mean line (m, p): least squares of the two-sided distance to the derived "
                             "mean line (Nelder-Mead from the best of a 25 x 24 grid)",
            "fit_thickness": "4-digit t: linear least squares of y_t(x) to the constant half-thickness, x uniform 0-1",
            "fit_outline": "(m, p, t) together: least squares of the two-sided distance between the section outline "
                           "(outer, inner, both end faces) and the profile outline (standard open trailing edge)",
            "fit_outline_no_fold": "as fit_outline, profiles whose concave side folds (fold ratio >= 1) excluded",
            "closest_valid_designation": "same measure over valid designations: m 0-9 %, p 0.1-0.9, t 1-99 %, "
                                         "no fold",
            "rms": "sqrt of the mean squared distance, averaged over the two directions (section points to "
                   "profile, profile points to section); max: the largest of either; both / chord",
            "fold_ratio": "max over x of y_t |kappa|, kappa the mean-line curvature; >= 1: the concave-side "
                          "surface runs backwards (folds) there",
        },
        "orientations": {f"le_at_{le}": {"frame": {"mirrored_vs_cad": frames[le]["mirrored"],
                                                   "origin_xy_m": frames[le]["origin"],
                                                   "x_axis_cad": frames[le]["x_axis"]}, **fits[le]}
                         for le in ("B", "A")},
        "best": {"le_end": best_le, **best,
                 "pseudo_designation": f"m {best['m']:.3f}, p {best['p']:.3f}, t {best['t']:.3f} "
                                       f"(no 4-digit designation: m above 0.095)" if best["m"] > 0.095 else None},
        "representable": representable,
        "reasons": reasons,
        "figure": f"fit_{name}.png" if plot else None,
    }
    res = _r(res)
    (out / f"fit_{name}.json").write_text(json.dumps(res, indent=1) + "\n")
    if plot:
        _plot_fit(out / f"fit_{name}.png", frames[best_le], fits[best_le], best_le, sec, c)
    return res


def _plot_fit(path, fr, fits, le, sec, c):
    plt = _mpl()
    from matplotlib.gridspec import GridSpec
    other = "A" if le == "B" else "B"
    fo, cd = fits["fit_outline"], fits["closest_valid_designation"]
    series = [  # key, colour, short label, long label
        ("fit_outline", BLUE, "least squares" + ("" if fo["valid_profile"] else " (folds)"),
         "least squares" + ("" if fo["valid_profile"] else " (folds: not a valid profile)")),
        ("fit_outline_no_fold", ORANGE, "least squares, no fold", "least squares, folding profiles excluded"),
        ("closest_valid_designation", AQUA, f"NACA {cd['designation']} (closest valid)",
         f"closest valid designation, NACA {cd['designation']}")]
    fig = plt.figure(figsize=(13.0, 7.6))
    gs = GridSpec(2, 2, width_ratios=[1.3, 1.0], hspace=0.42, wspace=0.18, figure=fig)

    ax = fig.add_subplot(gs[:, 0])
    ring = fr["ring"]
    ax.fill(ring[:, 0], ring[:, 1], color=STONE, alpha=0.55, lw=0, zorder=1)
    ax.plot(ring[:, 0], ring[:, 1], color=INK2, lw=0.8, zorder=2,
            label=f"blade v1 section, wall {sec['wall'] * 1e3:.3f} mm (measured)")
    ax.plot(fr["mean"][:, 0], fr["mean"][:, 1], color=INK, lw=0.9, zorder=3, label="blade mean line (derived)")
    ax.plot([0, 1], [0, 0], color=INK2, lw=0.7, zorder=3, label=f"chord line, {c * 1e3:.2f} mm (derived)")
    for key, col, _, lab in series:
        s = fits[key]
        rr = naca4_ring(s["m"], s["p"], s["t"], 401)
        ax.plot(rr[:, 0], rr[:, 1], color=col, lw=1.3, zorder=4,
                label=f"{lab}: m {s['m']:.3f}, p {s['p']:.3f}, t {s['t']:.3f}; RMS {100 * s['rms_over_c']:.2f} % c")
    dm = fits["mean_line"]
    ax.plot(dm["x_at_max_camber_over_c"], dm["max_camber_over_c"], "o", ms=4, color=INK, zorder=5)
    ax.annotate(f"blade max camber {dm['max_camber_over_c']:.3f} c\nat x {dm['x_at_max_camber_over_c']:.3f} c",
                (dm["x_at_max_camber_over_c"], dm["max_camber_over_c"]), textcoords="offset points",
                xytext=(10, 12), fontsize=7.5, color=INK2)
    ax.annotate(f"end {le}: x = 0", (0, 0), textcoords="offset points", xytext=(-10, -22), ha="right",
                fontsize=8, color=INK2)
    ax.annotate(f"end {other}: x = 1", (1, 0), textcoords="offset points", xytext=(6, -16), ha="left",
                fontsize=8, color=INK2)
    if not fo["valid_profile"]:
        xf = fo["p"]
        yf = float(mean_line(np.array([xf]), Naca("fit", 4, fo["t"], m=fo["m"], p=fo["p"]))[0][0]) \
            - float(half_thickness(xf, fo["t"]))
        ax.annotate("fold", (xf, yf), textcoords="offset points", xytext=(22, -26), fontsize=7.5, color=INK2,
                    arrowprops={"arrowstyle": "-", "color": INK2, "lw": 0.6})
    ax.set_aspect("equal")
    ax.set_xlim(-0.2, 1.15)
    ax.set_ylim(-0.25, 0.62)
    ax.set_xlabel(f"x / c  (chord frame, leading edge at end {le})")
    ax.set_ylabel("y / c  (towards the convex side)")
    ax.set_title("(a) Blade v1 section against NACA 4-digit fits", loc="left", fontsize=10, color=INK)
    ax.legend(loc="upper center", fontsize=7.4, bbox_to_anchor=(0.5, -0.12))

    b = fig.add_subplot(gs[0, 1])
    h = 0.5 * sec["wall"] / c
    xr = dm["x_range_over_c"]
    b.plot(xr, [100 * h, 100 * h], color=STONE, lw=3.0, solid_capstyle="butt",
           label=f"blade: constant {100 * h:.2f} % c (measured wall)")
    x = np.linspace(0, 1, 801)
    for key, col, short, _ in series:
        b.plot(x, 100 * half_thickness(x, fits[key]["t"]), color=col, lw=1.3,
               label=f"{short}: t {fits[key]['t']:.3f}")
    top = 2.6 * max(100 * h, 50 * max(fits[k]["t"] for k in ("fit_outline", "fit_outline_no_fold")))
    if 50 * cd["t"] > top:
        b.text(0.30, top * 0.97, f"NACA {cd['designation']} peaks at {50 * cd['t']:.1f} % c, off scale",
               ha="left", va="top", fontsize=7.2, color=INK2)
    b.set_xlim(-0.1, 1.05)
    b.set_ylim(0, top)
    b.set_xlabel("x / c")
    b.set_ylabel("half-thickness, % c")
    b.set_title("(b) Thickness: constant wall against the 4-digit distribution", loc="left", fontsize=10, color=INK)
    b.legend(loc="upper right", fontsize=7.2, bbox_to_anchor=(1.0, 0.86))

    e = fig.add_subplot(gs[1, 1])
    P = _resample(ring, 2000)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = s / s[-1]
    peak = 0.0
    for key, col, short, _ in series:
        rr = naca4_ring(fits[key]["m"], fits[key]["p"], fits[key]["t"], 401)
        dd = 100 * dist_to_polyline(rr, P)
        peak = max(peak, dd.max())
        e.plot(s, dd, color=col, lw=1.1, label=short)
    L = [np.linalg.norm(np.diff(fr["outer"], axis=0), axis=1).sum(), np.linalg.norm(fr["outer"][-1] - fr["inner"][-1]),
         np.linalg.norm(np.diff(fr["inner"], axis=0), axis=1).sum()]
    cum = np.cumsum(L) / (sum(L) + np.linalg.norm(fr["inner"][0] - fr["outer"][0]))
    for v in cum:
        e.axvline(v, color=INK2, lw=0.6)
    e.set_xlim(0, 1)
    e.set_ylim(0, 1.25 * peak)
    for xm, txt in ((cum[0] / 2, f"outer (convex) surface, end {le} to {other}"),
                    ((cum[1] + cum[2]) / 2, f"inner (concave) surface, {other} to {le}")):
        e.text(xm, 1.22 * peak, txt, ha="center", va="top", fontsize=7.2, color=INK2)
    e.set_xlabel("position along the section outline (fraction of its perimeter)")
    e.set_ylabel("distance to profile, % c")
    e.set_title("(c) Distance from the section outline to each profile", loc="left", fontsize=10, color=INK)
    e.legend(loc="upper center", fontsize=7.2, ncol=3, bbox_to_anchor=(0.5, -0.2))
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------------------- CLI
def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("designation", nargs="?", help="NACA 4-digit (e.g. 0012, 4412) or 5-digit (e.g. 23012, 23112)")
    ap.add_argument("--chord", type=float, default=100.0, help="chord, mm (default 100)")
    ap.add_argument("--n", type=int, default=121,
                    help="points per surface including leading and trailing edge, cosine spaced (default 121)")
    te = ap.add_mutually_exclusive_group()
    te.add_argument("--closed-te", dest="closed_te", action="store_true",
                    help="closed trailing edge (a4 = -0.1036)")
    te.add_argument("--open-te", dest="closed_te", action="store_false",
                    help="standard open trailing edge, 0.021 t thick (a4 = -0.1015; the default)")
    ap.add_argument("--angle", type=float, default=0.0,
                    help="rotation, deg, counter-clockwise (+X towards +Y) about the pivot; nose-up pitch is negative")
    ap.add_argument("--pivot", type=float, default=0.0,
                    help="rotation centre on the chord line, x/c (default 0, the leading edge)")
    ap.add_argument("--offset", type=float, nargs="+", default=[0.0, 0.0, 0.0], metavar="MM",
                    help="X Y [Z] added after scaling and rotation, mm (Z sets the sketch plane)")
    ap.add_argument("--plot", action="store_true", help="also write a PNG of the profile")
    ap.add_argument("--out", help="output folder (default: the current folder; cfd/geometry/naca_out for --fit)")
    ap.add_argument("--fit", nargs="?", const=str(SECTION_DEFAULT), metavar="SECTION_JSON",
                    help="fit NACA 4-digit parameters to a section written by make_section.py "
                         "(default cfd/geometry/section_v1.json)")
    return ap


def _show(p):
    p = Path(p).resolve()
    try:
        return str(p.relative_to(Path.cwd()))
    except ValueError:
        return str(p)


def main(argv=None):
    ap = build_parser()
    a = ap.parse_args(argv)
    if a.fit:
        r = fit_section(a.fit, Path(a.out) if a.out else FIT_OUT_DEFAULT)
        b, sec = r["best"], r["section"]
        o = r["orientations"][f"le_at_{b['le_end']}"]
        print(f"section {r['source']['file']}: chord (mean-line ends) {sec['chord_line']['chord_mm']:.3f} mm, "
              f"wall {sec['thickness']['wall_m'] * 1e3:.4f} mm = {sec['thickness']['t_over_c']:.4f} c")
        ml = o["mean_line"]
        print(f"mean line (leading edge at end {b['le_end']}): max camber {ml['max_camber_over_c']:.4f} c at x "
              f"{ml['x_at_max_camber_over_c']:.4f}; turning {ml['turning_deg']:.2f} deg; x from "
              f"{ml['x_range_over_c'][0]:.4f} to {ml['x_range_over_c'][1]:.4f}")
        print(f"best fit: m {b['m']:.4f}, p {b['p']:.4f}, t {b['t']:.4f}; RMS {100 * b['rms_over_c']:.2f} % c, max "
              f"{100 * b['max_over_c']:.2f} % c; fold ratio {b['fold_ratio']:.2f}")
        nf, cd = o["fit_outline_no_fold"], o["closest_valid_designation"]
        print(f"no-fold fit: m {nf['m']:.4f}, p {nf['p']:.4f}, t {nf['t']:.4f}; RMS {100 * nf['rms_over_c']:.2f} % c")
        print(f"closest valid designation: NACA {cd['designation']}, RMS {100 * cd['rms_over_c']:.2f} % c")
        print(f"representable as a 4-digit profile: {'yes' if r['representable'] else 'no'}")
        for why in r["reasons"]:
            print(f"  - {why}")
        out = Path(a.out) if a.out else FIT_OUT_DEFAULT
        print(f"wrote {_show(out / ('fit_' + Path(a.fit).stem + '.json'))}"
              + (f", {_show(out / r['figure'])}" if r["figure"] else ""))
        if not a.designation:
            return 0
    if not a.designation:
        ap.error("give a designation (e.g. 4412) or --fit")
    if len(a.offset) not in (2, 3):
        ap.error("--offset takes X Y or X Y Z")
    try:
        g = generate(a.designation, a.chord, a.n, a.closed_te, a.angle, a.pivot, a.offset,
                     a.out or ".", a.plot)
    except ValueError as err:
        ap.error(str(err))
    pr, spec = g["properties"], g["spec"]
    te = "closed" if a.closed_te else "open"
    print(spec.describe())
    print(f"  chord {a.chord:g} mm, {a.n} points per surface (cosine), {te} trailing edge, angle {a.angle:g} deg "
          f"about x/c {a.pivot:g}, offset {tuple((list(a.offset) + [0.0])[:3])} mm")
    camber = (f"max camber {pr['max_camber']:.3f} mm at x/c {pr['x_max_camber']:.3f}"
              if pr["x_max_camber"] is not None else "no camber")
    print(f"  max thickness {pr['max_thickness']:.3f} mm at x/c {pr['x_max_thickness']:.3f}; {camber}; "
          f"leading-edge radius {pr['le_radius']:.3f} mm; trailing edge {pr['te_thickness']:.3f} mm thick")
    folded = pr["fold_ratio"] >= 1.0
    if folded:
        print(f"  WARNING: the surface on the concave side of the mean line folds (fold ratio "
              f"{pr['fold_ratio']:.2f}); not a valid profile. The files are written for inspection only; "
              f"do not print from them (exit status 3)")
    print(f"  wrote {_show(g['paths']['solidworks'])} ({g['n_solidworks']} points, closed loop)")
    for k in ("selig", "csv", "png"):
        if k in g["paths"]:
            print(f"        {_show(g['paths'][k])}")
    return 3 if folded else 0


if __name__ == "__main__":
    sys.exit(main())
