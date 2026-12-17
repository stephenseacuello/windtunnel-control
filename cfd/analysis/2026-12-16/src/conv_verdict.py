#!/usr/bin/env python3
"""Verdicts on the iterated-step ('hybrid') restarts, the St test and the partial control of 16 Dec 2026 (README.md,
section 'Iterated-step results (16 Dec 2026)'). Next to src/restart_verdict.py, whose helpers it imports.

    nice -n 10 python3 cfd/analysis/2026-12-16/src/conv_verdict.py --cache "${TMPDIR:-/tmp}/jump_cache"

Runs (read only; run folders are local and git-ignored), each from the 150-c/U fields with a forceCoeffsStep record:
  cfd/stage2/runs/_conv_a270_tex0_n10         alpha-270 reference (20 um wall, t 0), maxCo 2.5, 150-162 c/U
  cfd/section2d/runs/_conv_a180_Co0p625       alpha 180, medium mesh, maxCo 0.625, 150-162 c/U
  cfd/stage2/runs/_convctl_a270_tex0p025_n10  alpha 270, t 0.025 mm (clean under the standard numerics), the same
                                              settings; cancelled at 152.15 c/U of the planned 162 (partial control)
      'Hybrid' iterated steps: PIMPLE nOuterCorrectors 20, residualControl p tolerance 1e-3 relTol 0; relaxation
      p 0.3 (field) and U 0.7 (equation) in the non-final outer iterations, 1 in the final one.
  cfd/section2d/runs/_jumpst_a180_Co0p3125    alpha 180 at maxCo 0.3125, 150-152 c/U, numerics unchanged (the St test)
and, for comparison, the sources, the 150-450 c/U continuation and restarts (0) and (c) (restart_verdict.py).
README rules applied:
  clean    over the last 10 c/U: median first pressure residual (the step's first pressure solve) below 0.01, under
           5 % of steps above 0.1, sigma_w below 0.002 (jump_diagnosis.CLEAN_*, as T8 and restart_verdict V2);
  means    a clean run's mean drag against the noisy means (alpha 270: 0.213 over 50-150 c/U, 0.217 over 150-450;
           alpha 180: 0.903), within 2 %;
  St test  (Open points of 16 Dec, from Recommendation (0)): the alpha-180 St 28-40 component is physical if its St
           holds at maxCo 0.3125, numerical if it moves with the step.
Prints tables V5-V9 and the checks; exits non-zero if a check fails. Writes nothing (--cache keeps the parsed logs as
.npz, as jump_diagnosis.py). Labels: measured (read from a run), calculated; the README labels the readings.
"""
import argparse
import hashlib
import math
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True       # write nothing, also no __pycache__ next to the imported modules
SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
import numpy as np                    # noqa: E402
from scipy.signal import welch        # noqa: E402
import jump_diagnosis as J            # noqa: E402  load, records, solver (the clean test), jump_lag, sigma_white
import restart_verdict as RV          # noqa: E402  every_step, shares, peak_above, pgram, band_pass, core, tmean
from logscan import scan              # noqa: E402

REPO, S = J.REPO, J.S
SRC180_3125 = J.SEC + "a180.0_U23.0_SST_medium_Tu1.0_Co0.3125n2"
CONV = [   # key, folder, source key, the noisy means it is compared with
    ("conv a270", J.ST2 + "_conv_a270_tex0_n10", "T270 t0", ("alpha 270, 50-150 c/U", "alpha 270, 150-450 c/U")),
    ("conv a180", J.SEC + "_conv_a180_Co0p625", "S180 Co0.625", ("alpha 180, 50-150 c/U",)),
]
CTL = ("ctl a270 t0.025", J.ST2 + "_convctl_a270_tex0p025_n10", "T270 t0.025")   # partial (cancelled) control
CTL_C = ("(c) a270 t0.025", J.ST2 + "_ddtcorr_a270_tex0p025_n10")               # restart (c): the same case, switch
STRUN = ("St a180 Co0.3125", J.SEC + "_jumpst_a180_Co0p3125", "S180 Co0.3125")
REF0 = ("(0) a180", J.SEC + "_jump0_a180_Co0p625", "S180 Co0.625")   # restart (0): the same test at maxCo 0.625
SOURCES = {"T270 t0": RV.SRC270, "S180 Co0.625": RV.SRC180, "S180 Co0.3125": SRC180_3125, "T270 t0.025": RV.SRC025}
MAXIT = 20             # nOuterCorrectors of the iterated-step runs
TOL = 1e-3             # residualControl p tolerance (relTol 0)
SETTINGS = dict(nOuter=20, tol=1e-3, relTol=0.0, p=0.3, U=0.7)
SKIP_CU = RV.SKIP_CU   # windows start 1 c/U after the restart (as restart_verdict V4)
MEAN_TOL = RV.MEAN_TOL
NSEG_HF = 4096         # Welch segments (Hann, 50 % overlap, linear detrend per segment) for the content above St 25
ST_HF = 25.0           # Nyquist frequency of the 0.02-c/U samples


