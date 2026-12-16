# Analysis of 16 Dec 2026: why some drag records jump between samples

The B2 report says that the smooth section's α-180 drag record "jumps between samples" at the two smallest
steps (maxCo 0.625 and 0.3125). It gives no α-270 texture change because the α-270 smooth reference on the
20 µm wall "has not settled by 450 c/U". `record_health()` (`../2026-12-06/src/b2_effects.py`) flags both α-180
records and the α-270 reference in both its windows (to 150 c/U, and 150–450 c/U in the continuation): jump
ratio 0.86–1.17, lag-1 autocorrelation −0.34 to +0.18. This note finds the cause, says what it means for the
quoted means, and proposes the smallest tests that settle what is left. Labels: *measured* (read from a run),
*calculated*, *inferred*, *proposed*.

```
nice -n 10 python3 cfd/analysis/2026-12-16/src/jump_diagnosis.py --cache "${TMPDIR:-/tmp}/jump_cache"
```
About 3 min the first time (it parses 12 GB of solver logs; `--cache` keeps them for reruns, about 25 s), then
prints tables T1–T8 and 64 checks; it exits non-zero if a check fails. It writes nothing else. It needs the
run folders, which are local and git-ignored. `--all` lists every run screened in T6.

| Script | Reads (read only) |
|---|---|
| `src/jump_diagnosis.py` | per case: `case.json`, `results.json`, `mesh_info.json`, `log.pimpleFoam`, `postProcessing/{forceCoeffs1,forces1,probes1}`, `constant/polyMesh` and the last time folder (`U`, `U_0`, `phi`, `phi_0`, `pMean`, `pPrime2Mean`, `wallShearStressMean`); the α-180 t 0.20 mm run's `forceCoeffs1` (T5); for T6–T7, every finished SST run at 23 m/s (`case.json`, `forceCoeffs1`, 40 pieces of `log.pimpleFoam`) and the October α-0 fine run's whole log; `../2026-12-06/out/b2_timestep.csv`, `b2_tex_levels.csv` (checks) |
| `src/logscan.py` | per-step solver data from `log.pimpleFoam` (time step, Courant number, every pressure solve, k bounds) |
| `src/foambin.py` | OpenFOAM binary mesh and field files (no OpenFOAM install needed) |

Checks: `record_health()` reproduces the report's jump ratio and lag-1 for the flagged records
(`b2_timestep.csv`, `b2_tex_levels.csv`); each log's step count equals `results.json`; every force sample
matches a logged step; the integral of `pMean` and `wallShearStressMean` reproduces the sampled mean drag
(T5); cell volumes sum to the far-field polygon minus the section; the α-180 texture change reproduces
`b2_tex_levels.csv` (T5); the proposed clean test gives each run the state T2–T4 show (T8).

## Answer

1. **The jumps are numerical** (inferred from the measured evidence below; restart (0) did not decide it
   directly, see Restart results). In 89–100 % of the steps of these records the pressure–velocity coupling does
   not converge. The first pressure solve starts 0.14–0.73 out of balance (normalised residual), against 4e-5 to
   2e-3 in healthy records. The PISO correctors lower it by at most 39 %, and the second outer iteration starts
   from the same value again. The resulting pressure noise sits at the wall: at the tip-A inner corner at α 180,
   and along the whole wall at α 270. It reaches the drag through the pressure. The every-step record of restart
   (0) shows that the drag does not jump from one step to the next: lag-1 0.839–0.917, and an r.m.s. change per
   step of 0.41–0.57 of its r.m.s. (white noise 1.41). The jumps between samples come from fluctuations at
   St 25–800 (periods of 4–130 steps) that the 0.02-c/U samples alias: 98.5 % of the mean square of the
   sample-to-sample change at α 180, and 63.5 % at α 270, where the rest is content at St 25 and below of the same
   red, broadband spectrum. At α 180 (maxCo 0.625) a narrowband component at St 28–40 holds 41.9 % of the
   every-step variance. Its alias band, St 10–22, covers the samples' St 14–16 hump (12× the band median, 27 % of
   the St 2–25 variance; T2). The switch of restart (b), a purely numerical change, removed both (St 28–40: 1.6 %
   of the variance; the hump: 1.4× the median) and left the shedding (St 0.222): numerical too (inferred). At
   maxCo 0.3125 and at α 270 the samples' largest peak is 1.7–2.1× the median with 4–5 % of the variance, just
   above the white-noise level of this measure (1.4–1.8×, 1–2 %).
2. **Not sub-step mixing and not the time-step limiter** (measured). Each sample is one end-of-step value,
   60–130 steps from the last; the step is constant to about 2e-5 per step, and the limiter holds Co_max at
   maxCo. The 0.02-c/U samples cannot exclude a signal that is smooth from step to step but faster than their
   Nyquist frequency (St 25), which they would alias into jumps; restart (0) records every step.
