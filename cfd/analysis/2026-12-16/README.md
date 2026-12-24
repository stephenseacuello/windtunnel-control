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

## Iterated-step results (16 Dec 2026)

The 'Not clean' lever of the Recommendation (each step iterated; called *hybrid* below) ran on Unity on 16 Dec 2026
from the 150-c/U fields, together with the St test of Recommendation (0) (re-proposed in the Open points).
`src/conv_verdict.py` prints the numbers of this section (tables V5–V9 and 43 checks) in a few seconds once the logs
are cached; numbers from another script say so. It imports `restart_verdict.py` and `jump_diagnosis.py`, writes
nothing else and exits non-zero if a check fails.
```
nice -n 10 python3 cfd/analysis/2026-12-16/src/conv_verdict.py --cache "${TMPDIR:-/tmp}/jump_cache"
```
Checks:
- one `forceCoeffsStep` row per logged step, with every `forceCoeffs1` sample among them;
- each run at its end time, or (the partial control) stopped before it;
- `fvSchemes` and `decomposeParDict` byte-identical to the source's. `fvSolution` is identical too, apart from the
  iterated-step entries (byte-identical for the St test). `controlDict` and `caseParameters` differ only in the
  restart's own entries;
- the stopping rule below in every step;
- restart (0)'s quoted values, the noisy means as rounded above, and the spectral estimator's scaling on white
  noise.

Departures from the plan:
- The runs went 12 c/U, not 20. That covers the clean test's last 10 c/U after the 1-c/U skip, at the inferred
  3–10 times the step cost.
- The steps were not converged as planned. ESI tested the iteration's last pressure solve, and the unrelaxed final
  iteration starts at 0.64–0.79 (How the loop stopped; The residual signature).
- The clean test gave a split result, which its rule did not foresee.
- Three runs submitted after these results were cancelled (Cancelled).

| Run | Folder in `cfd/` | Source | c/U | Steps | Outer iterations per step | Wall time (ranks), core-hours |
|---|---|---|---|---|---|---|
| hybrid, α 270 | `stage2/runs/_conv_a270_tex0_n10` | T270 t0 | 150–162 | 37,100 | 7 (37,061 steps), 8 or 9 | 4.64 h (32), 148.5 |
| hybrid, α 180 | `section2d/runs/_conv_a180_Co0p625` | S180 Co0.625 | 150–162 | 40,347 | 17 (38,950 steps), 18 | 4.25 h (16), 68.0 |
| partial control, hybrid, α 270 t 0.025 mm | `stage2/runs/_convctl_a270_tex0p025_n10` | T270 t0.025 | 150–152.15 (cancelled) | 6,969 | 7 | 0.56 h (32), 18.0 |
| St test, maxCo 0.3125 | `section2d/runs/_jumpst_a180_Co0p3125` | S180 Co0.3125 | 150–152 | 12,964 | 2 (numerics unchanged) | 0.44 h (16), 7.1 |

Hybrid settings (V5):
- `nOuterCorrectors 20` and `residualControl { p { tolerance 1e-3; relTol 0; } }`;
- relaxation of p (field) 0.3 and of U (equation) 0.7 in the non-final iterations, and 1 in the final one;
- mesh, schemes, maxCo and correctors as in the source.

The step follows the flow: 3,096 and 3,368 steps per c/U, against 3,088 and 3,258 in (0). Measured: a step cost
2.76 and 4.20 times one of (a) and (b), on other nodes. The Recommendation had inferred 3–10 times.

**How the loop stopped** (V6; measured).
- In every step, ESI ended the relaxed iterations at the first one whose *last* pressure solve started below 1e-3,
  then ran the final iteration.
- The tested solve differs between the cases:
  - At α 270 (one non-orthogonal corrector) it is the non-orthogonal solve, which starts at 1.6 % of its
    corrector's first. The loop therefore stopped with the iteration's first solve at 0.077, 11 times below
    iteration 1's.
  - At α 180 it is the second corrector's solve, and the first solve stood at 1.2e-3, 735 times below.
- The comment in the two hybrid runs' `fvSolution` ("until the first pressure solve of an iteration starts below
  1e-3") states the intent, not what ESI v2606 did.

**The residual signature comes from the relaxation switch** (V6; measured; the reading inferred). Medians over the
last 10 c/U (the partial control: from 151 c/U).

| | Iteration 1 | Last relaxed | Final | Carry-over | Switch | Ux at the switch | Final, corrector 2 / 1 |
|---|---|---|---|---|---|---|---|
| hybrid, α 270 | 0.835 | 0.077 | 0.793 | ×0.978 | ×14.9 | ×0.911 | 0.077 |
| hybrid, α 180 | 0.898 | 1.2e-3 | 0.641 | ×0.966 | ×742 | ×0.943 | 0.155 |
| partial control (clean case) | 0.822 | 0.077 | 0.779 | ×0.978 | ×14.7 | ×0.908 | 0.085 |

The first three columns give the first pressure solve of each iteration. *Carry-over* is the next relaxed
iteration's first solve over the previous iteration's second-corrector first solve; *switch* is the same ratio into
the final iteration.

- **The jump happens only at the switch.** Between relaxed iterations the pressure residual carries over. Into the
  final iteration it jumps ×15 and ×742, while the momentum predictor's residual does not jump.
- **Reading (inferred).**
  - The same operations separate the two solves in both ratios. Only the relaxation factors differ at the switch, so
    the pressure equation changes there.
  - With U relaxed by α, `rAU` is α/D and `HbyA` carries (1 − α)U. At the state the relaxed iterations reach, the
    unrelaxed equation is therefore out of balance by (1/α − 1) ∇·(φ − S_f·U_f), the divergence of the
    momentum-interpolation part of the face flux.
  - The converged solution of momentum interpolation depends on the relaxation factor (Majumdar, 1988).
  - The signature comes from this switch, not from the noisy state.
- **The clean case shows it at the same size**, though its first solve is 3.6e-5 under the standard numerics
  (source over 140–150 c/U; outer 2 / outer 1 0.56 over 50–150 c/U, T3). Under these settings, the clean test's
  residual parts measure the switch, not the coupling.
- **The final iteration's correctors do contract**: second over first 0.077 and 0.155, against the sources' last
  corrector over first, 0.61 and 1.03 (T3; one corrector step against three, so the contrast holds a fortiori).

**The drag records are smooth; the clean test says not clean** (V7; calculated). Over 151–162 c/U ((0): 150–152
c/U; the clean test over the last 10 c/U, 152–162).

| | First p residual (median) | Steps above 0.1 | σ_w | Clean test | Every-step lag-1 | r.m.s. above St 25 |
|---|---|---|---|---|---|---|
| hybrid, α 270 | 0.835 | 100 % | 2.2e-5 | not clean | 0.99999 | 1.35e-5 |
| its source (140–150 c/U) | 0.726 | 100 % | 0.115 | not clean | | |
| (0) α 270 | | | | | 0.917 | 0.101 |
| hybrid, α 180 | 0.898 | 100 % | 1.4e-5 | not clean | 0.99989 | 9.7e-6 |
| its source (140–150 c/U) | 0.216 | 100 % | 0.0429 | not clean | | |
| (0) α 180 | | | | | 0.839 | 0.0204 |

- **By the README's test neither run is clean.** Both residual parts fail, and they measure the switch (above).
  σ_w passes, about 90 and 140 times below its limit and about 5,000 and 3,000 times below the source's.
- **Above St 25 the every-step drag's r.m.s. is about 7,000 and 2,000 times lower than in (0).** It is measured by
  Welch with Hann windows and a linear detrend per segment, since a whole-record FFT leaks the trend.
- **Reading (inferred).** Changing the PIMPLE iteration settings alone (mesh, schemes and maxCo unchanged) removed
  the force noise: numerical. These runs do not separate the extra iterations from the relaxation. Their steps also
  end one unrelaxed iteration away from a relaxation-dependent state, so they do not show that converging the
  coupling removes the noise. The relaxation variants below take this further.

