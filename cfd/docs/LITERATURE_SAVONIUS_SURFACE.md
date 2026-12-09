# Savonius surface treatments and printed roughness: literature review

6 Dec 2026; section 5 updated 9 Dec 2026 for the B2 results. Dr. Jahangiri noted on 1 Nov that
roughness generally lowers HAWT performance, while surface modifications, not necessarily equivalent to
random 3D-printing roughness, have improved Savonius rotors in several experiments, and recommended this
review. It serves J2 (turbulence and roughness modelling) and J4 (why the gains appear only at high
roughness).

47 sources, metadata checked against Crossref or the publisher; BibTeX in
[`literature_savonius_surface.bib`](literature_savonius_surface.bib). `[@key, abstract]`: only the
abstract was read. Searches ran to 6 Dec 2026. Labels: *measured* or *modelled* as the source states;
ours are *calculated*, *figure-read* (read from a source's plot), *inferred* or *proposed*. `n…` names
are macros in [`numbers.tex`](../../reports/cfd_verification_2026-12/numbers.tex).

**In short.** Each Savonius experiment found that added a deliberate texture measured a gain with its
best texture; distributed roughness lowered performance in the two studies found, both CFD; no study
measured a printed surface. On bluff bodies roughness moves the drag crisis to lower Re and raises
the drag beyond it; our rough wall function holds only the second effect (inferred).

## 1 · Surface treatments on Savonius rotors

Two-blade rotors, in air, against the same rotor untreated, unless stated.

| Source | Kind | Treatment | Conditions | Result |
|---|---|---|---|---|
| [@sumiati2024tiered] | measured; printed PLA+ | tiered zigzag, concave face | open jet, 3.3–6.0 m/s | Cp 0.286 vs 0.24 at 6 m/s, TSR 0.54–0.55: +19 % (calculated; paper +16 %) |
| [@dinata2025experimental] | measured; printed PLA | zigzag 0.5, 1, 2 mm, concave face | 4–6 m/s | gain rises with height: 2 mm +26.5 % at 6 m/s; 0.5 mm +18.4 % at 4 m/s, −4.5 and −2.6 % at 5 and 6 m/s (figure-read) |
| [@alabsi2021experimental, abstract] | measured; blade count not given | zigzag, concave face; size not given | 9 m/s | Cp 0.292 vs 0.26: +12.3 % (calculated) |
| [@mishra2020numerical] | measured; PVC | dimples 1 mm deep, convex face | 0.86–3.85 m/s; electrical Cp | peak Cp +11 % (one stage), +4 % (two), figure-read |
| [@sampelawang2024enhancing] | measured; water | grooves 4 mm deep, concave face | 60 rpm; static Cd in air | efficiency 35.66 vs 30.96 % (TSR 1.26); static Cd 3.081 vs 2.71, peaking at 12.5–15 mm width |
| [@sumiati2024zigzag] | modelled; 3D URANS | zigzag 0.25–1 mm, concave face | 5 m/s | Cp at 1 mm +29 % stated, about +42 % from its Fig. 5; Cp from peak torque |
| [@gong2026numerical, abstract] | modelled; 2D URANS | serrations, concave face | TSR 0.6–1.4 named | hz/r 0.175: +9.08 % (TSR 1.2), +22.31 % (1.4); hz/r 0.375: −12 % (TSR 0.6) |
| [@matyazik2023effect, abstract] | modelled; static rotor, blade count not given | roughness on the blades | not given | roughness "decreases the static coefficient" |
| [@abhista2024numerical] | modelled; conference | sandpaper no. 120–320, convex faces | 5 m/s | peak Cm −3.38 %, Cp −3.34 %; mean Cd +2.5 to +3.2 % |
| [@ang2026performance] | measured; 3 blades, printed ABS | none; surface unmeasured | 3–5 m/s | blockage-corrected Cp 0.181–0.186, 26 % below the authors' CFD |

- **Established within these sources.** Each texture experiment measured a gain for its best texture
  [@sumiati2024tiered; @dinata2025experimental; @alabsi2021experimental, abstract;
  @sampelawang2024enhancing; @mishra2020numerical]. The authors credit more drag or pressure on the
  concave face and more wetted area [@sumiati2024zigzag; @sumiati2024tiered; @dinata2025experimental;
  @sampelawang2024enhancing], or later separation on the convex face, as on a golf ball
  [@mishra2020numerical], without measuring it. Treatments also lost: the smallest zigzag at 5–6 m/s
  [@dinata2025experimental], taller serrations [@gong2026numerical, abstract], capped vents, which
  cut positive and added negative torque [@rathod2019effect, abstract], and distributed roughness in
  both CFD studies, neither giving a sand-grain height [@matyazik2023effect, abstract;
  @abhista2024numerical].
- **Weight.** Three of the seven texture studies come from one group of three authors
  [@sumiati2024zigzag; @sumiati2024tiered; @dinata2025experimental], and no experiment read in full
  reports an uncertainty
  [@sumiati2024tiered; @dinata2025experimental; @mishra2020numerical; @sampelawang2024enhancing]. The
  closest to our method, printed plain and textured rotors in a tunnel, did not measure the surfaces
  [@sumiati2024tiered]; the printed three-blade test names surface roughness among unmeasured causes
  of its shortfall [@ang2026performance].
- **Scale and regime (calculated).** Where stated, the textures are 0.25–4 mm, 2.6–105 times our
  scanned height k (about 38 µm for Plain, FS 0.05 and FS 0.10; 84–97 µm for FS 0.20; measured,
  `cfd/docs/ROUGHNESS_KS.md` §2). Air tests ran at 9 m/s or less, and where TSR is reported the
  comparisons are at 0.25 or above [@dinata2025experimental; @sumiati2024tiered;
  @sampelawang2024enhancing]. Our three-blade rotor ran at 10.2–38 m/s, at TSR 0.090–0.181 at
  23 m/s (measured; `nLamHeavyLo`, `nLamLightHi`).

## 2 · Equivalent sand-grain roughness of printed surfaces

- **No measured ks for FDM or fuzzy skin in external flow.** The one FDM flow study that assigns a
  sand-grain height equates it with a gauged ridge depth, 70–210 µm for ridges designed at 0.1–0.6 mm
  (0.70–0.35 of design, calculated), and found no measurable friction-factor change under its
  conditions (pipe flow, Re ≈ 6,300); sub-mm ridges were "partially masked by intrinsic deposition
  texture and filament swelling" [@harmon2026design]. The
  one fuzzy-skin morphology study has no flow data [@vesco2025fuzzy, abstract]. Printing also
  filtered a designed random surface, krms 101 to 91 µm [@flack2020skin], and our scans read 2–8
  times below the nominal Ra (`nNomOverRaLo`/`Hi`).
- **Ra does not fix ks.** On additively manufactured surfaces ks/Ra was about 1.1–2.3
  [@hartsfield2021understanding] and 12–16 [@stimpson2017scaling] (calculated) and 5.5–21
  (figure-read) [@wildgoose2024roughness]. Hartsfield et al. found "no correlation" with any standard
  roughness statistic, and ks at least 40 % below the Adams et al. (2012) Ra rule
  [@hartsfield2021understanding]; the Flack–Schultz correlation was tried "with little or no success"
  [@stimpson2017scaling]; a fit on rms height and skewness beat Ra-based correlations on friction,
  though in-sample against out-of-sample [@wildgoose2024roughness].
- **Correlations are fitted elsewhere.** Our ks = 2.09 t (`ROUGHNESS_KS.md` §3) rests on
  ks ≈ 4.43 krms(1+Sk)^1.37, fitted to 16 fully rough surfaces (13 with ks above 500 µm); it
  over-predicts the two smallest by 106–113 % and excludes wavy roughness [@flack2010review]. At
  Sk ≈ 0 a later four-surface fit, ks ≈ 2.11 krms [@flack2020skin], gives about half: 25–398 µm for
  FS 0.025–0.40 against 52–835 µm (calculated; `nKsNomFs*`). Use beyond a fitted region "involves a
  dangerous degree of extrapolation", and in the transitionally rough regime ks alone is insufficient
  [@chung2021predicting].
- **Slope matters at low slope.** The effective slope ES scales the roughness function of irregular
  walls, changing behaviour near 0.15 [@napoli2008effect, abstract]; pyramids with ES < 0.35 did not
  scale with height [@chung2021predicting]. On printed surfaces with ES 0.09–0.14, unfiltered krms
  and kt ranked ks in reverse, ES in order [@barros2018measurements]. The slope factor of
  [@forooghi2017toward, abstract] rises from 0.27 to 0.97 over the nominal ES of FS 0.025–0.20
  (0.083–0.673, ES = (2t/3)/0.2 mm; calculated; the first two below its fitted ES of about 0.2), and
  rescaling one AM surface raised ks 14-fold for a 2.5-fold rise in Ra [@garg2023large].

## 3 · Roughness and the drag of bluff bodies and curved plates

- **Two opposite effects.** On cylinders roughness lowers the critical Re and raises the minimum and
  post-crisis drag ([@achenbach1971influence] as summarised in [@pasam2023influence;
  @rodriguez2017les]); on spheres it lowers the critical Re and raises the transcritical CD
  [@achenbach1974effects, abstract]. At ks/D 1.1–3 × 10⁻³ a cylinder's critical Re fell from about
  2 × 10⁵ to 1 × 10⁵ and its CD at Re 6.8 × 10⁵ rose from 0.87 to 1.01 [@pasam2023influence]. Beyond
  the crisis a larger momentum deficit makes the layer separate earlier [@guven1980surface,
  abstract]; at it, flow separating in dimples reattaches turbulent with high near-wall momentum,
  cutting CD by over 50 % for Re ≥ 0.9 × 10⁵ but not at 0.5 × 10⁵ [@choi2006mechanism].
  Subcritically roughness leaves the layer unchanged [@achenbach1971influence, as summarised], though
  at k/D = 0.02 an LES finds it triggering transition there too [@rodriguez2017les].
- **Height, form and flow move the threshold.** Deeper dimples [@choi2006mechanism], taller ribs and
  rougher fabrics [@skeide2020significant] lower the critical Re and raise the drag floor; the lowest
  mean drag came from an intermediate rib height, and among plain fabrics from the roughest
  [@skeide2020significant]. Seams and higher turbulence lowered critical Re and drag
  [@nasresfahani2024effect, abstract]; blockage raised both for spheres [@achenbach1974effects,
  abstract]; dimples keep post-crisis CD nearer smooth than sand does [@bearman1993control,
  abstract]; strips reproduce high-Re flow where distributed roughness cannot
  [@nakamura1982effects, abstract]. On falling spheres grooves moved the crisis from Re 2.8 to
  0.8 × 10⁵, while random beads gave no crisis and 10 µm sanding nothing [@lyotard2007polymer].
- **Curved plates.** Thin arcs show a step "force crisis" whose critical Re falls with incidence
  (1.44 × 10⁵ at 11°), set by relaminarisation behind the leading-edge bubble; roughness was not
  tested [@souppez2022turbulent]. Our blade is deeper and thicker: depth/chord about 0.46 against a
  camber/chord of 0.22, t/c 0.039 against 0.009–0.018 (calculated; `cfd/MEASUREMENTS_NEEDED.md`,
  `cfd/README.md`, `cfd/rotor2d/README.md`).

## 4 · CFD practice, and roughness on lift-type rotors

- **On lift-type rotors the sign follows the boundary-layer regime.** In tests at Re 0.8–4.4 × 10⁶,
  140 µm roughness at 15 % density cut maximum L/D by 42 % [@langel2015analysis], and erosion cost
  about 5–25 % of annual energy (modelled) [@sareen2014effects]. On a small H-rotor, smoothing as-made
  blades lowered performance below Re ≈ 3 × 10⁴ and raised it above [@howell2010wind]; roughening a
  VAWT's shaft raised the turbine's CP by 1.7 % by making the shaft flow critical (modelled)
  [@rezaeiha2017effect].
- **Dimension and model.** 2D Savonius Cp exceeded 3D by 17.7–41.5 %, through the transverse force
  [@ferrari2017cfd]; 2D was "significantly higher" for an H-rotor too [@howell2010wind]. SST beat
  three other models on Savonius rotors [@nasef2013evaluation, abstract], with Spalart–Allmaras and
  realizable k–ε about 10 % below it [@ferrari2017cfd]; comparison with tunnel data "revealed the
  importance of applying a laminar–turbulent transition model" [@kacprzak2013numerical, abstract].
  For H-rotors only SST and its transitional forms were acceptable, the latter recommended below
  Re_c ≈ 2.5 × 10⁵ [@rezaeiha2019accuracy].
- **Convergence.** A 1 % revolution-to-revolution test passed while CP was still about 9 % high, and
  about 100 cells along the chord gave a spurious stall [@balduzzi2016critical]; a finer step is
  advised after any change that could alter separation, roughness included (not simulated)
  [@rezaeiha2018towards]; Ferrari et al. refined only outside a fixed wall layer [@ferrari2017cfd].
- **Roughness in RANS.** Fluent's sand-grain wall function shifts the log law by ΔB(Ks+), zero below
  Ks+ 2.25 and transitional to 90 (Cebeci–Bradshaw); rough wall functions need yP > Ks, Cs is left at
  0.5 for lack of guidelines, and "there is no universal roughness function that is valid for all
  types of roughness" [@blocken2007cfd]. Three SST roughness implementations reach acceptable
  numerical uncertainty with significantly different settings [@eca2011numerical, abstract]. Roughness-triggered transition has been added to γ–Reθ,
  judged qualitatively at Re about 10⁶ [@langel2015analysis]; SST with intermittency and a rough-wall
  law matched rough-cylinder Cd within −4.8 to +9.4 % at Re_D 2.9–8.0 × 10⁴ [@rezaeiha2017effect].

## 5 · What this means for J2 and J4 (our inference)

*Inference or proposal throughout; the sources give the premises, the project files the numbers.*

**J2.**
1. SST with an LM (γ–Reθ) check follows Savonius and VAWT practice [@nasef2013evaluation;
   @kacprzak2013numerical; @rezaeiha2019accuracy]; our chord Re, 3.2 × 10⁴–1.2 × 10⁵
   (`cfd/docs/LEARNING_LOG.md` §3), lies where transitional models are recommended
   [@rezaeiha2019accuracy], supporting the planned LM rotor.
2. `nutkRoughWallFunction` has the same roughness function and limits as Fluent's [@blocken2007cfd]
   (`ROUGHNESS_KS.md` §1). It models the turbulent-wall penalty [@guven1980surface, abstract], not the
   crisis [@pasam2023influence; @choi2006mechanism], consistent with the rough blade's drag rise with
   its convex side to the wind (+5.5 % at Ks 400 µm; `nWfOneEightyTwoFive`). The scanned heights put
   the blades at Ks+ 2–7 (`nKspSecLo`/`Hi`), astride its 2.25 switch, where printed random surfaces
   had already left the smooth regime (ks+ 0.7–6) [@barros2018measurements; @flack2020skin]: the
   small modelled effect there (+0.73 % edge-on at Ks 50 µm; `nWfNinetyFifty`) reflects the chosen
   transition function as much as the surface.
3. The 2D rotor's C_Q is not a tunnel prediction [@ferrari2017cfd]. Its B1 meshes share one 870 µm
   wall cell (`nRotWallCellUm`), so the grid study tests the outer mesh only; the gain's spread (+62,
   +27, +36 %, coarse to fine; `nBoneROneCoarsePct`, `nRotEffTenPct`, `nBoneROneFinePct`) could come
   from where that mesh places separation [@balduzzi2016critical], and a roughness effect needs its
   own grid study [@eca2011numerical, abstract]. Resolved roughness is resolution-sensitive too:
   13.6–21.4 % in an LES [@rodriguez2017les]; our texture's α-180 rise went from +13.6 to +5.9 % on
   the 20 µm wall (`nTexEffLong`, `nBoneTTwoEff`).
