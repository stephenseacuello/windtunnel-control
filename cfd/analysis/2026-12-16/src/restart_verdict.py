#!/usr/bin/env python3
"""Verdicts on the restarts of 16 Dec 2026, (0) and (a)-(c), by the rules of README.md (Recommendation; next to src/).

    nice -n 10 python3 cfd/analysis/2026-12-16/src/restart_verdict.py --cache "${TMPDIR:-/tmp}/jump_cache"

(0)  every-step force record (forceCoeffsStep), unchanged numerics, 150 to 152 c/U, alpha-270 reference and alpha 180 at
     maxCo 0.625. README rule: step-to-step lag-1 below 0.5 with a spectrum flat up to the step Nyquist frequency
     (St 1,540-1,640) is step-scale noise: numerical. Lag-1 at least 0.99 with the variance above St 25 is a resolved
     signal that the 0.02-c/U samples alias: the jumps are a sampling artefact, origin open.
(a)-(c) OptimisationSwitches { experimentalDdtCorr 1; }: (a) alpha-270 reference and (b) alpha 180 at maxCo 0.625,
     150 to 170 c/U; (c) the control, alpha 270 with t 0.025 mm, 150 to 160 c/U. README rule: 'clean' over the last
     10 c/U (median first pressure residual below 0.01, under 5 % of steps with a first residual above 0.1, sigma_w
     below 0.002; jump_diagnosis.solver(), as T8 applies it); a clean run's mean drag against the noisy means (alpha
     270: 0.213 over 50-150 c/U, 0.217 over 150-450; alpha 180: 0.903), within 2 %, and against the control's own shift.

Reads (read only; run folders are local and git-ignored):
  the restarts cfd/stage2/runs/{_jump0_a270_tex0_n10, _ddtcorr_a270_tex0_n10, _ddtcorr_a270_tex0p025_n10} and
      cfd/section2d/runs/{_jump0_a180_Co0p625, _ddtcorr_a180_Co0p625}: case.json, log.pimpleFoam, system/,
      postProcessing/{forceCoeffsStep, forceCoeffs1, forces1, probes1}
  their sources cfd/stage2/runs/a270.0_U23.0_SST_tex0.{000,025}_s1_n10_Tu1.0_Co2.5n2 and
      cfd/section2d/runs/a180.0_U23.0_SST_medium_Tu1.0_Co0.625n2, and the 150-450 c/U continuation
      cfd/stage2/runs/_cont_a270_tex0_n10: case.json, results.json, log.pimpleFoam, system/, postProcessing/
Writes nothing (--cache keeps parsed logs as .npz, as jump_diagnosis.py). Prints tables V0-V4, the verdicts and the
checks; exits non-zero if a check fails. README.md, section 'Restart results (16 Dec 2026)', quotes this output.
Labels: measured (read from a run), calculated; the next step's cost is inferred (README factor 3-10 per step).
The runs are named in RUNS and V1-V4; fvSolution is checked against the source's (V0), so a restart with other solver
settings needs both changed.
"""
import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True       # write nothing, also no __pycache__ next to the imported modules
SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
import numpy as np                    # noqa: E402
from scipy.signal import welch, periodogram   # noqa: E402
import jump_diagnosis as J            # noqa: E402  load, records, solver (the clean test), jump_lag, psd, sigma_white
from logscan import scan              # noqa: E402

REPO, S = J.REPO, J.S
SRC270 = J.ST2 + "a270.0_U23.0_SST_tex0.000_s1_n10_Tu1.0_Co2.5n2"
SRC180 = J.SEC + "a180.0_U23.0_SST_medium_Tu1.0_Co0.625n2"
SRC025 = J.ST2 + "a270.0_U23.0_SST_tex0.025_s1_n10_Tu1.0_Co2.5n2"
CONT = J.ST2 + "_cont_a270_tex0_n10"
RUNS = [   # key, restart folder, source key, switch on
    ("(0) a270", J.ST2 + "_jump0_a270_tex0_n10", "T270 t0", False),
    ("(0) a180", J.SEC + "_jump0_a180_Co0p625", "S180 Co0.625", False),
    ("(a) a270", J.ST2 + "_ddtcorr_a270_tex0_n10", "T270 t0", True),
    ("(b) a180", J.SEC + "_ddtcorr_a180_Co0p625", "S180 Co0.625", True),
    ("(c) a270 t0.025", J.ST2 + "_ddtcorr_a270_tex0p025_n10", "T270 t0.025", True),
]
SOURCES = {"T270 t0": SRC270, "S180 Co0.625": SRC180, "T270 t0.025": SRC025}
L1_NUM, L1_SMOOTH = 0.5, 0.99    # README (0): lag-1 below 0.5 (numerical), at least 0.99 (smooth, aliased)
FLAT = 0.5      # 'flat up to the step Nyquist frequency' (README gives no number): mean PSD over the top half of the band
                # (Nyquist/2 to Nyquist) at least FLAT x that over St 25 to Nyquist/2; white noise gives 1
ST_SAMP = 50.0  # forceCoeffs1 samples per c/U (Nyquist St 25: content above it is aliased in the samples)
SKIP_CU = 1.0   # the mean-drag window starts 1 c/U after the restart (switch transient; see V3)
MEAN_TOL = 0.02
QUOTED = {"alpha 270, 50-150 c/U": 0.213, "alpha 270, 150-450 c/U": 0.217, "alpha 180, 50-150 c/U": 0.903}
COST = (3, 10)  # README, Recommendation, 'Not clean': converging each step costs 3-10 times per step (inferred)
NEXT_CU = 20.0  # length of the proposed converged-step restarts, as (a) and (b)


# ------------------------------------------------------------------------------------------------ helpers
def every_step(c):
    """forceCoeffsStep: one row per time step (time, Cd, Cl)."""
    names, a = S.read_table(c["dir"] / "postProcessing" / "forceCoeffsStep", "coefficient.dat")
    col = {n: i for i, n in enumerate(names)}
    return a[:, 0], a[:, col["Cd"]], a[:, col["Cl"]]


