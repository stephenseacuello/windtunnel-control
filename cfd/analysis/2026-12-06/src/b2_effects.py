"""B2 effects (submitted 6 Dec 2026): the rough-wall Ks sweep, the resolved texture on the 20 um wall at alpha 90
and 270, the equivalent Ks of each texture level, the smaller-step check of the smooth section, and the static
rough rotor. Runs on whatever rows exist: a case not yet finished is absent from the outputs, and the report
prints "pending" for it.

Reads (read only):
  cfd/stage2/results/stage2_polars.csv        rough wall (wf) and texture (tex) runs
  cfd/section2d/results/section_polars.csv    smooth wall-resolved section
  cfd/rotor2d/results/rotor_static.csv        static rotor
  cfd/stage2/runs/<case>/{case.json, log.pimpleFoam, postProcessing/forceCoeffs1}   the texture runs of
                                              b2_tex_convergence.csv (record_health, window_record; local, git-ignored)
  cfd/analysis/2026-12-16/out/long_runs.csv   the alpha-270 A9c reference (run cfd/analysis/2026-12-16/src/long_runs.py
                                              first; without it the dCd_A9c columns are blank)
  cfd/analysis/2026-10-15/out/roughness_wf_effects.csv   (check: the October rough-wall effects)
  reports/cfd_verification_2026-12/numbers.tex           (check: the B1 texture effects quoted in the report)
Writes cfd/analysis/2026-12-06/out/:
  b2_wf_sweep.csv       alpha, Ks: Cd, Cl, change from Ks 0 at the same alpha, Ks+ (maxCo 2.5, medium wf mesh)
  b2_tex_levels.csv     alpha, wall spacing (nseg), t, seed: Cd, Cl, St, change from t 0 seed 1 of the same mesh family;
                        the smooth reference's drag-record health (ref_jump_ratio, ref_lag1; below), ref_settled and
                        ref_source ('run to 150 c/U', or for alpha 270 on the 20 um wall, once pulled, 'continued to
                        450 c/U, last 300')
  b2_ks_equivalent.csv  the Ks at which the rough-wall drag change equals each texture level's drag change
  b2_tex_convergence.csv  added 24 Dec 2026 (J1, textured blade): alpha 90 and 180, t 0.20 against t 0 (seed 1) on
                        each wall spacing (40, 20, 10 um: nseg 5, 10, 20) and maxCo run (S2c, S2f, S2i, S2k): Cd, Cl,
                        St, Cd_std, Cl_std and cycles of both runs, the change, each record's health (jump ratio,
                        lag-1, healthy), the window screen (window_record: first-residual median and share above 0.1,
                        sigma_w, clean), the drag spectrum's peak St_cd and the change in each 25-c/U block
                        (dCd_b1-b4, 50-75 ... 125-150 c/U)
  b2_wf_step.csv        added 24 Dec 2026 (S2j): the rough wall (medium wf mesh) at maxCo 5, 2.5, 1.25 and 0.625, alpha 90
                        and 180: Cd and Cl at Ks 0 and 400, the Ks-400 changes, and the clean test over each run's last
                        10 c/U (clean_last)
  b2_tex_levels.csv also carries, at alpha 270 on the 20 um wall (24 Dec 2026), the change against the A9c smooth
                        reference's whole-cycle mean (Cd0_A9c, dCd_A9c_pct), its range with the reference moved by the
                        two stated A9c differences (dCd_A9c_lo, _hi; not a bound) and the equivalent-Ks flag against
                        that reference (Ks_flag_A9c); b2_tex_convergence.csv carries the same flag (Ks_flag)
  b2_timestep.csv       smooth section, medium mesh, alpha 90 and 180: Cd and Cl at each maxCo, observed order,
                        Richardson estimate and GCI (Celik et al. 2008) over the three smallest steps; drag-record
                        health (Cd_jump_ratio, Cd_lag1)
  b2_static_rotor.csv   static rotor, assembly A: C_Q at each theta, Ks 0 and 400 (same rough wall function), with 2u
                        from each run's CQ_sem and whether the change is resolved beyond it (resolved_2u). C_Q and
                        theta in the CCW frame of the rotating runs (the static files ran CW: C_Q sign flipped,
                        theta = (-theta_file) mod 120; theta_deg_file keeps the file value)
  b2_check.csv          reproduction checks

Conventions. Changes are relative to the smooth case of the same family, angle and time step: rough wall
against Ks 0 (nutkRoughWallFunction, Cs 0.5), texture against t 0 with seed 1 on the same wall spacing. The two
families have different smooth levels (wall function against wall resolved), so the equivalent Ks matches
relative drag changes, not drag levels. Completeness: a stage-2 or section row counts when t_end_conv reaches its
run length (150 c/U, or N in an _N<N>A<n> name); a static rotor row when avg_window_complete is True.

Drag-record health (added 9 Dec 2026). The alpha-270 smooth reference's drag is noise at the sampling interval
(median change between successive samples 0.88 of its r.m.s., lag-1 autocorrelation 0.18; its first pressure solve
starts above 0.1 in every step), so its mean is not a usable reference however many cycles its spectrum seems to
hold. Cd_jump_ratio = median |Cd(i+1) - Cd(i)| / Cd r.m.s. over the averaging window, from the run's
postProcessing/forceCoeffs1 (local, git-ignored; blank when the run folder is not on this machine): about 0.95 for
white noise, about 2 pi / N for a sinusoid sampled N times a period (0.07 for the alpha-90 reference's shedding at
St 0.65, sampled every 0.02 c/U), and insensitive to a few isolated spikes
(the alpha-180 20 um reference has start-up spikes at 50-70 c/U, lag-1 0.004 over its window, ratio 0.0001). A
smooth reference counts as settled when its window holds at least 5 cycles or its drag barely fluctuates (Cd_std
< 1 % of Cd), and its record is healthy (ratio < 0.5, or Cd_std < 1 % of Cd; unknown counts as healthy, which
leaves the result as before this check). After the alpha-270 continuation is pulled, also read its solver log.
"""
import csv
import math
import re
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[1]
REPO = BASE.parents[2]
OUT = BASE / "out"
ALPHAS = (90.0, 180.0, 270.0)
TEX_T = (0.025, 0.05, 0.1, 0.2)