**Means** (V8; calculated; direction only, as neither run is clean). Every step is weighted by its step.
- **α 270: below the noisy means, and still falling, more slowly.**
  - The means are 0.1759 (151–162 c/U) and 0.1732 (152–162 c/U): −17.4 and −18.6 % against 0.2128, and −19.0 and
    −20.3 % against 0.2172. Both lie below every 10-c/U block mean of both noisy records.
  - Means over whole shedding periods go 0.1928, 0.1804, 0.1703, 0.1640, 0.1591 (152.5–160.9 c/U), and the mean
    lift with them from +0.958 to +0.712.
  - The per-period St goes from 0.556 to 0.633. The noisy source's own shedding periods (67 over 50–150 c/U) give
    St 0.524–1.341 and mean Cl +0.694 to +0.944 (5th–95th percentile).
- **α 180: within 0.2 % so far, but rising, and in another state.**
  - The means are 0.9033 (151–162 c/U) and 0.9048 (152–162 c/U): −0.01 and +0.16 % against 0.9034, inside its
    10-c/U block-mean range (0.9002–0.9108). With the record still rising (+2.6 % per 10 c/U from 152 c/U), these
    are point differences for this window, not a bound, and do not show equality.
  - Per shedding period: St 0.238 and 0.261, mean Cl −1.129 and −1.142. The source's own 21 periods give St
    0.217–0.231 and Cl −1.091 to −1.086 (5th–95th percentile); both hybrid periods lie outside.
- **The settings' own effect on a mean** (partial control; indicative, 1.15 c/U). Over 151–152.15 c/U the clean case
  is 1.31 % below restart (c) in the same window. Against its source's 50–150 c/U mean it is −0.78 %, whose own
  10-c/U block means span −0.18 to +0.20 %; (c) is +0.54 %. Mean lift: +1.142, against +1.125 in (c).
- **Inferred.** The α-270 fall cannot be put down to the noise alone; part may be the settings' own effect.
  Neither difference is a verdict on the noisy means.

**St test** (V9; measured, calculated). Every-step records, 150–152 c/U, numerics unchanged, maxCo 0.3125 against
restart (0) at 0.625; Welch at matched resolution (about 1.6 St).
- **The St does not hold.**
  - At maxCo 0.3125 the drag's and the lift's largest peak at St 25–200 is at St 58.6.
  - For Welch segments of 1,024–8,192 steps the drag's largest peak lies at St 57.0–60.2. At St 28–40 only local
    maxima remain, 2–16 % of its height (St 30–38).
  - The St 28–40 variance falls 17 times (drag) and 36 times (lift).
- **Which way it moves is not shown.**
  - At maxCo 0.625 the drag has two near-equal peaks, St 30.2 (1.00) and 38.2 (0.95); the lift has one, at
    St 38.2. Which drag peak is the larger depends on the estimator: the whole-record periodogram puts it at St 38.0.
  - If the St-58.6 peak continues the St-30.2 peak, its period in steps holds: 108 to 111 (exponent β 0.96 of St
    on the step ratio; 1: period in steps holds).
  - If it continues the St-38.2 peak, it moves ×1.53 (85 to 111 steps; β 0.62).
  - One peak at 0.3125 cannot show which (inferred).
- **By the rule of Recommendation (0)** the component is not physical, because its St does not hold (inferred).
- **Limits.** The run is in its source's state (first-solve median 0.144; the source's 0.137 over 50–150 c/U and
  0.142 over its last 10 c/U). Each comparison rests on one 2-c/U record.

**Cancelled** (16 Dec 2026). Three runs proposed after the first results were cancelled once the logs showed that the
residual signature comes from the relaxation switch. The control ran 0.56 h (V5); the two long runs about the same
time (Slurm).
- **A control**, the hybrid on the clean case for 12 c/U. It could no longer separate the two explanations it was
  for: the switch or the noisy state. Its partial record (`_convctl_a270_tex0p025_n10`) is used above.
- **Two long hybrid runs**, which would have carried the switch for 150 and 100 c/U (to 300 and 250 c/U). Their
  partial records stayed on Unity.

Earlier text these results qualify (left as written; to revise at the next edit):
- Answer 1, and Restart results 'What follows': "numerical (inferred)" has more support. The iteration settings
  alone removed the force noise (V7), and the St 28–40 component's St does not hold (V9).
- Answer 3 and Post-processing, bias "untested": there is now direction-only evidence at α 270 (−17 to −20 %).
  The runs are not clean, and part of the difference may be the settings' own effect.
- Finding 6, α-270 "stationary": true of the noisy record. Under iterated steps the α-270 mean over 151–162 c/U
  lies 17–20 % below the noisy means, and falls through the record (0.1928 to 0.1591 over whole periods).
- Finding 6, "the noisy state may be what keeps them shedding": the hybrid α-180 run is free of the force noise and
  still sheds.
- Restart results, Next step: "20 c/U each" (the runs went 12), and "If not: finer tip-corner cells", which the
  relaxation variants below take up.

## Relaxation variants (16 Dec 2026)

**Design** (proposed and submitted 16 Dec 2026). Each case restarts from its 150-c/U fields for 2 c/U, with the force
written every step, under four PIMPLE settings. Three more settings were added after the first results (below).
Four of the five runs submitted after B2 and A9c were read are in the matrix too (After B2 and A9c).
`src/relax_matrix.py` prints tables W1–W6, the verdicts, the α-270 decision and its checks, and exits non-zero
if a check fails. Its checks cover, for every run:
- one row per logged step, with every sample among them;
- the end time;
- the source;
- the byte identity of `fvSchemes` and `decomposeParDict`, and of `controlDict`, `caseParameters` and
  `fvSolution` apart from their stated entries;
- the PIMPLE and relaxation settings as described.

Runs not yet on this machine print 'pending'.
```
nice -n 10 python3 cfd/analysis/2026-12-16/src/relax_matrix.py --cache "${TMPDIR:-/tmp}/jump_cache"
```

| Setting | PIMPLE settings | α 270 t 0 (noisy) | α 180 maxCo 0.625 (noisy) | α 270 t 0.025 mm (clean) |
|---|---|---|---|---|
| standard | 2 outer iterations, no relaxation | `_jump0_a270_tex0_n10` | `_jump0_a180_Co0p625` | `_jump0_a270_tex0p025_n10` |
| hybrid | as above | `_conv_a270_tex0_n10` (150–152 c/U) | `_conv_a180_Co0p625` (150–152 c/U) | `_convctl_a270_tex0p025_n10` (partial) |
| A | the hybrid, with the final iteration's U factor also 0.7 | `_relaxA_a270_tex0_n10` | `_relaxA_a180_Co0p625` | `_relaxA_a270_tex0p025_n10` |
| B | no equation relaxation; p field 0.3 in the non-final iterations | `_relaxB_a270_tex0_n10` | `_relaxB_a180_Co0p625` | `_relaxB_a270_tex0p025_n10` |
| A9 (added) | A with the U factor 0.9 in every iteration | `_relaxA9_a270_tex0_n10` | `_relaxA9_a180_Co0p625` | `_relaxA9_a270_tex0p025_n10` |
| B2 (added) | B from A9's clean 152-c/U fields | `_relaxB2_a270_tex0_n10` | | |
| A9c (added) | A9 with 4 outer iterations and no `residualControl` | `_relaxA9c_a270_tex0_n10` | `_relaxA9cL_a180_Co0p625` (added after B2; 150–300 c/U, read over 150–152) | `_relaxA9c_a270_tex0p025_n10` (added after B2; 150–160 c/U) |
| A9c2 (added after B2) | A9c from A9's clean 152-c/U fields, B2's start | `_relaxA9c2_a270_tex0_n10` | | |
| std10 (added after B2) | standard, 150–160 c/U | | | `_jump0L_a270_tex0p025_n10` |

- **A** tests the reading above: with the same U factor in every iteration, the pressure equation does not change
  at the switch.
- **B** tests whether the unrelaxed coupling converges at all. A field factor does not move the converged point, so
  a converged B step is the standard model's own step.
- **B's tolerance on the tested solve** is 1e-5 for stage 2, whose tested solve is the non-orthogonal one, about
  1 % of the iteration's first. Section2d keeps 1e-3. Both then stop near a first solve of 1e-3.

**Rules.** The four verdict rules were set in `relax_matrix.py`'s docstring before the results were read; the
What-follows rules only in this README. The first steps' residuals were looked at while the runs went.
- **A removes the switch** if the final iteration's first solve, over the last relaxed iteration's second-corrector
  first solve, is below 2 (median). The hybrid gives 15 and 742.
