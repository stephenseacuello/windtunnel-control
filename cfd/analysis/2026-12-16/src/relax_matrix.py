#!/usr/bin/env python3
"""The 2-c/U relaxation matrix of 16 Dec 2026 (README.md, section 'Relaxation variants (16 Dec 2026)'): three cases,
each restarted with the force written every step, under several PIMPLE settings.

    nice -n 10 python3 cfd/analysis/2026-12-16/src/relax_matrix.py --cache "${TMPDIR:-/tmp}/jump_cache"

Cases (run folders local, git-ignored):
  a270 t0       the alpha-270 reference, 20 um wall, smooth (noisy under the standard numerics), stage2
  a180 Co0.625  alpha 180, medium mesh, maxCo 0.625 (noisy), section2d
  a270 t0.025   alpha 270, 20 um wall, t 0.025 mm (clean under the standard numerics), stage2
Settings (each from the case's 150-c/U fields unless stated):
  standard  2 outer iterations, no relaxation (the sources'): _jump0_*
  hybrid    20 outer iterations at most, residualControl p 1e-3 (ESI tests the iteration's last pressure solve), p 0.3
            (field) and U 0.7 (equation) in the non-final iterations, 1 in the final one: _conv_* (150-152 c/U of
            150-162) and the partial control _convctl_* (cancelled at 152.15 c/U)
  A         the hybrid, but the final iteration keeps U 0.7 (UFinal 0.7): _relaxA_*
  B         no equation relaxation; p 0.3 (field) in the non-final iterations; residualControl 1e-5 (stage 2, whose
            tested solve is the non-orthogonal one) or 1e-3 (section2d): _relaxB_*
  added after the first results:
  A9        A with the U factor 0.9 in every iteration: _relaxA9_*
  B2        B at a270 t0 from A9's clean 152-c/U fields (B diverged from the noisy fields): _relaxB2_a270_tex0_n10
  A9c       A9 at a270 t0 with 4 outer iterations and no residualControl, so that the momentum imbalance left at the
            end of a step falls to about 0.1^4 of the step's: _relaxA9c_a270_tex0_n10
  added after B2 and A9c were read (README, 'After B2 and A9c'):
  A9c2      A9c at a270 t0 from A9's 152-c/U fields, B2's start, so that the two compare over 153-154 c/U:
            _relaxA9c2_a270_tex0_n10
  A9c       at a270 t0.025 over 150-160 c/U (_relaxA9c_a270_tex0p025_n10) against std10, the standard numerics over
            the same 10 c/U (_jump0L_a270_tex0p025_n10: _jump0's fields and numerics, writes aligned to 160 c/U); and
            at a180 Co0.625, the long run _relaxA9cL_a180_Co0p625 (150-300 c/U) read over its first 2 c/U (LONG)
Rules (the first four set before the results were read; the README states what followed):
  A removes the switch    the final iteration's first pressure solve over the last relaxed iteration's second-corrector
                          first solve (median) below 2 (hybrid: 15 and 742)
  B converges             no step prints 'not converged', and the final iteration's first solve (median) below 0.01
  clean (2-c/U form)      over the second c/U after the restart: median first solve of the step below 0.01, under 5 %
                          of steps above 0.1; sigma_w of the 0.02-c/U samples over the 2 c/U below 0.002
  clean mean in place     the a270 t0.025 mean over 151-152 c/U within 0.5 % of the standard run's over the same window
The alpha-270 decision (README, 'What followed'; set before B2 and A9c were read): B2 converges and is clean ->
  a long B run; else A9c clean with momentum carry below 0.01 -> a long A9c run; else finer wall cells.
Rules set after B2 and A9c were read, before the runs added then (README, 'After B2 and A9c'):
  A9c matches B           a270 t0: A9c2 against B2 over 153-154 c/U; a180: part (i), A9c against B over 151-152 c/U
                          (part (ii) and the a180 verdict are long_runs.py's); mean Cd within 0.5 %
  clean-case A9c shift    A9c against std10 over 159-160 c/U (W6); stated, not a gate; within 0.5 %: in place
  std10 repeats _jump0    mean Cd over 151-152 c/U within 0.05 % (a check)
Also printed: the momentum carried into the final iteration (its Ux initial residual over iteration 1's: 1 - alpha for
a U factor alpha, so the step ends that much short of its momentum solution). The first lift extremum after the
restart, printed in W2 until 16 Dec 2026, is dropped: on a 2-c/U record it moves with the low-pass bins kept (alpha 180
standard: 150.206 c/U with 4 bins, 151.191 with 3); W4 gives the timing.
W5 also gives each pair's timing from the lift (W4) and from the drag, and the drag difference left after a stretch
by each k (stretched_diff); W6 also gives std10's lift and the shift over the whole 10 c/U; the std10 line gives its
relative step difference from _jump0.
Prints W1-W6, the verdicts, the alpha-270 decision and the checks; a run not on this machine, or still running (no
'End' in its log; LONG and PARTIAL runs excepted), prints 'pending'; exits non-zero if a check fails.
Writes nothing (--cache keeps parsed logs). Labels: measured, calculated; the README labels the readings.
"""
import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
import numpy as np                    # noqa: E402
import jump_diagnosis as J            # noqa: E402
import restart_verdict as RV          # noqa: E402
import conv_verdict as CV             # noqa: E402  scan_outer, col, hf, strip_fvsolution
from logscan import scan              # noqa: E402