4. The B2 equivalent Ks of t 0.20 mm at α 180 is 426 µm on the 20 µm wall but above 400 µm (878 µm
   extrapolated) on the 40 µm wall (`nKsEqTwentyOneEighty`, `nKsEqFortyOneEighty`), and at α 90 (edge-on)
   beyond the Ks-400 run: it moves with the mesh, so it tests neither 4.43 Rq (422 µm) [@flack2010review]
   nor 2.11 krms (about 201 µm) [@flack2020skin] (calculated).

**J4.** Measured peak-power change against Plain: FS 0.05 +1.8 % [−0.6, +4.2] (not resolved), FS 0.10
+12.8 % [+10.1, +15.5], FS 0.20 +16.2 % [+13.5, +19.0] (`nGainFs*`; Tukey 95 %). Readings the sources
allow, none tested on our blades:
1. **The sign is open.** Both Savonius roughness studies predict a loss [@matyazik2023effect,
   abstract; @abhista2024numerical]; our rotor CFD gains at Ks 400 µm through the advancing blade's
   edge-on drag (against the same wall function at Ks 0; `cfd_verification.tex` §J3), by an amount not
   converged in the mesh; the returning blade's drag rise, as in [@abhista2024numerical], is not resolved
   if the rotor 2u is too narrow. The static rotor's mean starting torque rises with Ks 400 µm
   (`nStaticDcq`, +0.0134 ± 0.0051 in C_Q, +23 %; it rises at θ 60–105° and falls at 0, 30 and 45°; 15°:
   not resolved), the opposite sign to the decrease that [@matyazik2023effect, abstract] reports; that
   abstract gives no roughness heights, so only the sign compares.
