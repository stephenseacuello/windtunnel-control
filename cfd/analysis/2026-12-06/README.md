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

## First result, before B2 (6 Dec, existing runs)
t 0.20 mm of resolved texture changes the drag like the rough wall function at Ks ≈ 424 µm edge-on (40 µm
wall) and ≈ 427 µm at α 180 (20 µm wall), both extrapolated just beyond the 400 µm run. The correlation
Ks = 4.43 Rq (Flack and Schultz 2010) gives 422 µm for the nominal texture at this level
(`cfd/docs/ROUGHNESS_KS.md` section 3). On the 40 µm wall at α 180 the match is 894 µm: the under-resolved
wall overstated the texture's effect, as B1 found.
