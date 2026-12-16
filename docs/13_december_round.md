# December Tunnel Round — test plan

The rotor runs planned for the tunnel from about 18 December 2026: the four blade sets tested on
1 Oct and the three printed in November, each on two mountings, with rotor speed logged through
every load ramp. They address two of Dr. Jahangiri's requests of 1 Nov, J6 (more roughness levels)
and J7 (rotor speed through the loading), and they carry the open rig records.

**Status, 6 Dec 2026: proposed, not run.** For Y. Kim and the group to check before the tunnel
day. Nothing here is a December measurement. Each claim is labelled:

- **measured** (with its file) or **recorded** (written in the repo, method not stated);
- **calculated** or **estimated**;
- **inferred**, **assumed** or **proposed** (a design choice).

"The 1 Oct report" is `reports/roughness_2026-09/report/report.tex`; "the verification report" is
`reports/cfd_verification_2026-12/cfd_verification.tex`. The sweep and the comparison rules are
those of `docs/07_blade_campaign.md`, except the peak-power estimator and the wind-speed definition
(§6, §10); safety is `FIELD_CARD.md` and `TRAINING.md` §0.

Not in this plan: the blade-force test (J5, `docs/12_section_force_test.md`), on hold pending
review by R. Cassin and Y. Kim; turbulence intensity and a wind calibration above 700 rpm
(`cfd/MEASUREMENTS_NEEDED.md` §3).

---

## The plan in one table

| Question | Decision |
|---|---|
| Purpose | J6: FS 0.025, FS 0.40 and a second Plain print beside the four 1 Oct sets. J7: rotor speed at every load step of every run, and a coast-down at every mounting. |
| Sets | Seven (§2). |
| Runs | 15 sweeps, each on its own mounting: every set twice, the new Plain (Plain2) three times, first, middle and last. |
| Order | Plain2, the other six in random order, Plain2, the same six reversed, Plain2. Python, seed 20261218 (§4). |
| Protocol | `src/blade_sweep.py --step-amps 0.02 --dwell 1.0`: fingerprint `94bed28333f7`, as every 1 Oct run. |
| Rotor speed | The tachometer and its logger, set up as on 1 Oct; one file per mounting. |
| Before the day | Print records, labels, masses, photos; Keyence scans of the new sets as on 1 Oct (§3). |
| Tunnel time | 6.4–7.4 h without interruption, plus about 1 h contingency (estimated, §8). |
| Stop rule | A Plain2 run more than ±3.0 % from the Plain2 run before it stops the session; if a repeat confirms it, the block between them is invalid (§9). |

---

## 1 · Purpose

- **J6, more roughness levels.** 1 Oct measured four levels, one print and one mounting each.
  FS 0.10 and FS 0.20 gave +12.8 % [+10.1, +15.5] and +16.2 % [+13.5, +19.0] more peak power than
  Plain; FS 0.05's +1.8 % [−0.6, +4.2] was not resolved (measured; Tukey 95 %;
  `reports/roughness_2026-09/HANDOFF.md`). This round adds:
  - **FS 0.025**, below FS 0.05. On measured Ra the four tested sets already resemble a nominal
    texture of 0.021–0.032 mm (verification report §6).
  - **FS 0.40**, twice FS 0.20. Its scan shows whether a heavier programmed texture survives
    printing: for FS 0.05–0.20 the programmed texture's Ra is 2–8 times the measured Ra
    (calculated; `reports/cfd_verification_2026-12/numbers.tex`, `nNomOverRaLo`/`Hi`).
  - **Plain2**, a second Plain print, on a 0.4 mm nozzle. Plain1 against Plain2 is a print
    difference without texture.
  - **A second mounting of every set.** On 1 Oct each set was mounted once and run twice without
    removal (1 Oct report §2.3). The FS 0.05–0.20 run notes ("1 Oct mount 1", "mount 2") and
    commit 73e2cc4 ("every rotor mounted twice") say otherwise. But runs 1 and 2 of FS 0.05, 0.10
    and 0.20 were 0.7–0.8 min apart, against 7.3–8.9 min for a set change, so those notes do not
    record a remount (inferred; `logs/sweep_v1_*_20261001_trace.csv`). Plain's two runs were 52 min
    apart, which the timing cannot decide. The 1 Oct gains over Plain stay resolved only for a
    mounting-to-mounting variation up to 2.0 % (FS 0.10) and 2.6 % (FS 0.20) (same report, §4.1),
    and that variation is unmeasured.
  - **A test of the 7 Oct prediction**
    (`reports/roughness_2026-09/MEETING_2026-10-07_Jahangiri.md`): if the gains come from
    roughness-triggered transition, a rougher set's gain starts at lower wind speeds and its band of
    largest gains moves down.
- **J7, rotor speed through the loading.** On 1 Oct speed was logged at 2,754 load steps of the
  four sets (2,742 valid). At 23 m/s the tip-speed ratio fell from 0.158–0.181 at the lightest load
  to 0.090–0.105 at the heaviest; peak power was at 0.121–0.136 (measured; verification report,
  Fig. 5). The new sets need the same record; every run here gets one.
  - The coast-downs add what that record leaves out: the generator torque "excludes bearing
    friction" (1 Oct report §6), and "a spin-down test of each mounted rotor would separate
    aerodynamic from resisting torque" (§8, recommendation 3).
- **Rig records.** The four items of `docs/checklists/rig_records_next_visit.md`, open since 22 Oct
  (§7).

---

## 2 · The sets

| Code | Set | Fuzzy skin (slicer) | Nozzle | Layer | Print file | Slicer mass per blade | Ra, 1 Oct scan |
|---|---|---|---|---|---|---|---|
| `Plain1` | Plain, tested 1 Oct (`v1_smooth`) | none | 0.2 mm, stated; doubtful (a) | 0.2 mm, measured | no slicer record | — | 12.7 µm |
| `FS005` | FS 0.05, tested 1 Oct (`v1_Ra20`) | 0.050 mm (run log) | 0.2 mm, stated | 0.1 mm, measured | unconfirmed (b) | — | 9.4 µm |
| `FS010` | FS 0.10, tested 1 Oct (`v1_Ra40`) | 0.101 mm | 0.2 mm, stated | 0.1 mm, measured | plate "40 RA" | 39.08 g | 8.2 µm |
| `FS020` | FS 0.20, tested 1 Oct (`v1_Ra80`) | 0.202 mm | 0.2 mm, stated | 0.1 mm, slicer | plate "80 RA" | 40.63 g | 10.3 µm, two fields |
| `Plain2` | Plain, new | none | 0.4 mm, stated | to confirm | to confirm | 38.83 g, estimate | to scan |
| `FS040` | FS 0.40 ("160 RA"), new | 0.40 mm, as asked on 7 Oct; to confirm | to confirm | to confirm | to confirm | 51.37 g, estimate | to scan |
| `FS0025` | FS 0.025 ("10 RA"), new | 0.025 mm on the 12 Oct "10 RA" plate; to confirm | to confirm (c) | to confirm | to confirm | 38.46 g, estimate | to scan |