3. **The quoted means are the solver's own time means** (measured). Sampled means equal the every-step means
   to within one batch standard error, and the noise averages down (batch SE ±0.1 % at α 180; ±0.8 % at α 270
   over 300 c/U). Whether the noisy state biases them is **untested**. Three runs left the state for good.
   S180 Co1.25 left at 14 c/U and T270 t0.025 at 13 c/U, both during start-up, so they give no before/after
   mean. T180 t0 left at 69 c/U and is the only before/after comparison: its noisy-state mean drag differs by
   −2.6 to +1.3 % depending on the window start (at most 1.5 combined SE), its median by −5 %, its lift by
   1.5–4.5 SE. Both α-180 runs that left the state ended steady. The two α-180 records still in it shed, with a
   mean drag 24–26 % below the steady maxCo-1.25 run's.
4. **Smallest change that settles it** (proposed): restarts from 150 c/U of the α-270 reference and of α 180
   at maxCo 0.625, in two steps.
   - (0) Numerical or physical: 2 c/U with unchanged numerics and the force written at every step. It shows
     directly whether the drag jumps from one step to the next. 16 and 8 min of wall time on Unity,
     11 core-hours together.
   - (a), (b) Cause and means: one optimisation switch, `OptimisationSwitches { experimentalDdtCorr 1; }`, in
     `system/controlDict`, for 20 c/U. 2.7 and 1.4 h, 107 core-hours, plus an optional 0.6-h control (c).

## Cases (T1–T5, T8)

| Key | Run | Record |
|---|---|---|
| S180 Co1.25 / 0.625 / 0.3125 | `section2d/runs/a180.0_U23.0_SST_medium_Tu1.0_Co*n2` | in the state at 7–13 c/U, then steady; jumps; jumps |
| S180 Co2.5 | the same at maxCo 2.5 (October) | shedding; in and out of the state, corner spikes |
| S90 Co0.3125 | `section2d/runs/a090.0_U23.0_SST_medium_Tu1.0_Co0.3125n2` | healthy, same step |
| T270 t0 / cont | `stage2/runs/a270.0_U23.0_SST_tex0.000_s1_n10_Tu1.0_Co2.5n2`, `_cont_a270_tex0_n10` | jumps |
| T270 t0.025 | `stage2/runs/a270.0_U23.0_SST_tex0.025_s1_n10_Tu1.0_Co2.5n2` | in the state at 11–12 c/U, then steady |
| T90 t0 | `stage2/runs/a090.0_U23.0_SST_tex0.000_s1_n10_Tu1.0_Co2.5n2` | healthy, shedding |
| T180 t0 | `stage2/runs/a180.0_U23.0_SST_tex0.000_s1_n10_Tu1.0_Co2.5n2` | in the state at 9–68 c/U, then steady |

## Findings

**1. Sampling and time step (T1; measured, and the v2606 source).** `forceCoeffs1` writes with
`writeControl runTime` every c/(50U), at the first step within half a step of each multiple
(`timeControl.C`). Function objects run after the whole PIMPLE loop (`Time::run()`), so each sample is one
end-of-step value. Samples are 127–130 steps apart at maxCo 0.3125, 65–67 at 0.625 and 60–63 in the α-270
runs. The step stays at maxCo (Co_max/maxCo 0.999–1.001 from the 1st to the 99th percentile), with an r.m.s.
step-to-step change in ln dt of 1.0–2.1e-5, so samples fall 0.0197–0.0203 c/U apart. No sub-steps are
mixed, and the limiter does not oscillate. Parity test: in the high-pass drag, the means of samples taken on
even and on odd steps differ by 0.3–4.3 % of its r.m.s., within 1.6 SE. There is no two-step (odd–even)
oscillation. A signal smooth over several steps but faster than St 25 would alias into the samples; only an
every-step record can show it (restart (0)).

**2. What the jumps are made of (T2; measured).**

| | S180 Co0.625 | S180 Co0.3125 | T270 cont | healthy (S90, T90, T270 t0.025) |
|---|---|---|---|---|
| Cd r.m.s. | 0.035 | 0.021 | 0.141 | 0.0004–0.063 (physical) |
| white-noise floor σ_w (PSD at St 10–25) | 0.042 | 0.020 | 0.128 | 0.00002–0.0006 |
| variance above St 5 | 94 % | 80 % | 70 % | 0–0.2 % |
| largest PSD peak at St 2–25: St, × band median, share of the St 2–25 variance | 14.6, 12×, 27 % | 14.2, 2.1×, 5 % | 3.5, 1.7×, 4 % | – |
| pressure drag: jump ratio / lag-1 | 1.17 / −0.34 | 0.88 / 0.07 | 0.86 / 0.18 | 0.02–0.08 / 0.99–1.00 |
| viscous drag: jump ratio / lag-1 | 0.90 / 0.36 (r.m.s. 1e-4) | 0.17 / 0.96 | 0.50 / 0.72 | ≤ 0.06 / ≥ 0.99 |

The peak measure gives 1.8× and 2 % for white noise of a 100-c/U record (95th percentile 2.0×, 2.4 %) and
1.4× and 1 % for 300 c/U (1.5×, 1.3 %). T270 t0 (100 c/U): St 2.5, 2.0×, 4 %.
- The noise is broadband up to the sampling Nyquist frequency (St 25). The PSD at St 15–25 is 0.7–2.0 times
  that at St 5–15. The noise lives in the pressure force.
