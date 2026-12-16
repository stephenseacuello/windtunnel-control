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

1. **The jumps are numerical** (inferred from the measured evidence below; restart (0) tests it directly).
   This holds for the broadband part of the noise, which carries 73–96 % of the drag variance at St 2–25. In
   89–100 % of the steps of these records the pressure–velocity coupling does not converge. The first pressure
   solve starts 0.14–0.73 out of balance (normalised residual), against 4e-5 to 2e-3 in healthy records. The
   PISO correctors lower it by at most 39 %, and the second outer iteration starts from the same value again.
   The resulting step-to-step pressure noise sits at the wall: at the tip-A inner corner at α 180, and along the
   whole wall at α 270. It reaches the drag through the pressure. A narrowband high-frequency component matters
   only at α 180 with maxCo 0.625 (St 14.6: 12× the band median, 27 % of the St 2–25 variance). At maxCo 0.3125
   and at α 270 the largest peak is 1.7–2.1× the median with 4–5 % of the variance, just above the white-noise
   level of this measure (1.4–1.8×, 1–2 %).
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

## Open points
- Numerical or physical, directly: restart (0).
- Cause or symptom: the coefficient jump is a correlate, clearly so only at α 270. Restart (a) decides it
  there; at α 180, (b) tests the switch on the residual signature.
- Which α-180 state is the model's answer at small steps: the noisy one (shedding, Cd 0.90–0.93) or a clean
  one. Both α-180 runs that left the state ended steady (maxCo 1.25: Cd 1.22; the 20 µm wall: 1.046).
  Restart (b) decides it.
- The St 14–18 component at α 180 (tone at maxCo 1.25, hump at 0.625, trace at 0.3125) may be a
  separated-shear-layer mode of the model or numerical. It carries 1e-4 to about 0.02 of drag r.m.s. and does
  not affect the means.
- Why α 165–195, and α 270 on the 20 µm wall, fall into the state while α 0 and 90 mostly do not is not
  established. The common feature is slow near-wall flow next to a sharp tip corner (inferred).
- T6 samples 40 stretches of each log, not every step; T1–T5 and T8 use every step.