Sources: 1 Oct report Table 1 and `reports/roughness_2026-09/build/derived/surface_roughness.csv`
(Ra; layer periods 203, 101.5 and 101.7 µm); `blades/as_printed/README.md` (G-code masses);
`reports/roughness_2026-09/inputs/print_lab_20261012/README.md` (Print Lab statement and slices of
12 Oct); `reports/cfd_verification_2026-12/stated_values.csv` (new sets: Print Lab estimates
approved 9 Nov; the approval itself is not in the repo). The new sets were printed in late
November; their settings are not yet in the repo.

- (a) The Print Lab stated a 0.2 mm nozzle for every set printed before 12 Oct, but Plain1's 0.2 mm
  layers exceed the 0.14 mm maximum of that nozzle's profile. It was not printed from
  `BaselineTurbine.gcode`, which has 0.10 mm layers (inferred).
- (b) The "Ra20" G-code has no fuzzy skin. If FS005 was printed from it, FS005 is in effect a Plain
  set with 0.1 mm layers (`blades/as_printed/README.md`; ask the Print Lab).
- (c) FS0025's estimated 38.46 g per blade equals the 12 Oct "10 RA" slice on the 0.2 mm nozzle,
  which suggests that slice (inferred, not confirmed). But its estimated 10 h per blade
  (`stated_values.csv`, `print_fs025_h`) does not match that slice's 6 h 04 min
  (`print_lab_20261012/README.md`), so the nozzle stays open (§12, question 1).

**What differs, and which comparisons are clean.**
- Plain1 against the 1 Oct FS sets: layer height, 0.2 against 0.1 mm (measured).
- The 1 Oct sets against the new ones: the print round, and the nozzle at least for Plain2 (0.4
  against 0.2 mm, stated). Layer heights and wall counts of the new sets are unknown.
- Same nozzle and layer, as far as recorded: FS005, FS010 and FS020 ("the three fuzzy-skin sets
  share 0.1 mm layers", 1 Oct report §6). FS0025 joins them if it was printed from the "10 RA"
  plate. Plain2 and FS040 pair only if FS040 shares Plain2's nozzle and layer.
- Each set is one print of three blades: print-to-print variation within a level is not measured,
  as on 1 Oct.
- Not run: the fifth 1 Oct set (`v1_unk`), which the 1 Oct report excludes, and FS 0.805, sliced
  only.

**Names.** The codes follow the 1 Oct report's fuzzy-skin names, not the `_Ra<N>` labels: those
were never measured roughness, and "Ra10" has meant two different sets (`NEXT_SESSION.md`;
`reports/roughness_2026-09/OCT1_RUN_SHEET.md`). Every run keeps the geometry token `v1`
(`docs/07_blade_campaign.md`, Naming). The dashboard lists these runs without a mesh or a finish
badge, which is not an error (`blades/README.md`).

---

## 3 · Before the tunnel day

### 3.1 Print records ☐

- From the Print Lab, for Plain2, FS040 and FS0025: nozzle, layer height and first layer, wall
  loops, line widths, fuzzy-skin thickness and point distance, printer, filament, project file and
  plate, print date. Record them in `blades/as_printed/README.md` (proposed).
- FS005's print file, note (b).
- Plain1: one blade broke at the end of its second run on 1 Oct (1 Oct report §2.3). Is the set
  complete? A replaced blade makes it a different set: record it, or drop Plain1 (§4).

### 3.2 Labels and inspection ☐

- On each blade's end face (untextured on the 1 Oct sets, `cfd/MEASUREMENTS_NEEDED.md` §0), with a
  marker, not tape: the set code and B1–B3, B1 being the magnet blade. Dot tip A (end of the long
  leg) and tip B (end of the curl), as checklist item 1.
- Inspect for cracks at the two holes and along the edges, layer separation and broken tips. A
  cracked blade is not run.

### 3.3 Masses ☐

- Each blade twice, on the 0.01 g scale (`cfd/MEASUREMENTS_NEEDED.md` §1, Tools). A kitchen scale
  reading to 1 g cannot resolve the 0.37 g between the Plain2 and FS0025 estimates (38.83 and
  38.46 g, §2).
- Each magnet; one assembled rotor and a spare blade (checklist item 4, inertia).
- The slicer masses of §2 include the brim (assumed), so a blade should weigh less. Differences
  within and between sets are reported; they do not exclude a blade.

### 3.4 Photos ☐

- Each set's three blades side by side, labels visible, one photo per face: 14 photos. Rule in
  frame, camera square, no people (public repo).

### 3.5 Keyence scans of the new sets ☐

Exactly as the 1 Oct scans in `keyence readings 20261001/`, measured on 1 Oct between 13:07 and
13:22, before the runs (file headers). The scans decide each new set's CFD stand-in (verification
report, Table 6: "after scans"). The settings, read from those headers:

| Setting | 1 Oct value |
|---|---|
| Instrument | Keyence VR-6000, measurement unit VR-6100 |
| Camera magnification | High magnification, ×160 |
| Capture | Manual; image type Normal |
| Height measurement mode | White resin |
| Measurement direction | Both sides |
| Pixel (XY calibration) | 1.853 µm |
| Field | 1053–1100 × 769–774 pixels: about 2.0 × 1.4 mm |
| Export | ImageDataCsv, output image "Height", unit mm; and a screenshot (.png) |

- **Orientation.** Layer lines horizontal on the screen, as in the 1 Oct maps; the image columns
  then run along the span, across the layers. The analysis takes each column as one profile, so a
  map turned 90° measures along the layers and is not comparable.