- The only clear narrowband part is a hump at St 14–16 at maxCo 0.625. It also appears in lift (St 15.6,
  23 %) and in the wake probe 1 c behind (St 14.5, 14 %), but not upstream. Inferred: a candidate
  separated-shear-layer oscillation of the model. At maxCo 0.3125 a trace remains at St 14.2. The steady
  maxCo-1.25 run carries a pure tone at St 17.6 with drag r.m.s. 1e-4 (last 10 c/U). At α 270 the largest
  values sit at the band's low end (St 2.5–3.5), on a broadband spectrum: no narrowband part.
- Probe 2 c upstream, high-pass r.m.s.: 6–7e-4 q at α 180 and 5.4–5.8e-3 q at α 270, against 1.1–3.3e-4 q in
  the healthy shedding runs. At α 270 it is about the same as 2 c downstream (6.0–7.1e-3 q). From the body it
  decays alike upstream and downstream: 1.4–1.9e-2 q at 1 c, 2.8–3.1e-3 q at 4 c. The noise is therefore an
  instantaneous pressure-field response to a source at the body, with no detectable part carried into the
  wake (inferred). At α 180 the wake probes' own shedding signals stay smooth (lag-1 ≥ 0.987); at α 270 the
  wake probes carry the noise too (lag-1 down to 0.36).

**3. Solver state (T3; measured).**

| | p residual, 1st solve (median) | steps > 0.1 | outer 2 / outer 1 | last corrector / first | final p iterations |
|---|---|---|---|---|---|
| S180 Co0.625 / 0.3125 | 0.22 / 0.14 | 100 / 89 % | 1.03 / 1.02 | 1.03 / 1.00 | 26 / 30 |
| T270 t0 / cont | 0.72 / 0.73 | 100 % | 1.01 | 0.61 | 29 / 28 |
| healthy (S90, T90, T270 t0.025) | 4e-5 – 2e-3 | 0 % | 0.54–0.56 | 0.16–0.36 | 3–15 |

- In the noisy records the second outer iteration starts from the same residual as the first. The PIMPLE
  loop (2 outer iterations × 2 correctors, no relaxation) therefore ends each step with an unconverged
  pressure–velocity pair, and the final pressure solve needs 26–30 iterations against 3–15. The stage-2 cases
  also run 1 non-orthogonal corrector, so 8 pressure solves per step. T3 compares each corrector's first
  solve; in T270 the non-orthogonal second solve starts at 5 % of the first in the first corrector and 12 % in
  the last.
- Continuity: after the last corrector the volume-weighted mean |∇·φ| is 0.9–2.7e-9 s⁻¹ in the noisy records
  and 0.3–2.6e-9 in the healthy ones, so every step ends mass-conservative. After the first corrector it is
  1.1–3.2e-5 against 0.6–17e-8 (65 to 5,000 times larger).
- No step bounds ω. "bounding k" appears in every step of every run, from the k = 0 wall value
  (`section2d/README.md` §5), so neither discriminates.
- Every run that enters the state does so during start-up (first 1-c/U median above 0.1 at 4–11 c/U). The
  flagged records never leave it. Three runs left it for good:
  - S180 Co1.25 at 7–13 c/U (block medians 0.12–0.61, drag r.m.s. up to 2.1 per c/U). It left at 14 c/U and
    settled steady: Cd 1.32 at 14 c/U, 1.22 by 50 c/U.
  - T270 t0.025 at 11–12 c/U (0.16–0.18). It left at 13 c/U and settled steady (Cd 0.160).
  - T180 t0 at 9–68 c/U. Over 65–68 c/U the residual was 0.12–0.14, the final solve took 23–24 iterations and
    the drag r.m.s. per c/U was 0.6–1.0. At 70 c/U these were 1e-3, 10 and 0.004, and it stayed steady.
- The October S180 Co2.5 run moves in and out of the state: 14 of its 1-c/U blocks between 4 and 141 c/U lie
  above 0.1.

**4. Where (T4; measured at the final step, and from the every-step `fieldAverage`).** Each run keeps only
its last time folder, so the step-to-step quantities below come from one step pair per run.
- Step-to-step velocity change |U − U_0|/dt within 1.3 mm of the wall, 99th percentile: 0.7–1.0e5 m/s² at
  α 180 and 0.7–1.1e6 at α 270, against 3e1 to 1.2e4 in healthy runs. The largest values, up to 2.3e6 m/s²,
  are in slow flow (|U| 0.6–2.7 m/s) 0.03–1.04 mm from the wall. Those cells change velocity by their own
  magnitude in 1.5–9 steps. If that acceleration were advective (a = U²/L), the flow would change over
  L = U²/a = 0.6–6 µm (calculated). The cells' smallest extent is 8–114 µm (mesh), so L is 0.005–0.4 of a cell:
  sub-grid, not a resolved flow structure (inferred).
- Wall-pressure r.m.s. over the window (every step), α 180: peaks at the tip-A inner corner face, 0.40 q
  (maxCo 0.3125) and 0.67 q (0.625), against 0.006 q at maxCo 1.25. The October maxCo-2.5 run's corner spikes
  sit at the same face (64 q).