- **B converges** if no step prints 'not converged' and the final iteration's first solve is below 0.01 (median).
- **Clean, by the 2-c/U form of the clean test:** over 151–152 c/U, the step's first solve below 0.01 (median) and
  under 5 % of steps above 0.1; σ_w of the samples over 150–152 c/U below 0.002.
- **A setting leaves a clean mean in place** if the clean case's mean over 151–152 c/U is within 0.5 % of the
  standard run's over the same window.
- **What follows:**
  - If B converges and is clean at α 270 and α 180, and leaves the clean mean in place: long B runs (α 270
    150–300 c/U, α 180 150–250 c/U).
  - A long record is settled when each of its last three 25-c/U means differs from the one before by less than
    0.5 %, and the changes are not all in one direction. If it is not settled at the end, its last 25-c/U mean is
    given with its trend as a bound, and no verdict.
  - If B does not converge: A's clean-case shift bounds its relaxation dependence. Long A runs only if that shift
    is within 0.5 %; otherwise the lever is finer wall cells.

**Results** (W1–W4; measured, calculated).
- **Scope.** All runs but B at α 270 t 0 (diverged) ran to 152 c/U on 16 Dec 2026, US Eastern; the logs and
  `hpc_jobs.jsonl` give UTC, 17 Dec.
- **Windows.** Solver and means over 151–152 c/U (a 1-c/U skip); σ_w over the samples of 150–152 c/U.
- **Limit.** One c/U is under one shedding period (St about 0.6 at α 270, 0.24 at α 180). The means therefore
  compare settings over one window, not settled values.

| Case | Setting | Iterations per step | First p residual (median) | Switch | Ux carried into the final iteration | σ_w | Mean Cd | Against standard |
|---|---|---|---|---|---|---|---|---|
| α 270 t 0 | standard | 2 | 0.731 | | 0.422 (outer 2 / 1) | 0.134 | 0.20149 | |
| | hybrid | 7 | 0.829 | 14.89 | | 5.17e-4 | 0.20298 | +0.74 % |
| | A | 2 | 1.92e-4 | 1.01 | 0.316 | 5.38e-5 | 0.19307 | −4.18 % |
| | B | diverged in its first step | | | | | | |
| | A9 | 2 | 2.49e-4 | 1.28 | 0.108 | 6.08e-5 | 0.20386 | +1.17 % |
| | B2 (153–154 c/U) | 11–20 | 4.13e-4 | 1.08 | 0.000 | 4.76e-6 | 0.20510 | |
| | A9c | 4 | 2.88e-4 | 1.06 | 0.002 | 2.29e-5 | 0.20737 | +2.91 % |
| α 180 | standard | 2 | 0.205 | | 0.036 (outer 2 / 1) | 0.0245 | 0.90216 | |
| | hybrid | 17 | 0.896 | 738.0 | | 2.79e-5 | 0.88780 | −1.59 % |
| | A | 2 | 5.65e-4 | 0.72 | 0.311 | 3.13e-6 | 0.87682 | −2.81 % |
| | B | 2 | 1.04e-3 | 0.83 | 0.001 | 4.90e-6 | 0.87744 | −2.74 % |
| | A9 | 2 | 8.05e-4 | 0.77 | 0.105 | 3.34e-6 | 0.87832 | −2.64 % |
| α 270 t 0.025 (clean) | standard | 2 | 4.39e-5 | | 0.001 (outer 2 / 1) | 2.38e-7 | 0.16092 | |
| | hybrid | 7 | 0.822 | 14.75 | | 1.51e-6 | 0.15874 | −1.36 % |
| | A | 2 | 1.10e-5 | 2.41 | 0.301 | 1.50e-5 | 0.16184 | +0.57 % |
| | B | 2 | 4.27e-5 | 1.60 | 0.001 | 2.61e-6 | 0.16092 | −0.00 % |
| | A9 | 2 | 1.27e-5 | 2.07 | 0.100 | 1.06e-5 | 0.16124 | +0.20 % |

- The first p residual is the step's first solve (iteration 1).
- The Ux column is the final iteration's momentum-predictor initial residual over iteration 1's; for the standard
  runs it is outer iteration 2 over 1.
- B2 restarted at 152 c/U: its solver and means are over 153–154 c/U and its σ_w over 152–154 c/U. The standard
  restart `_jump0` (150–152 c/U) does not cover that window, and no standard run starts from A9's 152-c/U fields.
  B2 and A9c are read in After B2 and A9c.
- **B at α 270 t 0 diverged in its first step**, from the noisy fields.
  - Its outer iteration did not converge in 20 iterations.
  - The Ux initial residual fell from 9.1e-6 to 2.4e-6, then rose ×1.61 per iteration (median, from iteration 4) to
    4.7e-3.
  - Co_max reached 121,022, and the step fell from 6.8e-7 s to 1.4e-11 s (median 1.1e-10 s over the 402 later
    steps). It was cancelled after 404 steps, still at 150.0003 c/U.

By the rules:
- **A removes the switch** at α 270 t 0 (1.01) and α 180 (0.72), and so does A9 (1.28 and 0.77). On the clean case
  the ratios are 2.41 and 2.07, above the rule's 2. They are ratios between residuals near 1e-5, about five orders
  below the hybrid's, but by the rule the switch is not removed there.
- **B converges** at α 180 and on the clean case, and is clean in both. The final iteration's first solve is
  3.2e-4 and 2.4e-5, and no step is unconverged.
- **Clean, by the 2-c/U form:** every A, B and A9 run that finished, both noisy cases included.
- **Clean mean in place:** B (−0.00 %) and A9 (+0.20 %) leave it there. A (+0.57 %) and the hybrid (−1.36 %) move
  it by more than 0.5 %.
- **By these rules, the outcome is finer wall cells:** B failed at α 270, and A's clean-case shift is above 0.5 %.

The two settings that are clean everywhere differ in one more respect, measured after the rules were applied:
- **A and A9 converge the pressure but not the momentum.** ESI's `residualControl` tests only p. Each final iteration
  therefore starts with 1 − α of the step's momentum imbalance (0.30–0.32 for A, 0.10–0.11 for A9; B 0.001), and
  the step ends short of its momentum solution.
- **The records show it as slower flow** (W4, lift stretched in time about the restart):
  - At α 180, A fits B with k 0.832, i.e. it evolves 17 % slower (r.m.s. difference 4.8e-4, against 1.6e-3
    unstretched). A9 fits B with k 0.992.
  - At α 270, A fits A9 with k 0.862.
  - The clean case's lift barely moves over the window, so it gives no timing.
- **On the clean case the shifts are a transient** (W3, 0.1-c/U blocks against the standard run):
  - A goes from +1.10 to −0.07 %, and A9 from +0.53 to −0.13 %; both cross zero near 151.6–151.8 c/U.
  - B stays within 0.01 % in every block.
  - The +0.57 % and +0.20 % are therefore values of one window, not offsets of a converged solution.

Readings (inferred):
- **The noisy state is the unrelaxed coupling failing to converge at these walls.** This is measured at α 180,
  where B converges its steps, removes the noise and equals the standard run on the clean case. At α 270 it is
  inferred from A and A9, which converge a relaxed, momentum-lagged coupling. The standard runs show the failure
  directly: outer 2 / outer 1 is 1.01–1.03 (T3), and at α 270 the momentum predictor's residual in outer 2 is 0.42
  of outer 1's (W1).
- **The per-step cost is about the standard's.** At α 270, A and A9 take 0.143 and 0.176 s against 0.160 s (32
  ranks); at α 180, A, B and A9 take 0.054, 0.087 and 0.057 s against 0.077 s (16 ranks). These are whole-run wall
  times, each on a different node.
- **The hybrid's residual signature came from its switch**, as the Iterated-step results say (The residual
  signature comes from the relaxation switch).
- **A and A9 differ by 5.6 % at α 270 t 0, mostly through A's slower dynamics** (k 0.862), not a converged-solution
  offset. The 1/α − 1 scaling of a converged-solution offset (Majumdar) is not shown by these runs.
- **The differences from the noisy standard runs are no verdict on the noisy means.** For A, B and A9 they are −4.2
  to +1.2 % at α 270 and −2.8 to −2.6 % at α 180, one c/U after the restart and inside the transition from the
  noisy state.