- **Fields.** One per set, as on 1 Oct; two on FS040, as on FS 0.20, the coarsest 1 Oct set
  (proposed). Write down the blade, the face, the distance from the near end and the position
  across the chord: the 1 Oct locations were not recorded (§12, question 7).
- **Names.** Set the measurement data name to `<set>_B<n>_<face>_<k>`, with face `convex` or
  `concave` in lower case (proposed) and `<k>` the field number from 1, for example
  `FS040_B2_convex_1`. The export adds `_Height`, as "20 1" became `20 1_Height.csv` (inferred
  from the six 1 Oct files). Save to `keyence readings <YYYYMMDD>/` at the repository root, with the
  screenshot under the same name. Each height file is about 7 MB.
- **How `reports/roughness_2026-09/src/keyence.py` reads them.**
  - `load()` reads the header block down to the row "Height", then the grid. It asserts µm for XY
    and mm for height, so another export format fails there.
  - `analyse()` keeps columns with at least 90 % valid points (98 % within their span), fills short
    gaps, removes a least-squares line from each column and cuts all to the shortest. Pa is the mean
    absolute deviation; Ra is the same after an ISO 16610-21 Gaussian filter, λc = 0.25 mm, with
    λc/2 dropped at each end; the layer period is the spectral peak between 60 and 320 µm.
  - `by_rotor()` reads only the files named in its `SCANS` table, from the folder set in
    `reports/roughness_2026-09/src/data.py` (`keyence readings 20261001/`). New scans are read by
    the December scan reader below, `reports/roughness_2026-09/src/keyence_december.py`, which
    leaves this module unchanged.
  - The scan height k used for the CFD stand-ins (half the 1–99 % height range) is not in that
    module. It was computed for the 7 Oct meeting notes; that code was not found in the repository.
    The December scan reader levels each column with a least-squares line, as `display_map()`
    does, unclipped, and takes half the 1–99 % range of all heights. This reproduces the published
    values, 38.4–38.6 µm ("about 38") and 83.7 and 96.6 µm ("84–97") (inferred: the 7 Oct method
    is not recorded).
- **Check each map before leaving the instrument.** The 1 Oct maps lost 1.8 % or fewer of their
  columns, FS 0.20 5.1 % (1 Oct report, App. B); FS040's programmed displacement is twice FS 0.20's.
  From the repository root, with the system `python3` (numpy and scipy):

  ```bash
  python3 -c 'import sys; sys.path.insert(0, "reports/roughness_2026-09/src"); import keyence; print(keyence.analyse("keyence readings YYYYMMDD/FS040_B2_convex_1_Height.csv"))'
  ```

  On `keyence readings 20261001/baseline_Height.csv` it gives Pa 19.0 µm, Ra 12.7 µm, a layer period
  of 203 µm and 1036 of 1054 columns kept (run 6 Dec).
- **Process the session the same day.** From the repository root, with the same `python3`:

  ```bash
  python3 reports/roughness_2026-09/src/keyence_december.py "keyence readings YYYYMMDD"
  ```

  - It reads every file of the folder named as above, runs `load()` and `analyse()` unchanged and
    adds k. It writes `keyence_<YYYYMMDD>_scans.csv` (per scan: set, blade, face, field number
    (`scan`), Ra, Pa, k, spectral peak, kept-column and valid-pixel fractions, map size,
    screenshot) and `keyence_<YYYYMMDD>_sets.csv` (per set: means, spreads, smallest and largest k)
    to `reports/roughness_2026-09/build/keyence/` (`--out` for another folder).
  - It flags a scan whose header differs from the table above, the field included (outside 1 Oct's
    1053–1100 × 769–774 pixels, or a map read at another size than its header gives, as from a file
    cut short); whose data name is not its file name; or whose date is not the folder's. It lists
    the files whose names it does not recognise and those it cannot read. Exit status 1 when a file
    cannot be read or no scan is found; flags and skipped files leave it at 0.
  - The spectral peak, which `analyse()` gives as the layer period, is one only where the map shows
    layer lines: the 1 Oct report measures none for FS 0.20, whose texture hides them (Table 1); its
    two fields peak at 285 and 229 µm. The sets file leaves a set's peak blank when its fields'
    peaks differ by more than 10 % of their mean (proposed), as FS020's do (21 %).
  - On `keyence readings 20261001/`, read through the `SCANS` table (blade and face not recorded),
    the sets file reproduces `reports/roughness_2026-09/build/derived/surface_roughness.csv`:
    scans, columns, profiles, Pa, Ra (12.7, 9.4, 8.2 and 10.3 µm for Plain1, FS005, FS010, FS020),
    spreads, and the layer period as the spectral peak, blank for FS020. k comes out 38.4, 38.6 and
    38.6 µm, and 83.7 and 96.6 µm for the two FS020 fields (calculated), consistent with the
    published "about 38" and "84–97" (inferred method). Run 16 Dec,
    `tests/test_keyence_december.py`.
- **Proposed, if instrument time allows** (1 Oct report §8, recommendation 5): fields at fixed
  locations on two blades and both faces, for all seven sets.

### 3.6 Magnets ☐

- One magnet per set, on B1, at the place that triggers the tachometer, glued the day before so the
  glue has set (proposed; on 1 Oct one magnet was re-glued for each set, 1 Oct report §2.2).
- Mass, size, radius and height of each (record row 1.18).

### 3.7 Rig, logger and software (set-up, on the day) ☐

```bash
python src/run.py status                  # must answer from the drive
python src/tunnel_node.py id              # must answer tunnel-node
python src/merge_load_facts.py --check    # load facts intact (docs/07)
python src/tunnel_node.py read            # against the reference thermometer
```

- The first two as in `reports/roughness_2026-09/OCT1_RUN_SHEET.md`. On the keypad, read par 5310
  (expected 103) and 5311 (expected 104) and write them on the run sheet (`NEXT_SESSION.md` §0); if
  either differs, see §9, Drive.
- If the node and the reference thermometer differ by more than 0.5 °C,
  `python src/tunnel_node.py calibrate <°C>` (proposed limit; the board self-heats by about 20 °C,
  `NEXT_SESSION.md` §1).
