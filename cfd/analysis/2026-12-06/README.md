# Analysis of 6 Dec 2026: the B2 runs

B2 was submitted on 6 Dec 2026 under the rules set before B1 (`reports/cfd_verification_2026-12`, Table 1):
texture runs on the 20 µm wall (B1's T2a), the rough-wall Ks sweep, the rotor's per-blade wall data and the
static rotor; the rotor Ks sweep was dropped because the rotor gain is mesh-dependent
(`../2026-11-15/out/b1_rotor_pairs.csv`). A smaller-step check of the smooth section ran with it (maxCo 0.3125 at
α 90 and 180, and 0.625 at α 90; `cfd/section2d/queues/priority8_smallstep.txt`).

```
nice -n 10 python3 cfd/analysis/2026-12-06/src/b2_effects.py    # after cfd/hpc/pull_results.py and ../2026-12-16/src/long_runs.py
for c in cfd/rotor2d/runs/*_surf; do python3 cfd/post/rotor_surface.py "$c"; done   # the four surface runs
nice -n 10 python3 cfd/analysis/2026-12-06/src/b2_rotor_surface.py                  # J3, then the report
```

After the α-270 continuation (`stage2/runs/_cont_a270_tex0_n10`) is pulled, read its force record and solver
log (first pressure-solve residual per step) before rerunning the report.
`cfd/analysis/2026-12-06/src/b2_effects.py` takes its last 300 c/U as the reference only if that record is healthy
and settled (Definitions); otherwise the report prints a dash, not "pending", in the α-270 cells.

| Script | Reads (read only) | Writes |
|---|---|---|
| `b2_effects.py` | `cfd/stage2/results/stage2_polars.csv`, `cfd/section2d/results/section_polars.csv`, `cfd/rotor2d/results/rotor_static.csv`; the texture run folders (`record_health`, `window_record`); `../2026-12-16/out/long_runs.csv` (the α-270 A9c reference) | `out/b2_wf_sweep.csv`, `out/b2_tex_levels.csv`, `out/b2_ks_equivalent.csv`, `out/b2_tex_convergence.csv`, `out/b2_timestep.csv`, `out/b2_static_rotor.csv`, `out/b2_check.csv` |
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

## The 10 µm wall and the half step (24 Dec 2026)

S2i (`cfd/stage2/queues/S2i_wall10.txt`) ran the 10 µm wall (nseg 20) at α 90 and 180, and the 20 µm wall at half the
step (maxCo 1.25) at α 90. Its runs ended on 17–18 Dec 2026 (US Eastern) and were pulled on 24 Dec. `b2_effects.py`
writes `out/b2_tex_convergence.csv`. The table gives the means over 50–150 c/U and the change at t 0.20 mm against
t 0 on the same wall and step, overall and by 25-c/U block (50–75 … 125–150 c/U). St is the largest peak of the lift's
and of the drag's spectrum (calculated). '–' means `section_summary.strouhal` gives no value: each such drag spectrum
peaks at the lift's St, but the record's drift puts more power at the two-cycle floor.

| α | Wall (µm) | maxCo | Cd at t 0 | Cd at t 0.20 | Change | Change by block | t 0: St lift, St drag, Cd_std, Cl_std | t 0.20: St lift, St drag, Cd_std, Cl_std |
|---|---|---|---|---|---|---|---|---|
| 90 | 40 | 2.5 | 0.2168 | 0.3225 | +48.7 % | +48.1, +48.2, +49.6, +49.1 | 0.649, 0.649, 0.047, 0.046 | 0.730, 0.730, 0.014, 0.021 |
| 90 | 40 | 1.25 | 0.2103 | 0.3277 | +55.8 % | +55.3, +57.6, +55.1, +55.3 | 0.062, 0.650, 0.056, 0.232 | 0.730, 0.730, 0.043, 0.038 |
| 90 | 20 | 2.5 | 0.2201 | 0.4268 | +93.9 % | +95.2, +93.6, +93.4, +93.5 | 0.647, 0.647, 0.057, 0.062 | 0.093, 0.094, 0.0001, 0.0011 |
| 90 | 20 | 1.25 | 0.2909 | 0.3266 | +12.3 % | +13.7, +9.9, +12.0, +13.5 | 0.046, 0.745, 0.062, 0.152 | 0.730, 0.730, 0.059, 0.056 |
| 90 | 10 | 2.5 | 0.2467 | 0.3925 | +59.1 % | +57.6, +59.8, +59.6, +59.4 | 0.109, 0.647, 0.003, 0.014 | 0.105, 0.188, 0.0004, 0.003 |
| 180 | 40 | 2.5 | 0.9026 | 1.0255 | +13.6 % | +14.8, +13.6, +13.1, +12.9 | 0.219, 0.218, 0.004, 0.014 | 0.186, –, 0.011, 0.014 |
| 180 | 40 | 1.25 | 0.9195 | 1.0750 | +16.9 % | +19.8, +16.8, +15.7, +15.4 | 0.212, 0.212, 0.009, 0.009 | 0.180, –, 0.028, 0.010 |
| 180 | 20 | 2.5 | 1.0472 | 1.1094 | +5.9 % | +5.8, +5.6, +6.1, +6.2 | 0.185, (noisy), 0.344, 0.261 | 0.208, –, 0.002, 0.001 |
| 180 | 10 | 2.5 | 1.0210 | 1.0030 | −1.8 % | +0.8, −1.9, −2.8, −3.1 | 0.199, 0.398, 0.002, 0.032 | 0.193, –, 0.019, 0.007 |

**B1's rule, applied as written, adopts the finer wall: the texture effect is not converged.** The rule
(`cfd/stage2/queues/S2f_verify.txt`; the report) was set at α 180 to choose the wall. Keep the 40 µm wall and maxCo 2.5
if all of these hold; otherwise adopt the finer setting:
- the smooth Cd(180) moves by at most 5 %;
- the t-0.20 effect stays within ±5 points of +13.6 %;
- the lift change keeps its sign, and the dominant shedding stays the same.

Read against it (calculated):
- **From 40 to 20 µm** the smooth Cd(180) moves +16.0 % (0.9026 to 1.0472), and the effect is 7.7 points from +13.6 %.
  The finer wall is adopted.
- **From 20 to 10 µm** the smooth Cd moves −2.5 %, and the effect lies 15.4 points from +13.6 %, 7.7 from the 20 µm
  value. The rule's consequence is to adopt the 10 µm wall and test a finer one, which no run does yet.
- **At α 90 no rule was set before S2i.** Read with the same ±5 points and 5 %, an addition after reading:
  - the effect is +48.7, +93.9 and +59.1 % on the three walls at maxCo 2.5, +55.8 % on the 40 µm wall at half the
    step, and +12.3 % on the 20 µm wall at half the step. No pair of neighbouring walls or steps agrees within
    5 points;
  - the smooth Cd moves +1.5 % from the 40 to the 20 µm wall and +12.1 % from the 20 to the 10 µm wall.
- **Verdict:** the texture effect is not converged in wall spacing at α 180, nor in wall spacing or step at α 90.

**Readings** (inferred).
- **At α 90, half the step adds a slow lift oscillation to the smooth blade's shedding.**
  - At maxCo 2.5 on the 40 and 20 µm walls the smooth blade sheds at St 0.65, in both lift and drag.
  - At maxCo 1.25 its drag still peaks at the shedding frequency (St 0.65–0.75). The lift's largest peak moves to
    St 0.05–0.06, with a larger swing (Cl_std 0.15–0.23).
  - On the 10 µm wall at maxCo 2.5 it nearly stops shedding. Its Cd_std falls to 0.003 (from 0.047–0.057), its Cd
    rises 12.1 % from the 20 µm wall, and the lift's largest peak moves to St 0.11. The drag's largest peak stays at
    St 0.65 but is small. The +59.1 % there compares this weakly oscillating reference with a near-steady textured
    run.
- **At t 0.20 the flow sheds at St 0.73 in three of the five runs.** It is nearly steady in the other two (Cd_std at
  most 0.0004): the 20 µm wall at maxCo 2.5, and the 10 µm wall.
- **Half the step moves both runs on the 20 µm wall:** the smooth reference's Cd by +32.2 % (0.2201 to 0.2909), and
  the t-0.20 run's by −23.5 % (0.4268 to 0.3266).
  - The effect's fall from +93.9 to +12.3 % comes from both, not only from the textured run's near-steady state. On
    the 40 µm wall, the same halving moves the smooth reference by −3.0 %.
  - The +12.3 %, which anchors S2k's rule, runs +9.9 to +13.7 % by block.
- **At α 180 the effect shrinks as the wall is refined, and three of the four textured records still drift.** By
  block, the effect runs from +14.8 to +12.9 % (40 µm, maxCo 2.5), from +19.8 to +15.4 % (40 µm, 1.25) and from +0.8
  to −3.1 % (10 µm). The −1.8 % on the 10 µm wall is the window mean of a falling record, not a settled value.
- **An asymmetry:** at α 180 the step is tested on the 40 µm wall only (+3.3 points). The 20 and 10 µm walls have one
  step each, and no run is planned for them.
- **The equivalent-Ks matches (Results, 8 Dec) inherit this.** On the 20 µm wall at maxCo 2.5 they are 395, 564 and
  743 µm at α 90 (t 0.05, 0.10, 0.20) and 426 µm at α 180. On the 40 µm wall they are 423 µm (α 90) and 878 µm
  (α 180) (`b2_ks_equivalent.csv`). `b2_tex_convergence.csv` (Ks_flag) gives the flag for every run of the table.

**Health.** Every record passes the drag-record health test (jump ratio below 0.5, or Cd_std below 1 % of Cd). All
but one also pass the window screen of `../2026-12-16` (first pressure residual sampled from the log: median below
0.01, under 5 % above 0.1; σ_w below 0.002; `window_record`).
- The exception is the α-180 smooth run on the 20 µm wall: 19.2 % of its sampled window steps are above 0.1, and σ_w
  is 0.32. The log is sampled from the byte at which the window's first step starts (`byte_frac_at`).
- Its drag swings widely over 50–70 c/U and then holds, which the median in the jump ratio does not see (Results,
  8 Dec: +6.0 % after 70 c/U).

**What follows.**
- **α 90:** S2k (`cfd/stage2/queues/S2k_tex_step.txt`, submitted 24 Dec) completes the square at the small steps, with
  the 20 µm wall at maxCo 0.625 and the 10 µm wall at maxCo 1.25. Its rule anchors on the 20 µm wall's +12.3 % at
  maxCo 1.25, whose blocks run +9.9 to +13.7 %.
- **α 270:** the texture changes are now given against the A9c smooth reference (`b2_tex_levels.csv`, dCd_A9c_pct): −2.86,
  +13.55, +43.99 and +60.74 % at t 0.025–0.20 mm. Their limits are stated in `../2026-12-16/README.md` (Long runs:
  results). S2l tests t 0.20 at half the step.

**Earlier text these results qualify** (left as written; to revise at the next edit):
- **The α-270 reference rule and "the report prints a dash"** (lines 15–18): overtaken. The α-270 changes are now given
  against the A9c reference.
- **Results (8 Dec):** "from t 0.05 mm the flow is nearly steady (Cd_std ≤ 0.0004) with +44.8 to +93.9 % drag". This
  holds on the 20 µm wall at maxCo 2.5. At half the step t 0.20 sheds, and the change is +12.3 %.
- **Results (8 Dec):** "At α 270 … its rows are flagged and its equivalent Ks withheld until the continuation … is
  pulled". The continuation's 0.21715 is noisy, 31.7 % above the A9c reference.
- **Results (8 Dec), equivalent Ks:** "426 µm on the 20 µm wall" at α 180. On the 10 µm wall the texture's change
  (−1.8 %) lies at or below Ks 0 (Ks_flag), so no Ks matches it. At α 90 the matches rest on the 20 µm wall at
  maxCo 2.5.
- **Results (8 Dec):** the α-270 equivalent Ks, withheld. Against the A9c reference no α-270 level matches a Ks in the
  swept range (`b2_tex_levels.csv`, Ks_flag_A9c): t 0.025 lies at or below Ks 0, and t 0.05–0.20 above Ks 400.
- **Results (8 Dec), Smaller step:** "Cd(180) 0.903 and 0.930 at maxCo 0.625 and 0.3125 (+2.9 % …)", with "the health of
  those two runs … unverified". Under converged steps the values are 0.88398 and 0.88385 (−0.015 %), and the noisy
  values are 2.2 and 5.2 % high (`../2026-12-16/README.md`, Long runs: results).
- **The report** (`reports/cfd_verification_2026-12`), to revise with these:
  - the keybox's α-90 "nearly steady flow from t = 0.05 mm up, with drag changes of +44.8 to +97.1 %", and the J3 text
    that repeats it;
  - the two sentences saying half maxCo "turns the smooth reference's regular shedding (St 0.65) into a slow
    oscillation (St 0.06)". The drag keeps shedding, and the half step adds a slow lift oscillation;
  - "A 10 µm check is needed before any texture level is quoted" (done: not converged);
  - the status table's "flow-state switch between t 0.025 and 0.05 mm".

## The rough wall at the small steps (S2j, 24 Dec 2026)

S2j (`cfd/stage2/queues/S2j_wf_smallstep.txt`) ran Ks 0 and 400 on the medium wf mesh at maxCo 1.25 and 0.625, at
α 90 and 180. The runs ended on 24 Dec 2026 and took 1.4–5.6 h each on 8 ranks. `b2_effects.py` writes
`out/b2_wf_step.csv` (calculated; means over 50–150 c/U).

| α | maxCo | Ks-400 change in Cd | Ks-400 change in Cl |
|---|---|---|---|
| 90 | 5 | +44.40 % | +64.14 % |
| 90 | 2.5 | +45.43 % | +67.01 % |
| 90 | 1.25 | +46.59 % | +70.26 % |
| 90 | 0.625 | +48.11 % | +75.71 % |
| 180 | 5 | +5.81 % | −6.36 % |
| 180 | 2.5 | +5.50 % | −7.31 % |
| 180 | 1.25 | +5.74 % | −8.25 % |
| 180 | 0.625 | +6.28 % | −8.94 % |

**By S2j's rule** (set before the runs): a change stands if it keeps its sign at maxCo 2.5, 1.25 and 0.625 and moves by
at most 5 points over the last halving; every record must pass the clean test over its last 10 c/U.
- **All eight new records are clean,** and every change keeps its sign.
- **The drag changes stand:** +48.1 % at α 90 and +6.3 % at α 180 at maxCo 0.625, after +1.5 and +0.5 points over the
  last halving.
- **The α-180 lift change stands:** −8.9 %, after −0.7 points.
- **The α-90 lift change does not:** it moves +5.5 points over the last halving (+70.3 to +75.7 %), so it is given with
  that band.
- **No observed order** (calculated): at α 90 the drag change grows by 1.0, 1.2 and 1.5 points over the three
  halvings, so the steps do not shrink. The smooth (Ks 0) drag falls by 1.2, 1.2 and 1.6 % per halving (0.1955,
  0.1932, 0.1909, 0.1879).

**The rough wall against the texture** (inferred): the rough wall's edge-on drag change holds at the small steps (+44
to +48 %), while the resolved texture's does not (+12 to +94 %; above).

**The smooth section at maxCo 0.625, coarse mesh** (`cfd/section2d/queues/priority9_mesh0625.txt`; interim). The coarse
mesh gives Cd 0.21534 at α 90 and 0.91036 at α 180 (`section_polars.csv`). The three-mesh reading waits for the fine
runs and, at α 180, for each mesh's B restart; the coarse one, `section2d/runs/_relaxBL_a180_coarse_Co0p625` (Unity
job 3711995), runs from 150 to 300 c/U, as the medium mesh's.