REPO, S = J.REPO, J.S
T0SRC = {"a270 t0": J.ST2 + "a270.0_U23.0_SST_tex0.000_s1_n10_Tu1.0_Co2.5n2",
         "a180 Co0.625": J.SEC + "a180.0_U23.0_SST_medium_Tu1.0_Co0.625n2",
         "a270 t0.025": J.ST2 + "a270.0_U23.0_SST_tex0.025_s1_n10_Tu1.0_Co2.5n2"}
RUNS = [   # case, setting, folder, source folder (relative), expected settings
    ("a270 t0", "standard", J.ST2 + "_jump0_a270_tex0_n10", T0SRC["a270 t0"], None),
    ("a270 t0", "hybrid", J.ST2 + "_conv_a270_tex0_n10", T0SRC["a270 t0"], "hybrid"),
    ("a270 t0", "A", J.ST2 + "_relaxA_a270_tex0_n10", T0SRC["a270 t0"], "A"),
    ("a270 t0", "B", J.ST2 + "_relaxB_a270_tex0_n10", T0SRC["a270 t0"], "B5"),
    ("a270 t0", "A9", J.ST2 + "_relaxA9_a270_tex0_n10", T0SRC["a270 t0"], "A9"),
    ("a270 t0", "B2", J.ST2 + "_relaxB2_a270_tex0_n10", J.ST2 + "_relaxA9_a270_tex0_n10", "B5"),
    ("a270 t0", "A9c", J.ST2 + "_relaxA9c_a270_tex0_n10", T0SRC["a270 t0"], "A9c"),
    ("a270 t0", "A9c2", J.ST2 + "_relaxA9c2_a270_tex0_n10", J.ST2 + "_relaxA9_a270_tex0_n10", "A9c"),
    ("a180 Co0.625", "standard", J.SEC + "_jump0_a180_Co0p625", T0SRC["a180 Co0.625"], None),
    ("a180 Co0.625", "hybrid", J.SEC + "_conv_a180_Co0p625", T0SRC["a180 Co0.625"], "hybrid"),
    ("a180 Co0.625", "A", J.SEC + "_relaxA_a180_Co0p625", T0SRC["a180 Co0.625"], "A"),
    ("a180 Co0.625", "B", J.SEC + "_relaxB_a180_Co0p625", T0SRC["a180 Co0.625"], "B3"),
    ("a180 Co0.625", "A9", J.SEC + "_relaxA9_a180_Co0p625", T0SRC["a180 Co0.625"], "A9"),
    ("a180 Co0.625", "A9c", J.SEC + "_relaxA9cL_a180_Co0p625", T0SRC["a180 Co0.625"], "A9c"),
    ("a270 t0.025", "standard", J.ST2 + "_jump0_a270_tex0p025_n10", T0SRC["a270 t0.025"], None),
    ("a270 t0.025", "std10", J.ST2 + "_jump0L_a270_tex0p025_n10", T0SRC["a270 t0.025"], None),
    ("a270 t0.025", "hybrid", J.ST2 + "_convctl_a270_tex0p025_n10", T0SRC["a270 t0.025"], "hybrid"),
    ("a270 t0.025", "A", J.ST2 + "_relaxA_a270_tex0p025_n10", T0SRC["a270 t0.025"], "A"),
    ("a270 t0.025", "B", J.ST2 + "_relaxB_a270_tex0p025_n10", T0SRC["a270 t0.025"], "B5"),
    ("a270 t0.025", "A9", J.ST2 + "_relaxA9_a270_tex0p025_n10", T0SRC["a270 t0.025"], "A9"),
    ("a270 t0.025", "A9c", J.ST2 + "_relaxA9c_a270_tex0p025_n10", T0SRC["a270 t0.025"], "A9c"),
]
STANDARD = ("standard", "std10")      # the sources' numerics (logscan.scan); every other setting iterates (scan_outer)
LONG = {"_relaxA9cL_a180_Co0p625"}    # long runs (iterated settings only), read over their first 2 c/U
PARTIAL = {"_convctl_a270_tex0p025_n10"}   # cancelled before its end on purpose (the partial control)
EXPECT = {   # nOuter, residualControl p tolerance, p field factor, U, UFinal, '.*' equation factor
    "hybrid": dict(nOuter=20, tol=1e-3, p=0.3, U=0.7, UFinal=None, other=1.0),
    "A": dict(nOuter=20, tol=1e-3, p=0.3, U=0.7, UFinal=0.7, other=1.0),
    "A9": dict(nOuter=20, tol=1e-3, p=0.3, U=0.9, UFinal=0.9, other=1.0),
    "A9c": dict(nOuter=4, tol=None, p=0.3, U=0.9, UFinal=0.9, other=1.0),
    "B5": dict(nOuter=20, tol=1e-5, p=0.3, U=None, UFinal=None, other=1.0),
    "B3": dict(nOuter=20, tol=1e-3, p=0.3, U=None, UFinal=None, other=1.0),
}
STOPPED = {"_relaxB_a270_tex0_n10": "diverged in its first step and was cancelled"}
SWITCH_MAX, B_FIN_MAX, MEAN_PCT = 2.0, 0.01, 0.5
MATCH_PCT, CARRY_MAX = 0.5, 0.01       # README, 'After B2 and A9c': A9c matches B; the decision's carry limit


def is_clean(q):
    """The clean test, 2-c/U form (docstring), on a W1/W2 row."""
    return q["it1"] < J.CLEAN_MED and q["frac"] < J.CLEAN_FRAC and q["sw"] < J.CLEAN_SW