- The tachometer and its logger as on 1 Oct: channel 3 the tachometer, and channel 1, which tracked
  the generator voltage on 1 Oct (a divider, inferred) and aligns the clocks
  (`reports/roughness_2026-09/src/tacho.py`); 359.97 Hz or faster; the same export (relative time,
  date and time stamp, five channels, events). Photograph the logger and host clocks side by side
  at the start and the end. Clock photographs stay off the repo, or are cropped to the two clocks
  (public repo).
- Load leads landed at the rectifier, VSense at the rectifier output, not on the load's own binding
  posts (`docs/07_blade_campaign.md`, Before you press enter).
- A reference barometer, for hand-written pressure if the node is not recording. None is named in
  the repo; write the instrument on the run sheet.
- The phone for item 2 and a clamp to fix it at a test-section window (§7), the checklist's kit, and
  §4 printed as the run sheet.

### 3.8 File names

| Record | Name | Where |
|---|---|---|
| Run (`--blade`) | `v1_<set>_m<k>_<YYYYMMDD>`. A repeat on the same mounting adds a letter, `v1_FS040_m1b_<YYYYMMDD>`; a new mounting takes the set's next unused number, `v1_FS040_m3_<YYYYMMDD>`, and the run sheet says why | — |
| Rig files | `sweep_<run>_points.csv`, `_summary.csv`, `_trace.csv`, written by `blade_sweep.py` | `logs/` |
| Rotor speed | `sweep_<run>_RPM.csv`, one per mounting; stored `gzip -9 -n` with SHA256SUMS and a README, as `reports/roughness_2026-09/inputs/taegu_rpm_20261001/` | `logs/tacho_<YYYYMMDD>/` (proposed) |
| Scans | `<set>_B<n>_<face>_<k>_Height.csv` and `.png`; face `convex` or `concave` (proposed), `<k>` the field number | `keyence readings <YYYYMMDD>/` |
| Photos | `<YYYYMMDD>_<code>.jpg`: R1, R2, R4, S1, S2 (S3–S6, R5 if time allows); blades `<YYYYMMDD>_<set>_<face>.jpg` | `cfd/inputs/photos/` (checklist rule) |
| Rotation | slow-motion video, off the repo; a still, `<YYYYMMDD>_rotation.jpg` | `cfd/inputs/photos/` |
| Rig records | rows of the record table | `cfd/inputs/rig_geometry.json` (`cfd/MEASUREMENTS_NEEDED.md` §5) |
| Coast-downs | per mounting, checklist item 4's fields: date, rotor, load state, how spun, clock times, sampling rate, masses. The README names each logger file in `logs/tacho_<YYYYMMDD>/` by file name and SHA-256 instead of copying it: one file holds a mounting's run and coast-down (a deliberate change from the checklist) | `cfd/inputs/coastdown/README.md` (checklist item 4) |
| Masses | set, blade, two readings (g), scale, date | `blades/as_printed/masses_<YYYYMMDD>.csv` (proposed) |
| Run sheet | §4, filled in | `logs/run_sheet_<YYYYMMDD>.md` (proposed) |

---

## 4 · Run order

Each run is its own mounting: the set comes off the rig and goes back on, as between sets on 1 Oct.
On 1 Oct each set ran twice on one mounting, so mounting variation was never measured
(`docs/11_open_questions.md` §2).

```python
import random
rng = random.Random(20261218)
others = ["Plain1", "FS0025", "FS005", "FS010", "FS020", "FS040"]
block1 = sorted(others, key=lambda s: rng.random())
order = ["Plain2"] + block1 + ["Plain2"] + block1[::-1] + ["Plain2"]
```

- **Seed.** 20261218, the planned first tunnel day, fixed before the draw; the order was not
  redrawn.
