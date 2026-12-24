#!/usr/bin/env python3
"""The long runs of 16 Dec 2026 (README.md, 'Relaxation variants', What followed, and 'After B2 and A9c'): 25-c/U
block means, the settled rule and the pairs.

    nice -n 10 python3 cfd/analysis/2026-12-16/src/long_runs.py --cache "${TMPDIR:-/tmp}/jump_cache"

Runs (local, git-ignored; a run still going is read as far as it is on this machine):
  a180 B    150-300 c/U  section2d/runs/_relaxBL_a180_Co0p625     the alpha-180 answer, if it settles
  a180 A9c  150-300 c/U  section2d/runs/_relaxA9cL_a180_Co0p625   added after B2: A9c against B where B converges
  a270 A9c  152-302 c/U  stage2/runs/_relaxA9cL_a270_tex0_n10     the alpha-270 answer, if it settles (the decision)
  a270 A9   150-300 c/U  stage2/runs/_relaxA9long_a270_tex0_n10   context (proposed): the momentum lag and A9's looser
                                                                   pressure, together, in a long mean
  a180h B   300-450 c/U  section2d/runs/_relaxBL_a180_Co0p3125    added 17 Dec 2026: B at maxCo 0.3125 from BL's settled
                                                                   300-c/U fields, for the last halving at alpha 180
Rules (README; set before any of these runs was read):
  settled   each of the last three 25-c/U means differs from the one before by less than 0.5 %, and the changes are
            not all in one direction. A settled run's mean is its step-weighted mean over the four blocks the test
            compares (its last 100 c/U). The trend of a run not settled at its end is its last block-to-block change,
            stated with its last 25-c/U mean, and no verdict is drawn. A run that stops before its end time is
            continued; if it cannot be, its complete blocks are read as an unsettled run.
  a180      A9c matches B if both parts hold: (i) A9c's mean Cd over 151-152 c/U within 0.5 % of B's 2-c/U run's
            (section2d/runs/_relaxB_a180_Co0p625; as relax_matrix.py, W5); (ii) both long runs end settled, with
            settled means within 0.5 %. (i) alone does not separate the settings at alpha 180, so if either long run
            does not settle, no match is claimed and both differences are stated.
  a180h     the last halving at alpha 180 (README, 'Long runs: first results'): if the maxCo-0.3125 run settles and no
            step prints 'not converged', its settled mean against BL's; if it does not settle, its last 25-c/U mean
            against BL's settled mean, with its trend, and no verdict; with 'not converged' steps, no value.
  a270      the alpha-270 answer is A9c's settled mean, stated with the clean case's A9c shift (relax_matrix.py, W6)
            and A9c2's difference from B2 (W5). A9 against A9c is context; their blocks start at their own
            restarts, 150 and 152 c/U.
Per 25-c/U block after the restart: the step-weighted mean Cd and Cl of the every-step record (forceCoeffsStep), the
change in Cd from the block before, sigma_w of the 0.02-c/U Cd samples (forceCoeffs1), and the shedding St of the
0.02-c/U lift samples low-passed below St 2. A run with residualControl also prints its count of 'not converged'
steps (information, not a check).
L3 (added 24 Dec 2026; README, 'Long runs: results'): whole shedding cycles over each run's last 100 c/U (50 for
S2l's reference), from the down-crossings of its lift after a local, symmetric filter (cycles(): the one-period
running mean and the second harmonic removed, no phase shift, finite support): the cycle count and median period,
the period's spread, the drag's standard deviation, the per-cycle mean Cd's standard deviation, range and trend (95 %
interval), the whole-cycle mean Cd from the first crossing to the last, and the span of the means of 25-c/U windows
started every 1 c/U over the same stretch. A 25-c/U block cuts a
cycle at an arbitrary phase, so a record with a large drag swing can fail the settled rule while its cycles repeat
exactly; the whole-cycle mean is then its value (alpha 270: a departure from the settled rule, stated in the README).
Checks: the PIMPLE and relaxation settings (relax_matrix.settings); every 0.02-c/U sample is an every-step row; the
every-step times increase with no gap above 1.5 steps; the record starts within 0.01 c/U after its restart; a run
that has ended reached its end time and printed End. Prints L1-L3, the verdicts and the checks; exits non-zero if a
check fails. Writes out/long_runs.csv (cfd/analysis/2026-12-16/out; one row per run: the settled-rule values and L3);
--cache keeps parsed logs. Labels: measured, calculated.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.dont_write_bytecode = True
SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
import numpy as np                    # noqa: E402
import jump_diagnosis as J            # noqa: E402  load, sigma_white
import restart_verdict as RV          # noqa: E402  every_step, tmean, strouhal_lp, head_tail
import relax_matrix as RM             # noqa: E402  settings, EXPECT, load_run (part (i))

REPO, S = J.REPO, J.S
RUNS = [   # case, setting, folder, expected settings (relax_matrix.EXPECT)
    ("a180", "B", J.SEC + "_relaxBL_a180_Co0p625", "B3"),
    ("a180", "A9c", J.SEC + "_relaxA9cL_a180_Co0p625", "A9c"),
    ("a270", "A9c", J.ST2 + "_relaxA9cL_a270_tex0_n10", "A9c"),
    ("a270", "A9", J.ST2 + "_relaxA9long_a270_tex0_n10", "A9"),
    ("a180h", "B", J.SEC + "_relaxBL_a180_Co0p3125", "B3"),
    ("a270h", "A9c", J.ST2 + "_relaxA9cLh_a270_tex0_n10", "A9c"),
]
SPAN = {("a270h", "A9c"): 50.0}   # L3 span (c/U) where a rule names another: S2l's reference, its last 50 c/U
PART_I = (J.SEC + "_relaxB_a180_Co0p625", J.SEC + "_relaxA9cL_a180_Co0p625")   # B's 2-c/U run; A9c's long run (cut)
BLOCK, SETTLE_PCT, MATCH_PCT = 25.0, 0.5, 0.5
EDGE = 1e-6     # c/U: block-edge tolerance, above the 10-digit time rounding (2e-8 c/U), below one step (3e-4 c/U)


def count_lines(path, pat):
    """Lines of a (large) log that start with pat, read in chunks."""
    n, tail = 0, b""
    with open(path, "rb", buffering=1 << 24) as fh:
        while True:
            b = fh.read(1 << 26)
            if not b:
                break
            n += (tail + b).count(b"\n" + pat) - tail.count(b"\n" + pat)
            tail = b[-len(pat) - 1:]
    return n


def load(rel):
    """A long run's every-step record, 0.02-c/U samples (with the lift column found by name) and log state; None
    until it has at least two every-step rows."""
    d = REPO / rel
    if not (d / "postProcessing" / "forceCoeffsStep").exists() or not (d / "log.pimpleFoam").exists():
        return None
    names, _ = S.read_table(d / "postProcessing" / "forceCoeffsStep", "coefficient.dat")
    if names is None:
        return None                   # pulled in its first step: the record holds only its header
    c = J.load(rel)
    t, cd, cl = RV.every_step(c)
    if t.size < 2:
        return None
    fnames, fc = S.read_table(d / "postProcessing" / "forceCoeffs1", "coefficient.dat")
    col = {n: i for i, n in enumerate(fnames)}
    head, tail = RV.head_tail(d / "log.pimpleFoam")
    ended = tail.rstrip().endswith(b"Finalising parallel run") and b"\nEnd\n" in tail
    return dict(c=c, t=t, cd=cd, cl=cl, fc=fc, i_cd=col["Cd"], i_cl=col["Cl"], ended=ended,
                t0=float(c["P"]["restart"]["t_restart_conv"]), n_end=float(c["P"]["nConv"]),
                nc=count_lines(d / "log.pimpleFoam", b"PIMPLE: not converged"))


def blocks(r):
    """Complete 25-c/U blocks after the restart: start, end, mean Cd and Cl, sigma_w, St, weight."""
    c = r["c"]
    tc = r["t"] / c["tc"]
    dt = np.diff(np.concatenate([[r["t0"] * c["tc"]], r["t"]]))   # each row's own step (time mean, as fieldAverage)
    fct = r["fc"][:, 0] / c["tc"]
    out = []
    a = r["t0"]
    while a + BLOCK <= tc[-1] + EDGE:
        b = a + BLOCK
        m = (tc > a + EDGE) & (tc <= b + EDGE)
        mf = (fct > a + EDGE) & (fct <= b + EDGE)
        fs = c["tc"] / float(np.median(np.diff(r["fc"][mf, 0])))
        out.append(dict(a=a, b=b, cd=RV.tmean(r["cd"], dt, m), cl=RV.tmean(r["cl"], dt, m),
                        sw=J.sigma_white(r["fc"][mf, r["i_cd"]], fs),
                        st=RV.strouhal_lp(r["fc"][mf, 0], r["fc"][mf, r["i_cl"]], c), w=float(dt[m].sum())))
        a = b
    return out


def _box(x, n):
    """Centred moving average of odd length n ('valid' part: len(x) - n + 1 values, centred on x[n // 2:])."""
    c = np.cumsum(np.concatenate([[0.0], x]))
    return (c[n:] - c[:-n]) / n


def _crossings(tcu, cl, T, a, b):
    """Down-crossing times (c/U) in (a, b) of the lift minus its one-period running mean, smoothed over half a period:
    two centred moving averages (finite support, no phase shift), on a grid of T/200, valid parts only."""
    h = T / 200.0
    g = np.arange(a, b, h)
    y = np.interp(g, tcu, cl)
    n1, n2 = 201, 101                                         # about T and T/2, odd so the centres fall on samples
    z = y[n1 // 2: len(y) - n1 // 2] - _box(y, n1)            # the slow part removed
    z = _box(z, n2)                                           # the second harmonic (period T/2) removed
    gz = g[n1 // 2 + n2 // 2: len(g) - n1 // 2 - n2 // 2]
    k = np.nonzero((z[:-1] > 0) & (z[1:] <= 0))[0]
    return gz[k] + (gz[k + 1] - gz[k]) * z[k] / (z[k] - z[k + 1])


def cycles(r, st, span=100.0):
    """Whole cycles over the run's last `span` c/U (docstring, L3); None if no St or fewer than 6 cycles.

    Down-crossings of the lift after a local, symmetric filter (_crossings): it removes the lift's one-period running
    mean and its second harmonic without shifting the phase, and has a finite support (1.5 periods), so crossings of
    a periodic record are exact away from the ends. The period is first taken from St and then refined once from the
    crossings. The filter needs 0.75 period of record on each side, so the crossings start about a period after the
    span's start (or the restart) and end about a period before the record's end. The whole-cycle mean runs from the
    first crossing to the last. Means between crossings integrate the steps exactly (each row's Cd over its own step,
    split at the crossing). Per-cycle means: standard deviation, range (max - min) and their straight-line trend (% of
    the mean per 100 c/U), with a 95 % interval corrected for their serial correlation (AR(1): lag-1 of the
    residuals)."""
    from scipy.stats import t as tdist
    if not (st and np.isfinite(st) and st > 0):
        return None
    c = r["c"]
    t, cd, cl = r["t"], r["cd"], r["cl"]
    tcu = t / c["tc"]
    dt = np.diff(np.concatenate([[r["t0"] * c["tc"]], t]))
    lo = max(r["t0"], tcu[-1] - span)                       # the span, cut at the restart
    T = 1.0 / st
    for _ in range(2):                                       # the period from St, then refined from the crossings
        tx = _crossings(tcu, cl, T, lo, tcu[-1])
        if tx.size < 7:
            return None
        T = float(np.median(np.diff(tx)))
    per = np.diff(tx)
    # exact means between any two times: each row's Cd holds over its own step (t_{i-1}, t_i], as fieldAverage
    tlo = tcu - dt / c["tc"]
    F = np.concatenate([[0.0], np.cumsum(cd * dt / c["tc"])])      # the integral of Cd up to each row's start

    def integral(x):
        i = int(np.clip(np.searchsorted(tcu, x), 0, tcu.size - 1))  # the step holding x
        return F[i] + cd[i] * (x - tlo[i])

    def wmean(a, b):
        return (integral(b) - integral(a)) / (b - a) if b > a else float("nan")
    pc = np.array([wmean(a, b) for a, b in zip(tx[:-1], tx[1:])])
    mid = 0.5 * (tx[:-1] + tx[1:])
    A = np.vstack([mid - mid.mean(), np.ones_like(mid)]).T
    coef = np.linalg.lstsq(A, pc, rcond=None)[0]
    resid = pc - A @ coef
    dof = pc.size - 2
    s2 = float((resid ** 2).sum() / dof)
    se = np.sqrt(s2 / float(((mid - mid.mean()) ** 2).sum()))
    # serial correlation of the per-cycle means: an AR(1) correction of the interval (lag-1 rho of the residuals;
    # effective n = n (1 - rho) / (1 + rho), and the standard error times sqrt((1 + rho) / (1 - rho)))
    rho = float(np.clip((resid[:-1] * resid[1:]).sum() / (resid * resid).sum(), 0.0, 0.95))
    n_eff = pc.size * (1 - rho) / (1 + rho)
    se_ar = se * np.sqrt((1 + rho) / (1 - rho))
    slope = 100 * coef[0] * 100 / pc.mean()                  # % of the mean per 100 c/U
    half = 100 * tdist.ppf(0.975, max(n_eff - 2, 1.0)) * se_ar * 100 / pc.mean()
    starts = np.arange(lo, tcu[-1] - BLOCK + 1e-9, 1.0)
    w25 = [wmean(a, a + BLOCK) for a in starts]
    ms = tcu > lo
    cdm = float((cd[ms] * dt[ms]).sum() / dt[ms].sum())
    cd_std = float(np.sqrt((((cd[ms] - cdm) ** 2) * dt[ms]).sum() / dt[ms].sum()))
    return dict(n=int(per.size), period=float(np.median(per)), per_spread=float(100 * per.std() / np.median(per)),
                cd_swing=float(100 * cd_std / cdm), span=float(tcu[-1] - lo),
                wc_mean=wmean(tx[0], tx[-1]), wc_from=float(tx[0]), wc_to=float(tx[-1]),
                pc_spread=float(100 * pc.std() / pc.mean()), pc_range=float(100 * (pc.max() - pc.min()) / pc.mean()),
                pc_slope=float(slope), pc_slope_ci=float(half), pc_rho=rho,
                w25_span=float(100 * (max(w25) - min(w25)) / np.mean(w25)) if w25 else float("nan"))


def settled(bl):
    """The settled rule on the block means: (verdict or None if under 4 blocks, the three changes in %, the settled
    mean)."""
    if len(bl) < 4:
        return None, [], None
    v = [q["cd"] for q in bl[-4:]]
    ch = [100 * (v[i + 1] / v[i] - 1) for i in range(3)]
    ok = all(abs(x) < SETTLE_PCT for x in ch) and not (all(x > 0 for x in ch) or all(x < 0 for x in ch))
    w = np.array([q["w"] for q in bl[-4:]])
    return ok, ch, float((np.array(v) * w).sum() / w.sum())


def part_i(cache):
    """Part (i) of the alpha-180 match: A9c's mean Cd over 151-152 c/U against B's 2-c/U run's, in %; None until both
    are read (relax_matrix.load_run reads the long A9c run over its first 2 c/U)."""
    rb = RM.load_run(PART_I[0], True, cache)
    ra = RM.load_run(PART_I[1], True, cache)
    if not (ra and rb) or ra["t0"] != rb["t0"]:
        return None
    mean = []
    for r in (ra, rb):
        tcu = r["t"] / r["c"]["tc"]
        w = (tcu > r["t0"] + 1) & (tcu <= r["t0"] + 2 + 1e-9)
        mean.append(RV.tmean(r["cd"], r["lg"]["dt"], w))
    return 100 * (mean[0] / mean[1] - 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", help="directory for parsed solver logs (.npz), as relax_matrix.py")
    args = ap.parse_args()
    checks, R, V = [], {}, {}
    for case, st, rel, exp in RUNS:
        r = load(rel)
        R[case, st] = r
        print(f"  {case} {st:4s} {rel}: " + ("pending" if r is None else f"read to {r['t'][-1] / r['c']['tc']:.2f} c/U"
              + (" (ended)" if r["ended"] else " (running)")), file=sys.stderr)
        if r is None:
            continue
        c = r["c"]
        got = RM.settings((c["dir"] / "system" / "fvSolution").read_text())
        checks.append((f"{case} {st}: settings as described ({exp})", got,
                       all(got[k] == v for k, v in RM.EXPECT[exp].items())))
        fc = r["fc"][r["fc"][:, 0] <= r["t"][-1] + 1e-12]
        i = np.clip(np.searchsorted(r["t"], fc[:, 0] - 1e-12), 0, r["t"].size - 1)
        ok = ((np.abs(r["t"][i] - fc[:, 0]) < 2e-10 + 1e-9 * fc[:, 0])
              & (np.abs(r["cd"][i] - fc[:, r["i_cd"]]) <= 1e-8) & (np.abs(r["cl"][i] - fc[:, r["i_cl"]]) <= 1e-8))
        checks.append((f"{case} {st}: every forceCoeffs1 sample is a forceCoeffsStep row (Cd and Cl)", int(ok.sum()),
                       bool(ok.all())))
        dts = np.diff(r["t"])
        checks.append((f"{case} {st}: every-step times increase, no gap above 1.5 steps",
                       f"{dts.min():.3e}-{dts.max():.3e} s", bool(dts.min() > 0 and dts.max() < 1.5 * np.median(dts))))
        checks.append((f"{case} {st}: starts within 0.01 c/U after its restart ({r['t0']:.4f} c/U)",
                       round(r["t"][0] / c["tc"], 4), 0 < r["t"][0] / c["tc"] - r["t0"] < 0.01))
        if r["ended"]:
            checks.append((f"{case} {st}: ended at its end time ({r['n_end']:g} c/U) and printed End",
                           round(r["t"][-1] / c["tc"], 4), abs(r["t"][-1] / c["tc"] - r["n_end"]) < 1e-6))
        if got["tol"] is not None:
            V[case, st, "nc"] = r["nc"]

    print("L1. 25-c/U blocks after the restart (calculated): step-weighted mean Cd and Cl (every-step record), the change "
          "in Cd from the block before, sigma_w of the\n    0.02-c/U Cd samples, the shedding St of the 0.02-c/U lift "
          "samples (low-pass below St 2)")
    for case, st, rel, exp in RUNS:
        r = R[case, st]
        if r is None:
            print(f"{case} {st}: pending")
            continue
        bl = blocks(r)
        V[case, st] = bl
        print(f"{case} {st} ({rel.split('/')[-1]}; {'ended' if r['ended'] else 'running'} at "
              f"{r['t'][-1] / r['c']['tc']:.2f} c/U)")
        prev = None
        for q in bl:
            d = "" if prev is None else f"{100 * (q['cd'] / prev - 1):+7.2f} %"
            print(f"  {q['a']:6.1f}-{q['b']:6.1f} c/U  Cd {q['cd']:.5f}  Cl {q['cl']:+.4f}  {d:>9s}  sigma_w "
                  f"{q['sw']:.2e}  St {q['st']:.3f}")
            prev = q["cd"]

    print("\nL3. Whole cycles over each run's last 100 c/U (calculated; docstring): cycles from the filtered lift's "
          "down-crossings, median period (c/U) and St, the period's\n    spread, the step-weighted Cd "
          "standard deviation over the span (% of the mean); the per-cycle mean Cd's standard deviation, range and "
          "trend (95 % interval corrected for the per-cycle means' serial correlation, AR(1)); the whole-cycle mean Cd\n"
          "    (first to last crossing; the steps between crossings integrated exactly), and the span of the means of 25-c/U windows "
          "started every 1 c/U")
    CY = {}
    for case, st, rel, exp in RUNS:
        r, bl = R[case, st], V.get((case, st))
        if r is None or not bl:
            continue
        q = cycles(r, bl[-1]["st"], SPAN.get((case, st), 100.0))
        CY[case, st] = q
        if q is None:
            print(f"  {case} {st}: no whole cycles found")
            continue
        print(f"  {case:5s} {st:4s} over its last {q['span']:.0f} c/U: {q['n']:3d} cycles, period {q['period']:.4f} c/U (St "
              f"{1 / q['period']:.4f}), period spread {q['per_spread']:.3f} %, Cd std {q['cd_swing']:.1f} % of its mean;\n"
              f"      per-cycle mean Cd: std {q['pc_spread']:.4f} %, range {q['pc_range']:.4f} %, trend "
              f"{q['pc_slope']:+.4f} +/- {q['pc_slope_ci']:.4f} % per 100 c/U (95 %, AR(1)-corrected, lag-1 "
              f"{q['pc_rho']:.2f}); whole-cycle mean Cd {q['wc_mean']:.5f} "
              f"over {q['wc_from']:.2f}-{q['wc_to']:.2f} c/U; 25-c/U windows span {q['w25_span']:.3f} %")

    print("\nL2. The settled rule and the pairs (calculated)")
    res = {}
    for case, st, rel, exp in RUNS:
        r, bl = R[case, st], V.get((case, st))
        if r is None:
            continue
        ok, ch, mean = settled(bl)
        res[case, st] = dict(ok=ok, mean=mean, last=bl[-1]["cd"] if bl else None, ended=r["ended"],
                             ch=100 * (bl[-1]["cd"] / bl[-2]["cd"] - 1) if len(bl) > 1 else None)
        nc = V.get((case, st, "nc"))
        ncs = "" if nc is None else f"; steps 'not converged': {nc}"
        if ok is None:
            print(f"  {case} {st}: {len(bl)} complete blocks, too few for the rule" + ("" if r["ended"] else
                  " (running)") + ncs)
        elif ok:
            print(f"  {case} {st}: settled" + ("" if r["ended"] else " so far (running)") + "; last three changes "
                  + ", ".join(f"{x:+.2f}" for x in ch) + f" %; settled mean Cd {mean:.5f} over "
                  f"{bl[-4]['a']:.0f}-{bl[-1]['b']:.0f} c/U{ncs}")
        elif r["ended"]:
            print(f"  {case} {st}: not settled at its end; last three changes " + ", ".join(f"{x:+.2f}" for x in ch)
                  + f" %; last 25-c/U mean Cd {bl[-1]['cd']:.5f}, trend {ch[-1]:+.2f} % (no verdict){ncs}")
        else:
            print(f"  {case} {st}: running; last three changes " + ", ".join(f"{x:+.2f}" for x in ch) + f" %{ncs}")

    # alpha 180: part (i) (151-152 c/U) and part (ii) (settled means), and the verdict
    p1 = part_i(args.cache)
    print("  a180 part (i): " + ("pending" if p1 is None else
          f"A9c's mean Cd over 151-152 c/U against B's {p1:+.2f} % -> " + ("holds" if abs(p1) <= MATCH_PCT else "fails")
          + f" (limit {MATCH_PCT} %)"))
    a, b = res.get(("a180", "A9c")), res.get(("a180", "B"))
    if not (a and b and a["ended"] and b["ended"]):
        print("  a180 part (ii): pending (both long runs must end); a180 verdict: pending")
    elif not (a["ok"] and b["ok"]):
        dd = (f"last 25-c/U means differ by {100 * (a['last'] / b['last'] - 1):+.2f} %" if a["last"] and b["last"]
              else "no complete block in at least one run")
        print(f"  a180 part (ii): no verdict (not both settled); {dd}. a180 verdict: no match claimed; both "
              "differences stated")
    else:
        d = 100 * (a["mean"] / b["mean"] - 1)
        p2 = abs(d) <= MATCH_PCT
        print(f"  a180 part (ii): A9c's settled mean against B's {d:+.2f} % -> " + ("holds" if p2 else "fails")
              + f" (limit {MATCH_PCT} %). a180 verdict: "
              + ("pending part (i)" if p1 is None else
                 "A9c matches B" if (p2 and abs(p1) <= MATCH_PCT) else "A9c does not match B"))
    # the last halving at alpha 180: B at maxCo 0.3125 against BL (maxCo 0.625)
    h, b = res.get(("a180h", "B")), res.get(("a180", "B"))
    nch = V.get(("a180h", "B", "nc"))
    if not (h and b and h["ended"] and b["ended"]):
        print("  a180 last halving (0.625 to 0.3125): pending (both runs must end)")
    elif not b["ok"]:
        print("  a180 last halving: no reference (BL not settled)")
    elif nch:
        print(f"  a180 last halving: the maxCo-0.3125 run has {nch} steps 'not converged': no value")
    elif h["ok"]:
        print(f"  a180 last halving: settled mean {h['mean']:.5f} against BL's {b['mean']:.5f} -> "
              f"{100 * (h['mean'] / b['mean'] - 1):+.2f} %")
    elif h["last"] is not None:
        trend = "no trend (one block)" if h["ch"] is None else f"trend {h['ch']:+.2f} %"
        print(f"  a180 last halving: not settled" + (" (too few blocks for the rule)" if h["ok"] is None else "")
              + f"; last 25-c/U mean {h['last']:.5f} against BL's settled {b['mean']:.5f} -> "
              f"{100 * (h['last'] / b['mean'] - 1):+.2f} %, {trend} (no verdict)")
    else:
        print("  a180 last halving: no complete block (no verdict)")
    a, b = res.get(("a270", "A9")), res.get(("a270", "A9c"))
    if a and b and a["ended"] and b["ended"] and a["last"] and b["last"]:
        print(f"  a270 (context): A9's last 25-c/U mean against A9c's {100 * (a['last'] / b['last'] - 1):+.2f} %"
              + (f"; settled means {100 * (a['mean'] / b['mean'] - 1):+.2f} %" if a["ok"] and b["ok"] else "")
              + " (blocks from each run's own restart: 150 and 152 c/U)")
    else:
        print("  a270 (context): A9 against A9c: pending (both runs must end with complete blocks)")

    # alpha 270: the value by whole cycles (a departure from the settled rule; README, 'Long runs: results')
    q, x = CY.get(("a270", "A9c")), res.get(("a270", "A9c"))
    if q and x and x["ended"] and not x["ok"]:
        print(f"  a270 A9c by whole cycles: {q['n']} cycles over {q['wc_from']:.2f}-{q['wc_to']:.2f} c/U, mean Cd "
              f"{q['wc_mean']:.5f}; per-cycle spread {q['pc_spread']:.3f} %, 25-c/U windows span {q['w25_span']:.2f} % "
              "(the settled rule's blocks cut the cycle; README)")

    out = SRC.parent / "out"
    out.mkdir(exist_ok=True)
    cols = ["case", "setting", "folder", "ended", "settled", "last4blocks_mean_Cd", "last25_mean_Cd", "trend_pct",
            "cycles", "cycles_span_cU", "period_cU", "St", "period_spread_pct", "percycle_std_pct", "percycle_range_pct",
            "percycle_trend_pct_per100", "percycle_trend_ci95", "wholecycle_mean_Cd", "wc_from_cU", "wc_to_cU",
            "win25_span_pct"]
    with open(out / "long_runs.csv", "w", newline="") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(cols)
        for case, st, rel, exp in RUNS:
            r, q, x = R[case, st], CY.get((case, st)), res.get((case, st))
            if r is None or x is None:
                continue
            wr.writerow([case, st, rel.split("/")[-1], r["ended"], x["ok"], "" if x["mean"] is None else f"{x['mean']:.6f}",
                         "" if x["last"] is None else f"{x['last']:.6f}", "" if x["ch"] is None else f"{x['ch']:.4f}"]
                        + ([""] * 13 if q is None else
                           [q["n"], f"{q['span']:.1f}", f"{q['period']:.5f}", f"{1 / q['period']:.5f}",
                            f"{q['per_spread']:.4f}", f"{q['pc_spread']:.5f}", f"{q['pc_range']:.5f}",
                            f"{q['pc_slope']:.5f}", f"{q['pc_slope_ci']:.5f}", f"{q['wc_mean']:.6f}", f"{q['wc_from']:.3f}",
                            f"{q['wc_to']:.3f}", f"{q['w25_span']:.4f}"]))
    print(f"  wrote {out / 'long_runs.csv'}")

    print()
    for name, val, ok in checks:
        if not ok:
            print(f"CHECK FAILED: {name}: {val}")
    print(f"{sum(ok for _, _, ok in checks)} of {len(checks)} checks pass")
    if not all(ok for _, _, ok in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