def rows(rel):
    with open(REPO / rel, newline="") as f:
        return {r["name"]: r for r in csv.DictReader(f)}


def complete(name, r):
    m = re.search(r"_N(\d+)A\d+", name)
    need = float(m.group(1)) if m else 150.0
    return r.get("t_end_conv") not in (None, "") and float(r["t_end_conv"]) >= need - 0.5


def f(x):
    return float(x) if x not in (None, "") else float("nan")


def pct(a, b):
    return 100.0 * (a / b - 1.0)


def write(name, recs, cols):
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in recs:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


def wf_name(alpha, ks):
    return f"a{alpha:05.1f}_U23.0_SST_wf_Ks{ks}_Tu1.0_Co2.5n2"


def tex_conv_name(alpha, t, nseg, maxco):
    """Seed-1 SST texture case at 23 m/s on the 40 / 20 / 10 um wall (nseg 5 / 10 / 20) at a given maxCo."""
    return f"a{alpha:05.1f}_U23.0_SST_tex{t:.3f}_s1{ {5: '', 10: '_n10', 20: '_n20'}[nseg]}_Tu1.0_Co{maxco:g}n2"


def tex_name(alpha, t, seed, nseg):
    return f"a{alpha:05.1f}_U23.0_SST_tex{t:.3f}_s{seed}{'_n10' if nseg == 10 else ''}_Tu1.0_Co2.5n2"


CONT270 = REPO / "cfd/stage2/runs/_cont_a270_tex0_n10"     # hysteresis_restart.py continuation of the t 0 case
JUMP_MAX = 0.5      # healthy drag record: median |dCd| between successive samples below half its r.m.s.


def record_health(run_dir, window=None):
    """(Cd_jump_ratio, Cd_lag1) of a run's drag record over its averaging window [t_end - window, t_end] (window in
    c/U; default the case's nAvg, as cfd/post/section_summary.py takes it), from postProcessing/forceCoeffs1; ("", "")
    when the run folder is not on this machine (run folders are git-ignored)."""
    import json
    import sys
    run_dir = Path(run_dir)
    if not (run_dir / "case.json").exists() or not (run_dir / "postProcessing" / "forceCoeffs1").exists():
        return "", ""
    sys.path.insert(0, str(REPO / "cfd/post"))
    import section_summary as S   # its restart-joining reader of postProcessing tables
    P = json.loads((run_dir / "case.json").read_text())
    names, fc = S.read_table(run_dir / "postProcessing" / "forceCoeffs1", "coefficient.dat")
    if fc.shape[0] < 32:
        return "", ""
    t, cd = fc[:, 0], fc[:, {n: i for i, n in enumerate(names)}["Cd"]]
    w = t >= max(t[0], t[-1] - (window if window else P["nAvg"]) * P["convTime"])
    x = cd[w] - cd[w].mean()
    if not np.any(x):
        return 0.0, ""
    return (float(np.median(np.abs(np.diff(cd[w]))) / np.sqrt((x * x).mean())),
            float((x[:-1] * x[1:]).sum() / (x * x).sum()))


def byte_frac_at(log, t_s):
    """Fraction of the log's bytes at which its first step with 'Time = ' at or after t_s (s) starts (bisection on
    byte offsets; a log's bytes per c/U are not uniform, so a fraction of the run's c/U is not a byte fraction)."""
    import re as _re
    size = log.stat().st_size
    lo, hi = 0, size
    with open(log, "rb") as fh:
        for _ in range(40):
            if hi - lo < 1 << 16:
                break
            mid = (lo + hi) // 2
            fh.seek(mid)
            m = _re.search(rb"\nTime = ([\d.eE+-]+)", fh.read(1 << 16))
            if not m or float(m.group(1)) >= t_s:
                hi = mid
            else:
                lo = mid
    return lo / size