**What followed** (16 Dec 2026). It departs from the rules:
- **B's rule applied at α 180 alone.** B converges there, is clean and leaves the clean mean in place, and its step
  is the standard model's own.
- **At α 270, two tests not foreseen by the rules.**
  - B2 restarts B from A9's clean 152-c/U fields. B diverged only from the noisy fields, and its stability from a
    clean state is untested.
  - A9c converges A9's momentum with 4 outer iterations a step, leaving about 0.1⁴ of the imbalance.
- **A long A9 run at α 270 is kept running as context** until B2 and A9c are read.
- **Cancelled:**
  - A long A run at α 270 and a long A9 run at α 180, submitted as calibration, once the momentum lag was found.
    Their calibration (A against A9, A9 against B) would mostly have measured the lag.
  - The first long B run at α 180 (to 250 c/U), resubmitted to 300 c/U so that the settled test's three changes
    come after the first 25-c/U block, which holds the transition.

| Run | Folder in `cfd/` | Status | Estimated cost |
|---|---|---|---|
| B at α 180, 150–300 c/U | `section2d/runs/_relaxBL_a180_Co0p625` | the α-180 answer if it settles | about 12 h on 16 ranks |
| B2 at α 270, 152–154 c/U | `stage2/runs/_relaxB2_a270_tex0_n10` | test: B from a clean state | 1–2 h on 32 ranks |
| A9c at α 270, 150–152 c/U | `stage2/runs/_relaxA9c_a270_tex0_n10` | test: A9 with its momentum converged | under 1 h on 32 ranks |
| A9 at α 270, 150–300 c/U | `stage2/runs/_relaxA9long_a270_tex0_n10` | context (momentum-lagged) | about 23 h on 32 ranks |

The costs are calculated from W1's s/step times steps per c/U times c/U; B2's assumes up to the 1.1 s per step of B's
19-iteration steps at α 270.

Set now, before B2 and A9c are read:
- **If B2 converges and is clean (2-c/U form over 153–154 c/U):** a long B run at α 270, from B2's end. Its settled
  mean is the α-270 answer, and the α-270 texture changes are given against it. B equals the standard run on the
  clean case, so the textured runs (clean under the standard numerics) and the B reference then share the same
  model.
- **If B2 fails and A9c is clean with its momentum carry below 0.01:** a long A9c run at α 270, as the α-270 answer
  with the clean case's A9c shift stated.
- **Otherwise:** finer wall cells, the rules' outcome.

## After B2 and A9c (16 Dec 2026)

Both ran to their end time on 16 Dec 2026, US Eastern (W1, W2, W4; measured, calculated).

**B2 runs stably from a clean state but does not converge by the rule** (measured). This answers What followed's
"its stability from a clean state is untested": over its 2 c/U the step stays at 6.70–6.73e-7 s and Co_max at
2.50 (largest 2.503). 13 % of its steps reach the iteration cap, all but the restart step within 8 % of the
tolerance at their last test.
- **839 of its 6,219 steps reach the 20-iteration cap** and print 'not converged'. The rest converge in 11–19
  iterations (median 13).
- **ESI tests iterations 1–18 only.** No step converges in 20. On 423 of the 838 capped steps after the first,
  iteration 19's tested solve is below 1e-5, yet they print 'not converged': iteration 19, which precedes the forced
  final iteration, is not tested. Iteration 1 is: B on the clean case converges in 2.
- **Apart from the restart step (152.0003 c/U), the capped steps fall in two stretches:** 152.835–153.048 c/U (606
  of its 661 steps capped) and 153.857–153.968 c/U (232 of 345). The iteration count rises and falls with a period
  of about 1 c/U.
- **On the 838 capped steps after the first, iteration 18's tested solve is 1.000–1.079e-5,** within 8 % of the
  tolerance. Near the cap it falls about 5 % per iteration (iteration 18 over 17, median 0.948).
- **B2 is clean over 153–154 c/U.** Its first solve is 4.1e-4 (median), no step is above 0.1 (in the whole log,
  only the restart step), and σ_w is 4.8e-6. Its final iteration's first solve is 9.5e-6, and its momentum carry
  is 0.000.
- **It costs 0.75 s a step,** 4.7 times the standard run's 0.16 s (32 ranks; whole-run wall times, each on a
  different node).

**An asymmetry in B's tolerance** (measured). It corrects the Design note that both tolerances "stop near a first
solve of 1e-3", and its premise.
- **The premise was** that stage 2's tested solve stays about 1 % of the iteration's first.
- **Section2d, where the design held:** B at α 180 stops at its first test, with a first solve of 1.04e-3 and a
  tested solve 0.37 of it (3.9e-4; medians, 151–152 c/U). 6,510 of its 6,516 steps converge in 2 iterations.
- **Stage 2, B2:** the tested solve is 0.30 of the iteration's first at iteration 1 and 0.84 at the last tested
  iteration (medians of the per-step ratios, whole log; 0.34 and 0.94 over 153–154 c/U). The last tested
  iteration's first solve is 1.1e-5 (median), about 90 times below the intended 1e-3.
- **Stage 2, B on the clean case,** stops at its first test because its tested solve there is 0.06 of the first
  (median, 151–152 c/U), with the step starting at 4.3e-5. The premise fails there too (6 %, not 1 %), without
  consequence.

**A9c converges the momentum, as designed, though less fast than the design's factor** (measured, calculated).
- 4 iterations a step, switch ratio 1.06.
- Momentum carry 0.002, about twice the 0.1³ = 0.001 that a factor 0.9 alone gives over three iterations. Its
  per-iteration ratios are 0.107, 0.117 and 0.176 (medians, 151–152 c/U); A and A9 sit within 8 % of their 1 − α.
- Clean over 151–152 c/U: first solve 2.9e-4, no step above 0.1 (in the whole log, only the restart step), σ_w
  2.3e-5.
- 0.21 s a step, 1.3 times the standard's (whole-run wall times, different nodes).
- It runs at about A9's pace: k 1.022–1.024 against A9 (W4, with 4 and 3 frequency bins kept; see the note on W4
  below).

**A second asymmetry: A9c is not held to B's test** (measured).
- A9c has no `residualControl`. Its tested solve after iterations 1–3 is 9.2e-5, 2.0e-5 and 3.2e-5 (medians,
  151–152 c/U) and never below 1e-5, so it would fail B's test on every step.
- Its final iteration starts at a pressure residual of 8.4e-5, against B2's 9.5e-6 (medians; the windows and start
  states differ).
- "Converges" for A9c therefore means its momentum (carry 0.002), with its pressure below A and A9's tolerance of
  1e-3 but not at B2's level.

**The decision.** It was set in What followed before B2 and A9c were read, and `relax_matrix.py` prints it. The rule
was committed in 6fae8bb at 21:49 EST, after both runs had started (21:45–21:46) and before any of their output was
read: the first look, at their early steps, followed the push.
- **B2 fails 'converges'** (measured). Its 839 capped steps come from the 1e-5 tolerance, which by the first
  asymmetry is a stricter test than the design intended (inferred).
  - On B2's recorded residuals, a tolerance of 1.1e-5 would leave only the restart step capped, and 4e-5 none
    (calculated; a run at another tolerance would take other steps).
  - The restart step's tested solve, in its tested iterations (1–18), never falls below 3.8e-5. B2 therefore fails
    the rule as written at any tolerance below that (calculated).
- **A9c is clean, with a momentum carry of 0.002,** below 0.01 (measured).
- **The decision is kept as set: a long A9c run at α 270, as the α-270 answer, with the clean case's A9c shift
  stated.**
  - Re-reading the rule at another tolerance after the results would be a departure.
  - A B run stopped at the intended point would take about 2 iterations a step (inferred). B2's iteration-1 first
    solve is 4.0e-4 (median) and at or above 1e-3 on only 18 steps after the first (largest 5.6e-3). That run
    would follow a different trajectory, untested at α 270.
  - A9c2 against B2 (below) compares A9c with the most converged B, from the same fields over one window
    (proposed). It is not the long B run the first branch called for. One c/U is under one shedding period
    (Results, Limit), and α 270 has no long B run to compare settled means, as α 180 has (an asymmetry).

**Runs submitted 16 Dec 2026** (after the decision):