- Wall-pressure r.m.s., α 270: about 1.0 q along the whole wall (median), against 0.003 q with t 0.025 mm.
- The ddtCorr coupling coefficient (v2606 `ddtScheme.C`: 1 − min(|φ − S_f·U_f| / |φ|, 1), singular where the
  face flux φ is small) jumps by more than 0.5 between the last two steps on 1,541–2,009 faces at α 270, 98 %
  of them within 1.3 mm of the wall, against 0 with t 0.025 mm. At α 180 it does so on 53 faces at maxCo 0.625
  and 18 at 0.3125 (45 and 15 within 1.3 mm). That barely separates from the healthy runs (0–11; T90 t0: 11)
  and the October maxCo-2.5 run (18). The field evidence therefore links the coefficient to the noise at α 270
  only; at α 180, restart (b) tests the switch on the residual signature alone.
- The Courant-normalised alternative in the same source (`fvcDdtPhiCoeffExperimental`), evaluated on the same
  fields, stays ≥ 0.83 in the noisy records and changes by ≤ 2.8e-3.
- The coefficient jump is a correlate; whether it causes the noise or follows from it is untested. Inferred:
  the ddtCorr term enters the pressure equation scaled by 1/dt, so a flickering coefficient injects a
  step-to-step source that grows as the step shrinks. The α-180 runs do not follow that alone: the share of
  noisy steps is 14, 0, 100 and 89 % at maxCo 2.5, 1.25, 0.625 and 0.3125, and from 0.625 to 0.3125 the noise
  halves (σ_w 0.042 to 0.020; median first residual 0.22 to 0.14).

**5. Physical or numerical (inferred from 2–4).** A physical mode resolved by the step would evolve smoothly
from step to step. Here the evidence points the other way:
- The coupling fails to converge in 89–100 % of steps, with residuals 230–330 times those of shedding runs
  at the same maxCo (S90 Co0.3125, T90 t0).
- If advective, the accelerations imply sub-grid lengths (0.005–0.4 of the local cell).
- The noise is broadband and not carried into the wake (inferred).
- It switched off with the solver state (T180 t0).

The broadband part is therefore numerical. Not directly excluded: a resolved signal above St 25, smooth over
several steps, that the 0.02-c/U sampling aliases; restart (0) tests it. A high-frequency mode resolved only
at small steps is not excluded at α 180 either, but it is small: the St 14–16 hump is 27 % of the St 2–25 drag
variance at maxCo 0.625, and only a trace remains at 0.3125. It is not what makes the maxCo-0.3125 or the
α-270 records jump.

**6. The means (T5; measured, calculated).**

| | sampled Cd | every-step Cd | batch SE | 10-c/U block means |
|---|---|---|---|---|
| S180 Co0.625 | 0.9034 | 0.9035 | 0.0010 | 0.900–0.911 |
| S180 Co0.3125 | 0.9300 | 0.9301 | 0.0008 | 0.925–0.933 |
| T270 t0 (50–150 c/U) | 0.2128 | 0.2106 | 0.0027 | 0.200–0.228 |
| T270 cont (150–450 c/U) | 0.2172 | 0.2169 | 0.0018 | 0.194–0.234 |

- The 0.02-c/U sampling neither biases nor aliases the mean. The every-step mean is the integral of `pMean`
  and `wallShearStressMean`, which `fieldAverage` accumulates at every step. The noise is near white and
  averages down.
- The α-270 reference is stationary: its two windows agree within 1.4 combined SE. Its 0.14 r.m.s. is noise
  (σ_w 0.128), not an unsettled flow. The report's reason for withholding the α-270 changes ("has not
  settled") should be reworded.
- Natural experiment (T180 t0, the only run that left the state after its start-up): steady from 70 c/U at
  Cd 1.046 ± 0.001. Its noisy-state mean from a window start of 25–50 c/U to 69 c/U differs by −2.6 to +1.3 %
  (at most 1.5 combined SE; batch SE 0.016–0.022). A start at 20 c/U gives −0.7 %, but 20–25 c/U is start-up
  flow (Cd 1.15). The noisy-state median is 5 % low: positive spikes skew the record (skewness 2.6). Lift moved
  by 1.5–4.5 combined SE. One run, so a drag bias of a few percent is not excluded, here or elsewhere.
- What stays open: the α-180 small-step runs and the α-270 reference never left the noisy state. Both α-180
  runs that did leave it ended steady (S180 Co1.25 at Cd 1.220, T180 t0 at 1.046). The two α-180 records still
  in it shed (St 0.22, `b2_timestep.csv`) at 0.903–0.930, 24–26 % below the steady run on the same mesh. The
  noisy state may therefore be what keeps them shedding (inferred, untested).
  - The −26.0 % of the report's second halving (maxCo 1.25 to 0.625) therefore compares a clean, steady state
    with a noisy, shedding one.
  - The +2.9 % between the two noisy runs is real for these settings (21 combined SE).