def settings(text):
    """PIMPLE and relaxation settings written in an fvSolution (comments removed)."""
    s = re.sub(r"//[^\n]*", "", text)
    pim = re.search(r"\nPIMPLE\s*\{(.*?)\n\}", s, re.S).group(1)
    no = re.search(r"nOuterCorrectors\s+(\d+);", pim)
    rc = re.search(r"residualControl\s*\{\s*p\s*\{([^}]*)\}", pim)
    rel = re.search(r"\nrelaxationFactors\s*\{(.*?)\n\}", s, re.S).group(1)
    fields = re.search(r"fields\s*\{([^}]*)\}", rel)
    eqs = re.search(r"equations\s*\{([^}]*)\}", rel).group(1)

    def num(pat, txt):
        m = re.search(pat, txt or "")
        return float(m.group(1)) if m else None
    return dict(nOuter=int(no.group(1)) if no else None,
                tol=num(r"tolerance\s+([\d.eE+-]+);", rc.group(1)) if rc else None,
                p=num(r"(?m)^\s*p\s+([\d.]+);", fields.group(1) if fields else ""),
                U=num(r"(?m)^\s*U\s+([\d.]+);", eqs), UFinal=num(r"(?m)^\s*UFinal\s+([\d.]+);", eqs),
                other=num(r'"\.\*"\s+([\d.]+);', eqs))


def load_run(rel, iterated, cache):
    """A run's every-step record, log and 0.02-c/U samples; None until it passes its second c/U. A LONG run is read
    up to t0 + 2 c/U only, and its s/step is its log's ClockTime there over its steps."""
    d = REPO / rel
    if not (d / "postProcessing" / "forceCoeffsStep").exists() or not (d / "log.pimpleFoam").exists():
        return None
    c = J.load(rel)
    names, _ = S.read_table(d / "postProcessing" / "forceCoeffsStep", "coefficient.dat")
    if names is None:
        return None                   # pulled in its first step: the record holds only its header
    t, cd, cl = RV.every_step(c)
    t0 = float(c["P"]["restart"]["t_restart_conv"])
    if t.size < 2 or t[-1] / c["tc"] < t0 + 2 - 1e-6:
        return None                   # still running or stopped before its second c/U
    long_ = d.name in LONG
    _, tail = RV.head_tail(d / "log.pimpleFoam")
    clk = re.findall(rb"ClockTime = ([\d.]+) s", tail)
    ended = tail.rstrip().endswith(b"Finalising parallel run") and b"\nEnd\n" in tail
    if not (ended or long_ or d.name in PARTIAL):
        return None                   # still running (or pulled mid-run): read once it has ended
    t_end = t0 + 2 + 1e-9             # c/U; a LONG run's record is cut here
    n_beyond = 0
    if long_:
        assert iterated, f"{rel}: LONG runs must be iterated settings (scan_outer)"
        keep = t / c["tc"] <= t_end
        n_beyond = int((~keep).sum())
        t, cd, cl = t[keep], cd[keep], cl[keep]
        lg = CV.scan_outer(d / "log.pimpleFoam", cache, t_stop=t_end * c["tc"])
    else:
        lg = CV.scan_outer(d / "log.pimpleFoam", cache) if iterated else scan(d / "log.pimpleFoam", cache)
    n = min(t.size, lg["t"].size)
    _, fc = S.read_table(d / "postProcessing" / "forceCoeffs1", "coefficient.dat")
    if long_:
        fc = fc[fc[:, 0] / c["tc"] <= t_end]
    sps = (float(lg["clock"][n - 1]) / n if long_ else float(clk[-1]) / lg["t"].size if clk else float("nan"))
    return dict(c=c, t=t[:n], cd=cd[:n], cl=cl[:n], lg={k: v[:n] for k, v in lg.items()}, fc=fc, iterated=iterated,
                fs=c["tc"] / float(np.median(lg["dt"][:n])), t0=t0, n_log=lg["t"].size, n_rows=t.size,
                sps=sps, ended=ended, long=long_, n_beyond=n_beyond)


def stopped_note(rel):
    """A run stopped early: steps logged, its last time, the largest Courant number, the step before and right after
    step 1 and the median of the later steps, and step 1's momentum-predictor residual by outer iteration."""
    lg = REPO / rel / "log.pimpleFoam"
    if not lg.exists():
        return "log not on this machine", {}
    co, dts, ts, ux1, it = [], [], [], [], 0
    with open(lg, "rb") as fh:
        for line in fh:
            if line.startswith(b"Courant Number mean:"):
                co.append(float(line.split()[5]))
            elif line.startswith(b"deltaT = "):
                dts.append(float(line.split()[2]))
            elif line.startswith(b"Time = "):
                ts.append(float(line.split()[2]))
            elif len(ts) == 1 and line.startswith(b"PIMPLE: iteration"):
                it += 1
            elif len(ts) == 1 and line.startswith(b"smoothSolver:  Solving for Ux,") and len(ux1) < it:
                ux1.append(float(line.split()[7][:-1]))
    c = J.load(rel)
    ux1 = np.array(ux1)
    grow = float(np.exp(np.median(np.diff(np.log(ux1[3:]))))) if ux1.size > 4 else float("nan")
    note = (f"{len(ts)} steps to {ts[-1] / c['tc']:.4f} c/U; Co_max up to {max(co):,.0f}; step {dts[0]:.2e} s at step 1, "
            f"{dts[1]:.2e} s at step 2, median {np.median(dts[2:]):.2e} s over the rest; step 1: {ux1.size} outer "
            f"iterations, Ux initial residual {ux1[0]:.1e} at iteration 1, {ux1.min():.1e} at its lowest, {ux1.max():.1e} "
            f"at its highest, x{grow:.2f} per iteration (median) from iteration 4")
    return note, dict(dt1=dts[0], dt2=dts[1], co=max(co), n=len(ts))


