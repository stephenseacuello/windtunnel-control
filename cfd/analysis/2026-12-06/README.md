# Analysis of 6 Dec 2026: the B2 runs

B2 was submitted on 6 Dec 2026 under the rules set before B1 (`reports/cfd_verification_2026-12`, Table 2):
texture runs on the 20 µm wall (B1's T2a), the rough-wall Ks sweep, the rotor's per-blade wall data and the
static rotor; the rotor Ks sweep was dropped because the rotor gain is mesh-dependent
(`../2026-11-15/out/b1_rotor_pairs.csv`). A smaller-step check of the smooth section (maxCo 0.3125) runs with it.

```
nice -n 10 python3 cfd/analysis/2026-12-06/src/b2_effects.py    # seconds; after cfd/hpc/pull_results.py
for c in cfd/rotor2d/runs/*_surf; do python3 cfd/post/rotor_surface.py "$c"; done   # the four surface runs
nice -n 10 python3 cfd/analysis/2026-12-06/src/b2_rotor_surface.py                  # J3, then the report
```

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
- **Static rotor**: the mean over θ 0–105° at 15° is one blade-passage period (three blades), the
  quasi-steady mean.
- **Reversed-flow fraction** (J3): the share of a long face's length where the wall shear has the sign
  opposite to flow from the leading tip (the tip nearer the stagnation point, from the largest Cp). It
  summarises separation through the turn; it is not a separation point. Tested on the 15 Nov smoke run
  (`runs/_smoke_surf_A_coarse_lam0.10_Ks0`, one revolution, blade 1: `--blade 1 --case ...`).

## Checks (`out/b2_check.csv`)
- The rough-wall drag changes at α 90 and 180, Ks 50–400, reproduce `../2026-10-15/out/roughness_wf_effects.csv`.
- The B1 texture changes quoted in the report (T2a +5.9 %, edge-on +48.7 %) are reproduced.

## Results (8 Dec 2026; all B2 runs except the α-270 smooth reference)
- **Rough wall at the scanned heights.** At Ks 25 and 38 µm the drag changes by +0.002 and +0.23 % edge-on
  and +0.06 and +0.09 % at α 180 (`b2_wf_sweep.csv`); at 90 µm, +3.7 and +0.6 %. At α 270, Ks 400 gives
  +10.4 % against +45.4 % at α 90.
- **Texture on the 20 µm wall** (`b2_tex_levels.csv`). Edge-on, the smooth blade and t 0.025 mm shed
  vortices (Cd_std 0.057, 0.052); from t 0.05 mm the flow is nearly steady (Cd_std ≤ 0.0004) with +44.8 to
  +93.9 % drag (seeds 2–3 at t 0.20: +97.1, +75.4 %). On the 40 µm wall t 0.20 kept shedding (+48.7 %), so
  the result depends on the wall spacing. At α 180 the texture nearly stops the shedding (Cd_std 0.34 to
  0.002), +5.9 % drag. At α 270 the smooth reference holds one slow cycle (ref_cycles 1.0): its rows are
  flagged and its equivalent Ks withheld until the continuation `stage2/runs/_cont_a270_tex0_n10`
  (to 450 c/U, Unity job 2859621) is pulled; `b2_effects.py` then uses its last 300 c/U as the reference
  (`cont270_reference`).
- **Equivalent Ks** (`b2_ks_equivalent.csv`). t 0.20 mm: 426 µm at α 180 (extrapolated just beyond 400 µm;
  Flack–Schultz 2010 gives 422 µm for the nominal texture) but 743 µm edge-on (extrapolated); t 0.025 mm
  edge-on (−1.7 %) matches no Ks. No single Ks represents the texture at every angle.
- **Smaller step** (`b2_timestep.csv`). Edge-on Cd 0.235, 0.211, 0.209 at maxCo 1.25, 0.625, 0.3125 (−1.0 %
  for the last halving); Cd(180) 0.903 and 0.930 at maxCo 0.625 and 0.3125 (+2.9 %, oscillatory over the
  three smallest steps).
- **Static rotor** (`b2_static_rotor.csv`, CCW sense). Mean starting torque +0.0134 ± 0.0051 in C_Q (+23 %).
- **Turning blade** (`b2_rotor_surface*.csv`, `fig/b2_rotor_surface.*`). In the advancing sector at λ 0.10,
  Ks 400 raises the convex-face Cp by 0.063 and lowers the concave-face Cp by 0.075 (each resolved in 5 of 6
  bins); the convex reversed-flow share changes by +3 points from 21 %.

An earlier note here (6 Dec) read the t 0.20 mm match as 424 µm edge-on; that used the 40 µm wall and is
superseded by the 20 µm result above.
