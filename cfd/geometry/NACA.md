# NACA profiles: generator and blade v1 fit

`cfd/geometry/naca.py` writes NACA 4- and 5-digit profiles as point files for SolidWorks, XFOIL and
CFD, and fits a NACA 4-digit profile to a measured blade section. Python 3 with numpy; matplotlib
only for the plots.

**Status, 6 Dec 2026: the profile choice is open.** Standard NACA profiles were proposed at the group
meeting of 4 Nov 2026 (R. Cassin; recorded in the 5 Nov update to the professors, not in this repo). No
designations have been chosen. Once one is, the files can be made the same day.

## Generate a profile

```bash
python3 cfd/geometry/naca.py 4412 --chord 100 --n 121 --closed-te --out <dir>
python3 cfd/geometry/naca.py 23012 --chord 48 --angle -10 --pivot 0.25 --offset 0 5 --plot --out <dir>
```

| Option | Meaning | Default |
|---|---|---|
| designation | 4-digit MPXX (0012, 4412) or 5-digit LPQXX (23012; reflex 23112) | required |
| `--chord` | chord, mm | 100 |
| `--n` | points per surface, leading and trailing edge included, cosine spacing | 121 |
| `--open-te`, `--closed-te` | trailing edge open, 0.021 t thick (a4 = -0.1015, the standard definition), or closed (a4 = -0.1036) | open |
| `--angle` | rotation, degrees, counter-clockwise (+X towards +Y) about the pivot; nose-up pitch is negative | 0 |
| `--pivot` | rotation centre on the chord line, x/c | 0, the leading edge |
| `--offset X Y [Z]` | added after scaling and rotation, mm; Z sets the sketch plane | 0 0 0 |
| `--plot` | also write a PNG of the placed profile | off |
| `--out` | output folder | current folder |

Designations:

- **4-digit MPXX:** max camber m = M/100 at p = P/10, thickness t = XX/100. Symmetric sections are 00XX.
- **5-digit LPQXX:** design lift coefficient 0.15 L, max camber at p = P/20, Q = 0 standard or 1 reflex, t = XX/100. Mean lines 210–250 and 221–251. The constants are for L = 2; other L scale the mean line by L/2.

Other series (6-series, modified 4-digit such as 0012-34) are refused.

The tool prints max thickness, camber, leading-edge radius and trailing-edge thickness. It warns
when the surface on the concave side of the mean line folds back: thickness larger than the mean
line's radius of curvature, fold ratio max(y_t·|κ|) ≥ 1. Example: NACA 9140, for which
`python3 cfd/geometry/naca.py 9140` reports a fold ratio of 2.81.

## Files

For `4412 --chord 100 --n 121 --closed-te`:

| File | Content |
|---|---|
| `naca4412_c100mm_n121_closedte_solidworks.txt` | X, Y, Z in mm, tab separated, Windows line ends, no header |
| `naca4412_n121_closedte.dat` | Selig format for XFOIL: a name line, then x/c and y/c (unit chord, not rotated or moved) |
| `naca4412_c100mm_n121_closedte.csv` | `i,surface,x_station,x_over_c,y_over_c,x_mm,y_mm,z_mm`; surface is upper, le or lower; x_station is the mean-line station |
| `naca4412_c100mm_n121_closedte.png` | with `--plot` only |

Angle, pivot and offset, when set, are added to the SolidWorks and CSV file names.

**Point order** is the same in all three files. It is one counter-clockwise loop:

1. the trailing edge;
2. the upper surface;
3. the leading edge, listed once;
4. the lower surface;
5. back to the trailing edge.

That is 2n − 1 points.

The SolidWorks file must close:

- **Closed trailing edge:** its last point already equals its first.
- **Open trailing edge:** the first point is repeated at the end (2n points).

No other point repeats. The tool refuses to write the SolidWorks file if two consecutive points
coincide at its printed precision (1e-6 mm). It reads each file back and compares it with the
computed points (to 1e-6).

**SolidWorks** (Curve Through XYZ Points):

1. Set the part to MMGS. The file carries no units.
2. Insert > Curve > Curve Through XYZ Points > Browse, file type .txt.
3. Check the first row (no angle, no offset). Closed trailing edge: X = chord, Y = 0. Open trailing
   edge (the default): the upper trailing-edge corner, X about chord and Y about 0.0105 t × chord
   (0.125 mm for 4412 at 100 mm). A value 1000 times too large or too small means a unit error.
4. The curve lies in the plane Z = offset; Z = 0 is the Front Plane. Sketch on that plane, Convert
   Entities, extrude.
5. Check the trailing edge. A closed edge should be a sharp point. On an open edge the last span is
   the 0.021 t base; if SolidWorks rounds it into the curve, delete the file's last line and close
   the sketch with a straight line.