def window_record(run_dir):
    """The averaging window's record of a run (forceCoeffs1 samples, 0.02 c/U; case.json nAvg), and what the drag
    record says beyond the jump ratio (24 Dec 2026): the window screen of cfd/analysis/2026-12-16 (first-pressure-solve
    residuals sampled from 40 pieces of the log over the window: median and share above 0.1; sigma_w of the Cd
    samples), the drag spectrum's largest peak (St_cd, cfd/post/section_summary.strouhal on Cd: blank when it returns
    no value, e.g. when a drifting record puts more power at its two-cycle floor than at its peak) and the four 25-c/U
    block means of Cd over the window. The log is sampled from the byte at which the window's first step starts
    (byte_frac_at). clean is '' when the log gives no residuals. {} when the run folder is not on this machine."""
    import json
    import sys
    run_dir = Path(run_dir)
    if not (run_dir / "case.json").exists() or not (run_dir / "postProcessing" / "forceCoeffs1").exists():
        return {}
    sys.path.insert(0, str(REPO / "cfd/post"))
    sys.path.insert(0, str(REPO / "cfd/analysis/2026-12-16/src"))
    import section_summary as S
    import jump_diagnosis as J
    P = json.loads((run_dir / "case.json").read_text())
    names, fc = S.read_table(run_dir / "postProcessing" / "forceCoeffs1", "coefficient.dat")
    col = {n: i for i, n in enumerate(names)}
    t, cd = fc[:, 0], fc[:, col["Cd"]]
    tc, nav, nend = P["convTime"], float(P["nAvg"]), float(P["nConv"])
    w = t >= max(t[0], t[-1] - nav * tc)
    fs = tc / float(np.median(np.diff(t[w])))
    lg = run_dir / "log.pimpleFoam"
    res = J.sample_log(lg, byte_frac_at(lg, (nend - nav) * tc)) if lg.exists() else np.array([])
    tcu = t / tc
    edges = np.linspace(nend - nav, nend, 5)
    blocks = [float(cd[(tcu > a + 1e-6) & (tcu <= b + 1e-6)].mean()) for a, b in zip(edges[:-1], edges[1:])]
    return dict(res_med=float(np.median(res)) if res.size else "", res_frac=float(np.mean(res > J.R_HIGH)) if res.size else "",
                sigma_w=float(J.sigma_white(cd[w], fs)), St_cd=float(S.strouhal(t[w], cd[w], P["cRef"], P["Uinf"])[0]),
                blocks=blocks, clean=("" if not res.size else
                                      bool(np.median(res) < J.CLEAN_MED and np.mean(res > J.R_HIGH) < J.CLEAN_FRAC
                                           and J.sigma_white(cd[w], fs) < J.CLEAN_SW)))


def clean_last(run_dir, span=10.0):
    """The clean test of cfd/analysis/2026-12-16 over a run's last `span` c/U: first-pressure-solve residuals sampled
    from 40 pieces of the log from the byte where that stretch starts (median < 0.01, under 5 % above 0.1) and sigma_w
    of the Cd samples (< 0.002). '' when the run folder or its log is not on this machine."""
    import json
    import sys
    run_dir = Path(run_dir)
    lg = run_dir / "log.pimpleFoam"
    if not (run_dir / "case.json").exists() or not lg.exists():
        return ""
    sys.path.insert(0, str(REPO / "cfd/post"))
    sys.path.insert(0, str(REPO / "cfd/analysis/2026-12-16/src"))
    import section_summary as S
    import jump_diagnosis as J
    P = json.loads((run_dir / "case.json").read_text())
    tc, nend = P["convTime"], float(P["nConv"])
    names, fc = S.read_table(run_dir / "postProcessing" / "forceCoeffs1", "coefficient.dat")
    t, cd = fc[:, 0], fc[:, {n: i for i, n in enumerate(names)}["Cd"]]
    w = t / tc > nend - span
    res = J.sample_log(lg, byte_frac_at(lg, (nend - span) * tc))
    if not res.size:
        return ""
    sw = J.sigma_white(cd[w], tc / float(np.median(np.diff(t[w]))))
    return bool(np.median(res) < J.CLEAN_MED and np.mean(res > J.R_HIGH) < J.CLEAN_FRAC and sw < J.CLEAN_SW)


def healthy(jump_ratio, cd_std, cd_mean):
    """Healthy drag record: steady (Cd_std < 1 % of Cd) or smooth between samples; unknown ('') counts as healthy."""
    return jump_ratio == "" or cd_std < 0.01 * abs(cd_mean) or jump_ratio < JUMP_MAX


def a9c_reference():
    """The alpha-270 smooth reference under the A9c (converged-coupling) settings: the whole-cycle mean Cd of
    _relaxA9cL_a270_tex0_n10 from cfd/analysis/2026-12-16/out/long_runs.csv, or None if that file or row is absent."""
    import csv as _csv
    pth = REPO / "cfd/analysis/2026-12-16/out/long_runs.csv"
    if not pth.exists():
        return None
    for row in _csv.DictReader(open(pth)):
        if row["case"] == "a270" and row["setting"] == "A9c" and row.get("wholecycle_mean_Cd"):
            return float(row["wholecycle_mean_Cd"])
    return None