# ------------------------------------------------------------------------------------------------ log parser
def _parse_outer(path, t_stop=None):
    """One row per time step, with each PIMPLE outer iteration's pressure solves: the first and the last solve's
    initial residual, the first solve of the second corrector (solve n // 2 of the iteration), the number of solves,
    and the iteration's first Ux initial residual (momentum predictor); the step's 'PIMPLE: converged in N
    iterations' (N; 0 for 'not converged'; -1 when absent). t_stop (s): read only the steps that end at or before it
    (the first steps of a long run)."""
    rows, cur = [], None
    pend_dt, pend_co = math.nan, math.nan
    with open(path, "rb", buffering=1 << 24) as fh:
        for line in fh:
            c = line[:1]
            if c == b"G":
                if line.startswith(b"GAMG:  Solving for p,") and cur is not None and cur["its"]:
                    cur["its"][-1].append(float(line.split()[7][:-1]))
            elif c == b"s":
                if line.startswith(b"smoothSolver:  Solving for Ux,") and cur is not None and cur["its"]:
                    if len(cur["ux"]) < len(cur["its"]):
                        cur["ux"].append(float(line.split()[7][:-1]))
            elif c == b"P":
                if cur is None:
                    continue
                if line.startswith(b"PIMPLE: iteration"):
                    cur["its"].append([])
                elif line.startswith(b"PIMPLE: converged in"):
                    cur["conv"] = int(line.split()[3])
                elif line.startswith(b"PIMPLE: not converged"):
                    cur["conv"] = 0
            elif c == b"C":
                if line.startswith(b"Courant Number mean:"):
                    pend_co = float(line.split()[5])
            elif c == b"d":
                if line.startswith(b"deltaT = "):
                    pend_dt = float(line.split()[2])
            elif c == b"T":
                if line.startswith(b"Time = "):
                    if cur is not None:
                        rows.append(cur)
                    t_new = float(line.split()[2])
                    if t_stop is not None and t_new > t_stop:
                        cur = None
                        break
                    cur = dict(t=t_new, dt=pend_dt, co=pend_co, its=[], ux=[], conv=-1, clock=math.nan)
                    pend_dt, pend_co = math.nan, math.nan
            elif c == b"E":
                if line.startswith(b"ExecutionTime = ") and cur is not None:
                    cur["clock"] = float(line.split()[6])
    if cur is not None:
        rows.append(cur)
    n = len(rows)
    out = dict(t=np.full(n, np.nan), dt=np.full(n, np.nan), co_max=np.full(n, np.nan), clock=np.full(n, np.nan),
               n_it=np.zeros(n, np.int16), conv=np.full(n, -1, np.int16), n_ps=np.zeros((n, MAXIT), np.int16),
               p_first=np.full((n, MAXIT), np.nan), p_last=np.full((n, MAXIT), np.nan),
               p_mid=np.full((n, MAXIT), np.nan), ux_first=np.full((n, MAXIT), np.nan))
    for i, r in enumerate(rows):
        out["t"][i], out["dt"][i], out["co_max"][i], out["clock"][i] = r["t"], r["dt"], r["co"], r["clock"]
        out["n_it"][i], out["conv"][i] = len(r["its"]), r["conv"]
        for j, ps in enumerate(r["its"][:MAXIT]):
            out["n_ps"][i, j] = len(ps)
            if ps:
                out["p_first"][i, j], out["p_last"][i, j], out["p_mid"][i, j] = ps[0], ps[-1], ps[len(ps) // 2]
        for j, v in enumerate(r["ux"][:MAXIT]):
            out["ux_first"][i, j] = v
    return out


def scan_outer(path, cache_dir=None, t_stop=None):
    """_parse_outer, cached as an .npz keyed on the log's path, size and mtime (as logscan.scan), and t_stop."""
    path = Path(path)
    st = path.stat()
    stop = "" if t_stop is None else f"|stop{t_stop!r}"
    key = hashlib.sha1(f"outer2|{path.resolve()}|{st.st_size}|{st.st_mtime_ns}{stop}".encode()).hexdigest()[:16]
    if cache_dir:
        cf = Path(cache_dir) / f"{path.parent.name}.outer2.{key}.npz"
        if cf.exists():
            with np.load(cf) as z:
                return {k: z[k] for k in z.files}
    out = _parse_outer(path, t_stop)
    if cache_dir:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cf, **out)
    return out


# ------------------------------------------------------------------------------------------------ helpers
def col(a, n_it, k):
    """Per step, column n_it - k of a (k = 1: the final iteration; k = 2: the last relaxed one)."""
    j = n_it.astype(int) - k
    v = np.full(a.shape[0], np.nan)
    ok = (j >= 0) & (j < a.shape[1])
    v[ok] = a[np.nonzero(ok)[0], j[ok]]
    return v


def relaxed_carry(o, rows):
    """Median over the given steps and every pair of consecutive relaxed iterations (k, k + 1) of the first pressure
    solve of k + 1 over the first solve of k's second corrector, and of the Ux initial residual of k + 1 over k's."""
    pr, ur = [], []
    for i in np.nonzero(rows)[0]:
        nrel = int(o["n_it"][i]) - 1
        for k in range(nrel - 1):
            pr.append(o["p_first"][i, k + 1] / o["p_mid"][i, k])
            ur.append(o["ux_first"][i, k + 1] / o["ux_first"][i, k])
    return float(np.median(pr)), float(np.median(ur))


def strip_fvsolution(text):
    """fvSolution without comments and without what the iterated-step test adds or changes: the PIMPLE
    nOuterCorrectors entry, the residualControl block and the relaxationFactors block."""
    s = re.sub(r"//[^\n]*", "", text)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"nOuterCorrectors\s+[^;]+;", "", s)
    s = re.sub(r"residualControl\s*\{\s*p\s*\{[^}]*\}\s*\}", "", s)
    s = re.sub(r"\nrelaxationFactors\s*\{.*?\n\}", "\n", s, flags=re.S)
    return re.sub(r"\s+", " ", s).strip()


def read_settings(text):
    """The iterated-step settings as written in fvSolution: nOuterCorrectors, residualControl p tolerance and
    relTol, field relaxation of p, equation relaxation of U, and the 'Final' / '.*' factors."""
    s = re.sub(r"//[^\n]*", "", text)
    pim = re.search(r"\nPIMPLE\s*\{(.*?)\n\}", s, re.S).group(1)
    rc = re.search(r"residualControl\s*\{\s*p\s*\{([^}]*)\}", pim).group(1)
    rel = re.search(r"\nrelaxationFactors\s*\{(.*?)\n\}", s, re.S).group(1)
    fields = re.search(r"fields\s*\{([^}]*)\}", rel).group(1)
    eqs = re.search(r"equations\s*\{([^}]*)\}", rel).group(1)
    return dict(nOuter=int(re.search(r"nOuterCorrectors\s+(\d+);", pim).group(1)),
                tol=float(re.search(r"tolerance\s+([\d.eE+-]+);", rc).group(1)),
                relTol=float(re.search(r"relTol\s+([\d.eE+-]+);", rc).group(1)),
                p=float(re.search(r"(?m)^\s*p\s+([\d.]+);", fields).group(1)),
                pFinal=float(re.search(r'"\.\*Final"\s+([\d.]+);', fields).group(1)),
                U=float(re.search(r"(?m)^\s*U\s+([\d.]+);", eqs).group(1)),
                other=float(re.search(r'"\.\*"\s+([\d.]+);', eqs).group(1)))


def slope10(t_cu, x, dt):
    """Least-squares slope of x against t (c/U), every step weighted by its step, per 10 c/U."""
    w = dt / dt.sum()
    tm, xm = (w * t_cu).sum(), (w * x).sum()
    return float(10.0 * (w * (t_cu - tm) * (x - xm)).sum() / (w * (t_cu - tm) ** 2).sum())