**7. Other runs with the solver signature (T6, T7; measured, calculated).** 30 of the 115 finished SST runs at
23 m/s have more than 5 % of their window steps with a first pressure residual above 0.1. All are at
α 165–195, apart from the α-270 smooth reference and the α-0 fine run. In most of them the noise hides under
shedding. The October jumps carried the same signature. In the α-0 fine run's 66 jump blocks (28–95 c/U; a
drag change above 0.5 between samples, as in `../2026-10-13/RESULTS.md`, addendum) the 1-c/U median of the first
residual is 0.26 (quartiles 0.15–0.34), against at most 0.035 before them and 0.006 after. Consequences for the
report:
- B1 mesh spread at α 180, maxCo 1.25 (5.0 %): the fine run carries the signature in 95 % of its steps (σ_w
  0.029 under Cd r.m.s. 0.135), and the coarse in 21 %. The medium run is clean.
- α-180 rough wall function, maxCo 2.5 (every Ks, 41–45 % of steps): σ_w about 0.002. The paired changes from
  Ks 0 are +0.058, +0.085 and +0.600 % at Ks 25, 38 and 90 µm, with batch SE 0.0002–0.0006 in Cd. The white
  noise contributes 4e-5 of that, so these changes are not affected.
- α 90 (section, 20 µm wall, wall function): no step above 0.1. The edge-on results are not affected.
- The 20 µm α-180 texture change (the report's +5.9 %, over 50–150 c/U) stands: over 70–150 c/U, after the
  reference left the noisy state, it is +6.0 % (`../2026-12-06/README.md`, Results; recomputed here: +6.00 %,
  T5), with both runs clean.

## Recommendation (proposed)

**Two steps, from the 150-c/U fields.** Mesh, maxCo, schemes and correctors stay unchanged. The restart tool
needs a complete `results.json`, so the α-270 restarts start from the 150-c/U run, the fields the continuation
started from. Prepare each restart with `cfd/hpc/hysteresis_restart.py <source> <_name> --maxco <the source's>
--nconv <2, 20 or 10> --ntasks <the source's ranks>`, then edit the restart's `system/controlDict` as below.
- Stage-2 sources ((0) and (a) at α 270, and (c)): add `--unity-case <RCFD>/stage2/runs/<_name>`. Without it
  the sbatch points at `section2d/runs/<_name>`, and the job stops at once ("no folder"). The tool also writes
  the job name, the Slurm log path and the `hpc_jobs.jsonl` stage for section2d; set them to stage2 by hand
  (`cfd.stage2.<_name>`, `<RCFD>/stage2/runs/_slurm/`, `"stage": "stage2"`), as in
  `stage2/runs/_cont_a270_tex0_n10/run_hysteresis.sbatch`.

The restarts are independent and can run together; (0) answers first. Costs use each source's measured step
count over its last 2, 10 or 20 c/U and its s/step (`results.json`); another node type can change them by up
to about 2 times (`section2d/README.md` §6):

| Restart | Steps | Wall time (ranks) | Core-hours |
|---|---|---|---|
| (0) every-step force, unchanged numerics, 150 to 152 c/U: α-270 reference / α 180 maxCo 0.625 | 6,160 / 6,570 | 16 min (32) / 8 min (16) | 8.6 / 2.2 |
| (a) switch on: α-270 reference, 150 to 170 c/U | 61,500 | 2.7 h (32) | 86 |
| (b) switch on: α 180, maxCo 0.625, 150 to 170 c/U | 65,500 | 1.4 h (16) | 22 |
| (c) optional control, switch on: α 270, t 0.025 mm, 150 to 160 c/U | 32,400 | 0.6 h (32) | 20 |

**(0) Every-step force record: numerical or physical.** Add a copy of the `forceCoeffs1` entry named
`forceCoeffsStep`, with `writeControl timeStep;` and `writeInterval 1;` (`forceCoeffs1` stays as it is for the
usual tools). Read `postProcessing/forceCoeffsStep/<start time>/coefficient.dat`:
- The drag changes by about its r.m.s. from one step to the next (step-to-step lag-1 below 0.5, spectrum flat
  up to the step Nyquist frequency, St 1,540–1,640): step-scale noise, which a resolved flow structure does
  not produce. Numerical.
- The drag is smooth from step to step (lag-1 at least 0.99), with its variance above St 25: a resolved signal
  that the 0.02-c/U samples alias. The jumps are then a sampling artefact, and the signal's origin stays open:
  physical if its St holds at maxCo 0.3125 (one more 2-c/U restart, 12,800 steps, 4.3 core-hours), numerical
  if it moves with the step.

**(a)–(c) The switch: cause and means.** Add `OptimisationSwitches { experimentalDdtCorr 1; }` to
`system/controlDict`. OpenFOAM reads it per case (`TimeIO.C`), and it switches the ddtCorr coefficient to the
Courant-normalised form. Adding `forceCoeffsStep` here too (200 bytes per step, 12–13 MB per run) shows,
against (0) from the same fields, whether the noise dies within a few steps of the switch (the coefficient
drives it) or only with a change of flow state over c/U.
- **Clean** means, over the last 10 c/U: median first pressure residual below 0.01, under 5 % of steps with a
  first residual above 0.1 (the T6 signature), and σ_w below 0.002. Applied to the ten runs here (T8), it gives
  each the state T2–T4 show. The earlier rule (outer-2 / outer-1 ratio below 0.8, and σ_w below 0.002 or a
  jump ratio below 0.5) got two wrong: it passed the October S180 Co2.5 run (26 % of its last 10 c/U above 0.1,
  σ_w 0.025: noise under shedding) and failed the clean, steady S180 Co1.25 run (outer-2 / outer-1 0.96).
- **Clean, with the mean within 2 % of the noisy one** (α 270: 0.213 over 50–150 c/U, 0.217 over
  150–450 c/U; α 180: 0.903) and within the control's own shift: the noisy-state means stand.
  - The α-270 texture changes can then be given against Cd 0.217 ± 0.002: −26.3, −13.8, +9.3 and +22.0 % for
    t 0.025, 0.05, 0.10 and 0.20 mm (`b2_tex_levels.csv`).
  - At α 180, the small-step state is the model's state for at least 20 c/U. A restart shows persistence, not
    uniqueness.
- **Clean, but the mean differs:** the noise biased the mean or the flow state (at α 180, the two runs that
  left the state went steady). Rerun the affected cases with the switch (the α-270 reference, α 180 at maxCo
  0.625 and 0.3125, the B1 α-180 fine run), then re-screen T6.
- **Not clean:** the coefficient is a symptom. The next lever is to converge each step: PIMPLE
  `residualControl` on p, `nOuterCorrectors` about 20, and relaxation p 0.3 / U 0.7 in the non-final
  iterations (inferred cost: 3–10 times per step). Finer tip-corner cells are the alternative.

**Post-processing, now (no run).**
- Flag records by the solver signature (share of window steps with a first pressure residual above 0.1,
  sampled from `log.pimpleFoam` as in T6) and by σ_w, not by the jump ratio alone. The jump ratio misses noise
  that hides under shedding (B1 fine run: jump ratio 0.02).
- Quote a noisy-state mean with its sampling (batch) SE, and say alongside it that any bias from the noisy
  state is untested until restarts (a) and (b): Cd 0.9034 ± 0.0010 and 0.9300 ± 0.0008 at α 180 (the steady
  maxCo-1.25 run gives 1.220, 31–35 % higher), 0.2172 ± 0.0018 at α 270.
- `../2026-12-06/src/b2_effects.py` and the report are not edited here.

## Restart results (16 Dec 2026)

The five restarts ran on Unity on 16 Dec 2026 from the 150-c/U fields, as proposed above. `src/restart_verdict.py`
prints every number in this section: tables V0–V4, the verdicts and 50 checks, in about 3 s once the logs are
cached (`--cache`, shared with `jump_diagnosis.py`). It writes nothing else and exits non-zero if a check fails.
```
nice -n 10 python3 cfd/analysis/2026-12-16/src/restart_verdict.py --cache "${TMPDIR:-/tmp}/jump_cache"
```
It reads the restart folders (local, git-ignored), their sources and the 450-c/U continuation, and imports
`jump_diagnosis.py` (the clean test as in T8, jump ratio, lag-1, σ_w) and `logscan.py`. Checks: one
`forceCoeffsStep` row per logged step, with every `forceCoeffs1` sample among them at the same Cd; the switch in a
log exactly when it is in that run's `controlDict`; `fvSchemes`, `fvSolution` and `decomposeParDict` byte-identical
to the source's, and `controlDict` and `caseParameters` different only by the restart's own entries; each run at
its end time; each write interval a whole number of the run's first steps; the sources' clean test as in T8; the
noisy means as rounded in the Recommendation.

| Restart | Folder in `cfd/` | Source | c/U | Steps | Wall time (ranks), core-hours |
|---|---|---|---|---|---|
| (0) α 270 | `stage2/runs/_jump0_a270_tex0_n10` | T270 t0 | 150–152 | 6,175 | 0.28 h (32), 8.8 |
| (0) α 180 | `section2d/runs/_jump0_a180_Co0p625` | S180 Co0.625 | 150–152 | 6,518 | 0.14 h (16), 2.2 |
| (a) α 270, switch | `stage2/runs/_ddtcorr_a270_tex0_n10` | T270 t0 | 150–170 | 61,845 | 2.81 h (32), 89.8 |
| (b) α 180, switch | `section2d/runs/_ddtcorr_a180_Co0p625` | S180 Co0.625 | 150–170 | 65,423 | 1.64 h (16), 26.3 |
| (c) control, α 270, t 0.025 mm, switch | `stage2/runs/_ddtcorr_a270_tex0p025_n10` | T270 t0.025 | 150–160 | 32,419 | 0.68 h (32), 21.8 |

Measured (V0): Co_max/maxCo 0.9995–1.0021 (1st–99th percentile) in every restart. The logs of (a)–(c), and only
those, print the switch ("Overriding OptimisationSwitches … experimentalDdtCorr 1").

**(0): neither outcome of its rule** (V1; measured, calculated). Every-step drag over 150–152 c/U, α 270 / α 180:
- Lag-1 0.917 / 0.839 (from step 300: 0.917 / 0.836; the content above St 25 alone: 0.832 / 0.827). Neither below
  0.5 nor at least 0.99.
- The spectrum is not flat. The mean PSD over the top half of the band is 0.024 / 0.033 of that at St 25 to half
  the step Nyquist frequency (St 1,544 / 1,629; white noise 1). From St 5–25 to St 1,200–Nyquist it falls 2,190 /
  26 times (Welch, 1024-step segments).
- Above St 25 lies 49.1 / 93.2 % of the variance (periodogram of the whole record).

The rule gives no consequence for this case, so (0) does not decide numerical against aliased-physical. It does
show what the jumps are made of:
- The drag does not jump from one step to the next. Its r.m.s. change per step is 0.41 / 0.57 of its r.m.s.
  (white noise 1.41), and its jump ratio 0.27 / 0.33, against 0.90 / 1.12 in the same run's 0.02-c/U samples.
- The jumps between samples come mostly from fluctuations at St 25–800, with periods of 4 to 124 / 130 steps,
  which the samples, 62 / 65 steps apart, alias: they give 63.5 / 98.5 % of the mean square of the drag change
  over the sample spacing. At α 270 the other 36.1 % comes from content at St 25 and below, which the samples
  resolve. Above St 800 (periods under 4 steps) lies 1.0 / 3.1 % of the variance.
- α 270: red and broadband, with no narrowband part (the samples' spectrum, every phase averaged, peaks at St 4.5,
  2.0× the St 2–25 median). α 180: a narrowband component at St 28–40 holds 41.9 % of the variance (drag peak
  St 30.2, 101× the St 25–200 median; lift St 38.2). At 50 samples per c/U it folds to St 10–22, which covers the
  samples' St 14–16 hump (Finding 2); 2 c/U cannot show that the hump is this alias.
- Both restarts reproduce the source's solver state: median first pressure residual 0.728 / 0.209 (sources over
  50–150 c/U: 0.720 / 0.219), every step above 0.1; in their samples, jump ratio 0.90 / 1.12 and lag-1 +0.17 /
  −0.20 (sources 0.88 / +0.18, 1.17 / −0.34). The α-270 noise level is typical of the source (sample r.m.s. above
  St 2: 0.123, against 0.093–0.145 in its 50 two-c/U windows over 50–150 c/U). The α-180 one is below all 50 of
  the source's (0.020 against 0.023–0.046, median 0.034).