2. **A crisis threshold (tripping).** At a fixed speed, a critical Re that falls as roughness grows
   (§3) could appear as gains only above a roughness threshold. By analogy only (diameter against
   chord), the scanned k/c of 0.8–2.0 × 10⁻³ (c = 48 mm; calculated) matches cylinders with the crisis
   at Re 1–2 × 10⁵ [@pasam2023influence], at or above our top chord Re of 1.2 × 10⁵, while the nominal
   FS 0.20 ks/c of 8.8 × 10⁻³ is near dimples (depth/D 9 × 10⁻³) that lowered CD from Re ≈ 4 × 10⁴
   [@bearman1993control, abstract]. Tripping across our speeds is therefore plausible only if the
   effective roughness is nearer the programmed than the scanned texture (`cfd_verification.tex`
   §J4). The 7 Oct prediction that a rougher set gains from a lower speed
   (`docs/13_december_round.md` §1) is consistent with these sources; FS 0.025 and FS 0.40 can test it.
3. **A slope or scaling threshold.** The nominal ES of FS 0.05–0.20 (0.17–0.67, calculated) spans the
   values where the sources report a change (0.15 [@napoli2008effect, abstract]; 0.35 for pyramids
   [@chung2021predicting]), and slope-weighted ks grows faster than height [@forooghi2017toward,
   abstract; @garg2023large]; our mapping is linear in t, and printed ES is unmeasured.