def band_pass(x, fs, lo, hi):
    """x with its Fourier content outside St (lo, hi] removed (whole-record FFT)."""
    X = np.fft.rfft(x - x.mean())
    f = np.fft.rfftfreq(x.size, 1.0 / fs)
    X[(f <= lo) | (f > hi)] = 0.0
    return np.fft.irfft(X, n=x.size)


def acf(x, k):
    d = x - x.mean()
    return float((d[:-k] * d[k:]).sum() / (d * d).sum())


def spectrum(x, fs):
    """Every-step record (fs steps per c/U), Welch PSD as jump_diagnosis.psd (1024-step Hann segments): mean PSD by St
    band; flatness (top half of the band against St 25 to Nyquist/2; white noise 1); fall from St 5-25 to St 1200-Nyquist."""
    f, s = J.psd(x, fs)
    nyq = fs / 2
    levels = {b: float(s[(f > b[0]) & (f <= b[1])].mean())
              for b in ((5, 25), (25, 100), (100, 400), (400, 800), (800, 1200), (1200, nyq))}
    flat = float(s[(f > nyq / 2) & (f <= nyq)].mean() / s[(f > 25) & (f <= nyq / 2)].mean())
    return dict(levels=levels, flat=flat, fall=levels[(5, 25)] / levels[(1200, nyq)])


def pgram(x, fs):
    """One-sided periodogram of the whole record (mean removed, no window), scaled so that it sums to the variance.
    Unlike Welch's 1024-step segments it keeps the content below about St 3."""
    p = np.abs(np.fft.rfft(x - x.mean())) ** 2 / x.size ** 2
    p[1:] *= 2.0
    if x.size % 2 == 0:
        p[-1] /= 2.0
    return np.fft.rfftfreq(x.size, 1.0 / fs), p


def shares(x, fs):
    """Shares of the record's variance by St band (pgram): St 0-25 (resolved by the 0.02-c/U samples), 25-100, 100-800,
    800 to Nyquist, the alpha-180 component at St 28-40, and everything above St 25."""
    f, p = pgram(x, fs)
    bands = {"0-25": (0, 25), "25-100": (25, 100), "100-800": (100, 800), "800-nyq": (800, fs / 2), "28-40": (28, 40)}
    out = {k: float(p[(f > a) & (f <= b)].sum() / p.sum()) for k, (a, b) in bands.items()}
    out["above25"] = 1.0 - out["0-25"]
    return out


def jump_split(x, fs, m):
    """Mean square of the drag change over m steps (the sample spacing), split by its content at St 25 and below and
    above St 25 (whole-record FFT): shares from above and from below, and the cross term (the three sum to 1)."""
    lo, hi = band_pass(x, fs, 0.0, ST_SAMP / 2), band_pass(x, fs, ST_SAMP / 2, fs / 2)
    d, dl, dh = (v[m:] - v[:-m] for v in (x, lo, hi))
    v = float((d * d).mean())
    return float((dh * dh).mean()) / v, float((dl * dl).mean()) / v, 2.0 * float((dl * dh).mean()) / v


def peak_above(x, fs, lo=25.0, hi=200.0, nseg=2048):
    """Largest PSD value at St lo-hi (Welch, nseg-step Hann segments): St, x the band median, and where it falls in
    the 0.02-c/U samples (alias St)."""
    f, s = welch(x - x.mean(), fs=fs, nperseg=min(nseg, x.size))
    band = (f > lo) & (f <= hi)
    i = int(np.argmax(np.where(band, s, 0)))
    return float(f[i]), float(s[i] / np.median(s[band])), float(abs(f[i] - ST_SAMP * round(f[i] / ST_SAMP)))


def aliased_peak(x, fs):
    """The record sub-sampled at the nearest whole number of steps per 0.02 c/U, periodograms of every phase averaged:
    the spectrum the 0.02-c/U samples see. Largest value at St 2-25: St and x the band median (as hf_peak)."""
    step = int(round(fs / ST_SAMP))
    n = x.size // step
    acc = 0.0
    for ph in range(step):
        z = x[ph::step][:n]
        f, p = periodogram(z - z.mean(), fs=fs / step, window="hann")
        acc = acc + p / step
    band = (f > 2) & (f <= 25)
    j = int(np.argmax(np.where(band, acc, 0)))
    return float(f[j]), float(acc[j] / np.median(acc[band]))


def windows(t, x, tc, a0, a1, w):
    """0.02-c/U samples in w-c/U windows (a, a + w] from a0 to a1: r.m.s. above St 2 (whole-window FFT) and sigma_w."""
    tt = t / tc
    fs = tc / float(np.median(np.diff(t)))
    rms, sw = [], []
    for a in np.arange(a0, a1 - 1e-6, w):
        m = (tt > a + 1e-9) & (tt <= a + w + 1e-9)
        rms.append(float(band_pass(x[m], fs, 2.0, fs / 2).std()))
        sw.append(J.sigma_white(x[m], fs))
    return np.array(rms), np.array(sw)


def hump(x, fs):
    """Mean PSD at St 14-16 over the St 2-25 median (Welch, 512-sample Hann segments, as jump_diagnosis.hf_peak): the
    alpha-180 hump of README Finding 2, in 0.02-c/U samples."""
    f, s = welch(x - x.mean(), fs=fs, nperseg=min(512, x.size))
    band = (f > 2) & (f <= 25)
    return float(s[(f >= 14) & (f <= 16)].mean() / np.median(s[band]))


def first_step(log):
    """deltaT and the initial residuals of the first step's Ux momentum predictor and first pressure solve (first
    256 kB of a log)."""
    with open(log, "rb") as fh:
        b = fh.read(1 << 18)
    pre, blk = b.split(b"\nTime = ")[:2]
    dt = float(re.findall(rb"\ndeltaT = ([\d.eE+-]+)", pre)[-1])
    ux = float(re.search(rb"Solving for Ux, Initial residual = ([\d.eE+-]+)", blk).group(1))
    p = float(re.search(rb"Solving for p, Initial residual = ([\d.eE+-]+)", blk).group(1))
    return dt, ux, p