**(a)–(c): the switch** (V2–V4; measured, calculated). The clean test over the last 10 c/U, as in T8, and each
source over its last 10 c/U before the restart (140–150 c/U):

| | Median first p residual | Steps above 0.1 | σ_w | Clean test |
|---|---|---|---|---|
| (a) α 270, 160–170 c/U | 0.728 | 100 % | 0.115 | not clean |
| its source | 0.726 | 100 % | 0.115 | not clean |
| (b) α 180, 160–170 c/U | 0.125 | 60.2 % | 0.0458 | not clean |
| its source | 0.216 | 100 % | 0.0429 | not clean |
| (c) control, 150–160 c/U | 5.58e-5 | 0 % | 1.94e-7 | clean |
| its source | 3.61e-5 | 0 % | 2.23e-7 | clean |

- (a): the switch was read (step 1's first pressure solve starts at 0.741318, against 0.731629 in (0) and 0.731638
  in the continuation) and changes nothing measured. The 1-c/U residual medians stay at 0.72–0.74 over the 20 c/U.
  By step range, the r.m.s. step change of Cd is 0.053–0.061, against 0.054–0.066 in (0). Lag-1 is 0.918 (0.917),
  and St 25–100 / 100–800 / above 800 hold 20.2 / 27.8 / 1.0 % of the variance (20.1 / 28.0 / 1.0 %). The noise
  dies neither within a few steps nor over 20 c/U. (0) is a reference by statistics only, not step by step.
  OpenFOAM fits a whole number of steps to the next write, so the write interval sets the step (V0): 6,159 steps
  per 2 c/U in (0) and 30,793 per 10 c/U in (a) and the continuation, 6.5e-5 apart. That alone separates the
  records: (0) and the continuation, neither with the switch, differ by 0.232 in Cd (1.7 r.m.s.) at their first
  sample (150.02 c/U).