- **Reproducible.** Only `random()` is used, whose sequence Python keeps for a given seed (the
  `random` module's documentation, "Notes on Reproducibility"). Python 3.9 to 3.14 give the same
  order (run 6 Dec).
- **Mirrored** (proposed). Block 2 is block 1 reversed, so every set's two runs have the same mean
  position as Plain2's three: 8 of 15 (7 of 13 without Plain1; 8.5 of 16 with the pause run). The
  limits, calculated:
  - A drift linear in run order cancels from every comparison. It is linear in time only while the
    runs are evenly spaced; voids, repeats and remounts break that.
  - Each set has one run in each block, so a step between the blocks cancels from comparisons
    between sets. It does not cancel against Plain2, which has two runs on one side of the step:
    each set − Plain2 difference keeps ±1/6 of the step, at most about ±0.5 % under the ±3.0 %
    stop rule (§9).
  - A curved drift, such as generator warm-up, does not cancel. It weighs most on the sets nearest
    the middle, FS0025 (runs 7, 9) and FS040 (runs 6, 10), against Plain2 (runs 1, 8, 15). The
    warm-up run of §12, question 9, would reduce it (inferred).

  On 1 Oct the sets ran in texture order, and a linear drift could explain the FS 0.05 difference
  (1 Oct report §6).

The run sheet (replace the date with the day's):

| # | Set | `--blade` | Block | Load ON | §9 checks | Notes |
|---|---|---|---|---|---|---|
| 1 | Plain2 | `v1_Plain2_m1_20261218` | reference | | | items 1, 3 before; item 2 filmed |
| 2 | FS010 | `v1_FS010_m1_20261218` | 1 | | | |
| 3 | FS005 | `v1_FS005_m1_20261218` | 1 | | | |
| 4 | FS020 | `v1_FS020_m1_20261218` | 1 | | | |
| 5 | Plain1 | `v1_Plain1_m1_20261218` | 1 | | | |
| 6 | FS040 | `v1_FS040_m1_20261218` | 1 | | | |
| 7 | FS0025 | `v1_FS0025_m1_20261218` | 1 | | | |
| 8 | Plain2 | `v1_Plain2_m2_20261218` | reference | | | compare with run 1 |
| 9 | FS0025 | `v1_FS0025_m2_20261218` | 2 | | | |
| 10 | FS040 | `v1_FS040_m2_20261218` | 2 | | | |
| 11 | Plain1 | `v1_Plain1_m2_20261218` | 2 | | | |
| 12 | FS020 | `v1_FS020_m2_20261218` | 2 | | | |
| 13 | FS005 | `v1_FS005_m2_20261218` | 2 | | | |
| 14 | FS010 | `v1_FS010_m2_20261218` | 2 | | | |
| 15 | Plain2 | `v1_Plain2_m3_20261218` | reference | | | compare with run 8 |

- **No break inside a block.** If the session has to pause or continue on another day, pause after
  run 8 and resume with an extra Plain2 run. Plain2 then has runs on both sides of the pause, and a
  step there cancels from comparisons with Plain2 as well. Plain2 is taken off for a pause to
  another day (proposed): the extra run is then a new mounting (§3.8, for example
  `v1_Plain2_m4_<date>`), with a new logger file. Only if Plain2 stays mounted through the pause is
  it `v1_Plain2_m2b_<date>`.
- **A void run** (§9), or one §9 says to repeat, is run again under a new name (§3.8):
  - after the protocol, load, set-point or `limited_by` checks: at once, on the same mounting;
  - after a blade or mount fault: after re-seating, as a new mounting (a re-glued magnet only once
    the glue has set, checklist Safety);
  - a set with a cracked blade is withdrawn (§3.2) and both its runs are dropped, which keeps the
    mirror, as without Plain1. A cracked Plain2 blade stops the session, since Plain2 is the
    reference (proposed).

  `blade_sweep.py` renames an earlier summary and points file of the same name, but overwrites its
  trace file.
- **Without Plain1** (§3.1), drop runs 5 and 11. The other runs keep their order and the mirror
  holds: 13 runs.

---

## 5 · Each mounting

- ☐ Fan stopped and confirmed, keypad in LOC, E-stop pressed, for every reach into the section
  (`docs/checklists/rig_records_next_visit.md`, Safety).
- ☐ Inspect the set's blades (§3.2). Mount the set as on 1 Oct, fully seated. Nothing loose in
  the section; tools, rule, tape and camera counted out.
- ☐ Start a new logger file, `sweep_<run>_RPM.csv`.
- ☐ Release the E-stop and switch to REM, for this run only. Nobody in the section or diffuser; a
  hand on the E-stop.
- ☐ Run the 1 Oct command with this run's name (`docs/07_blade_campaign.md`), for example:

  ```bash
  python src/blade_sweep.py --blade v1_FS040_m1_20261218 \
         --notes "FS 0.40 (160 RA), Nov print; mounting 1 of 2; magnet on B1" \
         --step-amps 0.02 --dwell 1.0
  ```

- ☐ If it prints `⚠ LOAD LEFT ON` instead of `clean shutdown`, the fan could not be confirmed
  stopped. Keypad in LOC, E-stop pressed. Confirm on the keypad that the fan has stopped, and see
  that the rotor has stopped. Only then switch the load off at the Chroma (`TRAINING.md` rule 2).
  Skip the spins.
- ☐ `clean shutdown` means the fan has stopped and then the load was switched off (if it also
  printed `could not switch the load off`, switch it off at the Chroma; `src/chroma_load.py`,
  `safe_shutdown()`). The files are written after it: when it has printed `protocol fingerprint: …`,
  make the checks of §9. Let the rotor stop by itself, the logger still recording; the part after
  the fan reads 0 rpm with the load off is a coast-down (checklist item 4).
- ☐ Keypad in LOC, E-stop pressed. Spin the rotor by hand three times, letting it stop each time,
  and write down each spin's clock time.
- ☐ Stop the logger file. Take the set off.
- ☐ The person at the logger copies `sweep_<run>_RPM.csv` to `logs/tacho_<YYYYMMDD>/` on the
  host; run the session check with `--logger` on it (§9.1) before the next mounting.

---

## 6 · What each run records

**In the run's files, written by `src/blade_sweep.py`:**
- the header: run name and notes; both protocol fingerprints and the settings behind them; the
  load's identity check; the drive's actual-signal settings (5310/5311); the host clock at the end;
- air: temperature, pressure, density and the node's offset state at the start; the temperature
  change and the density at the end. Only with the node connected: every 1 Oct header reads "not
  recorded — no tunnel node connected";
- every load step (`_points.csv`): time, commanded and measured fan rpm, wind speed, demanded, held
  and measured current, voltage, power, fan-motor current;
- every set point (`_summary.csv`): measured fan rpm and the wind speed from it, peak power (fit and
  largest step), the current and voltage there, `limited_by`, `clean`;
- about every 0.05 s (`_trace.csv`): fan rpm, fan-motor current and the rig's own pulse count.

Wind speed is v = 0.02132·N − 0.424 m/s (Test 1 calibration, measured only to 700 rpm and
extrapolated above; ±10 % until verified, `FIELD_CARD.md`). The summary feeds it the measured fan
rpm, the points file the commanded one. For λ and for every comparison with 1 Oct, N is the
commanded fan rpm, as in the 1 Oct report (`reports/roughness_2026-09/src/data.py`, `wind()`)
(proposed). `docs/09_results.md` prefers the summary's measured value; through the PMC the two
differed by at most 1 rpm (0.02 m/s) at all 139 set points of 1 Oct
(`logs/sweep_v1_*_20261001_summary.csv`).

**By the logger:** one file per mounting with the tachometer pulses (one per revolution) and the
generator-voltage channel, through the run, the coast to rest and the hand spins.

**By hand, on the run sheet:** load-ON time; which blade carries the magnet; the logger file; air
temperature and pressure from the reference thermometer and barometer (§3.7) if the node is not
recording; spin times; anything seen or heard (wobble, noise, contact); the operators, as already
named in the repo or by role (public repo). Once per session: the keypad values of 5310 and 5311,
the clock photographs and the node against the reference thermometer.

---

## 7 · Rig records folded in

Each item as in `docs/checklists/rig_records_next_visit.md`, with its safety notes.

| Item | When | What it saves |
|---|---|---|
| 1 · How the blades attach | First mounting (Plain2), before run 1 | photos R1, R4; rows 1.4, 1.5, 1.8, 1.10 |
| 2 · Rotation sense | Run 1, 500 rpm set point (held 35–42 s in nine of the ten 1 Oct runs, `logs/sweep_v1_*_20261001_trace.csv`). Before the E-stop is released, clamp the phone at a window, set to slow motion and recording. Nobody stays at the window or near the section during the run (`docs/07_blade_campaign.md`, Before you press enter). If the rotor does not turn at 500 rpm, take the still from the next set point | a still; rows 1.1–1.3 |
| 3 · Test section | After item 1, the rotor in place, fan stopped | photos S1, S2; rows 2.1–2.4 and 1.17 |
| 4 · Coast-down | Every mounting (§5), per recommendation 3 of the 1 Oct report; the checklist asks for the Plain rotor only | logger files, `cfd/inputs/coastdown/README.md`; masses (§3.3), photo R2 |
| If time allows | After run 15 | S3–S6; rotor out, R5 (row 1.14) |

If the phone cannot be fixed at a window, item 2 is the checklist's separate 20 s run at 500 rpm
instead, in its order (load ON at 10 mA first; LOC and E-stop after): about 5 min more (§8).

Values go into `cfd/inputs/rig_geometry.json`, the JSON block of `cfd/MEASUREMENTS_NEEDED.md` §5.

---

## 8 · Time

```
set-up (§3.7)                                            30 min
run 1's mounting: + item 1, item 3, camera for item 2    70 min on top of the mounting
runs 1–15, Plain2 compared after runs 8 and 15           15 mountings at 18.0–21.9 min
close: copy files, clock photograph                      15 min (+25 if time allows)
contingency, from the two 1 Oct stops                    about 60 min
```

| Step | Basis | Minutes |
|---|---|---|
| One run | `docs/07_blade_campaign.md`: 14 wind speeds, a 20 mA step at 1800 rpm scaled as v² below, 1.0 s dwells, stop at 80 % of the peak; about 350 dwells, "~10 min". Measured 1 Oct, 10 runs on this protocol: 328–362 dwells, 7.7–8.5 min from load ON to the last sample (`logs/sweep_v1_*_20261001_trace.csv`) | 7.7–10 |
| One change of set | Measured 1 Oct, end of one run to load ON of the next: 7.3, 7.3 and 8.9 min for three set changes (a fourth took 19.8 min, cause not recorded; same files). Those changes had no blade inspection, logger file or §9 checks | 7.3–8.9 |
| Coast-down, three spins | estimated | 3 |
| **One mounting** | sum | **18.0–21.9** |
| 15 mountings | 15 × 18.0; 15 × 21.9 | 270–328.5 |
| Rig records | item 1: 20 (estimated); item 2: 5 for the camera (estimated); item 3: 45 (`cfd/MEASUREMENTS_NEEDED.md` §4) | 70 |
| Set-up and close | 30 + 15 (estimated; the 1 Oct run sheet allowed 5 for its checks, without node, logger or camera) | 45 |
| **Total, without interruption** | 270 + 70 + 45; 328.5 + 70 + 45 | **385–443.5 (6.4–7.4 h)** |
| Contingency | Two unexplained stops on 1 Oct cost about 1 h: Plain's two runs were 52.4 min apart (trace end 15:57:59, next start 16:50:22) against 0.7–0.8 min for FS 0.05–0.20, and one set change took 19.8 min against 7.3–8.9 (same files) | about 60 |

Not in the total:
- the contingency above, about 60 min;
- the "if time allows" items: about 25 min (estimated);
- item 2 as the checklist's separate run, if the phone cannot be fixed at a window: about 5 min
  (estimated);
- each repeated run: 18.0–21.9 min;
- two days instead of one: a second set-up (30 min) and the extra Plain2 run (18.0–21.9 min);
- 2.0 s dwells (§12, question 6): the 1 Oct runs averaged 343 dwells, so about +5.7 min per run and
  +1.4 h over 15 runs (calculated).

**Against the verification report.** Its 28–31 tunnel hours (`tunnel_h_lo`/`tunnel_h_hi` in
`reports/cfd_verification_2026-12/stated_values.csv`) are for "the new sets and J5–J7", from the
plan of 15 Nov, which is not in the repo. This plan has no J5 and needs 6.4–7.4 h without
interruption, about 1 h more with the contingency. The difference is not traced (§12, question 8).

---

## 9 · Acceptance criteria

**Each run, checked before the next mounting.** From the repository root, the header lines:

```bash
grep -E '^# (instrument|instrument_check|protocol|protocol_full|drive_actual_signals|air|air_temp_c|air_pressure_pa|air_temp_offset),' logs/sweep_<run>_summary.csv
```

and the fan-motor current against run 1, as the median over each set point's dwells (the 1 Oct
report's measure). With the system `python3` (pandas), every 1 Oct run gives 0.1 A or less against
Plain run 1 (run 6 Dec):

```bash
python3 -c 'import io, sys, pandas as pd
def m(r): return pd.read_csv(io.StringIO("".join(l for l in open(f"logs/sweep_{r}_points.csv") if not l.startswith("#")))).groupby("fan_rpm").motor_amps.median()
d = (m(sys.argv[2]) - m(sys.argv[1])).dropna()
print(len(d), "set points; largest |difference|", round(d.abs().max(), 2), "A at", d.abs().idxmax(), "rpm")' v1_Plain2_m1_<YYYYMMDD> <run>
```

| Check | Pass | If not |
|---|---|---|
| Protocol | `protocol,94bed28333f7` and `protocol_full,b5ac081ac5c0` in the header, as all ten 1 Oct runs | Void: check the flags, repeat (§4) |
| Drive | `drive_actual_signals,5310=103;5311=104` | Record it; the run stands: with PMC firmware 5.7, fan speed and current are read from pars 0102 and 0104, not from the registers 5310/5311 select (`src/transport.py`; `NEXT_SESSION.md`, Known-good state). After the session, correct 5310/5311 on the keypad and power-cycle the drive, since group 53 is read only at boot (`docs/10_commissioning.md` Phases 5–6: Aerolab start switch OFF, nobody at the section); then read both back on the keypad |
| Load | `instrument_check,ok` | `no recorded identity`: `data/tunnel.json` has lost `load.identity`, which `merge_load_facts.py` does not restore (`data/load_facts.json` has no identity). The run stands if its `instrument` line reads `Chroma,63004-150-60,630041501113,2.01`, as every 1 Oct header; restore the identity from the committed `data/tunnel.json` before the next run. `MISMATCH` (written only when `--allow-instrument-change` was passed): void the run, and never pass that flag. Without it, a different load stops the sweep before it starts (`src/sweep_core.py`, `check_instrument`) |
| Set points | all 14 | One missing (`no terminal voltage`: the rotor did not start; or skipped after a load error): repeat once, on the same mounting, under a new name (1 Oct: `v1_unk` run 1 had no 500 rpm point, its repeat 3 min later had all 14). If it happens again, keep the run, note it, and compare on the common set points (`compare_blades.py` pairs matched set points) |
| `limited_by` | each `power-rolloff`, `load-cutout` or `rotor` (`docs/07_blade_campaign.md`: `rotor` is "fine") (1 Oct: 110 and 2 of 112 ladders, 1 Oct report §2.3) | `ceiling`: repeat with a higher `--max-amps`, which the fingerprint excludes (`docs/07_blade_campaign.md`) |
| Air | `air_temp_c` and `air_pressure_pa` in the header; offset not "NOT SET" | Write them from the reference thermometer and barometer (§3.7); fix the node before the next run |
| Fan | fan-motor current at each set point within 0.1 A of run 1 (command above), as across all 1 Oct runs (1 Oct report §2.2) | Flag it beside the air temperature; not a stop |
| Rotor speed | channel-3 pulses on the logger through the run (by eye). Pulses at every set point: the session check with `--logger` (§9.1) | The power data stand. Fix the tachometer before the next run; repeat this run after run 15, under a new name, if time allows (for J7 only, §10) |

**Each block: the drift reference.** After runs 8 and 15, and any extra Plain2 run, compare the new
Plain2 run with the Plain2 run before it:

```bash
python src/compare_blades.py v1_Plain2_m1_20261218 v1_Plain2_m2_20261218
```

- **LEVEL within ±3.0 %** (the paired mean power ratio over the 14 set points, from the fitted peaks
  when both runs have them): the block between them is accepted.
- **Outside:** stop. Check the seating, the blades and the magnet, and the fan current and air
  temperature in the headers. Remount Plain2 and run it again under a new name. Within ±3.0 % of
  the earlier Plain2 run: continue, and report both. Outside again: the block is invalid. Its files
  stay in `logs/`, its runs are not used for set comparisons, and it is repeated, on another day if
  needed.
- **Basis** (proposed limit). `NEXT_SESSION.md` §3 read a remount repeat within 3 % as consistent
  with the +13.7 % result of August. On one mounting, the two 1 Oct runs of each set differ by
  +0.96, −1.06, +0.83 and +0.99 % (`compare_blades.py` on `logs/sweep_v1_<set>_20261001` against
  `_repeat_20261001`, run 6 Dec).
- The limit catches a gross change; it is not the resolution. The change from run 1 to run 15 is
  reported and modelled (§10). A 1–2 % difference, like FS 0.05's +1.8 % [−0.6, +4.2], is for the
  analysis, not for this rule.

**Blades and mount.** A crack, a loose blade or magnet, rubbing or a new noise: E-stop
(`TRAINING.md` rule 1). The run is void. It is repeated after re-seating, as a new mounting, and a
set with a cracked blade is withdrawn (§4).

### 9.1 The session check, `scripts/december_session_check.py`

The December tachometer reader for the Rotor speed row, one run at a time (§10's analysis needs
its own). Added 16 Dec 2026; tested on the 1 Oct files only, as
`tests/test_december_session_check.py` lists. With the system `python3` (numpy, pandas; the
`venv` has no pandas), from the repository root:

```bash
# after `protocol fingerprint: …` (§5): run files, peak power and, for a Plain2 run, the stop rule
python3 scripts/december_session_check.py v1_Plain2_m2_20261218 --previous v1_Plain2_m1_20261218
# once the logger file is stopped and copied to logs/tacho_<YYYYMMDD>/ (§5): also rotor speed
python3 scripts/december_session_check.py v1_Plain2_m2_20261218 --previous v1_Plain2_m1_20261218 \
    --logger logs/tacho_20261218/sweep_v1_Plain2_m2_20261218_RPM.csv
```

- **Checks.** The Protocol, Drive, Load, Set points, `limited_by`, Air and Rotor speed rows
  above; P_max as §10 (the largest step, `p_max_fit_w` alongside); for a Plain2 run, the stop
  rule (`compare_blades.py`'s LEVEL). `--previous` must be a Plain2 run that started before this
  one; one other than the latest is noted, as for a repeat after a failed check. **Not checked:**
  the Fan row (run its command above), the coast-down and the spins.
- **Exit status.** 0: nothing to act on. 1: a check failed; "Before the next mounting" gives the
  action of the table above. 2: a file is missing or unreadable (also a logger export whose
  header is not the 1 Oct one: §12, question 4), or `--previous` is not an earlier Plain2 run.
  3: the check itself failed; make the checks of §9 by hand.
- **Limits** (proposed; the 1 Oct values measured). A step has no speed when the pulses around
  it have a gap longer than 1.6 local intervals. A set point fails when under 75 % of its steps
  have a speed (1 Oct: 84.6 % or more, 22 of 26), or when its median speed is more than 15 % from
  what its terminal voltage implies (inferred; 1 Oct: −0.8 to +6.4 %). The generator constant
  must be within 10 % of 1 Oct's 31.3–31.5 mV/rpm, which catches two pulses per revolution or a
  wrong channel.
- **Clocks.** Aligned as `reports/roughness_2026-09/src/tacho.py` aligned 1 Oct: channel 1
  against the rig's terminal voltage, within ±10 s of the logger's time stamps. Beyond that the
  check fails and searches for the voltage within ±15 min of the stamps and of whole-hour shifts
  of them up to ±5 h (a logger clock on another time zone). If it prints an offset and the clock
  photographs (§3.7) agree, rerun with `--clock-offset <s>` (logger minus host).
- **Found on the 1 Oct files.** The gap check removes 5 of the 2,742 speeds that
  `rotor_speed_by_dwell.csv` marks valid, all at 1700 rpm in Plain and FS 0.05 runs: their windows
  span a 1.3–2.5 s pulse gap, and their speeds (25–360 rpm) are 22–95 % below what the terminal
  voltage implies (inferred). The published table is unchanged.

---

## 10 · How the runs will be compared

- The rules of `docs/07_blade_campaign.md` hold: same fingerprint only; a fit power is never
  compared with a largest-step power.
- As in the 1 Oct report §3: per run, the mean over the 14 set points of ln(P_max/P_ref), with P_ref
  Plain2's geometric mean at that set point (over the set points common to all runs if a run lacks
  one, §9).
- P_max is the largest step power, as in the 1 Oct report, so the December sets compare with 1 Oct
  on the same estimator. `docs/07_blade_campaign.md` prefers `p_max_fit_w`, which is reported
  alongside; on 1 Oct it moved the differences by at most 0.5 points (1 Oct report, App. A). The
  §9 drift check uses the fit (`compare_blades.py`).
- Sets: one-way ANOVA over these run means, the mountings as replicates (two per set, three for
  Plain2), with Tukey 95 % intervals (`docs/12_section_force_test.md` §6.3). As checks, a drift term
  on the run start times and a block term are fitted, and both are reported (§4); the set ×
  set-point interaction gives the dependence on wind speed (§1, the 7 Oct prediction).
- **Which runs are analysed.** Only the scheduled runs enter P_ref and the ANOVA: 15 (13 without
  Plain1; one more with the pause run, §4). A void run's repeat (§4) takes its place. A rotor-speed
  repeat (§9) is used for J7 only. A Plain2 repeat after a failed stop-rule check (§9) replaces the
  scheduled run only if that run is shown to be faulty; otherwise both are reported and the
  scheduled run is analysed.
- **What it can resolve** (calculated). If remounting adds nothing to the 1 Oct scatter of a run
  mean, 0.58 % (1 Oct report §8.1), a set against Plain2 carries a Tukey 95 % half-width of about
  ±2.0 % (7 sets, 15 runs, 8 degrees of freedom). At a run-mean scatter of 1 % it is ±3.5 %; at 2 %,
  ±7.0 %. A gain the size of FS 0.10's on 1 Oct (+12.8 %) stays resolved up to a scatter of about
  3.5 %. A difference the size of FS 0.05's (+1.8 %) is not resolved even at 0.58 %.
- An interval that contains zero bounds a difference; it does not show that two sets are equal.
- The 1 Oct sets against their own 1 Oct runs: a check between sessions, through ratios between
  rotors only, since 1 Oct recorded no air density.
- J7: per load step, λ = 2πnR/(60·v) with R = 0.1016 m and v from the commanded fan rpm (§6),
  plotted against generator torque as in Fig. 5 of the verification report. The coast-downs give
  the friction at light load, with speed from the channel-3 pulses, not the channel-1 voltage,
  which is capacitor-held (checklist item 4).
- The 1 Oct analysis code reads only that day's files. The session check (§9.1) reads one
  December run's rotor speed and peak power; a reader for this analysis (P_ref, the ANOVA, the J7
  plots) is still to be written.

---

## 11 · Safety

- `FIELD_CARD.md`, `TRAINING.md` §0, the checklist's safety notes and "Before you press enter" in
  `docs/07_blade_campaign.md` apply unchanged.
- The hardwired E-stop is the safety device. A hand on it during every run; if something is wrong,
  press it.
- Load ON before wind UP, wind DOWN before load OFF. `src/blade_sweep.py` does this inside
  `TurbineInterlock` (`src/chroma_load.py`). The interlock, the load arming and the dashboard's load
  gate are not edited, bypassed or worked around.
- The comm watchdog (3018/3019) stays enabled; the host is not on a UPS.
- Any reach into the section (mounting, spins, measuring, camera): fan stopped and confirmed, keypad
  in LOC, E-stop pressed. The E-stop is released and the keypad set to REM only for a run, with
  nobody in the section or diffuser.
- Before every run: the set seated, nothing loose, tools counted out; blades marked with a marker,
  not tape; magnets glued and set.
- Blades are inspected at every mounting. One Plain1 blade broke at the end of a 1 Oct run (1 Oct
  report §2.3); how is not recorded. An FS040 blade is estimated at 51.37 g against Plain2's
  38.83 g: about 1.3 times the centrifugal load at the same rotor speed (calculated from the Print
  Lab estimates).
- Hand spins only after `clean shutdown`, with the fan stopped and the E-stop pressed.
- No people in photos or stills (public repo).

---

## 12 · Open questions

1. **Print settings of the new sets.** Nozzle, layer height, walls, line widths, project file and
   plate of Plain2, FS040 and FS0025 are not in the repo. They decide which comparisons are clean
   (§2). FS005's print file is still unconfirmed.
2. **Plain1.** Is the set complete after the 1 Oct breakage? If not, drop runs 5 and 11 (§4).
3. **The mount.** A redesigned base plate with a longer shaft was proposed
   (`cfd/MEASUREMENTS_NEEDED.md` §0). If it is fitted, the 1 Oct sets compare with their 1 Oct runs
   only as a check, and the wobble may differ.
4. **Tachometer and logger.** Are they available, with the 1 Oct channels and export? Can the logger
   sample faster than 359.97 Hz (per-revolution resolution n²/(60·Fs): 4.0 % at 864 rpm,
   `reports/roughness_2026-09/inputs/taegu_rpm_20261001/README.md`)? Can the pulse also feed the
   rig's own input, so speed is on the rig clock (1 Oct report §8, recommendation 3)?
5. **Magnet balance.** Balance masses on B2 and B3, or the magnet on the shaft (1 Oct report §8,
   recommendation 2)?
   Either changes every rotor against 1 Oct; decide before the day and apply it to all seven sets.
6. **Dwell.** 1.0 s is kept for comparability with 1 Oct, although speed was still settling at the
   end of a step (median 0.9 %, more than 2 % in 15 % of steps; 1 Oct report §6). 2.0 s changes the
   fingerprint for all seven sets and adds about 1.4 h (§8).
7. **Scan locations.** Where the 1 Oct fields were taken is not recorded, and repeating them exactly
   needs it. Should the 1 Oct sets be re-scanned at the new fixed locations (§3.5)?
8. **Tunnel hours.** 6.4–7.4 h here (about 1 h more with the contingency) against 28–31 h in the
   verification report; settle which holds before the report quotes it again.
9. **Reference and warm-up.** Plain2 after every third run (1 Oct report §8, recommendation 1)
   instead of three times: two more mountings, 36–44 min. A discarded Plain2 warm-up run before run
   1 (18.0–21.9 min): the generator constant fell 0.6 % over the 1 Oct session, probably as it
   warmed (1 Oct report §6).
10. **Tunnel node.** Is the Nano running the tunnel-node firmware, not the balance firmware of
    `docs/12_section_force_test.md`? Without it, air temperature and pressure are written by hand.