LP_BINS = {3: 1.75, 4: 2.25}   # low-pass cutoffs between FFT bins on a 2-c/U record (bins St 0.5 apart): 3 or 4 kept;
                               # a cutoff at St 2 itself keeps 3 or 4 depending on a 0.1 % step difference (README)


def cut2(r):
    """Mask of a run's every-step rows over its first 2 c/U after the restart."""
    return r["t"] / r["c"]["tc"] <= r["t0"] + 2 + 1e-9


def fs_of(r, m):
    """Steps per c/U over the rows in mask m (the median step there)."""
    return r["c"]["tc"] / float(np.median(r["lg"]["dt"][m]))


def stretch(r0, r1, hi, y="cl", ks=np.arange(0.70, 1.1001, 0.002)):
    """Best time-stretch factor k mapping run r1's low-passed record y (lift by default) onto r0's (see W4): returns
    k, the r.m.s. difference at k (after removing the mean difference) and at k = 1."""
    t0 = r0["t0"]
    ca, cb = cut2(r0), cut2(r1)       # each record over its first 2 c/U, so the low-pass sees the same span
    ta, tb = r0["t"][ca] / r0["c"]["tc"], r1["t"][cb] / r1["c"]["tc"]
    la = RV.band_pass(r0[y][ca], fs_of(r0, ca), 0.0, hi)
    lb = RV.band_pass(r1[y][cb], fs_of(r1, cb), 0.0, hi)
    m = (ta >= t0 + 0.2) & (ta <= t0 + 1.4)

    def err(k):
        yb = np.interp(t0 + (ta[m] - t0) / k, tb, lb)
        d = yb - la[m]
        return float(np.sqrt(np.mean((d - d.mean()) ** 2)))
    e = np.array([err(k) for k in ks])
    i = int(np.argmin(e))
    return float(ks[i]), float(e[i]), err(1.0)


