# Analysis of 6 Dec 2026: the B2 runs

B2 was submitted on 6 Dec 2026 under the rules set before B1 (`reports/cfd_verification_2026-12`, Table 1):
texture runs on the 20 µm wall (B1's T2a), the rough-wall Ks sweep, the rotor's per-blade wall data and the
static rotor; the rotor Ks sweep was dropped because the rotor gain is mesh-dependent
(`../2026-11-15/out/b1_rotor_pairs.csv`). A smaller-step check of the smooth section ran with it (maxCo 0.3125 at
α 90 and 180, and 0.625 at α 90; `cfd/section2d/queues/priority8_smallstep.txt`).

```
nice -n 10 python3 cfd/analysis/2026-12-06/src/b2_effects.py    # seconds; after cfd/hpc/pull_results.py
for c in cfd/rotor2d/runs/*_surf; do python3 cfd/post/rotor_surface.py "$c"; done   # the four surface runs
nice -n 10 python3 cfd/analysis/2026-12-06/src/b2_rotor_surface.py                  # J3, then the report
```

After the α-270 continuation (`stage2/runs/_cont_a270_tex0_n10`) is pulled, read its force record and solver
log (first pressure-solve residual per step) before rerunning the report.
`cfd/analysis/2026-12-06/src/b2_effects.py` takes its last 300 c/U as the reference only if that record is healthy
and settled (Definitions); otherwise the report prints a dash, not "pending", in the α-270 cells.

| Script | Reads (read only) | Writes |
|---|---|---|
| `b2_effects.py` | `cfd/stage2/results/stage2_polars.csv`, `cfd/section2d/results/section_polars.csv`, `cfd/rotor2d/results/rotor_static.csv` | `out/b2_wf_sweep.csv`, `out/b2_tex_levels.csv`, `out/b2_ks_equivalent.csv`, `out/b2_timestep.csv`, `out/b2_static_rotor.csv`, `out/b2_check.csv` |
| `b2_rotor_surface.py` | `cfd/rotor2d/runs/<case>/surface_phase.csv` of the four surface runs (`priorityG_mechanisms.txt`, surf=1; made by `cfd/post/rotor_surface.py`) | `out/b2_rotor_surface.csv` (azimuth bin: leading tip, face-mean Cp with 2u, reversed-flow fraction of each long face), `out/b2_rotor_surface_sectors.csv` (Ks 0, Ks 400 and the change by sector), `fig/b2_rotor_surface.png/.pdf` |

It runs on whatever rows exist, so it can be run while B2 is still going; the report prints "pending" for
anything missing.

## Definitions
- **Changes** are relative to the smooth case of the same family, angle and time step: rough wall against
  Ks 0, texture against t 0 with seed 1 on the same wall spacing.
- **Equivalent Ks** is the Ks at which the rough wall function's drag change equals the resolved texture's,
  at the same angle (linear interpolation in Ks; beyond the largest Ks run, a flagged linear extrapolation of
  the last segment). The two families have different smooth drag levels (wall function against wall
  resolved), so only relative changes are matched. Both are models; neither is a measurement.
- **Time step**: observed order, Richardson estimate and GCI (Celik et al. 2008, Fs 1.25) over the three
  smallest steps when they halve and change monotonically; otherwise the note says why not.
- **Drag-record health** (`Cd_jump_ratio` in `b2_timestep.csv`, `ref_jump_ratio` in `b2_tex_levels.csv`): the
  median change of Cd between successive samples (0.02 c/U apart) over the averaging window, divided by its
  r.m.s., from the run's `postProcessing/forceCoeffs1` (run folders are git-ignored: blank on a machine without
  them). About 0.95 for white noise, 2π/N for a sinusoid sampled N times a period, and insensitive to a few
  isolated spikes. A smooth reference counts as settled only if it is also healthy (ratio < 0.5, or Cd_std < 1 %
  of Cd).
- **Static rotor**: the mean over θ 0–105° at 15° is one blade-passage period (three blades), the
  quasi-steady mean. θ is in the turning runs' sense: the static files ran clockwise, so with three blades
  θ = (−θ_file) mod 120 (`theta_deg`; the file value is in `theta_deg_file`).
- **Reversed-flow fraction** (J3): the share of a long face's length where the wall shear has the sign
  opposite to flow from the leading tip (the tip nearer the stagnation point, from the largest Cp). It
  summarises separation through the turn; it is not a separation point. Tested on the 15 Nov smoke run
  (`runs/_smoke_surf_A_coarse_lam0.10_Ks0`, one revolution, blade 1: `--blade 1 --case ...`).