| Run | Folder in `cfd/` | Role | Estimated cost |
|---|---|---|---|
| A9c at α 270, 152–302 c/U | `stage2/runs/_relaxA9cL_a270_tex0_n10` | the α-270 answer, if it settles (the decision) | about 28 h on 32 ranks |
| A9c on the clean case, 150–160 c/U | `stage2/runs/_relaxA9c_a270_tex0p025_n10` | the clean-case A9c shift (the decision) | about 1 h on 32 ranks |
| std10: the standard on the clean case, 150–160 c/U | `stage2/runs/_jump0L_a270_tex0p025_n10` | the shift's reference over the same window | under 1 h on 32 ranks |
| A9c2: A9c from A9's 152-c/U fields, 152–154 c/U | `stage2/runs/_relaxA9c2_a270_tex0_n10` | added: A9c against B2 from the same fields | under 1 h on 32 ranks |
| A9c at α 180, 150–300 c/U | `section2d/runs/_relaxA9cL_a180_Co0p625` | added: A9c against B where B converges | about 11 h on 16 ranks |

- **Estimated costs** are the restart tool's, at the s/step given to it. Measured s/step: 0.22 s for the α-270 A9c
  (W1: 0.21 s), 0.25 s for A9c2, and 0.08 s for std10 (W1's standard on the clean case: 0.069 s). Assumed: 0.1 s
  for the clean-case A9c and 0.08 s for the α-180 A9c (W1 has no A9c row on the clean case or at α 180).
- **Every A9c run carries the setting's entries,** copied from the tested A9c: `nOuterCorrectors 4`, no
  `residualControl`, and its `relaxationFactors`. The α-180 run keeps section2d's other PIMPLE entries.
- **std10 has `_jump0`'s fields and numerics, but its writes are aligned to 160 c/U, not 152.** Its step sizes
  are therefore expected to differ slightly from `_jump0`'s from the first step (inferred). The check below tests
  whether its mean repeats `_jump0`'s.
- **The long A9 run at α 270 is kept as context** (`_relaxA9long_a270_tex0_n10`, 150–300 c/U). Its settled mean
  against A9c's is to show the combined effect, on a long mean, of the momentum lag (carry 0.108 against 0.002) and
  of A9's looser pressure (final iteration's first solve 1.7e-4 against 8.4e-5) (proposed). Their last 100 c/U are
  200–300 and 202–302 c/U.

**Rules for these runs.** They were set before any of the runs was read. The commit that adds this section precedes
the first pull of their output.
- **A9c matches B at α 270** if A9c2's mean Cd over 153–154 c/U is within 0.5 % of B2's (`relax_matrix.py`, W5
  and the verdicts). Otherwise the difference is stated with the α-270 answer. B2 is the reference although it
  fails 'converges' (a departure, stated). All its steps but the restart step meet the 1e-5 test to within 8 %,
  and it is the most converged α-270 run.
- **A9c's clean-case shift** is its mean Cd over 159–160 c/U against std10's over the same window (W6).
  - This departs from the first rules' clean-mean window, 151–152 c/U against `_jump0`, because W3 shows A's and
    A9's shifts over 151–152 to be transients. `relax_matrix.py` prints both; the 159–160 value is the one stated
    with the α-270 answer.
  - As the decision rule says, the shift is stated, not a gate (unlike the first rules' 'Long A runs only if that
    shift is within 0.5 %'). Within 0.5 %, the clean mean is in place.
  - If std10 does not repeat `_jump0` within 0.05 % (below), the shift is given with that repeat difference as its
    resolution.
- **A9c matches B at α 180** if both parts hold:
  - (i) its mean Cd over 151–152 c/U is within 0.5 % of that of B's 2-c/U run (`_relaxB_a180_Co0p625`);
  - (ii) both long runs (`_relaxBL_a180_Co0p625`, `_relaxA9cL_a180_Co0p625`) end settled, and their settled means
    are within 0.5 %.

  Part (i) alone does not separate the settings at α 180: A, with a momentum carry of 0.31, is within 0.07 % of B
  there (W2). If either long run does not settle, no match is claimed, and both differences are stated.
  `long_runs.py` prints both parts and the verdict.
- **std10 repeats `_jump0`** if its mean Cd over 151–152 c/U is within 0.05 % of `_jump0`'s (a check in
  `relax_matrix.py`).
- **The settled rule above applies to each long run.**
  - A settled run's mean is its step-weighted mean over the four 25-c/U blocks the test compares (its last
    100 c/U).
  - The "trend" of a run not settled at its end is its last block-to-block change. It is stated with the last
    25-c/U mean, and no verdict is drawn.
  - A long run that stops before its end time is continued from its last write. If it cannot be, its complete
    blocks are read as an unsettled run.
  - `src/long_runs.py` prints the blocks, the verdicts and the pairs; a run still going prints its complete blocks.
    ```
    nice -n 10 python3 cfd/analysis/2026-12-16/src/long_runs.py --cache "${TMPDIR:-/tmp}/jump_cache"
    ```

**A note on W4** (calculated). The time-stretch fit low-passes each 2-c/U lift record below St 2. Its frequency
bins are St 0.5 apart, so St 2 is itself a bin, and whether that bin is kept flips with a 0.1 % difference in the
step. The α-180 records kept it (4 bins), the α-270 records did not (3), and the k values in Results used those.
W4 now prints k with 3 and with 4 bins for every pair:
- α 180: A on B 0.806–0.832, A9 on B 0.992–0.994;
- α 270: A on A9 0.854–0.862, A9c on A9 1.022–1.024, A9c on A 1.100.

The readings stand: A runs 14–19 % slower and A9 within 1 % of B. W2 no longer prints the first lift extremum
after the restart. On a 2-c/U record it moves with the bins kept (α-180 standard: 150.206 c/U with 4 bins,
151.191 with 3). None was quoted, and W4 gives the timing.

**A note on σ_w** (calculated). `jump_diagnosis.sigma_white` includes the Nyquist bin or not, depending on the
floating-point rounding of the band edge. With the bin, σ_w differs by 0.3–1.7 % in the five rows checked (B2, A9
and A9c at α 270 t 0, the standard at α 270 t 0, and B on the clean case). No verdict depends on it (limit 0.002).

**Earlier text these results qualify** (left as written; to revise at the next edit):
- Design: "Each case restarts from its 150-c/U fields for 2 c/U". B2 and A9c2 restart at 152 c/U, std10 and the
  clean-case A9c run 10 c/U, and the α-180 A9c 150 c/U.
- Design: stage 2's tested solve is "about 1 % of the iteration's first", and "Both then stop near a first solve of
  1e-3". Neither holds for B2 (above).
- Results, Scope: "All runs but B at α 270 t 0 (diverged) ran to 152 c/U". B2 ran 152–154 c/U.
- Results, Windows: "Solver and means over 151–152 c/U". B2's are over 153–154 c/U.
- Results, W4 readings: "A fits B with k 0.832, i.e. it evolves 17 % slower", "A9 fits B with k 0.992" and "A fits
  A9 with k 0.862". They are 0.806–0.832, 0.992–0.994 and 0.854–0.862 (the note on W4).
- Readings: "The per-step cost is about the standard's". B2 costs 4.7 times and A9c 1.3 times the standard's.
- What followed: B's "stability from a clean state is untested". B2 ran stably (above).
- What followed: the A9 run is kept "until B2 and A9c are read". It stays as context (above).
- Open points: "B2 and A9c test the rest". They are read above.

## Runs added after B2 and A9c: first results (17 Dec 2026)

A9c2, std10 and the clean-case A9c ran to their end time. The long α-180 A9c run is read over its first 2 c/U (W1–W6;
measured, calculated). By the local files' change times, their output was pulled from 00:41:45 to 00:45:17 EST,
after the rules were committed (41555bc, 00:41:36).