- (b): the switch lowers the residual signature partly. The first residual falls from 0.238 at step 1 to 0.045 at
  step 10, then rises; the 1-c/U medians settle at 0.11–0.14. The drag noise does not fall; it moves to higher St.
  St 25–100 / 100–800 hold 7.3 / 84.3 % of the every-step variance over 160–170 c/U, against 53.4 / 36.7 % in (0),
  and the St 28–40 component drops from 41.9 to 1.6 %. In the samples the St 14–16 level falls from 7.2 times the
  St 2–25 median (source, 50–150 c/U) to 1.4 (151–170 c/U). Against the source's own record the samples are
  slightly noisier: r.m.s. above St 2 of 0.0437 and 0.0439 per 10 c/U, 1.29 times the median of the source's ten
  windows (0.0307–0.0393, median 0.0339); σ_w 0.0517 and 0.0457, against 0.0370–0.0493. Against (0), quieter than
  any of the source's 2-c/U windows, the rise looks two-fold (every-step r.m.s. 0.0443 against 0.0223). The flow
  state stays: the lift samples shed at St 0.222 (source 0.224).
- (c): clean, as its source. The switch transient is short: first residual 2.7e-2 at step 1, 9.6e-4 at step 2,
  4.5e-5 at step 100. The mean drag over 151–160 c/U (every step, weighted by its step) is 0.16024, +0.06 % from
  the source's 0.16014 over 50–150 c/U, within the source's own range of 10-c/U block means (−0.18 to +0.20 %; a
  slow St-0.06 oscillation). This is the control's shift.