def cont270_reference(window=300.0):
    """The alpha-270 smooth reference (t 0, seed 1, nseg 10) continued from 150 to 450 c/U (Unity job 2859621):
    cfd/post/section_summary.py over its last `window` c/U, or None while it is missing or unfinished."""
    import json
    import subprocess
    if not (CONT270 / "log.reconstructPar").exists():
        return None
    out = subprocess.run(["python3", str(REPO / "cfd/post/section_summary.py"), str(CONT270), "--window", str(window)],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    d = json.loads(out.stdout)
    return d if float(d.get("t_end_conv", 0)) >= 449.5 else None


def main():
    st2 = {n: r for n, r in rows("cfd/stage2/results/stage2_polars.csv").items() if complete(n, r)}
    c270 = cont270_reference()
    cont_used = False      # True once the alpha-270 reference is the continuation (b2_tex_levels.csv ref_source)
    if c270 is not None:   # replace the unsettled 150-c/U reference by the continuation's last 300 c/U
        key = tex_name(270.0, 0.0, 1, 10)
        if key in st2:
            jr, l1 = record_health(CONT270, window=300.0)
            st2[key] = dict(st2[key], Cd_mean=str(c270["Cd_mean"]), Cd_std=str(c270["Cd_std"]),
                            Cl_mean=str(c270["Cl_mean"]), St=str(c270.get("St", "")),
                            n_cycles_avg=str(c270["n_cycles_avg"]), St_peak_frac=str(c270.get("St_peak_frac", "")),
                            Cd_jump_ratio=jr, Cd_lag1=l1,
                            name=key + " (continued to 450 c/U, last 300)")
            cont_used = True
            print(f"alpha 270 reference: continuation, Cd {c270['Cd_mean']:.4f}, Cd_std {c270['Cd_std']:.4f}, "
                  f"{c270['n_cycles_avg']:.1f} cycles in the last 300 c/U, jump ratio {jr}, lag-1 {l1}")
    sec = {n: r for n, r in rows("cfd/section2d/results/section_polars.csv").items() if complete(n, r)}
    sta = {n: r for n, r in rows("cfd/rotor2d/results/rotor_static.csv").items() if r.get("avg_window_complete") == "True"}
    checks = []

    # ------------------------------------------------------------ rough-wall sweep (maxCo 2.5, medium wf mesh)
    wf, wf_curves = [], {}
    for a in ALPHAS:
        pat = re.compile(rf"^a{a:05.1f}_U23\.0_SST_wf_Ks(\d+)_Tu1\.0_Co2\.5n2$")
        ks = sorted(int(m.group(1)) for n in st2 if (m := pat.match(n)))
        if 0 not in ks:
            continue
        b = st2[wf_name(a, 0)]
        curve = []
        for k in ks:
            r = st2[wf_name(a, k)]
            rec = dict(alpha=a, Ks_um=k, case=r["name"], Cd=f(r["Cd_mean"]), Cl=f(r["Cl_mean"]),
                       dCd_pct=pct(f(r["Cd_mean"]), f(b["Cd_mean"])), dCl=f(r["Cl_mean"]) - f(b["Cl_mean"]),
                       ksplus_blade_mean=f(r["ksplus_blade_mean"]), Ks_over_yP=f(r["Ks_over_yP"]))
            wf.append(rec)
            curve.append((k, rec["dCd_pct"]))
        wf_curves[a] = dict(curve=curve, Cd0=f(b["Cd_mean"]))
    write("b2_wf_sweep.csv", wf, ["alpha", "Ks_um", "case", "Cd", "Cl", "dCd_pct", "dCl", "ksplus_blade_mean", "Ks_over_yP"])

    # ------------------------------------------------------------ texture levels (maxCo 2.5; 40 um wall nseg 5, 20 um nseg 10)
    tex = []
    for a in ALPHAS:
        for nseg in (5, 10):
            bn = tex_name(a, 0.0, 1, nseg)
            if bn not in st2:
                continue
            b = st2[bn]
            # the reference's drag-record health: the continuation carries its own; else the run folder, if here
            jr, l1 = ((b["Cd_jump_ratio"], b["Cd_lag1"]) if "Cd_jump_ratio" in b
                      else record_health(REPO / "cfd/stage2/runs" / bn))
            # the smooth reference counts as settled when its averaging window holds at least 5 cycles or its drag
            # barely fluctuates (Cd_std < 1 % of Cd), and its drag record is healthy (docstring)
            ref_settled = ((f(b["n_cycles_avg"]) >= 5 or f(b["Cd_std"]) < 0.01 * f(b["Cd_mean"]))
                           and healthy(jr, f(b["Cd_std"]), f(b["Cd_mean"])))
            ref_source = "continued to 450 c/U, last 300" if (a == 270.0 and nseg == 10 and cont_used) else "run to 150 c/U"
            for t in TEX_T:
                for seed in (1, 2, 3):
                    n = tex_name(a, t, seed, nseg)
                    if n not in st2:
                        continue
                    r = st2[n]
                    tex.append(dict(alpha=a, nseg=nseg, wall_um=40 if nseg == 5 else 20, t_mm=t, seed=seed, case=n,
                                    Cd=f(r["Cd_mean"]), Cl=f(r["Cl_mean"]), St=f(r["St"]), Cd_std=f(r["Cd_std"]),
                                    Cd0=f(b["Cd_mean"]), Cd0_std=f(b["Cd_std"]), ref_cycles=f(b["n_cycles_avg"]),
                                    ref_St_peak_frac=f(b.get("St_peak_frac", "")), ref_jump_ratio=jr, ref_lag1=l1,
                                    ref_settled=bool(ref_settled), ref_source=ref_source,
                                    dCd_pct=pct(f(r["Cd_mean"]), f(b["Cd_mean"])), dCl=f(r["Cl_mean"]) - f(b["Cl_mean"])))
    # alpha 270 (24 Dec 2026): the change against the A9c (converged-coupling) smooth reference's whole-cycle mean,
    # cfd/analysis/2026-12-16/out/long_runs.csv (README there, 'Long runs: results'); blank at the other angles
    # The range moves the reference by the two A9c differences stated with it (cfd/analysis/2026-12-16/README.md):
    # up by B2's level above A9c2 (+1.13 %, relax_matrix.py W5, one window) and down by the clean-case shift
    # (+0.39 % over 159-160 c/U, W6); neither is a bound.
    A9C_B2, A9C_CLEAN = 1.13, 0.39
    a9c = a9c_reference()
    c270 = wf_curves.get(270.0)
    for rec in tex:
        ok = rec["alpha"] == 270.0 and rec["nseg"] == 10 and a9c is not None
        rec["Cd0_A9c"] = a9c if ok else ""
        rec["dCd_A9c_pct"] = pct(rec["Cd"], a9c) if ok else ""
        rec["dCd_A9c_lo"] = pct(rec["Cd"], a9c * (1 + A9C_B2 / 100)) if ok else ""
        rec["dCd_A9c_hi"] = pct(rec["Cd"], a9c / (1 + A9C_CLEAN / 100)) if ok else ""
        dd = rec["dCd_A9c_pct"]
        rec["Ks_flag_A9c"] = ("" if not ok or not c270 else "at or below Ks 0" if dd <= c270["curve"][0][1] else
                              f"above Ks {c270['curve'][-1][0]}" if dd > c270["curve"][-1][1] else "within the swept Ks")
    write("b2_tex_levels.csv", tex, ["alpha", "nseg", "wall_um", "t_mm", "seed", "case", "Cd", "Cl", "St", "Cd_std", "Cd0",
                                     "Cd0_std", "ref_cycles", "ref_St_peak_frac", "ref_jump_ratio", "ref_lag1",
                                     "ref_settled", "ref_source", "dCd_pct", "dCl", "Cd0_A9c", "dCd_A9c_pct", "dCd_A9c_lo",
                                     "dCd_A9c_hi", "Ks_flag_A9c"])
    for rec in tex:
        if rec["dCd_A9c_pct"] != "":
            print(f"alpha 270 wall 20 um t {rec['t_mm']} seed {rec['seed']}: Cd {rec['Cd']:.5f}; against the A9c reference "
                  f"{rec['Cd0_A9c']:.6f}: {rec['dCd_A9c_pct']:+.2f} % (range {rec['dCd_A9c_lo']:+.2f} to "
                  f"{rec['dCd_A9c_hi']:+.2f} %; {rec['Ks_flag_A9c']}); against the noisy {rec['Cd0']:.5f}: "
                  f"{rec['dCd_pct']:+.2f} %")

    # ------------------------------------------------------------ rough wall at the small steps (S2j, 24 Dec 2026)
    # Ks 0 and 400 on the medium wf mesh at maxCo 5, 2.5, 1.25 and 0.625; the Ks-400 changes; the clean test of
    # cfd/analysis/2026-12-16 over each run's last 10 c/U (S2j's rule, cfd/stage2/queues/S2j_wf_smallstep.txt)
    wfs = []
    for a in (90.0, 180.0):
        for co, tag in ((5.0, ""), (2.5, "_Co2.5n2"), (1.25, "_Co1.25n2"), (0.625, "_Co0.625n2")):
            n0, n4 = f"a{a:05.1f}_U23.0_SST_wf_Ks0_Tu1.0{tag}", f"a{a:05.1f}_U23.0_SST_wf_Ks400_Tu1.0{tag}"
            if n0 not in st2 or n4 not in st2:
                continue
            b, r = st2[n0], st2[n4]
            c0, c4 = clean_last(REPO / "cfd/stage2/runs" / n0), clean_last(REPO / "cfd/stage2/runs" / n4)
            wfs.append(dict(alpha=a, maxCo=co, case0=n0, case=n4, Cd0=f(b["Cd_mean"]), Cd=f(r["Cd_mean"]),
                            dCd_pct=pct(f(r["Cd_mean"]), f(b["Cd_mean"])), Cl0=f(b["Cl_mean"]), Cl=f(r["Cl_mean"]),
                            dCl=f(r["Cl_mean"]) - f(b["Cl_mean"]), dCl_pct=pct(f(r["Cl_mean"]), f(b["Cl_mean"])),
                            clean0=c0, clean=c4))
    write("b2_wf_step.csv", wfs, ["alpha", "maxCo", "case0", "case", "Cd0", "Cd", "dCd_pct", "Cl0", "Cl", "dCl", "dCl_pct",
                                  "clean0", "clean"])
    for a in (90.0, 180.0):
        rr = [x for x in wfs if x["alpha"] == a]
        if len(rr) >= 2 and rr[-1]["maxCo"] == 0.625 and rr[-2]["maxCo"] == 1.25:
            dd, dl = rr[-1]["dCd_pct"] - rr[-2]["dCd_pct"], rr[-1]["dCl_pct"] - rr[-2]["dCl_pct"]
            signs = all(np.sign(x["dCd_pct"]) == np.sign(rr[0]["dCd_pct"]) for x in rr) and \
                all(np.sign(x["dCl_pct"]) == np.sign(rr[0]["dCl_pct"]) for x in rr)
            print(f"rough wall alpha {a:.0f}, Ks-400 change by maxCo " + ", ".join(f"{x['maxCo']:g}: Cd {x['dCd_pct']:+.2f} % "
                  f"Cl {x['dCl_pct']:+.2f} %" for x in rr) + f"; last halving Cd {dd:+.2f}, Cl {dl:+.2f} points; signs "
                  f"{'kept' if signs else 'change'}; clean " + str(all(x['clean0'] is True and x['clean'] is True for x in rr if x['maxCo'] <= 1.25)))

    # ------------------------------------------------------------ texture convergence: wall spacing and step (24 Dec 2026)
    conv = []
    for a in (90.0, 180.0):
        for nseg, co in ((5, 2.5), (5, 1.25), (10, 2.5), (10, 1.25), (10, 0.625), (20, 2.5), (20, 1.25)):
            n0, n1 = tex_conv_name(a, 0.0, nseg, co), tex_conv_name(a, 0.2, nseg, co)
            if n0 not in st2 or n1 not in st2:
                continue
            b, r = st2[n0], st2[n1]
            jr0, l10 = record_health(REPO / "cfd/stage2/runs" / n0)
            jr1, l11 = record_health(REPO / "cfd/stage2/runs" / n1)
            w0, w1 = window_record(REPO / "cfd/stage2/runs" / n0), window_record(REPO / "cfd/stage2/runs" / n1)
            blk = ([pct(x1, x0) for x0, x1 in zip(w0["blocks"], w1["blocks"])] if w0 and w1 else ["", "", "", ""])
            curve = wf_curves.get(a)
            dd = pct(f(r["Cd_mean"]), f(b["Cd_mean"]))
            ksf = ("" if not curve else "at or below Ks 0" if dd <= curve["curve"][0][1] else
                   f"above Ks {curve['curve'][-1][0]}" if dd > curve["curve"][-1][1] else "within the swept Ks")
            conv.append(dict(alpha=a, nseg=nseg, wall_um={5: 40, 10: 20, 20: 10}[nseg], maxCo=co, case0=n0, case=n1, Ks_flag=ksf,
                             Cd0=f(b["Cd_mean"]), Cd=f(r["Cd_mean"]), dCd_pct=pct(f(r["Cd_mean"]), f(b["Cd_mean"])),
                             Cl0=f(b["Cl_mean"]), Cl=f(r["Cl_mean"]), dCl=f(r["Cl_mean"]) - f(b["Cl_mean"]),
                             St0=f(b["St"]), St=f(r["St"]), Cd0_std=f(b["Cd_std"]), Cd_std=f(r["Cd_std"]),
                             Cl0_std=f(b["Cl_std"]), Cl_std=f(r["Cl_std"]),
                             cycles0=f(b["n_cycles_avg"]), cycles=f(r["n_cycles_avg"]),
                             jump0=jr0, lag1_0=l10, healthy0=bool(healthy(jr0, f(b["Cd_std"]), f(b["Cd_mean"]))),
                             jump=jr1, lag1=l11, healthy=bool(healthy(jr1, f(r["Cd_std"]), f(r["Cd_mean"]))),
                             St_cd0=w0.get("St_cd", ""), St_cd=w1.get("St_cd", ""),
                             res_med0=w0.get("res_med", ""), res_frac0=w0.get("res_frac", ""), sigma_w0=w0.get("sigma_w", ""),
                             clean0=w0.get("clean", ""), res_med=w1.get("res_med", ""), res_frac=w1.get("res_frac", ""),
                             sigma_w=w1.get("sigma_w", ""), clean=w1.get("clean", ""),
                             dCd_b1=blk[0], dCd_b2=blk[1], dCd_b3=blk[2], dCd_b4=blk[3]))
    write("b2_tex_convergence.csv", conv, ["alpha", "nseg", "wall_um", "maxCo", "case0", "case", "Cd0", "Cd", "dCd_pct",
                                           "Cl0", "Cl", "dCl", "St0", "St", "Cd0_std", "Cd_std", "Cl0_std", "Cl_std",
                                           "cycles0", "cycles",
                                           "jump0", "lag1_0", "healthy0", "jump", "lag1", "healthy", "St_cd0", "St_cd",
                                           "res_med0", "res_frac0", "sigma_w0", "clean0", "res_med", "res_frac", "sigma_w",
                                           "clean", "dCd_b1", "dCd_b2", "dCd_b3", "dCd_b4", "Ks_flag"])

    # ------------------------------------------------------------ equivalent Ks: rough-wall drag change = texture drag change
    eq = []
    for r in tex:
        c = wf_curves.get(r["alpha"])
        if not c or len(c["curve"]) < 3:
            continue
        ks = np.array([k for k, _ in c["curve"]], float)
        d = np.array([v for _, v in c["curve"]], float)
        monotone = bool(np.all(np.diff(d) > 0))
        target = r["dCd_pct"]
        rec = dict(alpha=r["alpha"], nseg=r["nseg"], wall_um=r["wall_um"], t_mm=r["t_mm"], seed=r["seed"],
                   tex_dCd_pct=target, wf_Ks_max_um=float(ks[-1]), wf_dCd_max_pct=float(d[-1]),
                   wf_Cd0=c["Cd0"], tex_Cd0=r["Cd0"], wf_monotone=monotone, Ks_eq_um="", flag="", Ks_eq_extrap_um="",
                   ref_source=r["ref_source"])
        if not r["ref_settled"]:
            rec["flag"] = "reference not settled"
        elif target <= d[0]:
            rec["flag"] = "at or below Ks 0"
        elif target > d[-1]:
            rec["flag"] = f"above Ks {int(ks[-1])}"
            slope = (d[-1] - d[-2]) / (ks[-1] - ks[-2])
            rec["Ks_eq_extrap_um"] = float(ks[-1] + (target - d[-1]) / slope) if slope > 0 else ""
        else:
            # first crossing along increasing Ks (the curve need not be monotone)
            for i in range(len(ks) - 1):
                lo, hi = d[i], d[i + 1]
                if (lo - target) * (hi - target) <= 0 and hi != lo:
                    rec["Ks_eq_um"] = float(ks[i] + (target - lo) * (ks[i + 1] - ks[i]) / (hi - lo))
                    break
            rec["flag"] = "interpolated" if monotone else "interpolated (curve not monotone: first crossing)"
        eq.append(rec)
    write("b2_ks_equivalent.csv", eq, ["alpha", "nseg", "wall_um", "t_mm", "seed", "tex_dCd_pct", "Ks_eq_um", "flag",
                                       "Ks_eq_extrap_um", "wf_Ks_max_um", "wf_dCd_max_pct", "wf_Cd0", "tex_Cd0", "wf_monotone",
                                       "ref_source"])

    # ------------------------------------------------------------ smaller-step check, smooth section, medium mesh
    ts = []
    for a in (90.0, 180.0):
        seq = []
        for co, tag in ((5.0, ""), (2.5, "_Co2.5n2"), (1.25, "_Co1.25n2"), (0.625, "_Co0.625n2"), (0.3125, "_Co0.3125n2")):
            n = f"a{a:05.1f}_U23.0_SST_medium_Tu1.0{tag}"
            if n in sec:
                seq.append((co, n, f(sec[n]["Cd_mean"]), f(sec[n]["Cl_mean"]), f(sec[n].get("St", ""))))
        for i, (co, n, cd, cl, st) in enumerate(seq):
            jr, l1 = record_health(REPO / "cfd/section2d/runs" / n)
            rec = dict(alpha=a, maxCo=co, case=n, Cd=cd, Cl=cl, St=st, Cd_jump_ratio=jr, Cd_lag1=l1,
                       dCd_from_previous_pct="", p_obs="", Cd_extrap="", GCI_fine_pct="", note="")
            if i > 0:
                rec["dCd_from_previous_pct"] = pct(cd, seq[i - 1][2])
            ts.append(rec)
        # observed order and Richardson estimate over the three smallest steps, if they halve
        if len(seq) >= 3:
            (c3, _, f3, _, _), (c2, _, f2, _, _), (c1, _, f1, _, _) = seq[-3], seq[-2], seq[-1]
            last = ts[-1]
            if abs(c3 / c2 - 2) < 1e-9 and abs(c2 / c1 - 2) < 1e-9:
                e21, e32 = f1 - f2, f2 - f3
                if e21 == 0 or e32 == 0 or e32 / e21 <= 0:
                    last["note"] = "oscillatory or flat over the three smallest steps: no observed order"
                else:
                    p = math.log(abs(e32 / e21)) / math.log(2.0)
                    last["p_obs"] = p
                    if p > 0:
                        last["Cd_extrap"] = f1 + e21 / (2 ** p - 1)
                        last["GCI_fine_pct"] = 100 * 1.25 * abs(e21 / f1) / (2 ** p - 1)
                        last["note"] = "monotone over the three smallest steps"
                    else:
                        last["note"] = "diverging over the three smallest steps"
    write("b2_timestep.csv", ts, ["alpha", "maxCo", "case", "Cd", "Cl", "St", "Cd_jump_ratio", "Cd_lag1",
                                  "dCd_from_previous_pct", "p_obs", "Cd_extrap", "GCI_fine_pct", "note"])

    # ------------------------------------------------------------ static rotor, Ks 0 and 400 with the same rough wall function
    # rotor_static.csv gives C_Q in each case's own sense (cfd/rotor2d/README.md: Q' = s M_z / dz, and theta increases
    # in the direction of rotation); the static sweep of assembly A ran in the auto sense (CW) and its rotating runs
    # in CCW (the sense its static mean torque drives). C_Q and theta in the CCW frame of the rotating runs (the static
    # files ran CW: C_Q sign flipped, theta = (-theta_file) mod 120; theta_deg_file keeps the file value); with three
    # blades the CW position theta_file is the CCW position (-theta_file) mod 120.
    def ccw(r):
        sgn = {"CCW": 1.0, "CW": -1.0}[r["sense"]]
        return sgn * f(r["CQ_mean"]), f(r.get("CQ_sem", ""))

    srec, us = [], []
    for th in range(0, 120, 15):
        b, r, s_ = (f"A_sta_U23.0_th{th:05.1f}_SST_medium_Ks0", f"A_sta_U23.0_th{th:05.1f}_SST_medium_Ks400",
                    f"A_sta_U23.0_th{th:05.1f}_SST_medium")
        if b in sta and r in sta:
            (q0, e0), (q4, e4) = ccw(sta[b]), ccw(sta[r])
            th_ccw = float(th) if sta[b]["sense"] == "CCW" else float((-th) % 120)
            two_u = 2 * math.sqrt(e0 ** 2 + e4 ** 2)
            us.append(e0 ** 2 + e4 ** 2)
            srec.append(dict(theta_deg=th_ccw, theta_deg_file=float(th), sense_in_file=sta[b]["sense"], CQ_Ks0=q0,
                             CQ_Ks400=q4, dCQ=q4 - q0, two_u=two_u, resolved_2u=bool(abs(q4 - q0) > two_u),
                             CQ_spalding=ccw(sta[s_])[0] if s_ in sta else "",
                             ksplus_Ks400=f(sta[r]["ksplus_blade_mean"])))
    srec.sort(key=lambda x: x["theta_deg"])
    if len(srec) == 8:   # one blade-passage period (120 deg / 3 blades) at 15 deg: the quasi-steady (starting) mean
        m0 = float(np.mean([x["CQ_Ks0"] for x in srec]))
        m4 = float(np.mean([x["CQ_Ks400"] for x in srec]))
        srec.append(dict(theta_deg="mean", theta_deg_file="", sense_in_file="", CQ_Ks0=m0, CQ_Ks400=m4, dCQ=m4 - m0,
                         two_u=2 * math.sqrt(sum(us)) / 8, resolved_2u="", CQ_spalding="", ksplus_Ks400="",
                         dCQ_pct=100 * (m4 / m0 - 1)))
    write("b2_static_rotor.csv", srec, ["theta_deg", "theta_deg_file", "sense_in_file", "CQ_Ks0", "CQ_Ks400", "dCQ",
                                        "two_u", "resolved_2u", "dCQ_pct", "CQ_spalding", "ksplus_Ks400"])

    # ------------------------------------------------------------ checks
    wfe = {r["case"]: r for r in csv.DictReader(open(REPO / "cfd/analysis/2026-10-15/out/roughness_wf_effects.csv"))}
    mine = {(r["alpha"], r["Ks_um"]): r for r in wf}
    for a in (90.0, 180.0):
        for k in (50, 100, 200, 400):
            ref = wfe.get(f"a{a:05.1f}_U23.0_SST_wf_Ks{k}_Tu1.0_Co2.5n2")
            m = mine.get((a, k))
            if ref and m:
                ok = abs(m["dCd_pct"] - float(ref["dCd_pct"])) <= 1e-4 * max(1.0, abs(float(ref["dCd_pct"])))
                checks.append(dict(check=f"wf a{a:g} Ks{k} dCd_pct = 15 Oct roughness_wf_effects.csv",
                                   value=m["dCd_pct"], reference=float(ref["dCd_pct"]), passed=ok))
    nums = {}
    for ln in open(REPO / "reports/cfd_verification_2026-12/numbers.tex"):
        mm = re.match(r"\\newcommand\{\\(\w+)\}\{([^}]*)\}", ln)
        if mm:
            nums[mm.group(1)] = mm.group(2)
    texd = {(r["alpha"], r["nseg"], r["t_mm"], r["seed"]): r for r in tex}
    for key, macro in (((180.0, 10, 0.2, 1), "nBoneTTwoEff"), ((90.0, 5, 0.2, 1), "nBoneTexNinetyA")):
        if key in texd and macro in nums:
            ref = float(nums[macro].replace("+", "").replace(r"\textminus{}", "-"))
            ok = abs(round(texd[key]["dCd_pct"], 1) - ref) < 1e-9
            checks.append(dict(check=f"tex {key} dCd_pct = report {macro}", value=texd[key]["dCd_pct"], reference=ref, passed=ok))
    write("b2_check.csv", checks, ["check", "value", "reference", "passed"])

    print(f"wf sweep: {len(wf)} rows over alpha {sorted({r['alpha'] for r in wf})}")
    print(f"texture: {len(tex)} rows; equivalent Ks: {len(eq)} rows")
    for r in eq:
        ks = r["Ks_eq_um"] if r["Ks_eq_um"] != "" else r["flag"]
        print(f"  alpha {r['alpha']:g} wall {r['wall_um']} um t {r['t_mm']} s{r['seed']}: tex {r['tex_dCd_pct']:+.1f}% -> Ks_eq {ks}"
              + (f" (extrapolated {r['Ks_eq_extrap_um']:.0f})" if r["Ks_eq_extrap_um"] != "" else ""))
    for r in ts:
        print(f"  section a{r['alpha']:g} maxCo {r['maxCo']}: Cd {r['Cd']:.3f} {r['note']}")
    print(f"static rotor: {len(srec)} rows")
    print(f"{sum(c['passed'] for c in checks)} of {len(checks)} checks pass")
    if not all(c["passed"] for c in checks):
        raise SystemExit("check failed")


if __name__ == "__main__":
    main()