## Checks (`out/b2_check.csv`)
- The rough-wall drag changes at α 90 and 180, Ks 50–400, reproduce `../2026-10-15/out/roughness_wf_effects.csv`.
- The B1 texture changes quoted in the report (T2a +5.9 %, edge-on +48.7 %) are reproduced.

## Results (8 Dec 2026; all B2 runs except the α-270 smooth reference)
- **Rough wall at and below the scanned heights.** At Ks 25 µm (about 3 Ra of FS 0.10) and 38 µm (k of Plain, FS 0.05 and
  0.10) the drag changes by +0.002 and +0.23 % edge-on and +0.06 and +0.09 % at α 180 (`b2_wf_sweep.csv`); at
  90 µm (within FS 0.20's 84–97 µm), +3.7 and +0.6 %. At α 270, Ks 400 gives +10.4 % against +45.4 % at α 90.
- **Texture on the 20 µm wall** (`b2_tex_levels.csv`). At α 90, the smooth blade and t 0.025 mm shed
  vortices (Cd_std 0.057, 0.052); from t 0.05 mm the flow is nearly steady (Cd_std ≤ 0.0004) with +44.8 to
  +93.9 % drag (seeds 2–3 at t 0.20: +97.1, +75.4 %). On the 40 µm wall t 0.20 kept shedding (+48.7 %), so
  the result depends on the wall spacing. At α 180 the drag rises +5.9 %, and neither run sheds: the smooth
  run's Cd_std of 0.34 comes from force spikes in a start-up transient (50–70 c/U, inside the averaging
  window; Cd_std 0.004 after 70 c/U, where the rise is +6.0 %; checked 9 Dec from postProcessing/forceCoeffs1).
  At α 270 every textured run is nearly steady (Cd_std ≤ 0.0004, t 0.025 mm included), but the smooth
  reference's drag is noise at the sampling interval: Cd_std 0.13 on a mean of 0.21, jump ratio 0.88, lag-1
  autocorrelation 0.18, and its first pressure solve starts above 0.1 in every step from 25 to 150 c/U (median
  0.72, against 0.002 for the α-90 reference; checked 9 Dec from forceCoeffs1 and log.pimpleFoam). Its
  `ref_cycles` of 1.0 is an artifact of the Strouhal fit, which extrapolated below the two-cycle floor of a
  spectrum still rising there (St_peak_frac 0.015; `cfd/post/section_summary.py` gives no frequency for such a
  spectrum since 9 Dec). Its rows are flagged and its equivalent Ks withheld until the continuation
  `stage2/runs/_cont_a270_tex0_n10` (to 450 c/U, Unity job 2859621) is pulled; `b2_effects.py` then uses its
  last 300 c/U as the reference if that record is healthy and settled (`cont270_reference`).
- **Equivalent Ks** (`b2_ks_equivalent.csv`). t 0.20 mm at α 180: 426 µm on the 20 µm wall (extrapolated
  just beyond 400 µm) but 878 µm on the 40 µm wall, so the match moves with the wall spacing and does not test
  Flack–Schultz 2010 (422 µm for the nominal texture). At α 90, t 0.10 and 0.20 mm exceed the Ks-400 change;
  linear extrapolation (564, 743 µm) passes y_P = 440 µm, where the wall function does not apply on this
  mesh. t 0.025 mm at α 90 (−1.7 %) matches no Ks. No single Ks represents the texture at every angle.
- **Smaller step** (`b2_timestep.csv`). Edge-on Cd 0.235, 0.211, 0.209 at maxCo 1.25, 0.625, 0.3125 (−1.0 %
  for the last halving); Cd(180) 0.903 and 0.930 at maxCo 0.625 and 0.3125 (+2.9 %, oscillatory over the
  three smallest steps). Both α-180 records jump between samples (jump ratio 1.17, 0.88; lag-1 −0.34, 0.08;
  the first pressure solve starts above 0.1 in 100 and 91 % of steps from 25 c/U, median 0.23 and 0.14, against
  0.0007 at maxCo 1.25), so the health of those two runs is unverified; the α-90 records are smooth (0.07–0.08).
- **Static rotor** (`b2_static_rotor.csv`, CCW sense). Mean starting torque +0.0134 ± 0.0051 in C_Q (+23 %);
  by rotor position it rises at θ 60–105° and falls at 0, 30 and 45° (15°: within 2u).
- **Turning blade** (`b2_rotor_surface*.csv`, `fig/b2_rotor_surface.*`). In the advancing sector at λ 0.10,
  Ks 400 raises the convex-face Cp by 0.063 and lowers the concave-face Cp by 0.075 (each resolved in 5 of 6
  bins); the convex reversed-flow share changes by +3 points from 21 %.

An earlier note here (6 Dec) read the t 0.20 mm match as 424 µm edge-on; that used the 40 µm wall and is
superseded by the 20 µm result above.