| Case | Setting | Iterations per step | First p residual (median) | Switch | Ux carry | σ_w | Mean Cd | Against |
|---|---|---|---|---|---|---|---|---|
| α 270 t 0 | A9c2 (153–154 c/U; σ_w over 152–154) | 4 | 2.78e-4 | 1.06 | 0.002 | 5.73e-6 | 0.20279 | B2: −1.13 % |
| α 180 | A9c (151–152 c/U) | 4 | 9.02e-4 | 1.09 | 0.001 | 4.26e-6 | 0.87864 | B: +0.14 % |
| α 270 t 0.025 (clean) | std10 (151–152 c/U) | 2 | 4.39e-5 | | 0.001 (outer 2 / 1) | 3.04e-7 | 0.16092 | `_jump0`: −0.0006 % |
| | A9c (151–152 c/U) | 4 | 8.92e-6 | 1.10 | 0.001 | 4.42e-6 | 0.16118 | standard: +0.16 % (the first rules' window) |

All four are clean by the 2-c/U form.

By the rules (After B2 and A9c). Each bold verdict is the rule's, on the unstretched means. The sub-bullets add
analyses made after reading, to weigh the verdicts; none changes one. These are W5's stretches, stretched blocks and
whole-record means, W6's lift rows, A9c's block values and the 150–160 mean, and the std10 step differences. The
drag-fit stretch is a signal chosen after reading.
- **A9c does not match B at α 270.** A9c2's mean Cd over 153–154 c/U is 1.13 % below B2's (calculated; limit
  0.5 %). This unstretched value is the one stated with the α-270 answer.
  - The window is under one shedding period. By 0.2-c/U block from the restart the difference runs +0.54, +0.63,
    +0.88, +1.00, +0.42, −0.94, −1.80, −1.74, −1.08 and −0.08 %. Over the whole 152–154 c/U it is −0.23 % (W5).
  - A uniform time stretch removes part of it (calculated, W5). W4's fit on the lift gives k 0.980. Stretched by
    it, A9c2's drag is 0.87 % below B2's over 153–153.96 c/U (1.19 % unstretched over the same steps). The fit on
    the drag gives k 0.954–0.956, which leaves 0.47–0.50 % over 153–153.91 c/U (1.26 % unstretched). The two
    signals give different paces, and the lift fit is weak here: its stretch cuts the r.m.s. difference by 15–17 %
    (W4).
  - What the stretch leaves is not a constant offset. After the drag's stretch the difference still runs from
    +0.49 % over the first 0.2 c/U to −1.17 % at the window's end. By 0.2-c/U block it is +0.49, +0.27, +0.06,
    +0.19, +0.44, +0.29, −0.21, −0.69, −0.92 and −1.17 %.
  - Neither a uniform stretch nor a constant offset accounts for the difference. The two records differ in timing
    and in the shape of the cycle, and one window cannot separate the two (inferred).
- **The clean-case A9c shift is +0.39 % over 159–160 c/U** (W6; limit 0.5 %): the clean mean is in place.
  - By 1-c/U block it runs between −0.32 and +0.39 %. Over the whole 150–160 c/U it is +0.077 %.
  - Both runs carry the clean case's slow oscillation. In the source, its lift peaks at St 0.061 (the source's
    results.json; Restart results (c)), a period of about 16 c/U, longer than the record. std10's 1-c/U lift means
    rise from 1.1197 (150–151 c/U) to 1.1290 (153–154) and fall to 1.1011 (159–160). Its drag means lie between
    0.15942 and 0.16092.
  - A9c runs ahead of std10 in that oscillation (W6). Its lift peaks over 152–153 c/U (1.1273), std10's over 153–154
    (1.1290). Its drag turns up after 157–158 c/U (0.15950, 0.15987, 0.16008), while std10's stays flat (0.15942,
    0.15946).
  - The shift therefore varies with the oscillation's phase, and the +0.39 % is one phase of it, not a value after a
    transient (inferred). W3 does show A9c's 151–152 transient. What does not hold for A9c is the rule's premise
    that the shift has settled once that transient has passed (inferred). The outcome, in place, holds in every
    1-c/U block.
- **std10 repeats `_jump0`.** Its mean Cd over 151–152 c/U is 0.0006 % below `_jump0`'s (limit 0.05 %).
  - Its steps differ from `_jump0`'s by a relative 6.2e-5 at the first step, 7.1e-5 (median) and at most 2.6e-4
    over 150–152 c/U (measured).
  - The cause is the different write alignment (inferred).
- **A9c at α 180: part (i) holds.** Its mean Cd over 151–152 c/U is 0.14 % above B's (limit 0.5 %), and its lift is
  0.23 % larger in magnitude. Part (ii) waits for both long runs.
  - Part (i) alone does not separate the settings (After B2 and A9c). Over the same window A is 0.07 % below B and
    A9 0.10 % above, so A9c is the farthest of the three.
  - Here the difference is a level: +0.13 to +0.15 % in every 0.2-c/U block after the first, and +0.13 to +0.16 %
    after the drag's stretch (W5).
  - The lift and the drag put A9c's pace against B on opposite sides of 1 (k 1.032–1.034 and 0.976–0.986), so the
    pace is not determined here.

**Costs** (measured). Wall time per step is from each log (the α-180 A9c over its first 2 c/U). By the logs' host
lines, each compared pair ran on different nodes.
- A9c2: 0.18 s a step (32 ranks), against B2's 0.75 s.
- A9c at α 180: 0.14 s (16 ranks), 1.6 times B's 0.087 s.
- The clean-case A9c: 0.14 s, 2.1 times std10's 0.066 s.

**For the α-270 answer** (proposed). If the long A9c run settles, its settled mean is the answer. The rules (41555bc)
give it with:
- the clean-case shift, +0.39 % over 159–160 c/U;
- A9c2's −1.13 % from B2 over 153–154 c/U, against a B2 that fails 'converges'.

Added after reading, to weigh them:
- **The clean-case shift's range is not a bound.** Its block range (−0.32 to +0.39 %) and its 150–160 mean
  (+0.077 %) cover 10 c/U, about 0.6 of the slow oscillation's period.
- **The A9c2 difference is one window,** under one shedding period, and neither a uniform stretch nor a constant
  offset.
- **α 270 has no long B run, while α 180 has one.** A match at α 180 carries over to α 270 only by inference, and
  the two cases differ:
  - the two pairs start from different states and windows. At α 180 it is the noisy 150-c/U fields over 151–152 c/U;
    at α 270, A9's clean 152-c/U fields over 153–154 c/U;
  - at α 180, A9c and B differ by a flat level.
- **The long run starts from A9c's own 152-c/U fields,** reached from the noisy 150-c/U state. A9c2 and B2 start from
  A9's fields.

If it does not settle, its last 25-c/U mean is given with its trend, and no verdict (the settled rule).