**XFOIL:** `LOAD naca4412_n121_closedte.dat`, then `PANE` to repanel.

**Printing (inferred):** the open trailing edge is 0.021 t c thick, 0.25 mm for 0012 at c = 100 mm.
The closed one is 0. Both are narrower than a 0.4 mm nozzle's line, so check the slicer preview at
the trailing edge.

## Equations

All in fractions of chord, with x from the leading edge (Abbott and von Doenhoff 1959; NACA Report
824).

- Half-thickness: y_t = 5t (0.2969 √x − 0.1260 x − 0.3516 x² + 0.2843 x³ + a4 x⁴).
  - a4 = −0.1015: open trailing edge.
  - a4 = −0.1036: closed trailing edge (the coefficients sum to zero).
  - Leading-edge radius: 1.1019 t².
- 4-digit mean line:
  - y_c = m/p² (2px − x²) for x < p;
  - y_c = m/(1−p)² ((1 − 2p) + 2px − x²) for x ≥ p.
- 5-digit standard mean line:
  - y_c = k1/6 (x³ − 3r x² + r²(3 − r) x) for x < r;
  - y_c = k1 r³/6 (1 − x) for x ≥ r.
- 5-digit reflex mean line, with k21 = k2/k1:
  - y_c = k1/6 ((x − r)³ − k21 (1 − r)³ x − r³ x + r³) for x < r;
  - y_c = k1/6 (k21 (x − r)³ − k21 (1 − r)³ x − r³ x + r³) for x ≥ r.
- Surfaces, with thickness applied perpendicular to the mean line and θ = atan(dy_c/dx):
  - upper: x − y_t sin θ, y_c + y_t cos θ;
  - lower: x + y_t sin θ, y_c − y_t cos θ.

The 5-digit constants are for design lift coefficient 0.3 (NACA Report 824; NASA TM-4741):

| Mean line | p | r | k1 | k2/k1 |
|---|---|---|---|---|
| 210 | 0.05 | 0.0580 | 361.400 | standard |
| 220 | 0.10 | 0.1260 | 51.640 | standard |
| 230 | 0.15 | 0.2025 | 15.957 | standard |
| 240 | 0.20 | 0.2900 | 6.643 | standard |
| 250 | 0.25 | 0.3910 | 3.230 | standard |
| 221 | 0.10 | 0.1300 | 51.990 | 0.000764 |
| 231 | 0.15 | 0.2170 | 15.793 | 0.00677 |
| 241 | 0.20 | 0.3180 | 6.520 | 0.0303 |
| 251 | 0.25 | 0.4410 | 3.191 | 0.1355 |

`cfd/geometry/test_naca.py` checks each row against what defines it:

- the maximum of the mean line is at p;
- the thin-aerofoil design lift coefficient is within 0.01 of 0.3;
- the reflex lines have |C_m,c/4| < 0.0015, and the standard lines are below −0.003.

## Fit to blade v1

```bash
python3 cfd/geometry/naca.py --fit cfd/geometry/section_v1.json --out cfd/geometry/naca_out
```

This takes about 20 s. It writes `cfd/geometry/naca_out/fit_section_v1.json`, the source of every
number below, and `cfd/geometry/naca_out/fit_section_v1.png`.

**Input (measured).** The v1 section from `blades/v1.stl`, as stored in
`cfd/geometry/section_v1.json`: an outer B-spline and a constant wall of 1.8542 mm. Rebuilt with
numpy, it passes within 6.4e-10 m of all 49 points of `cfd/geometry/section_v1.csv`.

Ends: end A is the outer tip with the lower CAD y. End B is the other tip, nearer the tighter bend.

**Derived from the section:**

| Quantity | Value |
|---|---|
| Chord line | through the mean-line ends (end-face midpoints); chord 44.61 mm. Other definitions of the same section: 46.16 mm outer tip to tip (`section_v1.json`) and 48.0 mm, the CAD bounding-box extent quoted as chord_mm in `blades/v1.json`; camber and turning are relative to this chord, so they differ from `blades/v1.json` (42 %, 183°) |
| Mean line | midway between the surfaces; 68.54 mm long |
| Max camber | 0.442 c, at 0.258 c from end B (0.742 c from end A) |
| Mean-line angle to the chord | 128.9° at end B, −61.5° at end A; turning 190.4° |
| Overhang | the mean line runs 0.058 c past end B; 11.5 % of its length lies outside 0 ≤ x ≤ c |
| Thickness | constant 4.16 % c (the wall), perpendicular to the mean line; square ends, no nose radius |