**What follows** (Recommendation, 'Not clean'). (a) and (b) are not clean: the coefficient is a symptom. At α 270
restart (a) settles this. At α 180, Finding 4 left the decision to (a) and gave (b) the residual signature to test:
the switch lowered it partly, not to clean, and moved the drag noise to higher St instead of lowering it.
- The mean comparison applies to clean runs only and is not reached. The noisy means stand only as quoted, with
  their batch SE: 0.2128 ± 0.0027 and 0.2172 ± 0.0018 at α 270, 0.9034 ± 0.0010 at α 180. A bias from the noisy
  state stays untested, and the α-270 texture changes are still not given against 0.217 ± 0.002.
- For context only (both runs noisy; V4): (a) 0.21376 over 151–170 c/U, +0.43 % and −1.56 % against the two α-270
  means; 19 c/U of this record do not resolve 2 % (the continuation's 10-c/U block means span 0.1944–0.2339).
  (b) 0.89282, −1.17 %; its means over 151–160 and 160–170 c/U, 0.89101 and 0.89445, lie below the source's
  10-c/U block-mean range (0.9002–0.9108). Inferred: the switch moved the α-180 noisy-state mean by about 1 %.
- Inferred: the St 28–40 component at α 180 is numerical. A purely numerical change removed it, with the samples'
  St 14–16 hump, and left the shedding.
- Which α-180 state is the model's answer at small steps stays open.

**Earlier text these results qualify** (left as written; to revise at the next edit):
- Answer 2 and Finding 1, last sentence: (0) has recorded every step; the content above St 25 is there and
  aliased.
- Finding 2: "broadband up to the sampling Nyquist frequency" describes the samples only. The St 14–16 hump fits
  the alias of the St 28–40 component (inferred numerical) rather than a shear-layer oscillation.
- Finding 5: the drag evolves over several steps (lag-1 0.839–0.917), so the opening premise no longer separates
  physical from numerical, and at α 180 the noise is not only broadband. "It is small": the St 28–40 component
  holds 41.9 % of the every-step variance at α 180 (150–152 c/U).
- Finding 6, "near white": white in the samples only; at every step the PSD falls 2,190 / 26 times from St 5–25 to
  St 1,200–Nyquist. The means still average down (T5).
- Recommendation: the two outcomes of rule (0) did not cover the measured case. Post-processing: the bias stays
  untested after (a) and (b).

**Next step** (proposed). The 'Not clean' lever: restart the α-270 reference and α 180 at maxCo 0.625 from the same
150-c/U fields with each step converged (PIMPLE `residualControl` on p, `nOuterCorrectors` about 20, relaxation
p 0.3 / U 0.7 in the non-final iterations), 20 c/U each, with `forceCoeffsStep`, judged by the same clean test. At
3–10 times the cost per step of (a) and (b) (the inferred factor above): 8–28 h on 32 ranks (269–898 core-hours)
and 5–16 h on 16 ranks (79–263 core-hours). If they are clean, the noise depends on converging the coupling, so it
is numerical (inferred), and the mean comparison applies, with (c)'s +0.06 % as the control's shift. If not: finer
tip-corner cells, the alternative named above. `restart_verdict.py` names its five runs and checks `fvSolution`
against the source's; both need changing for these runs.

## Open points
- Numerical or physical, directly: restart (0) gave neither of its outcomes (lag-1 0.839–0.917; Restart results),
  so "numerical" stays inferred. A clean converged-step restart (Next step) would show that the noise depends on
  converging the coupling.
- Cause or symptom: restart (a) settles it at α 270 as a symptom (not clean; nothing measured changed). At α 180,
  (b) lowered the residual signature partly (median 0.216 to 0.125; steps above 0.1 from 100 to 60.2 %), not to
  clean.
- Which α-180 state is the model's answer at small steps: the noisy one (shedding, Cd 0.90–0.93) or a clean one.
  Both α-180 runs that left the state ended steady (maxCo 1.25: Cd 1.22; the 20 µm wall: 1.046). Restart (b) did
  not decide it: not clean, and still shedding (St 0.222). A clean converged-step restart would.
- Whether the noisy state biases the means: untested. Neither (a) nor (b) was clean, so the mean comparison was
  not reached.
- The St 14–18 component at α 180 (tone at maxCo 1.25, hump at 0.625, trace at 0.3125): at maxCo 0.625 the hump
  fits the alias of the St 28–40 component that restart (b) removed (inferred numerical). The tone at maxCo 1.25
  and the trace at 0.3125 are not explained. A 2-c/U every-step restart at maxCo 0.3125 (12,800 steps,
  4.3 core-hours; proposed) would show whether the St 28–40 component moves with the step. It carries 1e-4 to
  about 0.02 of drag r.m.s. and does not affect the means.
- Why α 165–195, and α 270 on the 20 µm wall, fall into the state while α 0 and 90 mostly do not is not
  established. The common feature is slow near-wall flow next to a sharp tip corner (inferred).
- T6 samples 40 stretches of each log, not every step; T1–T5 and T8 use every step.