**Earlier text these results qualify** (left as written; to revise at the next edit):
- Cases: T270 t0.025 "then steady"; Findings: "settled steady (Cd 0.160)". It is not steady:
  - its lift oscillates at St 0.061, with a standard deviation of 0.0066 (the source's results.json);
  - std10's 1-c/U lift means span 1.1011–1.1290 over 150–160 c/U.
- After B2 and A9c, Rules: the 159–160 window was chosen because W3 shows the 151–152 shifts to be transients. For
  A9c on the clean case the difference follows the slow oscillation and does not decay over 10 c/U (inferred).

## Long runs: first results (17 Dec 2026)

`long_runs.py` (L1, L2; measured, calculated). The long B run at α 180 ended at 05:30 EST and was read after the rules
were committed (41555bc). The other three long runs are still going.

**B at α 180, maxCo 0.625, settles** (150–300 c/U, `_relaxBL_a180_Co0p625`).
- Its 25-c/U means are 0.87807, 0.88224, 0.88393, 0.88382, 0.88397 and 0.88422. The last three changes, −0.01, +0.02
  and +0.03 %, meet the settled rule. After leaving the noisy state the mean rises for 50 c/U (+0.48 % into the
  second block, +0.19 % into the third), then holds.
- **Settled mean Cd 0.88398** over 200–300 c/U (calculated). The lift's block means lie between −1.0731 and
  −1.0794.
- It sheds at St 0.225 in every block and is clean throughout (σ_w 4.0–4.7e-6). No step prints 'not converged'.
- It took 0.056 s a step on 16 ranks (27,804 s over 492,380 steps).

**What it answers.**
- **At maxCo 0.625, the α-180 value under converged steps is Cd 0.884** (this run's settled mean). The noisy record
  at the same step gives 0.903 over 50–150 c/U (its results.json; the report's value), 2.2 % higher, at the same St
  (0.224) (calculated; the windows differ).
- **At α 180 and maxCo 0.625, the noisy state biases the mean by about +2 %** against converged steps (inferred from
  the two windows). The noisy mean at maxCo 0.3125 (0.930) stays untested until the run below.
- **From the noisy run's 150-c/U fields, converged steps at maxCo 0.625 reach a shedding state**: St 0.225, at the
  noisy record's St, and Cd 0.884, settled over the last 100 c/U. It is not the hybrid's state (St 0.24–0.26,
  per-period mean Cl −1.13 to −1.14; Iterated-step results), and not the steady one (maxCo 1.25: Cd 1.22).
- **Its limit:** it shows the state that converged steps reach, or keep, from that start, which was already
  shedding. It does not exclude the steady state at maxCo 0.625 from another start.
- **Part (ii) of 'A9c matches B at α 180'** waits for the long A9c run (about 18:30 EST).

**Next: the last halving at α 180** (proposed; the rules are set before the run is read).
- The report gives the α-180 change over the last halving (maxCo 0.625 to 0.3125) as +2.9 %, from two noisy records
  whose run health it calls unverified.
- **The run:** B at maxCo 0.3125, restarted from BL's settled 300-c/U fields for 150 c/U
  (`section2d/runs/_relaxBL_a180_Co0p3125`, 300–450 c/U). About 15–24 h on 16 ranks, from BL's 0.056 s and the
  2-c/U B run's 0.087 s a step.
- **Rules:**
  - If it settles by the settled rule and no step prints 'not converged', the last halving's change at α 180 is its
    settled mean against BL's (0.88398). This replaces the noisy +2.9 % in the report.
  - If it does not settle, its last 25-c/U mean against 0.88398 is given with its trend, and no verdict.
  - If any step prints 'not converged', the run is reported as not converged and gives no value.
  - `long_runs.py` prints the verdict.
- **Its limit:** it starts from BL's shedding state. It tests whether that state holds at half the step, not which
  state a run from another start would select.

**Earlier text these results qualify** (left as written; to revise at the next edit):
- Answer 3: "Whether the noisy state biases them is **untested**". At α 180 and maxCo 0.625 it is tested: about
  +2 % (above).
- Recommendation, Post-processing: "any bias from the noisy state is untested until restarts (a) and (b)". The same.
- Restart results, What follows: "A bias from the noisy state stays untested". The same.
- Restart results: "Which α-180 state is the model's answer at small steps stays open". At maxCo 0.625, from the noisy
  start, converged steps reach a shedding state (above).
- What followed: "the first 25-c/U block, which holds the transition". The mean kept rising into the third block.
- Open points: 'Which α-180 state …' and 'Whether the noisy state biases the means'. Both are answered for α 180 at
  maxCo 0.625, from the noisy start (above). The long B run had the second candidate's settings but did not reach the
  hybrid's state.

## The α-270 A9c run: extension and its rule (24 Dec 2026)

Set before the extension is read. The long A9c run at α 270 (152–302 c/U) ended unsettled by the settled rule: its
last three 25-c/U changes are −1.04, +0.24 and +0.64 % (calculated from its every-step record; the scripted
`long_runs.py` verdict follows with the rest of the long runs). Its drag sheds at St 0.70 (standard deviation 31 % of
its mean over 202–302 c/U), and the 25-c/U means carry a modulation of about ±0.6 % about their 100-c/U mean (0.16517).
A run that keeps such a modulation meets the 0.5 % rule only by chance, so a longer run under that rule alone would be
optional stopping.
- **The run:** `stage2/runs/_relaxA9cLx_a270_tex0_n10`, the same settings from the 302-c/U fields, 302–402 c/U
  (Unity job 3691669, about 25 h on 32 ranks).
- **Rule (a departure from the settled rule, stated):** the α-270 value is the step-weighted mean Cd over 202–402 c/U,
  given with the batch standard error of its eight 25-c/U blocks. The settled rule is still applied to the joined
  record and reported. If the eight block means show a trend (the 95 % interval of a straight-line slope through them
  excludes zero), the value is given with that trend and no verdict.

## Long runs: results (24 Dec 2026)

The long runs and the half-step run ended on Unity on 17–18 Dec 2026 (US Eastern). The long B run at α 180 was pulled
and read on 17 Dec (Long runs: first results); the others were pulled on 24 Dec. `long_runs.py` prints L1–L3 and
writes `out/long_runs.csv` (measured, calculated).

**α 180: settled, and the last halving is −0.015 %** (rules of 41555bc and 68f5111).
- **B at maxCo 0.3125** (300–450 c/U) settles. Its last three changes are −0.02, +0.04 and −0.05 %, its settled mean
  is 0.88385 over 350–450 c/U, and no step prints 'not converged'.
- **Against BL's 0.88398 the last halving is −0.015 %** (calculated from the unrounded means). By 68f5111's rule this
  replaces the report's +2.9 % from the two noisy records. Paired in order, the two records' 25-c/U blocks (L1) give
  −0.06 to +0.02 %, so the halving is resolved to about 0.05 %: negligible either way.
- **Its limit** (68f5111): the run restarted from BL's settled shedding state, on the medium mesh. It shows that this
  state holds at half the step, not which state another start would select. The previous halving (maxCo 1.25 to
  0.625) goes from a steady state (Cd 1.220) to shedding. The three-mesh check at maxCo 0.625 is running
  (`cfd/section2d/queues/priority9_mesh0625.txt`).
- **A9c's long run settles at 0.88425** over 200–300 c/U (changes −0.02, +0.01, +0.03 %). Part (ii) is +0.03 % against
  B (limit 0.5 %). With part (i) (+0.14 %), **A9c matches B at α 180**.
- **The noisy records' bias at α 180, at both small steps** (calculated): +2.2 % at maxCo 0.625 (0.903407 against
  0.883984) and +5.2 % at maxCo 0.3125 (0.929953 against 0.883851).
  - The windows differ: the noisy means are over 50–150 c/U from a cold start (their results.json). The converged means
    are over 200–300 and 350–450 c/U, after BL's +0.67 % rise over its first 50 c/U (L1).
  - The report's +2.9 % is the two biases' ratio (1.0522 / 1.0220) combined with the −0.015 % halving: +2.94 %.
- **The cycles repeat** (L3; calculated). All three runs shed at St 0.225, with a period spread of at most 0.001 % and a
  per-cycle mean Cd standard deviation of 0.0007–0.014 %. None has a resolved per-cycle trend: each 95 % interval,
  corrected for the per-cycle means' serial correlation, includes zero. Their whole-cycle means (0.88395, 0.88421,
  0.88387) lie within 0.01 % of their settled means.

**α 270: the A9c run's cycles repeat, and its whole-cycle mean is Cd 0.16486.** Taking that mean is a departure from
the settled rule, decided after the record was read.
- **By the rule** it is not settled at its end (changes −1.04, +0.24, +0.64 %). Its last 25-c/U mean is 0.16573, with
  a trend of +0.64 %, and no verdict.
- **Its cycles repeat** (L3; calculated): 67 cycles over 204.25–300.62 c/U, period 1.4382 c/U (St 0.6953), period
  spread 0.002 %. The drag swings with a standard deviation of 30.8 % of its mean.
  - The per-cycle mean Cd has a standard deviation of 0.0027 % and a range of 0.0115 %.
  - Its trend is −0.005 ± 0.017 % per 100 c/U (95 %, corrected for the per-cycle means' serial correlation): no
    resolved trend.
  - A limit cycle, then (inferred from the repeating cycles).
- **A 25-c/U block holds 17.4 cycles, and its partial cycle moves the block mean.** The means of 25-c/U windows
  started every 1 c/U span 1.46 % (calculated). That is why the settled rule fails here (inferred).
- **The α-270 value is therefore the whole-cycle mean, Cd 0.16486** (calculated).
- **Two departures, both decided after reading:**
  - The whole-cycle mean replaces the settled rule's verdict.
  - The extension and its rule are withdrawn. The rule was committed in 38b85f47 (24 Dec, 15:31 EST), after the job
    was submitted and before any of its output was read. It is withdrawn because its 25-c/U blocks are moved by the
    partial cycle, and the per-cycle means already repeat.
  - The extension (Unity job 3691669) was cancelled; sacct gives 'CANCELLED, elapsed 00:57:52'. Its partial output was
    not pulled and is not used.
  - L3's per-cycle trend takes the place of the withdrawn rule's trend test. It finds no resolved trend (above).
- **A9 (context) repeats its cycles as well:** St 0.6801, drag standard deviation 30.2 % of its mean, whole-cycle mean
  0.16398 (L3), 0.53 % below A9c.
  - Its frequency is 2.2 % lower, as W4's k of 1.022–1.024 for A9c against A9 shows.
  - Its 25-c/U window means span 0.018 %, against A9c's 1.46 %, because each block holds 17.0 of its cycles
    (inferred). That is why it passes the settled rule (0.16397).
  - Its last 25-c/U mean is 1.06 % below A9c's (L2).

**What it means for α 270** (calculated; inferred where labelled).
- **The A9c (converged-coupling) reference is 24.1 % below the noisy reference** that `../2026-12-06/src/b2_effects.py`
  used: 0.16486 against 0.21715, the continuation's last 300 c/U. The noisy value is 31.7 % above it (through the
  departure).
- **Against it, `b2_effects.py` now gives the texture's drag changes** on the 20 µm wall at maxCo 2.5
  (`b2_tex_levels.csv`, dCd_A9c_pct): −2.9, +13.6, +44.0 and +60.7 % at t 0.025, 0.05, 0.10 and 0.20 mm. Against the
  noisy reference they were −26.3, −13.8, +9.3 and +22.0 %.
  - With the reference moved by the two stated A9c differences (below), they range over −4.0 to −2.5, +12.3 to +14.0,
    +42.4 to +44.6 and +59.0 to +61.4 % (dCd_A9c_lo, _hi). That range is not a bound.
  - Against this reference no α-270 level matches a Ks in the swept range (Ks_flag_A9c): t 0.025 lies at or below
    Ks 0, and t 0.05–0.20 above Ks 400.
- **What this reference is not** (stated):
  - A9c does not match B at α 270: A9c2 is 1.13 % below B2 over one window (limit 0.5 %), and B2 itself fails
    'converges'.
  - α 270 has no long B run, so the α-180 match carries over only by inference.
  - It is not step-tested yet (S2l, below).
  - 'Converged-coupling' means its momentum is converged (carry 0.002); its pressure is not at B2's level (A second
    asymmetry).
  - Its numerics differ from the textured runs'.
    - A9c takes 4 outer iterations, with U relaxed 0.9 and the pressure field relaxed 0.3 in the non-final ones, over
      204–301 c/U.
    - The textured runs take the standard 2, unrelaxed, over 50–150 c/U from a cold start.
  - The clean-case shift indicates what A9c's numerics do on a clean case. It is +0.39 % over 159–160 c/U by the rule;
    by 1-c/U block it runs −0.32 to +0.39 %, and over 150–160 c/U it is +0.077 %. That is one phase of the clean
    case's slow oscillation (Runs added after B2 and A9c), an indication, not a bound.