4. **Placed versus random texture.** Gains rose with zigzag height [@dinata2025experimental] and
   static drag rose then fell with groove width [@sampelawang2024enhancing]: a threshold, perhaps an
   optimum, for features 5–105 times our scanned k. Random beads gave no crisis where grooves did
   [@lyotard2007polymer], and our 2D texture is spanwise ridges, expected to trip more readily than
   the print (`cfd_verification.tex` §J2).
5. **The surface may not be the cause.** One print per level; Plain has 0.2 mm layers against 0.1 mm
   for FS 0.05 and FS 0.10 (`nLayerPlain`, `nLayerFsFive`, `nLayerFsTen`); mounting variation is
   unmeasured (`docs/13_december_round.md` §1); whether the speed gain is aerodynamic or a change in
   resisting torque is not determined (`reports/roughness_2026-09/HANDOFF.md`). No source separates
   these; the December repeats and coast-downs are designed to (proposed).

## 6 · Gaps

- No measured ks or drag for FDM or fuzzy skin; fuzzy-skin Sa and Sdq [@vesco2025fuzzy, abstract]
  need library access. Proposed for the Keyence processing: ES, Sk and filtered krms beside Ra
  [@barros2018measurements; @chung2021predicting; @wildgoose2024roughness].
- No Savonius study tests random roughness in a tunnel, measures a printed blade, compares printed
  with smoothed blades, textures a three-blade rotor, or compares textured and plain rotors below
  TSR 0.25 or above 9 m/s in air. None found on riblets (OpenAlex and web, 6 Dec 2026) or on a
  roughened isolated bucket or arc ([@souppez2022turbulent]: smooth arcs).
- No roughness-transition model in OpenFOAM; the published route was judged at Re about 10⁶
  [@langel2015analysis].
- Proposed edits to `ROUGHNESS_KS.md`: cite [@stimpson2017scaling] for the Ra/Dh rule; drop "3–6 Ra"
  as a bound; flag the Adams constant (5.683 in [@hartsfield2021understanding], 5.86 there); mark the
  Flack–Schultz coefficients as checked [@flack2010review; @flack2020skin] and Cs = 0.5 as the usual
  default [@blocken2007cfd].
- Leads, not reviewed: Kacprzak and Sobczak 2014, doi:10.1088/1742-6596/530/1/012063 (transition
  model, Savonius); Sampelawang et al. 2025, doi:10.4028/p-p8uv6k (grooves); Aulia, Sakti and
  Irfansyah 2023, Approach 7(2), 154–159 (sandpaper on a printed rotor; peer review unverified);
  Sanchez Ramirez et al. 2019, doi:10.1108/RPJ-09-2018-0251 (FDM aerofoil drag).