def stretched_diff(r0, r1, k, lo, hi):
    """Run r1's mean Cd against run r0's over r0's steps in (t0 + lo, t0 + end] c/U, with r1 read at t0 + (t - t0) / k
    (the W4 stretch; k = 1: no stretch) and weighted by r0's steps; end = min(hi, 2 k), since r1's record ends at t0 + 2.
    Returns the difference in % and end."""
    t0 = r0["t0"]
    ta, tb = r0["t"] / r0["c"]["tc"], r1["t"] / r1["c"]["tc"]
    end = min(hi, 2 * k)
    m = (ta > t0 + lo + 1e-9) & (ta <= t0 + end + 1e-9)
    yb = np.interp(t0 + (ta[m] - t0) / k, tb, r1["cd"])
    dt = r0["lg"]["dt"][m]
    return 100 * (float((yb * dt).sum() / (r0["cd"][m] * dt).sum()) - 1), end


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", help="directory for parsed solver logs (.npz)")
    args = ap.parse_args()
    checks = []
    R = {}
    for case, st, rel, srel, exp in RUNS:
        nm = rel.split("/")[-1]
        R[case, st] = None if nm in STOPPED else load_run(rel, st not in STANDARD, args.cache)
        print(f"  {case:13s} {st:8s} {rel}: {'read' if R[case, st] else 'pending'}", file=sys.stderr)

    print("W1. Solver over the second c/U after the restart (151-152 c/U; B2 and A9c2 153-154) (measured; medians): outer "
          "iterations per step; steps printing 'not converged' (whole log); first pressure solve of the\n    step "
          "(iteration 1) and of the final iteration; 'switch': the final iteration's first solve over the last relaxed "
          "iteration's second-corrector first solve; 'Ux carry': the final iteration's\n    momentum-predictor initial "
          "residual over iteration 1's (standard runs: outer 2 over outer 1); share of steps whose first solve exceeds "
          "0.1; wall seconds per step (the log's last ClockTime\n    over its steps). 'Whole log' and s/step cover a "
          "LONG run's first 2 c/U only")
    print(f"{'case':13s} {'setting':8s} {'iterations':>14s} {'n.c.':>5s} {'it 1':>9s} {'final':>9s} {'switch':>7s} "
          f"{'Ux carry':>8s} {'>0.1':>6s} {'s/step (ranks)':>15s}")
    W = {}
    for case, st, rel, srel, exp in RUNS:
        r = R[case, st]
        nm = rel.split("/")[-1]
        if r is None:
            if nm in STOPPED:
                note, info = stopped_note(rel)
                W[case, st] = dict(stopped=info)
                print(f"{case:13s} {st:8s} {STOPPED[nm]}: {note}")
            else:
                print(f"{case:13s} {st:8s} pending")
            continue
        c, lg = r["c"], r["lg"]
        tcu = r["t"] / c["tc"]
        w = (tcu > r["t0"] + 1) & (tcu <= r["t0"] + 2 + 1e-9)
        if r["iterated"]:
            vals, cnt = np.unique(lg["n_it"][w], return_counts=True)
            its = ", ".join(f"{v}: {n}" for v, n in zip(vals, cnt))
            nc = int(np.sum(lg["conv"] == 0))
            it1 = lg["p_first"][w, 0]
            fin = CV.col(lg["p_first"], lg["n_it"], 1)[w]
            lr_mid = CV.col(lg["p_mid"], lg["n_it"], 2)[w]
            ux_fin = CV.col(lg["ux_first"], lg["n_it"], 1)[w]
            q = dict(its=its, nc=nc, it1=float(np.median(it1)), fin=float(np.median(fin)),
                     switch=float(np.nanmedian(fin / lr_mid)), carry=float(np.nanmedian(ux_fin / lg["ux_first"][w, 0])),
                     frac=float(np.mean(it1 > J.R_HIGH)))
        else:
            npz = lg["n_p"][w].astype(int)
            first = lg["p_init"][w, 0]
            q = dict(its="2", nc=0, it1=float(np.median(first)), fin=float("nan"), switch=float("nan"),
                     carry=float(np.median(lg["ux_init"][w, 1] / lg["ux_init"][w, 0])),
                     frac=float(np.mean(first > J.R_HIGH)), o21=float(np.median(lg["p_init"][np.nonzero(w)[0], npz // 2]
                                                                             / first)))
        W[case, st] = q
        print(f"{case:13s} {st:8s} {q['its']:>14s} {q['nc']:5d} {q['it1']:9.2e} {q['fin']:9.2e} {q['switch']:7.2f} "
              f"{q['carry']:8.3f} {100 * q['frac']:5.1f}% {r['sps']:9.4f} ({c['P']['nProcs']:2d})")
        # checks: rows, samples, end, files, settings
        e_t, lt = r["t"], r["lg"]["t"]
        fc = r["fc"]
        fc = fc[fc[:, 0] <= e_t[-1] + 1e-12]
        i = np.clip(np.searchsorted(e_t, fc[:, 0] - 1e-12), 0, e_t.size - 1)
        ok = (np.abs(e_t[i] - fc[:, 0]) < 2e-10 + 1e-9 * fc[:, 0]) & (np.abs(r["cd"][i] - fc[:, 1]) <= 1e-8)
        partial = nm in PARTIAL
        checks += [(f"{case} {st}: one forceCoeffsStep row per logged step" + (" (the cancelled run's log may hold the "
                    "step in progress)" if partial else ""), (r["n_rows"], r["n_log"]),
                    (r["n_rows"] == r["n_log"] or (partial and r["n_log"] == r["n_rows"] + 1))
                    and bool(np.all(np.abs(e_t - lt) < 1e-12))),
                   (f"{case} {st}: every forceCoeffs1 sample is a forceCoeffsStep row", int(ok.sum()), bool(ok.all())),
                   (f"{case} {st}: " + ("cancelled before its end (partial control)" if partial else
                                        "a long run cut at t0 + 2 c/U: rows beyond the cut, the log read to it, its "
                                        "last kept step within 0.001 c/U of it" if r["long"]
                                        else "ran to its end time and printed End"),
                    (round(e_t[-1] / c["tc"], 4), r["n_beyond"]),
                    (not r["ended"]) if partial else
                    (r["n_beyond"] > 0 and abs(e_t[-1] / c["tc"] - (r["t0"] + 2)) < 1e-3
                     and r["lg"]["t"][-1] / c["tc"] <= r["t0"] + 2 + 1e-9) if r["long"]
                    else (r["ended"] and abs(e_t[-1] / c["tc"] - c["P"]["nConv"]) < 1e-6))]
        sd = REPO / srel
        same = all((c["dir"] / "system" / f).read_bytes() == (sd / "system" / f).read_bytes()
                   for f in ("fvSchemes", "decomposeParDict"))
        core = all(RV.core(c["dir"] / "system" / f, f) == RV.core(sd / "system" / f, f)
                   for f in ("controlDict", "caseParameters"))
        fv, sfv = (c["dir"] / "system/fvSolution").read_text(), (sd / "system/fvSolution").read_text()
        checks.append((f"{case} {st}: restart of {sd.name}; fvSchemes and decomposeParDict byte-identical, controlDict "
                       "and caseParameters apart from the restart's entries, fvSolution apart from PIMPLE and relaxation",
                       None, same and core and c["P"]["restart"]["source"] == sd.name
                       and (fv == sfv if exp is None else CV.strip_fvsolution(fv) == CV.strip_fvsolution(sfv))))
        if exp is not None:
            got = settings(fv)
            checks.append((f"{case} {st}: settings as described", got,
                           all(got[k] == v for k, v in EXPECT[exp].items())))

    print("\nW2. Records and means over the second c/U after the restart (calculated): sigma_w and jump ratio of the "
          "0.02-c/U samples over the 2 c/U; every-step lag-1 and r.m.s. above St 25 (Welch, Hann,\n    linear detrend); "
          "step-weighted mean Cd and Cl, and the mean Cd against the standard run's over the same window")
    print(f"{'case':13s} {'setting':8s} {'sigma_w':>9s} {'jump':>5s} {'lag-1':>8s} {'rms>St25':>9s} {'Cd':>8s} {'Cl':>8s} "
          f"{'dCd vs std':>10s}")
    for case, st, rel, srel, exp in RUNS:
        r = R[case, st]
        if r is None:
            continue
        c = r["c"]
        tcu = r["t"] / c["tc"]
        w = (tcu > r["t0"] + 1) & (tcu <= r["t0"] + 2 + 1e-9)
        fc = r["fc"]
        mf = (fc[:, 0] / c["tc"] > r["t0"] + 1e-9) & (fc[:, 0] / c["tc"] <= r["t0"] + 2 + 1e-9)
        fsf = c["tc"] / float(np.median(np.diff(fc[mf, 0])))
        dt = r["lg"]["dt"]
        W[case, st].update(sw=J.sigma_white(fc[mf, 1], fsf), jr=J.jump_lag(fc[mf, 1])[0], l1=J.jump_lag(r["cd"][w])[1],
                           rms=CV.hf(r["cd"][w], fs_of(r, w), 2048)[0], cd=RV.tmean(r["cd"], dt, w),
                           cl=RV.tmean(r["cl"], dt, w), t0=r["t0"])
    for case, st, rel, srel, exp in RUNS:
        q = W.get((case, st))
        if not q or "cd" not in q:
            continue
        ref = W.get((case, "standard"))
        same_win = ref and "cd" in ref and ref["t0"] == q["t0"]
        q["dstd"] = 100 * (q["cd"] / ref["cd"] - 1) if same_win else float("nan")
        print(f"{case:13s} {st:8s} {q['sw']:9.2e} {q['jr']:5.2f} {q['l1']:8.5f} {q['rms']:9.2e} {q['cd']:8.5f} "
              f"{q['cl']:+8.4f} {q['dstd']:+9.2f}%")

    print("\nW3. The clean case in 0.1-c/U blocks (calculated): each setting's step-weighted mean Cd against the standard "
          "run's in the same block, 150-152 c/U")
    rs = R.get(("a270 t0.025", "standard"))
    if rs:
        cs = rs["c"]
        ts_ = rs["t"] / cs["tc"]
        edges = np.round(np.arange(150.0, 152.0001, 0.1), 3)
        print("  block start c/U " + " ".join(f"{a:6.1f}" for a in edges[:-1]))
        for st in ("hybrid", "A", "B", "A9", "A9c"):
            r = R.get(("a270 t0.025", st))
            if not r:
                continue
            t_ = r["t"] / r["c"]["tc"]
            row = []
            for a, b in zip(edges[:-1], edges[1:]):
                m1 = (t_ > a + 1e-9) & (t_ <= b + 1e-9)
                m0 = (ts_ > a + 1e-9) & (ts_ <= b + 1e-9)
                row.append(100 * (RV.tmean(r["cd"], r["lg"]["dt"], m1) / RV.tmean(rs["cd"], rs["lg"]["dt"], m0) - 1))
            W["a270 t0.025", st]["blocks"] = row
            print(f"  {st:8s} " + " ".join(f"{v:+6.2f}" for v in row) + " %")

    print("\nW4. Timing (calculated): the lift of a run, low-passed below St 2 with 3 and with 4 frequency bins kept "
          "(cutoffs St 1.75 and 2.25; README, note on W4),\n    stretched in time about the restart, "
          "t -> t0 + (t - t0) / k, to fit a reference run's over t0 + 0.2 to t0 + 1.4 c/U\n    (an offset fitted too); "
          "k below 1: the run evolves more slowly. r.m.s. difference at the best k and at k = 1")
    # the clean case is left out: its lift barely moves over the window, so the fit has no timing signal (k runs to
    # the search bound)
    for case, run, ref in (("a180 Co0.625", "A", "B"), ("a180 Co0.625", "A9", "B"), ("a270 t0", "A", "A9"),
                           ("a270 t0", "A9c", "A9"), ("a270 t0", "A9c", "A"), ("a180 Co0.625", "A9c", "B"),
                           ("a270 t0", "A9c2", "B2")):
        r1, r0 = R.get((case, run)), R.get((case, ref))
        if not (r1 and r0) or r1["t0"] != r0["t0"]:
            continue
        res = {nb: stretch(r0, r1, hi) for nb, hi in LP_BINS.items()}
        W[case, run]["k_" + ref] = (res[3][0], res[4][0])
        print(f"  {case:13s} {run:4s} on {ref:3s}: " + "; ".join(
            f"{nb} bins: k {k:.3f}, r.m.s. difference {e_b:.2e} (k = 1: {e_1:.2e})" for nb, (k, e_b, e_1) in res.items()))

    print("\nW5. A9c against B from the same fields (calculated): step-weighted mean Cd and Cl over the second c/U after "
          "the restart; A9c's Cd against B's in 0.2-c/U blocks from the restart and over\n    the whole record; W4's "
          "time-stretch fit on the lift and on the drag (3 / 4 bins); A9c's Cd against B's after a stretch by each k, "
          "over the second c/U (to where A9c's\n    stretched record ends) against the same steps unstretched, and "
          "over the first 0.2 c/U; the 0.2-c/U blocks after the stretch by the drag's 3-bin k")

    def bmean(r, lo, hi):
        tc_ = r["t"] / r["c"]["tc"]
        return RV.tmean(r["cd"], r["lg"]["dt"], (tc_ > lo + 1e-9) & (tc_ <= hi + 1e-9))
    for case, a, b in (("a270 t0", "A9c2", "B2"), ("a180 Co0.625", "A9c", "B")):
        ra, rb = R.get((case, a)), R.get((case, b))
        if not (ra and rb):
            print(f"  {case:13s} {a} against {b}: pending")
            continue
        if ra["t0"] != rb["t0"]:
            print(f"  {case:13s} {a} against {b}: different restart times ({ra['t0']:.4f}, {rb['t0']:.4f} c/U)")
            continue
        t0, qa, qb = ra["t0"], W[case, a], W[case, b]
        qa["d_" + b] = 100 * (qa["cd"] / qb["cd"] - 1)
        edges = t0 + np.arange(0.0, 2.0001, 0.2)
        row = [100 * (bmean(ra, lo, hi) / bmean(rb, lo, hi) - 1) for lo, hi in zip(edges[:-1], edges[1:])]
        print(f"  {case:13s} {a} against {b} from {t0:.0f} c/U, over {t0 + 1:.0f}-{t0 + 2:.0f}: Cd {qa['cd']:.5f} against "
              f"{qb['cd']:.5f} ({qa['d_' + b]:+.2f} %), Cl {qa['cl']:+.4f} against {qb['cl']:+.4f} "
              f"({100 * (qa['cl'] / qb['cl'] - 1):+.2f} %)\n    Cd by 0.2-c/U block from the restart: "
              + " ".join(f"{v:+.2f}" for v in row) + " %"
              + f"\n    Cd over the whole record ({t0:.0f}-{t0 + 2:.0f} c/U): "
              + f"{100 * (bmean(ra, t0, t0 + 2) / bmean(rb, t0, t0 + 2) - 1):+.2f} %")
        # timing: W4's fit on the lift (W4) and on the drag, and the drag difference left after each stretch
        kl = W[case, a].get("k_" + b)
        kd = tuple(stretch(rb, ra, LP_BINS[nb], "cd")[0] for nb in (3, 4))
        print(f"    timing: k from the lift {kl[0]:.3f} / {kl[1]:.3f}, from the drag {kd[0]:.3f} / {kd[1]:.3f} "
              "(3 / 4 bins)")
        for name, k in (("lift k, 3 bins", kl[0]), ("lift k, 4 bins", kl[1]), ("drag k, 3 bins", kd[0]),
                        ("drag k, 4 bins", kd[1])):
            d2, e2 = stretched_diff(rb, ra, k, 1.0, 2.0)
            d0, _ = stretched_diff(rb, ra, 1.0, 1.0, e2)
            f2, _ = stretched_diff(rb, ra, k, 0.0, 0.2)
            print(f"    stretched by the {name} ({k:.3f}): Cd {d2:+.2f} % over {t0 + 1:.0f}-{t0 + e2:.3f} c/U (unstretched "
                  f"over the same steps {d0:+.2f} %); first 0.2 c/U {f2:+.2f} %")
        kb = kd[0]
        sb = [stretched_diff(rb, ra, kb, lo - t0, min(hi - t0, 2 * kb))[0] for lo, hi in zip(edges[:-1], edges[1:])
              if lo - t0 < 2 * kb]
        print(f"    Cd by 0.2-c/U block after the stretch by the drag's 3-bin k ({kb:.3f}; the last block ends at "
              f"{t0 + min(2.0, 2 * kb):.3f} c/U): " + " ".join(f"{v:+.2f}" for v in sb) + " %")

    print("\nW6. The clean case over 150-160 c/U (calculated): std10's and A9c's step-weighted mean Cd and Cl in 1-c/U "
          "blocks, A9c's against std10's, and A9c's Cd against std10's over the whole 10 c/U")
    ra, rs = R.get(("a270 t0.025", "A9c")), R.get(("a270 t0.025", "std10"))
    if (ra and rs and ra["t0"] == rs["t0"] and ra["t"][-1] / ra["c"]["tc"] > ra["t0"] + 10 - 1e-6
            and rs["t"][-1] / rs["c"]["tc"] > rs["t0"] + 10 - 1e-6):
        edges = ra["t0"] + np.arange(0.0, 10.0001, 1.0)    # restart-relative, as W1, W2 and W5 (the end step included)

        def bm(r, y, lo, hi):
            tc_ = r["t"] / r["c"]["tc"]
            return RV.tmean(y, r["lg"]["dt"], (tc_ > lo + 1e-9) & (tc_ <= hi + 1e-9))
        sd_ = [bm(rs, rs["cd"], lo, hi) for lo, hi in zip(edges[:-1], edges[1:])]
        dcd = [100 * (bm(ra, ra["cd"], lo, hi) / s_ - 1) for (lo, hi), s_ in zip(zip(edges[:-1], edges[1:]), sd_)]
        dcl = [100 * (bm(ra, ra["cl"], lo, hi) / bm(rs, rs["cl"], lo, hi) - 1) for lo, hi in zip(edges[:-1], edges[1:])]
        W["a270 t0.025", "A9c"]["blocks10"] = dcd
        print("  block start c/U " + " ".join(f"{a:7.0f}" for a in edges[:-1]))
        checks.append(("W6: every step of both 10-c/U runs falls in a block",
                       None, all(int(((r["t"] / r["c"]["tc"] > edges[0] + 1e-9)
                                      & (r["t"] / r["c"]["tc"] <= edges[-1] + 1e-9)).sum()) == r["t"].size
                                 for r in (ra, rs))))
        print("  std10 Cd        " + " ".join(f"{v:7.5f}" for v in sd_))
        print("  std10 Cl        " + " ".join(f"{bm(rs, rs['cl'], lo, hi):7.4f}" for lo, hi in zip(edges[:-1], edges[1:])))
        print("  A9c Cd (value)  " + " ".join(f"{bm(ra, ra['cd'], lo, hi):7.5f}" for lo, hi in zip(edges[:-1], edges[1:])))
        print("  A9c Cl (value)  " + " ".join(f"{bm(ra, ra['cl'], lo, hi):7.4f}" for lo, hi in zip(edges[:-1], edges[1:])))
        print("  A9c Cd          " + " ".join(f"{v:+6.2f}%" for v in dcd))
        print("  A9c Cl          " + " ".join(f"{v:+6.2f}%" for v in dcl))
        print(f"  A9c Cd against std10 over the whole {edges[0]:.0f}-{edges[-1]:.0f} c/U: "
              f"{100 * (bm(ra, ra['cd'], edges[0], edges[-1]) / bm(rs, rs['cd'], edges[0], edges[-1]) - 1):+.3f} %")
    elif ra and rs:
        print(f"  not computed: restart times {ra['t0']:.6f} and {rs['t0']:.6f} c/U, ends "
              f"{ra['t'][-1] / ra['c']['tc']:.4f} and {rs['t'][-1] / rs['c']['tc']:.4f} c/U")
        checks.append(("W6 computed once both 10-c/U runs are read", None, False))
    else:
        print("  pending")

    print("\nVerdicts (rules in the docstring; readings in the README):")
    for case, st, rel, srel, exp in RUNS:
        q = W.get((case, st))
        if not q or "cd" not in q or st in STANDARD or st == "hybrid":
            continue
        clean = is_clean(q)
        if st.startswith("B"):
            head = (f"{q['nc']} steps not converged, final iteration's first solve {q['fin']:.2e} -> "
                    + ("converges" if q["nc"] == 0 and q["fin"] < B_FIN_MAX else "does not converge"))
        else:
            head = (f"switch ratio {q['switch']:.2f} -> "
                    + ("the switch is removed" if q["switch"] < SWITCH_MAX else "the switch remains"))
        print(f"  {case} {st}: {head}; momentum carried into the final iteration {q['carry']:.3f}; clean (2-c/U form): "
              + ("yes" if clean else "no") + f" (median {q['it1']:.2e}, {100 * q['frac']:.1f} % above 0.1, sigma_w "
              f"{q['sw']:.1e})")
    for st in ("hybrid", "A", "B", "A9", "A9c"):
        q = W.get(("a270 t0.025", st))
        if q and "dstd" in q and not np.isnan(q["dstd"]):
            print(f"  a270 t0.025 {st}: mean Cd {q['dstd']:+.2f} % from the standard run over 151-152 c/U -> "
                  + ("in place" if abs(q["dstd"]) <= MEAN_PCT else "moved") + f" (limit {MEAN_PCT} %)"
                  + (" [the first rules' window; A9c's stated shift is W6's, 159-160 c/U]" if st == "A9c" else ""))
    for case, a, b, win in (("a270 t0", "A9c2", "B2", "153-154"), ("a180 Co0.625", "A9c", "B", "151-152")):
        q = W.get((case, a))
        if q and "d_" + b in q:
            ok = abs(q["d_" + b]) <= MATCH_PCT
            print(f"  {case} {a} against {b}: mean Cd {q['d_' + b]:+.2f} % over {win} c/U -> "
                  + (("part (i) holds" if ok else "part (i) fails") + f" (limit {MATCH_PCT} %; long_runs.py prints "
                     "part (ii) and the verdict)" if case == "a180 Co0.625" else
                     ("A9c matches B" if ok else "A9c does not match B") + f" (limit {MATCH_PCT} %)"))
    q = W.get(("a270 t0.025", "A9c"))
    if q and "blocks10" in q:
        print(f"  a270 t0.025 A9c: mean Cd {q['blocks10'][-1]:+.2f} % from std10 over 159-160 c/U -> "
              + ("in place" if abs(q["blocks10"][-1]) <= MEAN_PCT else "moved") + f" (limit {MEAN_PCT} %)")
    q = W.get(("a270 t0.025", "std10"))
    if q and "dstd" in q and R.get(("a270 t0.025", "standard")) is not None:
        r1, r0 = R[("a270 t0.025", "std10")], R[("a270 t0.025", "standard")]
        n = min(int(cut2(r1).sum()), r0["t"].size)
        rel = r1["lg"]["dt"][:n] / r0["lg"]["dt"][:n] - 1
        print(f"  a270 t0.025 std10 against _jump0: mean Cd {q['dstd']:+.4f} % over 151-152 c/U -> "
              + ("repeats" if abs(q["dstd"]) < 0.05 else "does not repeat") + " (limit 0.05 %); relative step "
              f"difference |dt / dt_jump0 - 1| over its first {n} steps: first {abs(rel[0]):.2e}, median "
              f"{np.median(np.abs(rel)):.2e}, largest {np.max(np.abs(rel)):.2e}")
        checks.append(("a270 t0.025 std10 repeats the standard run _jump0: mean Cd over 151-152 c/U within 0.05 %",
                       round(q["dstd"], 4), abs(q["dstd"]) < 0.05))
    # the alpha-270 decision set before B2 and A9c were read (README, 'Relaxation variants', What followed)
    b2, a9c = W.get(("a270 t0", "B2")), W.get(("a270 t0", "A9c"))
    if b2 and "cd" in b2 and a9c and "cd" in a9c:
        b2_ok = b2["nc"] == 0 and b2["fin"] < B_FIN_MAX and is_clean(b2)
        a9c_ok = is_clean(a9c) and a9c["carry"] < CARRY_MAX
        out = ("a long B run at alpha 270 from B2's end" if b2_ok else
               "a long A9c run at alpha 270, with the clean case's A9c shift stated" if a9c_ok else
               "finer wall cells")
        print(f"  alpha-270 decision: B2 converges {'yes' if b2['nc'] == 0 and b2['fin'] < B_FIN_MAX else 'no'} "
              f"({b2['nc']} steps not converged), clean {'yes' if is_clean(b2) else 'no'}; A9c clean "
              f"{'yes' if is_clean(a9c) else 'no'}, momentum carry {a9c['carry']:.3f} (limit {CARRY_MAX}) -> {out}")
    pend = [f"{c} {s}" for c, s, rel, _, _ in RUNS if R[c, s] is None and rel.split("/")[-1] not in STOPPED]
    print(f"  pending: {', '.join(pend) if pend else 'none'}")

    print()
    for name, val, ok in checks:
        if not ok:
            print(f"CHECK FAILED: {name}: {val}")
    print(f"{sum(ok for _, _, ok in checks)} of {len(checks)} checks pass")
    if not all(ok for _, _, ok in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