def blocks(t_cu, x, dt, a0, a1, w):
    """Means of every-step values (weighted by the step) in w-c/U blocks (a, a + w] from a0 to a1."""
    out = []
    for a in np.arange(a0, a1 - 1e-6, w):
        m = (t_cu > a + 1e-9) & (t_cu <= a + w + 1e-9)
        out.append(RV.tmean(x, dt, m))
    return np.array(out)


def hf(x, fs, nseg=NSEG_HF):
    """Content above St 25 of an every-step record: Welch (Hann, 50 % overlap, linear detrend per segment), the
    r.m.s. (square root of the PSD integral above St 25) and its share of the integral above St 0."""
    n = min(nseg, x.size)
    f, s = welch(x, fs=fs, window="hann", nperseg=n, noverlap=n // 2, detrend="linear")
    df = f[1] - f[0]
    return float(np.sqrt(s[f > ST_HF].sum() * df)), float(s[f > ST_HF].sum() / s[f > 0].sum())


def periods(t_cu, cd, cl, dt, fs, st0):
    """Whole shedding periods: down-crossings of the lift band-passed to St 0.5-2 x st0 (whole-record FFT); for each
    period its span, St (1 / period) and the step-weighted means of Cd and Cl."""
    d = RV.band_pass(cl, fs, 0.5 * st0, 2.0 * st0)
    idx = np.nonzero((d[:-1] > 0) & (d[1:] <= 0))[0] + 1
    out = []
    for a, b in zip(idx[:-1], idx[1:]):
        m = np.zeros(t_cu.size, bool)
        m[a:b] = True
        out.append((t_cu[a], t_cu[b], 1.0 / (t_cu[b] - t_cu[a]), RV.tmean(cd, dt, m), RV.tmean(cl, dt, m)))
    return out


def local_peaks(x, fs, nseg, lo=25.0, hi=200.0, k=3):
    """The k largest local maxima of the Welch PSD (Hann, 50 % overlap) at St lo-hi: (St, relative height)."""
    f, s = welch(x - x.mean(), fs=fs, nperseg=min(nseg, x.size))
    band = np.nonzero((f > lo) & (f <= hi))[0]
    loc = [i for i in band if s[i] >= s[i - 1] and s[i] >= s[i + 1]]
    loc.sort(key=lambda i: -s[i])
    top = s[loc[0]]
    return [(float(f[i]), float(s[i] / top)) for i in loc[:k]]


def pg_peak(x, fs, lo, hi):
    """Largest value of the whole-record periodogram (boxcar) at St lo-hi: St and the steps per period (fs / St)."""
    f, p = RV.pgram(x, fs)
    band = (f > lo) & (f <= hi)
    i = int(np.argmax(np.where(band, p, 0)))
    return float(f[i]), float(fs / f[i])


def band_var(x, fs, lo, hi):
    f, p = RV.pgram(x, fs)
    return float(p[(f > lo) & (f <= hi)].sum())


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", help="directory for parsed solver logs (.npz); none: parse every log")
    args = ap.parse_args()
    rels = [r[1] for r in CONV] + [CTL[1], STRUN[1], REF0[1], CTL_C[1]]
    missing = [rel for rel in rels if not (REPO / rel / "postProcessing" / "forceCoeffsStep").exists()]
    missing += [rel for rel in list(SOURCES.values()) + [RV.CONT] if not (REPO / rel / "log.pimpleFoam").exists()]
    if missing:
        raise SystemExit("run folders not on this machine (git-ignored): " + ", ".join(missing))
    checks = []

    # sources: records and the clean test over their last 10 c/U (as T8); the 150-450 c/U continuation
    SC, SR, SS = {}, {}, {}
    for k, rel in SOURCES.items():
        SC[k] = J.load(rel)
        SR[k] = J.records(SC[k])
        SS[k] = J.solver(SC[k], scan(SC[k]["dir"] / "log.pimpleFoam", args.cache), SR[k])
        print(f"  read source {k:13s} {SS[k]['n_steps']:7d} steps", file=sys.stderr)
    cc = J.load(RV.CONT)
    crec = J.records(cc)
    noisy_rec = {"alpha 270, 50-150 c/U": SR["T270 t0"], "alpha 270, 150-450 c/U": crec,
                 "alpha 180, 50-150 c/U": SR["S180 Co0.625"]}
    noisy, nblk = {}, {}
    for k, r in noisy_rec.items():
        noisy[k] = float(r["cd"].mean())
        nblk[k] = [float(r["cd"][j:j + 500].mean()) for j in range(0, r["cd"].size - 499, 500)]
        checks.append((f"noisy mean {k} rounds to the README's {RV.QUOTED[k]}", round(noisy[k], 4),
                       round(noisy[k], 3) == RV.QUOTED[k]))

    # the runs
    C, O, REC, E = {}, {}, {}, {}
    for key, rel, sk, _ in CONV + [CTL + (None,)]:
        c = J.load(rel)
        C[key], O[key], REC[key] = c, scan_outer(c["dir"] / "log.pimpleFoam", args.cache), J.records(c)
        t, cd, cl = RV.every_step(c)
        n = min(t.size, O[key]["t"].size)       # a cancelled run's log can hold one step more than its record
        for a in ("t", "dt", "co_max", "clock", "n_it", "conv", "n_ps", "p_first", "p_last", "p_mid", "ux_first"):
            O[key][a] = O[key][a][:n]
        E[key] = dict(t=t[:n], cd=cd[:n], cl=cl[:n], fs=c["tc"] / float(np.median(O[key]["dt"])))
        print(f"  read {key:16s} {n:6d} steps", file=sys.stderr)
    LG = {}
    for key, rel, sk in (STRUN, REF0):
        c = J.load(rel)
        C[key], LG[key], REC[key] = c, scan(c["dir"] / "log.pimpleFoam", args.cache), J.records(c)
        t, cd, cl = RV.every_step(c)
        E[key] = dict(t=t, cd=cd, cl=cl, fs=c["tc"] / float(np.median(LG[key]["dt"])))
    Z = {}
    for k0 in ("(0) a270", "(0) a180"):
        rel0 = [r[1] for r in RV.RUNS if r[0] == k0][0]
        c0 = J.load(rel0)
        l0 = scan(c0["dir"] / "log.pimpleFoam", args.cache)
        t0_, cd0, cl0 = RV.every_step(c0)
        Z[k0] = dict(c=c0, t=t0_, cd=cd0, cl=cl0, fs=c0["tc"] / float(np.median(l0["dt"])), lg=l0)
    ccC = J.load(CTL_C[1])
    tcC, cdC, clC = RV.every_step(ccC)

    # ---------------------------------------------------------------------------------------- V5
    print("V5. The runs (measured): source, span, steps in the log and rows of forceCoeffsStep, Co_max/maxCo (1st-99th "
          "percentile), outer iterations per step, wall time (the log's last ClockTime),\n    ranks, core-hours, "
          "s/step; settings read from system/fvSolution")
    print(f"{'run':17s} {'source':13s} {'c/U':>11s} {'steps':>6s} {'rows':>6s} {'Co/maxCo':>13s} {'iterations':>22s} "
          f"{'wall':>7s} {'ranks':>5s} {'core-h':>6s} {'s/step':>6s}")
    WALL = {}
    for key, rel, sk, _ in CONV + [CTL + (None,), STRUN + (None,)]:
        c, e = C[key], E[key]
        hdr, tail = RV.head_tail(c["dir"] / "log.pimpleFoam")
        ended = tail.rstrip().endswith(b"Finalising parallel run") and b"\nEnd\n" in tail
        clk = re.findall(rb"ClockTime = ([\d.]+) s", tail)
        WALL[key] = float(clk[-1]) if clk else float("nan")
        if key in O:
            lt, co = O[key]["t"], O[key]["co_max"]
            vals, cnt = np.unique(O[key]["n_it"], return_counts=True)
            its = ", ".join(f"{v}: {n}" for v, n in zip(vals, cnt))
        else:
            lt, co = LG[key]["t"], LG[key]["co_max"]
            its = "2 (unchanged)"
        cor = co[1:] / c["P"]["maxCo"]
        t0, t1 = e["t"][0] / c["tc"], e["t"][-1] / c["tc"]
        _, fc = S.read_table(c["dir"] / "postProcessing" / "forceCoeffs1", "coefficient.dat")
        fc = fc[fc[:, 0] <= e["t"][-1] + 1e-12]
        i = np.clip(np.searchsorted(e["t"], fc[:, 0] - 1e-12), 0, e["t"].size - 1)
        ok = (np.abs(e["t"][i] - fc[:, 0]) < 2e-10 + 1e-9 * fc[:, 0]) & (np.abs(e["cd"][i] - fc[:, 1]) <= 1e-8)
        print(f"{key:17s} {sk:13s} {t0:5.0f}-{t1:<5.2f} {lt.size:6d} {e['t'].size:6d} {np.percentile(cor, 1):6.4f}-"
              f"{np.percentile(cor, 99):.4f} {its:>22s} {WALL[key] / 3600:5.2f} h {c['P']['nProcs']:5d} "
              f"{WALL[key] * c['P']['nProcs'] / 3600:6.1f} {WALL[key] / lt.size:6.3f}"
              + ("  (cancelled before its end time)" if key == CTL[0] else ""))
        checks += [(f"{key}: one forceCoeffsStep row per logged step, at the logged times", e["t"].size,
                    e["t"].size == lt.size and bool(np.all(np.abs(e["t"] - lt) < 1e-12))),
                   (f"{key}: every forceCoeffs1 sample is a forceCoeffsStep row", int(ok.sum()), bool(ok.all()))]
        if key == CTL[0]:
            checks.append((f"{key}: cancelled: no End, last step before the end time", round(t1, 3),
                           (not ended) and t1 < c["P"]["nConv"] - 1))
        else:
            checks.append((f"{key}: ran to its end time (nConv {c['P']['nConv']:g} c/U) and printed End", round(t1, 6),
                           abs(t1 - c["P"]["nConv"]) < 1e-6 and ended))
        src = SC[sk]
        files = ("fvSchemes", "decomposeParDict") if key in O else ("fvSchemes", "fvSolution", "decomposeParDict")
        same = all((c["dir"] / "system" / f).read_bytes() == (src["dir"] / "system" / f).read_bytes() for f in files)
        checks.append((f"{key}: {', '.join(files)} = the source's; same maxCo, ranks, cells; restart from 150 c/U",
                       same, same and c["P"]["maxCo"] == src["P"]["maxCo"] and c["P"]["nProcs"] == src["P"]["nProcs"]
                       and c["P"].get("nCells") == src["P"].get("nCells") and c["P"]["restart"]["source"] == src["dir"].name
                       and abs(c["P"]["restart"]["t_restart_conv"] - 150.0) < 1e-6))
        same2 = all(RV.core(c["dir"] / "system" / f, f) == RV.core(src["dir"] / "system" / f, f)
                    for f in ("controlDict", "caseParameters"))
        checks.append((f"{key}: controlDict and caseParameters = the source's apart from the restart's own entries",
                       same2, same2))
        if key in O:
            txt, stxt = (c["dir"] / "system/fvSolution").read_text(), (src["dir"] / "system/fvSolution").read_text()
            st_ = read_settings(txt)
            checks.append((f"{key}: fvSolution = the source's apart from nOuterCorrectors, residualControl and "
                           "relaxationFactors", None, strip_fvsolution(txt) == strip_fvsolution(stxt)))
            checks.append((f"{key}: settings nOuterCorrectors 20, p tolerance 1e-3 relTol 0, relaxation p 0.3 U 0.7, "
                           "Final and other equations 1", st_,
                           all(st_[k] == v for k, v in SETTINGS.items()) and st_["pFinal"] == 1 and st_["other"] == 1))
            o = O[key]
            checks.append((f"{key}: every step printed 'PIMPLE: converged in N iterations' with N = the iterations "
                           "logged", int((o["conv"] == o["n_it"]).sum()), bool(np.all(o["conv"] == o["n_it"]))))
    print("  hybrid settings (all three, read from system/fvSolution): " +
          ", ".join(f"{k} {v:g}" for k, v in read_settings((C['conv a270']['dir'] / 'system/fvSolution').read_text()).items()))
    print("  steps per c/U: " + ", ".join(f"{k} {E[k]['fs']:.0f}" for k in ("conv a270", "conv a180", CTL[0])) +
          f"; restart (0): a270 {Z['(0) a270']['fs']:.0f}, a180 {Z['(0) a180']['fs']:.0f} (maxCo fixed; the step "
          "follows the flow)")
    for key, ka in (("conv a270", "(a) a270"), ("conv a180", "(b) a180")):
        rel_a = [r[1] for r in RV.RUNS if r[0] == ka][0]
        ca = J.load(rel_a)
        _, tail_a = RV.head_tail(ca["dir"] / "log.pimpleFoam")
        wall_a = float(re.findall(rb"ClockTime = ([\d.]+) s", tail_a)[-1])
        n_a = scan(ca["dir"] / "log.pimpleFoam", args.cache)["t"].size
        sa, sc = wall_a / n_a, WALL[key] / O[key]["t"].size
        print(f"  {key}: {sc:.4f} s per step on {C[key]['P']['nProcs']} ranks, {sc / sa:.2f} times restart {ka}'s "
              f"({sa:.4f} s); nodes differ (hpc_jobs.jsonl)")

    # ---------------------------------------------------------------------------------------- V6
    print("\nV6. Pressure solves by outer iteration (measured; medians over the window: the last 10 c/U, the partial "
          "control from 151 c/U). 'it 1', 'last rel', 'final': first solve of\n    iteration 1 (the step's first, the "
          "README's test), of the last relaxed iteration and of the final one; 'stop': last solve of the last relaxed "
          "iteration (what ESI tests);\n    'carry': first solve of the next relaxed iteration over the second "
          "corrector's first solve of the one before; 'switch': the same ratio into the final iteration;\n    'Ux sw': "
          "momentum-predictor residual of the final iteration over the last relaxed one's ('Ux rel': between relaxed "
          "iterations); 'fin c2/c1': the final iteration's\n    second corrector over its first; 'fall': iteration 1 over "
          "the last relaxed iteration's first solve; 'last/c2': the tested solve over its corrector's first solve")
    print(f"{'run':17s} {'it 1':>8s} {'last rel':>8s} {'final':>8s} {'stop':>8s} {'carry':>6s} {'switch':>7s} "
          f"{'Ux rel':>6s} {'Ux sw':>6s} {'fin c2/c1':>9s} {'fall':>5s} {'last/c2':>7s}")
    V6 = {}
    for key, rel, sk, _ in CONV + [CTL + (None,)]:
        o, c = O[key], C[key]
        tcu = o["t"] / c["tc"]
        w = (tcu >= tcu[-1] - J.CLEAN_CU) if key != CTL[0] else (tcu >= 150 + SKIP_CU)
        it1 = o["p_first"][:, 0]
        lr_first, lr_last, lr_mid = (col(o[a], o["n_it"], 2) for a in ("p_first", "p_last", "p_mid"))
        fin, fin_c2 = col(o["p_first"], o["n_it"], 1), col(o["p_mid"], o["n_it"], 1)
        ux_lr, ux_fin = col(o["ux_first"], o["n_it"], 2), col(o["ux_first"], o["n_it"], 1)
        carry, ux_rel = relaxed_carry(o, w)
        v = dict(it1=np.median(it1[w]), lr_first=np.median(lr_first[w]), fin=np.median(fin[w]),
                 stop=np.median(lr_last[w]), carry=carry, switch=np.median((fin / lr_mid)[w]), ux_rel=ux_rel,
                 ux_sw=np.median((ux_fin / ux_lr)[w]), fin_c21=np.median((fin_c2 / fin)[w]),
                 fall=np.median((it1 / lr_first)[w]), last_c2=np.median((lr_last / lr_mid)[w]),
                 fin_c2=np.median(fin_c2[w]), p5=np.percentile(fin[w], 5), p95=np.percentile(fin[w], 95),
                 it1_p5=np.percentile(it1[w], 5), it1_p95=np.percentile(it1[w], 95))
        V6[key] = {k: float(x) for k, x in v.items()}
        v = V6[key]
        print(f"{key:17s} {v['it1']:8.3f} {v['lr_first']:8.2e} {v['fin']:8.3f} {v['stop']:8.2e} {v['carry']:6.3f} "
              f"{v['switch']:7.1f} {v['ux_rel']:6.3f} {v['ux_sw']:6.3f} {v['fin_c21']:9.3f} {v['fall']:5.0f} "
              f"{v['last_c2']:7.3f}")
        # the stopping rule, measured: the final iteration follows the first relaxed iteration whose LAST pressure
        # solve starts below the tolerance (not its first solve)
        nrel = o["n_it"].astype(int) - 1
        stop_ok = np.ones(o["t"].size, bool)
        for j in range(MAXIT - 1):
            stop_ok &= ~((nrel > j + 1) & (o["p_last"][:, j] < TOL))
        stop_ok &= lr_last < TOL
        print(f"    stopping rule: in {int(stop_ok.sum())} of {o['t'].size} steps the loop ends after the first relaxed "
              f"iteration whose last pressure solve starts below {TOL:g}; in {int(np.sum(lr_first < TOL))} the first "
              f"solve of that iteration was below it; final iteration's first solve 5th-95th percentile "
              f"{v['p5']:.3f}-{v['p95']:.3f} (iteration 1's {v['it1_p5']:.3f}-{v['it1_p95']:.3f}); its second corrector "
              f"{v['fin_c2']:.3f}")
        checks.append((f"{key}: PIMPLE residualControl stopped on the iteration's last pressure solve in every step",
                       int(stop_ok.sum()), bool(stop_ok.all())))
    for sk in ("T270 t0", "S180 Co0.625", "T270 t0.025"):
        q = SS[sk]["clean"]
        print(f"  source {sk:13s} (last 10 c/U before the restart; 2 outer iterations, no relaxation): first solve "
              f"median {q['med']:.2e}, steps above 0.1 {100 * q['frac']:.1f} %, sigma_w {q['sw']:.2e}; outer 2 / outer 1 "
              f"{SS[sk]['outer2']:.2f}, last corrector / first {SS[sk]['contraction']:.2f} (whole window, T3)")

    # ---------------------------------------------------------------------------------------- V7
    print(f"\nV7. The README's clean test over the last {J.CLEAN_CU:g} c/U (calculated), and the drag records from "
          f"{150 + SKIP_CU:.0f} c/U (restart (0): 150-152 c/U): sigma_w and jump ratio of the 0.02-c/U samples;\n"
          f"    every-step lag-1; r.m.s. and share of the every-step drag above St {ST_HF:g} (Welch, {NSEG_HF}-step Hann "
          "segments, linear detrend); shedding St of the lift samples (section_summary.strouhal\n    below St 2) and "
          "mean Cl, both from 151 c/U")
    print(f"{'run':17s} {'p res med':>9s} {'>0.1':>6s} {'sigma_w':>9s} {'test':>9s} {'jump':>5s} {'lag-1':>8s} "
          f"{'rms>St25':>9s} {'share':>8s} {'St lift':>7s} {'Cl':>7s}")
    V7 = {}
    for key, rel, sk, _ in CONV:
        o, c, e, rec = O[key], C[key], E[key], REC[key]
        w10 = o["t"] >= o["t"][-1] - J.CLEAN_CU * c["tc"]
        f10 = o["p_first"][w10, 0]
        r10 = rec["t_all"] >= rec["t_all"][-1] - J.CLEAN_CU * c["tc"]
        x10 = rec["cd_all"][r10]
        fs10 = c["tc"] / float(np.median(np.diff(rec["t_all"][r10])))
        q = dict(med=float(np.median(f10)), frac=float(np.mean(f10 > J.R_HIGH)), sw=J.sigma_white(x10, fs10),
                 jump=J.jump_lag(x10)[0])
        q["clean"] = q["med"] < J.CLEAN_MED and q["frac"] < J.CLEAN_FRAC and q["sw"] < J.CLEAN_SW
        q["parts"] = (q["med"] < J.CLEAN_MED, q["frac"] < J.CLEAN_FRAC, q["sw"] < J.CLEAN_SW)
        m = e["t"] / c["tc"] >= 150 + SKIP_CU
        rms, share = hf(e["cd"][m], e["fs"])
        ms = rec["t_all"] / c["tc"] >= 150 + SKIP_CU
        q.update(l1=J.jump_lag(e["cd"][m])[1], rms=rms, share=share,
                 st=RV.strouhal_lp(rec["t_all"][ms], rec["cl_all"][ms], c), cl=float(RV.tmean(e["cl"], o["dt"], m)))
        V7[key] = q
        print(f"{key:17s} {q['med']:9.3f} {q['frac']:6.3f} {q['sw']:9.2e} {'clean' if q['clean'] else 'not clean':>9s} "
              f"{q['jump']:5.3f} {q['l1']:8.5f} {rms:9.2e} {100 * share:7.4f}% {q['st']:7.3f} {q['cl']:+7.4f}")
        qs, rs = SS[sk]["clean"], SR[sk]
        sts = RV.strouhal_lp(rs["t"], rs["cl"], SC[sk])
        print(f"{'  source ' + sk:17s} {qs['med']:9.3f} {qs['frac']:6.3f} {qs['sw']:9.2e} "
              f"{'clean' if qs['clean'] else 'not clean':>9s} {qs['jump']:5.3f} {'':>8s} {'':>9s} {'':>8s} {sts:7.3f} "
              f"{rs['cl'].mean():+7.4f}  (St, Cl: 50-150 c/U)")
    for k0 in ("(0) a270", "(0) a180"):
        z = Z[k0]
        rms0, share0 = hf(z["cd"], z["fs"])
        V7[k0] = dict(l1=J.jump_lag(z["cd"])[1], rms=rms0, share=share0)
        print(f"{'  restart ' + k0:17s} {'':9s} {'':6s} {'':9s} {'':9s} {'':5s} {V7[k0]['l1']:8.5f} {rms0:9.2e} "
              f"{100 * share0:7.4f}%  (150-152 c/U, numerics unchanged)")
        checks.append((f"{k0}: every-step lag-1 as the README quotes (Restart results)", round(V7[k0]["l1"], 3),
                       round(V7[k0]["l1"], 3) == {"(0) a270": 0.917, "(0) a180": 0.839}[k0]))
    for key, k0 in (("conv a270", "(0) a270"), ("conv a180", "(0) a180")):
        sw_src = SS[[r[2] for r in CONV if r[0] == key][0]]["clean"]["sw"]
        print(f"  {key}: r.m.s. above St 25 {V7[k0]['rms'] / V7[key]['rms']:.0f} times lower than in {k0}; sigma_w "
              f"{sw_src / V7[key]['sw']:.0f} times lower than the source's, {J.CLEAN_SW / V7[key]['sw']:.0f} times below "
              f"the test's limit {J.CLEAN_SW:g}")
    # the estimator's scaling: white noise of unit variance at 3,100 steps per c/U has (1550 - 25) / 1550 of its
    # variance above St 25
    wn = np.random.default_rng(20261216).normal(0.0, 1.0, 40000)
    r_wn, s_wn = hf(wn, 3100.0)
    checks.append(("hf(): white noise of unit variance gives r.m.s.^2 above St 25 = 1525/1550 within 3 %",
                   round(r_wn ** 2, 4), abs(r_wn ** 2 / (1525 / 1550) - 1) < 0.03 and abs(s_wn / (1525 / 1550) - 1) < 0.03))
    # the partial control against restart (c), the same clean case with the switch, over the same window
    ec, oc = E[CTL[0]], O[CTL[0]]
    tcu_c = ec["t"] / C[CTL[0]]["tc"]
    mc = tcu_c >= 150 + SKIP_CU
    rms_c = hf(ec["cd"][mc], ec["fs"])[0]
    tcuC = tcC / ccC["tc"]
    mC = (tcuC >= 150 + SKIP_CU) & (tcuC <= tcu_c[-1] + 1e-9)
    fsC = ccC["tc"] / float(np.median(np.diff(tcC)))
    print(f"  partial control, {150 + SKIP_CU:.0f}-{tcu_c[-1]:.2f} c/U: every-step lag-1 {J.jump_lag(ec['cd'][mc])[1]:.5f}, "
          f"r.m.s. above St 25 {rms_c:.2e}; restart (c), same window: {hf(cdC[mC], fsC)[0]:.2e}")

    # ---------------------------------------------------------------------------------------- V8 means
    print(f"\nV8. Mean drag (calculated): every step weighted by its step (as fieldAverage); against the noisy means "
          "(0.02-c/U samples) and the range of their 10-c/U block means")
    for k, r in noisy_rec.items():
        print(f"  noisy mean {k}: {noisy[k]:.4f} +- {J.batch_se(r['cd']):.4f} (README {RV.QUOTED[k]}); 10-c/U block "
              f"means {min(nblk[k]):.4f}-{max(nblk[k]):.4f}")
    V8 = {}
    for key, rel, sk, refs in CONV:
        o, c, e = O[key], C[key], E[key]
        tcu = e["t"] / c["tc"]
        dt = o["dt"]
        w = tcu >= 150 + SKIP_CU
        w10 = tcu >= tcu[-1] - J.CLEAN_CU
        mw, m10 = RV.tmean(e["cd"], dt, w), RV.tmean(e["cd"], dt, w10)
        b2 = blocks(tcu, e["cd"], dt, 150, round(tcu[-1]), 2)
        b2l = blocks(tcu, e["cl"], dt, 150, round(tcu[-1]), 2)
        w152 = tcu >= 152
        sl, sl152 = slope10(tcu[w], e["cd"][w], dt[w]), slope10(tcu[w152], e["cd"][w152], dt[w152])
        per = [p for p in periods(tcu, e["cd"], e["cl"], dt, e["fs"], V7[key]["st"]) if p[0] >= 150 + SKIP_CU]
        V8[key] = dict(win=mw, last10=m10, b2=b2, b2l=b2l, slope=sl, slope152=sl152, per=per)
        print(f"  {key}: {150 + SKIP_CU:.0f}-{tcu[-1]:.0f} c/U {mw:.4f}; last 10 c/U {m10:.4f}; slope {100 * sl / mw:+.1f} % "
              f"per 10 c/U ({150 + SKIP_CU:.0f}-end), {100 * sl152 / mw:+.1f} % (152-end)")
        print("      2-c/U blocks from 150 c/U: Cd " + " ".join(f"{b:.4f}" for b in b2) + "; Cl " +
              " ".join(f"{b:+.3f}" for b in b2l))
        print(f"      whole shedding periods (lift down-crossings, band St {0.5 * V7[key]['st']:.2f}-"
              f"{2 * V7[key]['st']:.2f}): " + "; ".join(f"{a:.1f}-{b:.1f} St {s:.3f} Cd {x:.4f} Cl {y:+.3f}"
                                                         for a, b, s, x, y in per))
        for k in refs:
            d1, d2 = 100 * (mw / noisy[k] - 1), 100 * (m10 / noisy[k] - 1)
            inr = sum(min(nblk[k]) <= v <= max(nblk[k]) for v in (mw, m10))
            V8[key][k] = (d1, d2)
            print(f"      against {k} {noisy[k]:.4f}: {d1:+.2f} % and {d2:+.2f} % ("
                  f"{'within' if max(abs(d1), abs(d2)) <= 100 * MEAN_TOL else 'outside'} 2 %); {inr} of the two means "
                  "inside the noisy record's 10-c/U block-mean range")
        # the source's own 11-c/U windows: shedding St and mean Cl
        rs, cs = SR[sk], SC[sk]
        tts = rs["t"] / cs["tc"]
        sts, cls = [], []
        for a in np.arange(50, 150 - 10.999, 11):
            mm = (tts > a) & (tts <= a + 11)
            sts.append(RV.strouhal_lp(rs["t"][mm], rs["cl"][mm], cs))
            cls.append(float(rs["cl"][mm].mean()))
        print(f"      source's 11-c/U windows over 50-150 c/U: lift St {np.nanmin(sts):.3f}-{np.nanmax(sts):.3f} "
              f"({int(np.sum(np.isnan(sts)))} without a peak), mean Cl {min(cls):+.4f} to {max(cls):+.4f}")
        dts_ = np.full(rs["t"].size, float(np.median(np.diff(rs["t"]))))
        per_s = periods(tts, rs["cd"], rs["cl"], dts_, rs["fs"], V7[key]["st"])
        sts_p = np.array([p_[2] for p_ in per_s])
        cls_p = np.array([p_[4] for p_ in per_s])
        print(f"      source's own shedding periods over 50-150 c/U (samples, the same band): {len(per_s)} periods, St "
              f"{np.percentile(sts_p, 5):.3f}-{np.percentile(sts_p, 95):.3f} (5th-95th percentile), mean Cl "
              f"{np.percentile(cls_p, 5):+.3f} to {np.percentile(cls_p, 95):+.3f}")
    for key, rel, sk, _ in CONV:
        tcu = E[key]["t"] / C[key]["tc"]
        span = O[key]["dt"][(tcu > 150 + 1e-9) & (tcu <= 152 + 1e-9)].sum() / (2 * C[key]["tc"])
        checks.append((f"{key}: the steps ending in 150-152 c/U sum to 2 c/U (block weights)", round(span, 6),
                       abs(span - 1) < 1e-3))
    # the partial control: its mean against the source's 50-150 c/U mean and 10-c/U block means, and against (c)
    rs025 = SR["T270 t0.025"]
    ms025 = float(rs025["cd"].mean())
    tts = rs025["t"] / SC["T270 t0.025"]["tc"]
    blk10 = [float(rs025["cd"][(tts >= a) & (tts < a + 10)].mean()) for a in range(50, 150, 10)]
    dtC = np.diff(np.concatenate([[tcC[0] - (tcC[1] - tcC[0])], tcC]))
    mctl = RV.tmean(ec["cd"], oc["dt"], mc)
    mclc = RV.tmean(ec["cl"], oc["dt"], mc)
    mC_cd, mC_cl = RV.tmean(cdC, dtC, mC), RV.tmean(clC, dtC, mC)
    mC10 = (tcuC >= 150 + SKIP_CU)
    V8["ctl"] = dict(mean=mctl, d=100 * (mctl / ms025 - 1), dC=100 * (mC_cd / ms025 - 1), lo=100 * (min(blk10) / ms025 - 1),
                     hi=100 * (max(blk10) / ms025 - 1), t1=float(tcu_c[-1]))
    print(f"  partial control (cancelled at {tcu_c[-1]:.2f} c/U of the planned 162): {150 + SKIP_CU:.0f}-{tcu_c[-1]:.2f} c/U "
          f"Cd {mctl:.5f} ({V8['ctl']['d']:+.2f} % against its source's 50-150 c/U mean {ms025:.5f}; the source's "
          f"10-c/U block means {V8['ctl']['lo']:+.2f} to {V8['ctl']['hi']:+.2f} %), Cl {mclc:+.4f} (source "
          f"{rs025['cl'].mean():+.4f})")
    print(f"      the partial control against restart (c) in the same window: {100 * (mctl / mC_cd - 1):+.2f} %")
    print(f"      restart (c) over the same window: Cd {mC_cd:.5f} ({V8['ctl']['dC']:+.2f} %), Cl {mC_cl:+.4f}; over "
          f"{150 + SKIP_CU:.0f}-160 c/U {RV.tmean(cdC, dtC, mC10):.5f} ({100 * (RV.tmean(cdC, dtC, mC10) / ms025 - 1):+.2f} %)")

    # ---------------------------------------------------------------------------------------- V9 the St test
    print("\nV9. The St test (measured, calculated): every-step drag and lift over 150-152 c/U with unchanged numerics at "
          "maxCo 0.625 (restart (0)) and 0.3125. Welch at matched resolution\n    (segments of 2048 steps at 0.625 and "
          "4096 at 0.3125: about 1.6 St), its three largest local maxima at St 25-200 (St, height relative to the "
          "largest);\n    the exponent beta of a peak's St on the step ratio (0: its St holds; 1: its period in steps "
          "holds); the variance at St 28-40 and 55-85 (periodogram);\n    the first-solve residual against the source; "
          "the drag's largest peak at 0.3125 for other segment lengths")
    V9 = {}
    fs_ref = E[REF0[0]]["fs"]
    for key in (REF0[0], STRUN[0]):
        c, e, lg = C[key], E[key], LG[key]
        sk = REF0[2] if key == REF0[0] else STRUN[2]
        nseg = int(2 ** round(math.log2(2048 * e["fs"] / fs_ref)))
        out = {}
        for q, x in (("Cd", e["cd"]), ("Cl", e["cl"])):
            pk = local_peaks(x, e["fs"], nseg)
            out[q] = dict(pk=pk, v2840=band_var(x, e["fs"], 28, 40), v5585=band_var(x, e["fs"], 55, 85),
                          var=float(x.var()), sh=RV.shares(x, e["fs"]))
        V9[key] = dict(out, fs=e["fs"], first=float(np.median(lg["p_init"][:, 0])), sk=sk, nseg=nseg,
                       src_first=SS[sk]["first_med"], src_first10=SS[sk]["clean"]["med"])
        v = V9[key]
        print(f"  {key}: {e['cd'].size} steps, {v['fs']:.0f} steps per c/U, Welch segments {nseg}; first-solve median "
              f"{v['first']:.3f} (source {sk}: {v['src_first']:.3f} over 50-150 c/U, {v['src_first10']:.3f} over its last "
              "10 c/U)")
        for q in ("Cd", "Cl"):
            o_ = v[q]
            print(f"    {q}: peaks " + ", ".join(f"St {s:.1f} ({h:.2f}; {v['fs'] / s:.0f} steps)" for s, h in o_["pk"]) +
                  f"; variance St 28-40 {o_['v2840']:.2e} ({100 * o_['v2840'] / o_['var']:.1f} %), St 55-85 "
                  f"{o_['v5585']:.2e} ({100 * o_['v5585'] / o_['var']:.1f} %); alias of the largest in the samples St "
                  f"{abs(o_['pk'][0][0] - 50 * round(o_['pk'][0][0] / 50)):.1f}")
    a, b = V9[REF0[0]], V9[STRUN[0]]
    rf = b["fs"] / a["fs"]
    for q in ("Cd", "Cl"):
        for s0, h0 in a[q]["pk"][:2]:
            s1 = b[q]["pk"][0][0]
            beta = math.log(s1 / s0) / math.log(rf)
            print(f"  {q}: St {s0:.1f} ({h0:.2f}) at maxCo 0.625 -> St {s1:.1f} at 0.3125: x{s1 / s0:.2f}, beta {beta:.2f}; "
                  f"{a['fs'] / s0:.0f} -> {b['fs'] / s1:.0f} steps per period")
    for q in ("Cd", "Cl"):
        print(f"  {q}: variance at St 28-40 falls {a[q]['v2840'] / b[q]['v2840']:.0f} times; St 55-85 at 0.3125 holds "
              f"{b[q]['v5585'] / a[q]['v2840']:.2f} of the St 28-40 variance at 0.625")
    e = E[STRUN[0]]
    rob = [local_peaks(e["cd"], e["fs"], n)[0][0] for n in (1024, 2048, 4096, 8192)]
    print("  drag's largest peak at maxCo 0.3125, St 25-200, Welch 1024/2048/4096/8192: " +
          " ".join(f"{s:.1f}" for s in rob))
    for n in (1024, 2048, 4096, 8192):
        lp_ = [(s_, h_) for s_, h_ in local_peaks(e["cd"], e["fs"], n, k=40) if 28 <= s_ <= 40]
        print(f"    segments {n}: local maxima at St 28-40: " + (", ".join(f"St {s_:.1f} ({h_:.2f} of the largest)"
                                                                         for s_, h_ in lp_) if lp_ else "none"))
    e0 = E[REF0[0]]
    print(f"  maxCo 0.625, whole-record periodogram (boxcar): drag's largest value at St 25-200 St "
          f"{pg_peak(e0['cd'], e0['fs'], 25.0, 200.0)[0]:.1f}; Welch (2048) St {a['Cd']['pk'][0][0]:.1f}")
    checks.append(("St test: the source's state is reproduced (first-solve median within 10 % of the source's)",
                   round(b["first"], 3), abs(b["first"] / b["src_first"] - 1) < 0.1))
    checks.append(("St test: restart (0)'s drag peak and St 28-40 share as the README quotes (St 30.2, 41.9 %)",
                   (round(a["Cd"]["pk"][0][0], 1), round(100 * a["Cd"]["sh"]["28-40"], 1)),
                   round(a["Cd"]["pk"][0][0], 1) == 30.2 and round(100 * a["Cd"]["sh"]["28-40"], 1) == 41.9))
    checks.append(("St test: at maxCo 0.3125 the drag's largest St 25-200 peak lies outside St 28-40 for every segment "
                   "length", rob, all(not (28 <= s <= 40) for s in rob)))

    print()
    for name, val, ok in checks:
        if not ok:
            print(f"CHECK FAILED: {name}: {val}")
    print(f"{sum(ok for _, _, ok in checks)} of {len(checks)} checks pass")
    if not all(ok for _, _, ok in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