def write_interval(d):
    """Top-level writeInterval of system/controlDict (s); a $name is read from system/caseParameters."""
    s = re.sub(r"//[^\n]*", "", (d / "system" / "controlDict").read_text())
    v = re.search(r"^writeInterval\s+([^;]+);", s, re.M).group(1).strip()
    if v.startswith("$"):
        cp = re.sub(r"//[^\n]*", "", (d / "system" / "caseParameters").read_text())
        v = re.search(r"^" + re.escape(v[1:]) + r"\s+([^;]+);", cp, re.M).group(1).strip()
    return float(v)


def head_tail(path, n=1 << 16, m=4096):
    """First n and last m bytes of a file."""
    with open(path, "rb") as fh:
        head = fh.read(n)
        fh.seek(max(0, Path(path).stat().st_size - m))
        return head, fh.read()


def tmean(x, dt, m):
    """Time mean of end-of-step values, each weighted by its step (as fieldAverage, base time)."""
    return float((x[m] * dt[m]).sum() / dt[m].sum())


def core(path, kind):
    """A restart's system/controlDict or system/caseParameters without what the restart may change: comments, the
    OptimisationSwitches block, the forceCoeffsStep function object, the top-level writeInterval (end time aligned by
    the restart tool) and fieldAverage restartOnRestart (controlDict); caseName, endTime and nConv (caseParameters)."""
    s = re.sub(r"//[^\n]*", "", Path(path).read_text())
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    if kind == "controlDict":
        s = re.sub(r"OptimisationSwitches\s*\{[^}]*\}", "", s)
        s = re.sub(r"forceCoeffsStep\s*\{[^}]*\}", "", s)
        s = re.sub(r"^writeInterval\s+[^;]+;", "", s, flags=re.M)
        s = re.sub(r"restartOnRestart\s+\w+;", "", s)
    else:
        s = re.sub(r"^(caseName|endTime|nConv)\s+[^;]+;", "", s, flags=re.M)
    return re.sub(r"\s+", " ", s).strip()