**Fits (modelled).** Each fit is least squares of the distance between the section outline and the
profile outline. Points are spaced evenly along each outline and measured in both directions; RMS
and max are in % chord. With the leading edge at end B (the frame is then a rotation of the CAD frame,
not a mirror), the unconstrained fit has the lower RMS (2.73 against 2.85 % c) and the closer valid
designation (NACA 9357 at 14.0 against NACA 9850 at 17.6 % c). With folding profiles excluded, end A is
slightly better (2.85 against 2.89 % c, at t 0.036).

| Fit, leading edge at end B | m | p | t | RMS | Max | Valid profile |
|---|---|---|---|---|---|---|
| Mean line only, then t to the wall | 0.468 | 0.074 | 0.052 | 2.74 | 8.4 | no, folds |
| m, p, t together | 0.469 | 0.069 | 0.050 | 2.73 | 8.4 | no, folds (ratio 3.4) |
| m, p, t, folding profiles excluded | 0.465 | 0.084 | 0.021 | 2.89 | 9.2 | at the fold limit |
| Closest valid designation, NACA 9357 | 0.090 | 0.300 | 0.570 | 14.0 | 48.6 | yes |

With the leading edge at end A, the best fit is m 0.461, p 0.954, t 0.036 at RMS 2.85 % c; it also
folds, marginally (fold ratio 1.004). The closest valid designation there is NACA 9850, at 17.6 % c.

On the 44.61 mm chord, the best fit's RMS of 2.73 % c is 1.22 mm and its max of 8.4 % c is 3.74 mm.

**Result: the v1 section is not a NACA 4-digit profile.** The fitted numbers are m 0.469, p 0.069,
t 0.050. No designation corresponds to them, for five reasons:

1. The camber of 0.442 c is above the 0.095 c that the single camber digit can stand for. That digit
   is at most 9 %.
2. The mean line turns 190.4°. Any mean line y_c(x) turns less than 180°, and a valid 4-digit one at
   most 72.3° (m 0.09 with p 0.1 or 0.9). The blade's mean line runs past its own chord end, which
   no y_c(x) can do.
3. The thickness is a constant wall with square ends. The 4-digit thickness is zero at a round
   leading edge, peaks at 0.30 c and thins to the trailing edge.
4. The best continuous fit folds on its concave side, so it is not a valid profile. With the
   leading edge at end B, excluding folds cuts t to 0.021 (the blade's wall is 4.16 % c) and leaves
   the profile at the fold limit.
5. Valid designations do far worse. The closest, NACA 9357, is 57 % thick, at RMS 14.0 % c. It spans
   the cup instead of following it (figure, panel a).

**Limits of the fit:**

- The chord is fixed at the mean-line ends. A profile placed on another chord line could sit
  closer; this was not tried.
- Every part of the outline counts equally, including the two 1.85 mm end faces.
- Only the 4-digit family was fitted.
- The fit compares shapes, not aerodynamics. v1 is a thin curved plate with square edges
  (`blades/v1.json`).

**What this means for the choice (inferred).** NACA sections would be new blades, not a
re-description of v1. Results with them would not carry over to v1 by shape alone.

## Tests

```bash
python3 -m pytest cfd/geometry/test_naca.py -q
python3 cfd/geometry/test_naca.py            # without pytest
```

There are 17 tests, taking about 10 s. They check:

- **Equations:**
  - 0012 half-thickness 0.06 c at 0.30 c;
  - 4412 camber 0.04 c at 0.40 c;
  - 23012 camber maximum at 0.15 c;
  - the 5-digit constants (above);
  - NACA 2412 thin-aerofoil zero-lift angle −2.077° and C_m,c/4 −0.053.
- **Trailing edge:** a closed trailing edge gives identical upper and lower points; an open one is
  0.021 t thick.
- **Files:**
  - loop order;
  - the only repeated point;
  - the three file formats read back;
  - placement;
  - errors for bad designations.
- **Fit:**
  - the section rebuild against section_v1.csv and section_v1.json;
  - recovery of known (m, p, t) from synthetic NACA shapes;
  - this document quotes the numbers in `cfd/geometry/naca_out/fit_section_v1.json`.

## References

- Abbott, I. H. and von Doenhoff, A. E. (1959). *Theory of Wing Sections*. Dover.
- Abbott, I. H., von Doenhoff, A. E. and Stivers, L. S. (1945). *Summary of Airfoil Data*. NACA
  Report 824.
- Ladson, C. L., Brooks, C. W., Hill, A. S. and Sproles, D. W. (1996). *Computer Program to Obtain
  Ordinates for NACA Airfoils*. NASA TM-4741.
- Anderson, J. D. *Fundamentals of Aerodynamics*. Thin-aerofoil theory; NACA 2412 worked example
  (zero-lift angle and quarter-chord moment).