- **The changes are not shown converged, in two ways** (inferred):
  - **In the step:** every textured α-270 run is near steady (Cd_std at most 0.0004), while the reference sheds. At
    α 90 the same near-steady state on the 20 µm wall at maxCo 2.5 did not hold at half the step
    (`../2026-12-06/README.md`, 24 Dec). S2l tests t 0.20 only, at maxCo 1.25, with the reference at maxCo 1.25
    (`stage2/runs/_relaxA9cLh_a270_tex0_n10`, job 3695669); its rule is in its header.
  - **In the wall spacing:** the 20 µm wall is not converged at α 90 or 180, and the report requires a 10 µm check
    before any texture level is quoted. No α-270 run on the 10 µm wall exists.

**Earlier text these results qualify** (left as written; to revise at the next edit):
- **Intro:** "It gives no α-270 texture change because the α-270 smooth reference … 'has not settled'". Under converged
  coupling it does (above).
- **Finding 6:** "The +2.9 % between the two noisy runs is real for these settings". It is the difference of the two
  noisy biases (+5.2 and +2.2 %). Under converged steps the last halving is −0.015 %.
- **Answer 3:** "Whether the noisy state biases them is **untested**". At α 180 it is tested at both small steps (+2.2
  and +5.2 %; the windows differ). At α 270 the noisy value is 31.7 % above the A9c reference, through the departure.
- **Recommendation, Post-processing:** the noisy means "0.9034 ± 0.0010 and 0.9300 ± 0.0008 … 0.2172 ± 0.0018" are
  quoted with "any bias … untested". They are +2.2 % and +5.2 % above the converged α-180 values, and 31.7 % above the
  A9c α-270 reference (calculated).
- **Restart results, What follows:** "A bias from the noisy state stays untested, and the α-270 texture changes are
  still not given against 0.217 ± 0.002". Both are answered (above).
- **Long runs: first results:** "The noisy mean at maxCo 0.3125 (0.930) stays untested until the run below". It is
  5.2 % above B's 0.88385.
- **The α-270 A9c run, extension:** "the 25-c/U means carry a modulation of about ±0.6 %", which "meets the 0.5 % rule
  only by chance". The block means move from partial cycles (an alias of the cycle), not from a modulation of the
  flow. The extension and its rule are withdrawn (above).
- **Runs added after B2 and A9c, For the α-270 answer:** "If the long A9c run settles, its settled mean is the answer".
  It did not settle by the rule. The answer is its whole-cycle mean, a departure (above).
- **Open points:** 'Whether the noisy state biases the means … The long runs are to decide both'. The bias is +2.2 and
  +5.2 % at α 180, and +31.7 % at α 270 (through the departure).
- **The report** (`reports/cfd_verification_2026-12`), to revise with these:
  - the α-270 note ("no α-270 change is given");
  - "the α-180 drag is not shown to" settle with the step;
  - the +2.9 % last halving at α 180.

## Open points
- **Numerical or physical, directly.** Restart (0) gave neither of its outcomes (lag-1 0.839–0.917; Restart
  results). "Numerical" rests on these (inferred):
  - the iteration settings alone removed the force noise;
  - B converges the coupling at α 180 and removes the noise;
  - the α-180 St 28–40 component's St does not hold at half the step (Iterated-step results; Relaxation variants).
- **Whether the ddtCorr coefficient is a cause or a symptom.** At α 270 it is a symptom: restart (a) was not clean,
  and nothing measured changed. At α 180, (b) lowered the residual signature partly, not to clean (median 0.216 to
  0.125; steps above 0.1 from 100 to 60.2 %).
- **Whether the unrelaxed coupling converges at α 270.**
  - B converges it at α 180 and on the clean case, but diverged at α 270 from the noisy fields.
  - A and A9 converge a relaxed coupling there, with a momentum lag.
  - B2 and A9c test the rest.
- **Which α-180 state is the model's answer at small steps.** There are three candidates:
  - the noisy one (shedding, Cd 0.90–0.93);
  - the one under iterated or relaxed steps. The hybrid (12 c/U) sheds at St 0.24–0.26 with a per-period mean Cl
    −1.13 to −1.14, against −1.09 in the noisy source. A, B and A9 ran 2 c/U, too short to show their state.
  - a steady one: both α-180 runs that left the noisy state ended steady (maxCo 1.25: Cd 1.22; the 20 µm wall:
    1.046).

  The long B run at α 180 (150–300 c/U) follows the second.
- **Whether the noisy state biases the means.**
  - At α 270, iterated steps give −17 to −20 % within 12 c/U, still falling, partly perhaps the settings' own
    effect.
  - At α 180 they give −0.01 % (151–162 c/U) and +0.16 % (152–162 c/U), while the record still rises.

  The long runs are to decide both, if their records settle by the rule.
- **The St 14–18 component at α 180** (tone at maxCo 1.25, hump at 0.625, trace at 0.3125).
  - At maxCo 0.625 the hump fits the alias of the St 28–40 component, whose St does not hold at half the step and
    which restart (b) removed: numerical (inferred).
  - The tone at maxCo 1.25 (drag r.m.s. 1e-4; T2) is not explained.
  - Neither is the trace at 0.3125. The component's main peak there sits at St 58.6, which aliases to St 8.6. A
    remaining drag maximum at St 36.4 (8 % of it) would alias to St 13.6, near the trace; untested.
- **Why α 165–195, and α 270 on the 20 µm wall, fall into the state while α 0 and 90 mostly do not.** This is not
  established. The common feature is slow near-wall flow (inferred): next to the tip-A inner corner at α 180, and
  along the whole wall at α 270 (Finding 4).
- **Coverage.** T6 samples 40 stretches of each log, not every step; T1–T5 and T8 use every step.