def strouhal_lp(t, y, c):
    """Strouhal number (section_summary.strouhal) of a record low-passed below St 2. A low-pass does not clean the
    0.02-c/U samples of a noisy record: their aliased noise lies at every St up to 25 (the drag of restart (b) peaks at
    St 1.7 in them, aliased from near St 150), so the shedding is read from the lift samples or the every-step drag."""
    fs = c["tc"] / float(np.median(np.diff(t)))
    return S.strouhal(t, band_pass(y, fs, 0.0, 2.0), c["P"]["cRef"], c["P"]["Uinf"])[0]


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", help="directory for parsed solver logs (.npz); none: parse every log")
    args = ap.parse_args()
    missing = [rel for _, rel, _, _ in RUNS if not (REPO / rel / "postProcessing" / "forceCoeffsStep").exists()]
    missing += [rel for rel in list(SOURCES.values()) + [CONT] if not (REPO / rel / "log.pimpleFoam").exists()]
    if missing:
        raise SystemExit("run folders not on this machine (git-ignored): " + ", ".join(missing))
    checks = []

    # sources: their last 10 c/U by the same clean test (jump_diagnosis T8), window records (T2, T5)
    SC, SR, SS = {}, {}, {}
    for k, rel in SOURCES.items():
        SC[k] = J.load(rel)
        SR[k] = J.records(SC[k])
        SS[k] = J.solver(SC[k], scan(SC[k]["dir"] / "log.pimpleFoam", args.cache), SR[k])
        print(f"  read source {k:13s} {SS[k]['n_steps']:7d} steps", file=sys.stderr)
    cc = J.load(CONT)
    crec = J.records(cc)                                   # 150-450 c/U window (added_conv 300)
    # restarts
    C, L, REC, SOL, E = {}, {}, {}, {}, {}
    for key, rel, sk, sw in RUNS:
        c = J.load(rel)
        C[key] = c
        L[key] = scan(c["dir"] / "log.pimpleFoam", args.cache)
        REC[key] = J.records(c)
        SOL[key] = J.solver(c, L[key], REC[key])
        t, cd, cl = every_step(c)
        E[key] = dict(t=t, cd=cd, cl=cl, fs=c["tc"] / float(np.median(L[key]["dt"])))
        print(f"  read restart {key:15s} {L[key]['t'].size:6d} steps", file=sys.stderr)

    # ---------------------------------------------------------------------------------------- V0
    print("V0. The restarts (measured): source, switch (log: 'Overriding OptimisationSwitches ... experimentalDdtCorr 1'),"
          " span, steps in the log and rows of forceCoeffsStep,\n    Co_max/maxCo (1st-99th percentile), r.m.s. step-to-step "
          "change of ln dt, forceCoeffs1 samples found among the forceCoeffsStep rows (same time, same Cd),\n    wall time "
          "(the log's last ClockTime) and core-hours (wall time x ranks)")
    print(f"{'restart':16s} {'source':13s} {'switch':>6s} {'c/U':>11s} {'steps':>6s} {'rows':>6s} {'Co/maxCo':>13s} "
          f"{'sd dln dt':>9s} {'samples':>9s} {'wall':>7s} {'ranks':>5s} {'core-h':>6s}  folder")
    WALL = {}
    for key, rel, sk, sw in RUNS:
        c, lg, e = C[key], L[key], E[key]
        hdr, tail = head_tail(c["dir"] / "log.pimpleFoam")
        sw_log = bool(re.search(rb"Overriding OptimisationSwitches according to \S+\n\s+experimentalDdtCorr 1;", hdr))
        ended = tail.rstrip().endswith(b"Finalising parallel run") and b"\nEnd\n" in tail
        clk = re.findall(rb"ClockTime = ([\d.]+) s", tail)
        WALL[key] = float(clk[-1]) if clk else float("nan")
        t0, t1 = e["t"][0] / c["tc"], e["t"][-1] / c["tc"]
        _, fc = S.read_table(c["dir"] / "postProcessing" / "forceCoeffs1", "coefficient.dat")
        i = np.clip(np.searchsorted(e["t"], fc[:, 0] - 1e-12), 0, e["t"].size - 1)
        ok = (np.abs(e["t"][i] - fc[:, 0]) < 2e-10 + 1e-9 * fc[:, 0]) & (np.abs(e["cd"][i] - fc[:, 1]) <= 1e-8)
        s = SOL[key]
        print(f"{key:16s} {sk:13s} {'on' if sw_log else 'off':>6s} {t0:5.0f}-{t1:<5.0f} {lg['t'].size:6d} {e['t'].size:6d} "
              f"{s['co_p1']:6.4f}-{s['co_p99']:.4f} {s['dlogdt']:9.1e} {int(ok.sum()):4d}/{fc.shape[0]:<4d} "
              f"{WALL[key] / 3600:5.2f} h {c['P']['nProcs']:5d} {WALL[key] * c['P']['nProcs'] / 3600:6.1f}  {rel}")
        checks += [(f"{key}: the switch is in the log exactly when it is in system/controlDict", sw_log,
                    sw_log == sw and (b"experimentalDdtCorr 1" in (c["dir"] / "system/controlDict").read_bytes()) == sw),
                   (f"{key}: one forceCoeffsStep row per logged step, at the logged times", e["t"].size,
                    e["t"].size == lg["t"].size and bool(np.all(np.abs(e["t"] - lg["t"]) < 1e-12))),
                   (f"{key}: every forceCoeffs1 sample is a forceCoeffsStep row", int(ok.sum()), bool(ok.all())),
                   (f"{key}: ran to its end time (nConv {c['P']['nConv']:g} c/U) and printed End", round(t1, 6),
                    abs(t1 - c["P"]["nConv"]) < 1e-6 and ended)]
        src = SC[sk]
        same = all((c["dir"] / "system" / f).read_bytes() == (src["dir"] / "system" / f).read_bytes()
                   for f in ("fvSchemes", "fvSolution", "decomposeParDict"))
        checks.append((f"{key}: fvSchemes, fvSolution, decomposeParDict = the source's; same maxCo, ranks, cells",
                       same, same and c["P"]["maxCo"] == src["P"]["maxCo"] and c["P"]["nProcs"] == src["P"]["nProcs"]
                       and c["P"].get("nCells") == src["P"].get("nCells") and c["P"]["restart"]["source"] == src["dir"].name
                       and abs(c["P"]["restart"]["t_restart_conv"] - 150.0) < 1e-6))
        same2 = all(core(c["dir"] / "system" / f, f) == core(src["dir"] / "system" / f, f)
                    for f in ("controlDict", "caseParameters"))
        checks.append((f"{key}: controlDict and caseParameters = the source's apart from the restart's own entries "
                       "(switch, forceCoeffsStep, write interval, restartOnRestart; caseName, endTime, nConv)", same2, same2))
    # the first step: OpenFOAM (writeControl adjustableRunTime) fits a whole number of steps into the time to the next
    # write, so the write interval (2 c/U in (0), 10 c/U otherwise) sets the step
    print("  first step (measured): deltaT, and how many steps of that size the write interval holds (system/controlDict, "
          "writeControl adjustableRunTime: OpenFOAM fits a whole number of steps to the next write)")
    FS = {}
    for key, c in [(r[0], C[r[0]]) for r in RUNS] + [("cont 150-450", cc)]:
        dt1, ux1, p1 = first_step(c["dir"] / "log.pimpleFoam")
        wi = write_interval(c["dir"])
        FS[key] = dict(dt=dt1, ux=ux1, p=p1, n=wi / dt1)
        print(f"    {key:16s} deltaT {dt1:.8e} s; write interval {wi / c['tc']:4.1f} c/U = {wi / dt1:10.4f} steps")
        checks.append((f"{key}: the first step fits a whole number of steps into the write interval",
                       round(wi / dt1, 4), abs(wi / dt1 - round(wi / dt1)) < 2e-3))

    # ---------------------------------------------------------------------------------------- V1
    print("\nV1. Restart (0), every-step drag (forceCoeffsStep, 150-152 c/U; measured, calculated). README: lag-1 below "
          f"{L1_NUM} with a spectrum flat up to the step Nyquist frequency: numerical;\n    lag-1 at least {L1_SMOOTH} with "
          "the variance above St 25: a resolved signal the 0.02-c/U samples alias ('flat': top-half PSD at least "
          f"{FLAT} x that at St 25 to Nyquist/2; white noise 1)")
    V0 = {}
    for key in ("(0) a270", "(0) a180"):
        c, e, s = C[key], E[key], SOL[key]
        sk = [r[2] for r in RUNS if r[0] == key][0]
        x, fs = e["cd"], e["fs"]
        jr, l1 = J.jump_lag(x)
        l1_300 = J.jump_lag(x[300:])[1]
        sp = spectrum(x, fs)
        sh = shares(x, fs)
        hp = band_pass(x, fs, 25.0, fs / 2)
        step = int(round(fs / ST_SAMP))
        js_hi, js_lo, js_x = jump_split(x, fs, step)
        pk = peak_above(x, fs)
        pkl = peak_above(e["cl"], fs)
        ap_ = aliased_peak(x, fs)
        if l1 < L1_NUM and sp["flat"] >= FLAT:
            v = "numerical (step-scale noise)"
        elif l1 >= L1_SMOOTH and sh["above25"] > 0.5:
            v = "aliased resolved signal (sampling artefact; origin open)"
        else:
            v = "neither README outcome"
        V0[key] = dict(l1=l1, flat=sp["flat"], above25=sh["above25"], jump_hi=js_hi, verdict=v)
        jr_s, l1_s = J.jump_lag(REC[key]["cd"])
        jr_src, l1_src = J.jump_lag(SR[sk]["cd"])
        rms0, _ = windows(REC[key]["t_all"], REC[key]["cd_all"], c["tc"], 150, 152, 2)
        rms_src, _ = windows(SR[sk]["t"], SR[sk]["cd"], SC[sk]["tc"], 50, 150, 2)
        print(f"  {key}: {x.size} steps, {fs:.0f} steps per c/U, step Nyquist St {fs / 2:.0f}; Cd mean {x.mean():.4f}, "
              f"r.m.s. {x.std():.4f}")
        print(f"    step to step: lag-1 {l1:+.3f} (from step 300: {l1_300:+.3f}), jump ratio {jr:.2f} (white noise about "
              f"0.95), r.m.s. step change / r.m.s. {np.diff(x).std() / x.std():.2f} (white noise 1.41)")
        print(f"    autocorrelation at 2, 5, 10 steps and at the sample spacing ({step} steps): "
              f"{acf(x, 2):+.2f} {acf(x, 5):+.2f} {acf(x, 10):+.2f} {acf(x, step):+.2f}")
        print(f"    variance share by St band (periodogram of the whole record, which sums to its variance): 0-25 "
              f"{100 * sh['0-25']:.1f} %, 25-100 {100 * sh['25-100']:.1f} %, 100-800 {100 * sh['100-800']:.1f} %, "
              f"800-{fs / 2:.0f} {100 * sh['800-nyq']:.1f} %; above St 25 {100 * sh['above25']:.1f} %;\n      St 28-40 "
              f"{100 * sh['28-40']:.1f} % (folds to St {ST_SAMP - 40:.0f}-{ST_SAMP - 28:.0f} in the samples)")
        print(f"    content above St 25: lag-1 {J.jump_lag(hp)[1]:+.3f}, periods {fs / 800:.0f}-{fs / 25:.0f} steps (St 800-25); "
              f"mean square of the drag change over the sample spacing ({step} steps): {100 * js_hi:.1f} % from content "
              f"above St 25,\n      {100 * js_lo:.1f} % from St 25 and below (cross term {100 * js_x:+.1f} %)")
        print("    mean PSD by St band (Welch, 1024-step segments): " +
              ", ".join(f"{a:g}-{b:.0f} {v_:.1e}" for (a, b), v_ in sp["levels"].items()) +
              f"; flatness {sp['flat']:.3f}; St 5-25 over St 1200-{fs / 2:.0f}: {sp['fall']:.0f} times")
        print(f"    largest PSD at St 25-200 (2048-step segments): Cd St {pk[0]:.1f} (x{pk[1]:.0f} band median; alias in "
              f"the samples St {pk[2]:.1f}), Cl St {pkl[0]:.1f} (x{pkl[1]:.0f}; alias St {pkl[2]:.1f}); sub-sampled "
              f"every {step} steps, all phases: largest at St 2-25 St {ap_[0]:.1f} (x{ap_[1]:.1f})")
        print(f"    reproduces the source's state: first-solve residual median {s['first_med']:.3f} (source over 50-150 "
              f"c/U {SS[sk]['first_med']:.3f}), steps > 0.1 {100 * s['frac_hi']:.0f} % ({100 * SS[sk]['frac_hi']:.0f} %); "
              f"0.02-c/U samples: jump ratio {jr_s:.2f}, lag-1 {l1_s:+.2f} (source {jr_src:.2f}, {l1_src:+.2f})")
        print(f"    noise level, 0.02-c/U samples, r.m.s. above St 2: {rms0[0]:.3f}; the source's {rms_src.size} two-c/U "
              f"windows over 50-150 c/U {rms_src.min():.3f}-{rms_src.max():.3f} (median {np.median(rms_src):.3f}; "
              f"{int((rms_src < rms0[0]).sum())} of them lower, the last, 148-150 c/U, {rms_src[-1]:.3f})")
        print(f"    README rule: lag-1 {l1:.3f} is {'below' if l1 < L1_NUM else 'not below'} {L1_NUM} and "
              f"{'at least' if l1 >= L1_SMOOTH else 'below'} {L1_SMOOTH}; spectrum {'flat' if sp['flat'] >= FLAT else 'not flat'} "
              f"(flatness {sp['flat']:.3f}); {100 * sh['above25']:.1f} % of the variance above St 25 -> {v}")
        checks.append((f"{key}: restart reproduces the source's solver state (median within 10 %, all steps > 0.1)",
                       round(s["first_med"], 3), abs(s["first_med"] / SS[sk]["first_med"] - 1) < 0.1
                       and s["frac_hi"] == 1.0 and SS[sk]["frac_hi"] == 1.0))
        checks.append((f"{key}: the periodogram sums to the record's variance", round(float(pgram(x, fs)[1].sum()), 8),
                       abs(pgram(x, fs)[1].sum() / x.var() - 1) < 1e-9))
        checks.append((f"{key}: the split of the drag change at St 25 is clean (cross term below 2 %)", round(js_x, 4),
                       abs(js_x) < 0.02))
    # (0) a270 against the 450-c/U continuation: same 150-c/U fields, schemes and solver settings, no switch in either,
    # but the write interval (2 against 10 c/U) sets a different step; and (0) a180 against (b)
    k0, ka = "(0) a270", "(a) a270"
    d1 = abs(REC[k0]["cd_all"][0] - crec["cd_all"][0])
    print(f"  (0) a270 against the 450-c/U continuation (same 150-c/U fields, schemes and solver settings, no switch; write "
          f"interval 2 against 10 c/U): step {FS[k0]['dt']:.7e} against {FS['cont 150-450']['dt']:.8e} s ((a): "
          f"{FS[ka]['dt']:.8e}),\n    {FS[k0]['dt'] / FS['cont 150-450']['dt'] - 1:+.1e} relative; step 1 Ux initial "
          f"residual {FS[k0]['ux']:.7e} against {FS['cont 150-450']['ux']:.7e} ((a): {FS[ka]['ux']:.7e}), "
          f"{FS[k0]['ux'] / FS['cont 150-450']['ux'] - 1:+.1e} relative; first p solve {FS[k0]['p']:.6f} against "
          f"{FS['cont 150-450']['p']:.6f} ((a): {FS[ka]['p']:.6f});\n    first 0.02-c/U sample "
          f"({REC[k0]['t_all'][0] / cc['tc']:.2f} c/U) Cd {REC[k0]['cd_all'][0]:.4f} against {crec['cd_all'][0]:.4f}: "
          f"difference {d1:.4f}, {d1 / E[k0]['cd'].std():.1f} x the r.m.s. of (0)")
    print(f"  (0) a180 against (b): step {FS['(0) a180']['dt']:.8e} against {FS['(b) a180']['dt']:.8e} s, "
          f"{FS['(0) a180']['dt'] / FS['(b) a180']['dt'] - 1:+.1e} relative")
    checks.append(("(0) a270 and the continuation: first 0.02-c/U samples at the same time",
                   round(REC[k0]["t_all"][0] / cc["tc"], 6),
                   abs(REC[k0]["t_all"][0] - crec["t_all"][0]) < 0.5 * FS[k0]["dt"]))

    # ---------------------------------------------------------------------------------------- V2
    print(f"\nV2. Restarts (a)-(c): the README's clean test over the last {J.CLEAN_CU:g} c/U (jump_diagnosis.solver(), as T8;"
          f" calculated): median first-solve residual < {J.CLEAN_MED:g}, share of steps above {J.R_HIGH:g} < "
          f"{J.CLEAN_FRAC:g},\n    sigma_w (forceCoeffs1, PSD at St 10-25) < {J.CLEAN_SW:g}; the same for the source over "
          "its last 10 c/U (140-150 c/U, before the restart); range of the restart's 1-c/U block medians")
    print(f"{'run':22s} {'c/U':>9s} {'p res med':>9s} {'>0.1':>6s} {'sigma_w':>9s} {'outer2/1':>8s} {'jump':>5s} "
          f"{'blocks med':>17s} {'test':>10s}")
    V2 = {}
    for key in ("(a) a270", "(b) a180", "(c) a270 t0.025"):
        sk = [r[2] for r in RUNS if r[0] == key][0]
        for lab, q, c, lg in ((key, SOL[key]["clean"], C[key], L[key]), (f"  source {sk}", SS[sk]["clean"], SC[sk], None)):
            blk = ""
            if lg is not None:
                kb = np.floor(lg["t"] / c["tc"] + 1e-9).astype(int)
                meds = [np.median(lg["p_init"][kb == k, 0]) for k in np.unique(kb) if (kb == k).sum() > 100]
                blk = f"{min(meds):.1e}-{max(meds):.1e}"
            tend = (c["P"]["nConv"] if "restart" in c["P"] else c["R"]["t_end_conv"])
            print(f"{lab:22s} {tend - J.CLEAN_CU:4.0f}-{tend:<4.0f} {q['med']:9.2e} {q['frac']:6.3f} {q['sw']:9.2e} "
                  f"{q['outer2']:8.2f} {q['jump']:5.2f} {blk:>17s} {'clean' if q['clean'] else 'not clean':>10s}")
        V2[key] = SOL[key]["clean"]
    for k, exp in (("T270 t0", False), ("S180 Co0.625", False), ("T270 t0.025", True)):
        checks.append((f"source {k}: the clean test over its last 10 c/U gives T8's state", SS[k]["clean"]["clean"],
                       SS[k]["clean"]["clean"] == exp))

    # ---------------------------------------------------------------------------------------- V3
    print("\nV3. (a) and (b) against (0), from the same 150-c/U fields (measured): the noise 'dies within a few steps of "
          "the switch (the coefficient drives it) or only with a change of flow state over c/U' (README).\n    The steps "
          "differ (V0, first step), so the records separate step by step without the switch too (V1): compared by statistics")
    for k0, k1 in (("(0) a270", "(a) a270"), ("(0) a180", "(b) a180")):
        x0, x1, l0, l1_ = E[k0]["cd"], E[k1]["cd"], L[k0], L[k1]
        n = x0.size
        d = np.abs(x1[:n] - x0[:n])
        print(f"  {k1} - {k0}: |Cd difference| after 1, 10, 50, 100 steps {d[0]:.4f} {d[9]:.4f} {d[49]:.4f} {d[99]:.4f} "
              f"((0) r.m.s. {x0.std():.4f})")
        for lo, hi in ((0, 10), (10, 100), (100, 1000), (1000, n)):
            print(f"    steps {lo + 1:4d}-{hi:<5d}: r.m.s. step change of Cd {np.diff(x0[lo:hi]).std():.4f} (0), "
                  f"{np.diff(x1[lo:hi]).std():.4f} switch; first-solve residual median {np.median(l0['p_init'][lo:hi, 0]):.3f}"
                  f" (0), {np.median(l1_['p_init'][lo:hi, 0]):.3f} switch")
        r = l1_["p_init"][:20, 0]
        c1, e1 = C[k1], E[k1]
        tt = e1["t"] / c1["tc"]
        m = tt >= tt[-1] - J.CLEAN_CU
        sh1, sh0 = shares(e1["cd"][m], e1["fs"]), shares(x0, E[k0]["fs"])
        f0, s0 = J.psd(x0, E[k0]["fs"])
        f1, s1 = J.psd(e1["cd"][m], e1["fs"])
        print(f"    switch run: first-solve residual at step 1 {r[0]:.3f}, over steps 1-20 {r.min():.3f}-{r.max():.3f} (lowest "
              f"at step {int(np.argmin(r)) + 1}); last 10 c/U every-step Cd r.m.s. {e1['cd'][m].std():.4f}, lag-1 "
              f"{J.jump_lag(e1['cd'][m])[1]:+.3f}, r.m.s. step change / r.m.s. {np.diff(e1['cd'][m]).std() / e1['cd'][m].std():.2f}")
        print(f"      variance share (periodogram) St 25-100 / 100-800 / above 800: {100 * sh1['25-100']:.1f} / "
              f"{100 * sh1['100-800']:.1f} / {100 * sh1['800-nyq']:.1f} % ((0): {100 * sh0['25-100']:.1f} / "
              f"{100 * sh0['100-800']:.1f} / {100 * sh0['800-nyq']:.1f} %), St 28-40 {100 * sh1['28-40']:.1f} % ((0) "
              f"{100 * sh0['28-40']:.1f} %);\n      mean PSD (Welch) at St 28-40 {s1[(f1 >= 28) & (f1 <= 40)].mean():.1e} ((0) "
              f"{s0[(f0 >= 28) & (f0 <= 40)].mean():.1e}), St 100-400 {s1[(f1 > 100) & (f1 <= 400)].mean():.1e} ((0) "
              f"{s0[(f0 > 100) & (f0 <= 400)].mean():.1e})")
    print("  noise level against the source's own record (0.02-c/U samples; 10-c/U windows (a, a + 10]): r.m.s. above "
          "St 2 and sigma_w")
    for k1, sk in (("(a) a270", "T270 t0"), ("(b) a180", "S180 Co0.625")):
        r1, c1 = REC[k1], C[k1]
        rr, sw1 = windows(r1["t_all"], r1["cd_all"], c1["tc"], 150, 170, 10)
        rs_, sws = windows(SR[sk]["t"], SR[sk]["cd"], SC[sk]["tc"], 50, 150, 10)
        print(f"    {k1}, 150-160 and 160-170 c/U: r.m.s. {rr[0]:.4f} {rr[1]:.4f}, sigma_w {sw1[0]:.4f} {sw1[1]:.4f}; source "
              f"{sk}, its {rs_.size} windows over 50-150 c/U: r.m.s. {rs_.min():.4f}-{rs_.max():.4f} (median "
              f"{np.median(rs_):.4f}), sigma_w {sws.min():.4f}-{sws.max():.4f};\n      ratio of the medians of the r.m.s. "
              f"{np.median(rr) / np.median(rs_):.2f}")
    rb, cb, eb = REC["(b) a180"], C["(b) a180"], E["(b) a180"]
    mb = rb["t_all"] / cb["tc"] >= 150 + SKIP_CU
    me = eb["t"] / cb["tc"] >= 150 + SKIP_CU
    fsb = cb["tc"] / float(np.median(np.diff(rb["t_all"])))
    print(f"  St 14-16 hump of the alpha-180 drag samples (mean PSD at St 14-16 over the St 2-25 median, Welch 512 samples): "
          f"(b) over 151-170 c/U {hump(rb['cd_all'][mb], fsb):.1f}; source over 50-150 c/U "
          f"{hump(SR['S180 Co0.625']['cd'], SR['S180 Co0.625']['fs']):.1f}")
    st_cl = strouhal_lp(rb["t_all"][mb], rb["cl_all"][mb], cb)
    st_cd = strouhal_lp(eb["t"][me], eb["cd"][me], cb)
    st_cle = strouhal_lp(eb["t"][me], eb["cl"][me], cb)
    st_cds = strouhal_lp(rb["t_all"][mb], rb["cd_all"][mb], cb)
    sts = strouhal_lp(SR["S180 Co0.625"]["t"], SR["S180 Co0.625"]["cl"], SC["S180 Co0.625"])
    print(f"  (b) shedding over 151-170 c/U (section_summary.strouhal below St 2): lift samples St {st_cl:.3f}, every-step "
          f"lift St {st_cle:.3f}, every-step drag St {st_cd:.3f} (drag samples: {st_cds:.2f}, aliased noise); source over "
          f"50-150 c/U, lift samples St {sts:.3f}\n    (results.json {SC['S180 Co0.625']['R']['St']:.3f}); mean Cl "
          f"{rb['cl_all'][mb].mean():+.4f} (source {SR['S180 Co0.625']['cl'].mean():+.4f})")

    # ---------------------------------------------------------------------------------------- V4
    print(f"\nV4. Mean drag (calculated): each restart from {SKIP_CU:g} c/U after its start to its end, over 151-160 c/U and "
          "over its last 10 c/U (every step, weighted by its step, as fieldAverage); against the noisy means of the\n"
          "    sources' records (0.02-c/U samples, as T5: batch SE of 10 batches, 10-c/U block means) and the README's "
          "rounded values; the control (c) against its source")
    noisy_rec = {"alpha 270, 50-150 c/U": SR["T270 t0"], "alpha 270, 150-450 c/U": crec,
                 "alpha 180, 50-150 c/U": SR["S180 Co0.625"]}
    noisy, blocks = {}, {}
    for k, r in noisy_rec.items():
        noisy[k] = float(r["cd"].mean())
        blocks[k] = [float(r["cd"][j:j + 500].mean()) for j in range(0, r["cd"].size - 499, 500)]
        print(f"  noisy mean {k}: {noisy[k]:.4f} +- {J.batch_se(r['cd']):.4f} (README {QUOTED[k]}); 10-c/U block means "
              f"{min(blocks[k]):.4f}-{max(blocks[k]):.4f}")
        checks.append((f"noisy mean {k} rounds to the README's {QUOTED[k]}", round(noisy[k], 4), round(noisy[k], 3) == QUOTED[k]))
    M = {}
    for key in ("(a) a270", "(b) a180", "(c) a270 t0.025"):
        c, e, lg = C[key], E[key], L[key]
        tt = e["t"] / c["tc"]
        dt = lg["dt"]
        w = tt >= 150 + SKIP_CU
        w1 = w & (tt <= 160 + 1e-9)
        w10 = tt >= tt[-1] - J.CLEAN_CU
        mw, m1, m10, mall = (tmean(e["cd"], dt, w), tmean(e["cd"], dt, w1), tmean(e["cd"], dt, w10),
                             tmean(e["cd"], dt, np.ones_like(w)))
        M[key] = dict(win=mw, first=m1, last10=m10, all=mall)
        refs = ([k for k in noisy if k.startswith("alpha 270")] if "a270" in key and "t0.025" not in key
                else ["alpha 180, 50-150 c/U"] if "a180" in key else [])
        line = (f"  {key:16s} {150 + SKIP_CU:.0f}-{tt[-1]:.0f} c/U {mw:.5f}; " + (f"151-160 c/U {m1:.5f}; " if tt[-1] > 165
                                                                                 else "") +
                f"last 10 c/U {m10:.5f}; whole restart {mall:.5f}" +
                ("" if V2[key]["clean"] else "  (not clean: the README compares only clean runs' means)"))
        for k in refs:
            dd = 100 * (mw / noisy[k] - 1)
            below = sum(m_ < min(blocks[k]) for m_ in (m1, m10))
            above = sum(m_ > max(blocks[k]) for m_ in (m1, m10))
            line += (f"\n      against {k} {noisy[k]:.4f}: {dd:+.2f} % ({'within' if abs(dd) <= 100 * MEAN_TOL else 'outside'}"
                     f" 2 %); of its 151-160 and last-10 means, {below} below and {above} above the source's 10-c/U "
                     "block-mean range")
        print(line)
    # the control's own shift: (c) against its source (clean throughout) over the source's window, and that window's
    # 10-c/U block means (the source carries a slow St-0.06 oscillation, so a 10-c/U mean moves by itself)
    rs = SR["T270 t0.025"]
    ms = rs["cd"].mean()
    tts = rs["t"] / SC["T270 t0.025"]["tc"]
    blk10 = [rs["cd"][(tts >= a) & (tts < a + 10)].mean() for a in range(50, 150, 10)]
    pkS = S.strouhal(rs["t"], rs["cd"], SC["T270 t0.025"]["P"]["cRef"], SC["T270 t0.025"]["P"]["Uinf"])
    shift = 100 * (M["(c) a270 t0.025"]["win"] / ms - 1)
    print(f"  control (c): source mean over 50-150 c/U {ms:.5f} (results.json {SC['T270 t0.025']['R']['Cd_mean']:.5f}); "
          f"10-c/U block means {min(blk10):.5f}-{max(blk10):.5f} ({100 * (min(blk10) / ms - 1):+.2f} to "
          f"{100 * (max(blk10) / ms - 1):+.2f} %), drag St {pkS[0]:.3f}\n"
          f"    (c) over 151-160 c/U {M['(c) a270 t0.025']['win']:.5f}: shift {shift:+.2f} %; over 150-160 c/U "
          f"{M['(c) a270 t0.025']['all']:.5f}: {100 * (M['(c) a270 t0.025']['all'] / ms - 1):+.2f} %; Cd at the first "
          f"step {E['(c) a270 t0.025']['cd'][0]:.6f} against the source's last sample {SR['T270 t0.025']['cd_all'][-1]:.6f} "
          f"({100 * (E['(c) a270 t0.025']['cd'][0] / SR['T270 t0.025']['cd_all'][-1] - 1):+.3f} %)")
    checks.append(("control shift lies within the source's own 10-c/U block-mean range", round(shift, 3),
                   min(blk10) <= M["(c) a270 t0.025"]["win"] <= max(blk10)))
    lc = L["(c) a270 t0.025"]
    tcu = lc["t"] / C["(c) a270 t0.025"]["tc"]
    print("    the switch transient in (c): first-solve residual at steps 1, 2, 10, 100: " +
          " ".join(f"{lc['p_init'][k, 0]:.1e}" for k in (0, 1, 9, 99)) +
          f"; median over 150-151 c/U {np.median(lc['p_init'][tcu < 151, 0]):.1e}, over 151-160 c/U "
          f"{np.median(lc['p_init'][tcu >= 151, 0]):.1e}")

    # ---------------------------------------------------------------------------------------- verdicts
    print("\nVerdicts (README, Recommendation):")
    for key in ("(0) a270", "(0) a180"):
        v = V0[key]
        print(f"  {key}: {v['verdict']}: lag-1 {v['l1']:.3f} (numerical needs < {L1_NUM}, aliased >= {L1_SMOOTH}), "
              f"flatness {v['flat']:.3f} (flat: about 1), {100 * v['above25']:.1f} % of the variance and "
              f"{100 * v['jump_hi']:.1f} % of the sample-to-sample change above St 25")
    for key in ("(a) a270", "(b) a180", "(c) a270 t0.025"):
        q = V2[key]
        if not q["clean"]:
            out = ("not clean -> README: 'the coefficient is a symptom'; next lever: converge each step (PIMPLE "
                   "residualControl on p, nOuterCorrectors about 20, relaxation p 0.3 / U 0.7); finer tip-corner cells "
                   "the alternative")
        elif key.startswith("(c)"):
            out = (f"clean (the control): its mean moves by {shift:+.2f} % (source's own 10-c/U range "
                   f"{100 * (min(blk10) / ms - 1):+.2f} to {100 * (max(blk10) / ms - 1):+.2f} %)")
        else:
            out = "clean -> compare the mean (V4)"
        print(f"  {key}: median {q['med']:.3g}, > 0.1 {100 * q['frac']:.0f} %, sigma_w {q['sw']:.3g}: {out}")
    n_clean = sum(V2[k]["clean"] for k in ("(a) a270", "(b) a180"))
    print(f"  clean among (a), (b): {n_clean}; the README's mean comparison (within 2 % of the noisy mean and within the "
          "control's shift) applies to clean runs only")
    out = []
    for key in ("(a) a270", "(b) a180"):
        h = WALL[key] / 3600 * NEXT_CU / (C[key]["P"]["nConv"] - 150.0)
        nr = C[key]["P"]["nProcs"]
        out.append(f"as {key[:3]} {COST[0] * h:.0f}-{COST[1] * h:.0f} h on {nr} ranks "
                   f"({COST[0] * h * nr:.0f}-{COST[1] * h * nr:.0f} core-hours)")
    print(f"  next step, {NEXT_CU:g} c/U with each step converged, at {COST[0]}-{COST[1]} times the cost per step of (a) "
          f"and (b) (inferred): " + "; ".join(out))

    print()
    for name, val, ok in checks:
        if not ok:
            print(f"CHECK FAILED: {name}: {val}")
    print(f"{sum(ok for _, _, ok in checks)} of {len(checks)} checks pass")
    if not all(ok for _, _, ok in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
