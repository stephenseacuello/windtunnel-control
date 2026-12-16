#!/usr/bin/env python3
"""Why some drag records jump between samples (analysis of 16 Dec 2026; README.md next to src/).

    nice -n 10 python3 cfd/analysis/2026-12-16/src/jump_diagnosis.py [--cache DIR] [--all]

A record 'jumps' when its drag changes between successive samples (0.02 c/U apart) by about its own r.m.s.
(record_health() in cfd/analysis/2026-12-06/src/b2_effects.py: jump ratio about 0.95 and lag-1 about 0 for
white noise). This script tests whether the jumps are numerical or physical and whether the time means hold.

Reads (read only; run folders are local and git-ignored):
  cfd/section2d/runs/<case>/ and cfd/stage2/runs/<case>/: case.json, results.json, mesh_info.json,
      log.pimpleFoam, postProcessing/{forceCoeffs1,forces1,probes1}, constant/polyMesh and the last time
      folder (U, U_0, phi, phi_0, pMean, pPrime2Mean, wallShearStressMean)
  cfd/analysis/2026-12-06/out/b2_timestep.csv, b2_tex_levels.csv (checks)
  cfd/analysis/2026-12-06/src/b2_effects.py (record_health), cfd/post/section_summary.py (read_table)
Writes nothing. Prints tables T1-T8 and the checks; exits non-zero if a check fails. --cache DIR keeps the
parsed solver logs (.npz) for reruns: the first run scans 12 GB of logs (about 3 min). --all lists every
screened run in T6, not only those with the solver signature. T8 applies the README's proposed 'clean' test
(for the restarts) to the last 10 c/U of each case.

Windows: each record's averaging window [t_end - nAvg, t_end] (100 c/U; 50 for _N80A50 runs) and, for the
alpha-270 continuation, its 300 added c/U (150-450 c/U), as b2_effects.py takes them.
"""
import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from scipy.signal import welch
from scipy.spatial import cKDTree

sys.dont_write_bytecode = True       # write nothing, also no __pycache__ next to the imported modules
SRC = Path(__file__).resolve().parent
REPO = SRC.parents[3]
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(REPO / "cfd" / "post"))
sys.path.insert(0, str(REPO / "cfd" / "analysis" / "2026-12-06" / "src"))
import foambin as F                    # noqa: E402
from logscan import scan               # noqa: E402
import section_summary as S            # noqa: E402  restart-joining reader of postProcessing tables
import b2_effects as B2                # noqa: E402  record_health, the measure the report uses

SEC, ST2 = "cfd/section2d/runs/", "cfd/stage2/runs/"
CASES = [   # key, folder, role
    ("S180 Co2.5", SEC + "a180.0_U23.0_SST_medium_Tu1.0_Co2.5n2", "section a180: shedding, Oct corner spikes"),
    ("S180 Co1.25", SEC + "a180.0_U23.0_SST_medium_Tu1.0_Co1.25n2", "section a180: state at 7-13 c/U, then steady"),
    ("S180 Co0.625", SEC + "a180.0_U23.0_SST_medium_Tu1.0_Co0.625n2", "section a180: jumps"),
    ("S180 Co0.3125", SEC + "a180.0_U23.0_SST_medium_Tu1.0_Co0.3125n2", "section a180: jumps"),
    ("S90 Co0.3125", SEC + "a090.0_U23.0_SST_medium_Tu1.0_Co0.3125n2", "section a90, same step: healthy"),
    ("T270 t0", ST2 + "a270.0_U23.0_SST_tex0.000_s1_n10_Tu1.0_Co2.5n2", "20 um wall a270, smooth: jumps"),
    ("T270 t0 cont", ST2 + "_cont_a270_tex0_n10", "the same, 150-450 c/U: jumps"),
    ("T270 t0.025", ST2 + "a270.0_U23.0_SST_tex0.025_s1_n10_Tu1.0_Co2.5n2",
     "20 um wall a270, t 0.025: state at 11-12 c/U, then steady"),
    ("T90 t0", ST2 + "a090.0_U23.0_SST_tex0.000_s1_n10_Tu1.0_Co2.5n2", "20 um wall a90, smooth: healthy"),
    ("T180 t0", ST2 + "a180.0_U23.0_SST_tex0.000_s1_n10_Tu1.0_Co2.5n2", "20 um wall a180, smooth: jumps to 69 c/U"),
]
NOISY = ("S180 Co0.625", "S180 Co0.3125", "T270 t0", "T270 t0 cont")
LEFT = ("S180 Co1.25", "T270 t0.025", "T180 t0")          # runs that entered the state and left it for good
R_HIGH = 0.1     # 'high' normalised initial residual of a step's first pressure solve (healthy windows: < 0.01)
# README's proposed 'clean' test for the restarts, over the last CLEAN_CU c/U: median first-solve residual,
# share of steps above R_HIGH, white-noise floor sigma_w of the drag
CLEAN_CU, CLEAN_MED, CLEAN_FRAC, CLEAN_SW = 10.0, 0.01, 0.05, 0.002
CLEAN_EXPECT = {"S180 Co2.5": False, "S180 Co1.25": True, "S180 Co0.625": False, "S180 Co0.3125": False,
                "S90 Co0.3125": True, "T270 t0": False, "T270 t0 cont": False, "T270 t0.025": True, "T90 t0": True,
                "T180 t0": True}                                 # the state each run ends in, from T2-T4


# ------------------------------------------------------------------------------------------------ helpers
def load(rel):
    d = REPO / rel
    P = json.loads((d / "case.json").read_text())
    R = json.loads((d / "results.json").read_text()) if (d / "results.json").exists() else {}
    cont = "restart" in P
    win = float(P["restart"]["added_conv"]) if cont else float(P["nAvg"])
    info = json.loads((d / "mesh_info.json").read_text()) if (d / "mesh_info.json").exists() else {}
    corners = {k: np.array(v) for k, v in info.get("frame", {}).get("corners_body_m", {}).items()}
    return dict(dir=d, P=P, R=R, tc=P["convTime"], win=win, cont=cont, q=0.5 * P["Uinf"] ** 2, info=info,
                corners=corners)


def window(t, c):
    return t >= max(t[0], t[-1] - c["win"] * c["tc"])


def jump_lag(x):
    d = x - x.mean()
    s = math.sqrt((d * d).mean())
    if s == 0:
        return 0.0, float("nan")
    return float(np.median(np.abs(np.diff(x))) / s), float((d[:-1] * d[1:]).sum() / (d * d).sum())


def psd(x, fs):
    n = min(1024, x.size)
    return welch(x - x.mean(), fs=fs, nperseg=n)


def sigma_white(x, fs):
    """White-noise floor: r.m.s. of a white signal with the record's mean PSD at St 10-25 (Nyquist 25)."""
    f, s = psd(x, fs)
    band = (f > 10) & (f <= fs / 2)
    return math.sqrt(s[band].mean() * fs / 2)


def hf_share(x, fs):
    f, s = psd(x, fs)
    return float(s[f > 5].sum() / s[f > 0].sum()) if s[f > 0].sum() > 0 else float("nan")


def flatness(x, fs):
    f, s = psd(x, fs)
    return float(s[(f > 15) & (f <= 25)].mean() / s[(f > 5) & (f <= 15)].mean())


def hf_peak(x, fs):
    """Largest PSD value at St 2-25 (Welch, 512-sample Hann segments): its St, its ratio to the band median
    (about 2 for white noise, >> 10 for a resolved mode) and the share of the St 2-25 variance within +-1.5 St of
    it above the median level."""
    f, s = welch(x - x.mean(), fs=fs, nperseg=min(512, x.size))
    band = (f > 2) & (f <= fs / 2)
    med = np.median(s[band])
    i = int(np.argmax(np.where(band, s, 0)))
    near = band & (np.abs(f - f[i]) <= 1.5)
    return float(f[i]), float(s[i] / med), float((s[near] - med).clip(0).sum() / s[band].sum())


def batch_se(x, nb=10):
    b = np.array([x[i * x.size // nb:(i + 1) * x.size // nb].mean() for i in range(nb)])
    return float(b.std(ddof=1) / math.sqrt(nb))


def nearest_corner(c, xy):
    k = min(c["corners"], key=lambda n: np.hypot(*(xy - c["corners"][n])))
    return k, float(np.hypot(*(xy - c["corners"][k])))


# ------------------------------------------------------------------------------------------------ records
def records(c):
    d = c["dir"]
    names, fc = S.read_table(d / "postProcessing" / "forceCoeffs1", "coefficient.dat")
    col = {n: i for i, n in enumerate(names)}
    _, fo = S.read_table(d / "postProcessing" / "forces1", "force.dat")
    _, pr = S.read_table(d / "postProcessing" / "probes1", "p")
    t = fc[:, 0]
    w = window(t, c)
    fs = c["tc"] / float(np.median(np.diff(t[w])))          # samples per c/U
    dd = np.array(c["P"]["dragDir"])
    qA = c["q"] * c["P"]["rhoInf"] * c["P"]["Aref"]
    wo = window(fo[:, 0], c)
    cdp = (fo[wo, 4] * dd[0] + fo[wo, 5] * dd[1]) / qA
    cdv = (fo[wo, 7] * dd[0] + fo[wo, 8] * dd[1]) / qA
    wp = window(pr[:, 0], c)
    loc = np.array(c["P"]["probeLocations"])[:, :2] / c["P"]["cRef"]
    return dict(t=t[w], cd=fc[w, col["Cd"]], cl=fc[w, col["Cl"]], cdp=cdp, cdv=cdv, fs=fs,
                probes=pr[wp, 1:], probe_loc=loc, n=int(w.sum()), t_all=t, cd_all=fc[:, col["Cd"]],
                cl_all=fc[:, col["Cl"]])


# ------------------------------------------------------------------------------------------------ solver log
def solver(c, L, rec):
    tc = c["tc"]
    t = L["t"]
    w = (t >= t[-1] - c["win"] * tc) & (L["n_p"] >= 4)        # steps with all their pressure solves logged
    npz = L["n_p"][w].astype(int)
    rows = np.nonzero(w)[0]
    per_corr = np.maximum(npz // 4, 1)    # solves per corrector (2 outer x 2 PISO): 1, or 2 with a non-orth. one
    first = L["p_init"][w, 0]
    lastc = L["p_init"][rows, npz - per_corr]
    outer2 = L["p_init"][rows, npz // 2]                     # first solve of the second outer iteration
    fin_it = L["p_it"][rows, npz - 1]
    # stage-2 cases (nNonOrthogonalCorrectors 1): each corrector's second, non-orthogonal solve against its first,
    # in the first and in the last corrector
    no_first = no_last = float("nan")
    if npz.min() >= 8:
        no_first = float(np.median(L["p_init"][rows, 1] / first))
        no_last = float(np.median(L["p_init"][rows, npz - 1] / lastc))
    dt = L["dt"][w] / tc
    dl = np.diff(np.log(L["dt"][w]))
    co = L["co_max"][w] / c["P"]["maxCo"]
    # continuity errors ('sum local' = dt x volume-weighted mean |div phi|): after the first and the last corrector
    ce = L["cont_local"][w]
    nce = np.sum(~np.isnan(ce), axis=1)
    okc = nce > 0
    cont_first = float(np.median(ce[okc, 0] / L["dt"][w][okc]))
    cont_last = float(np.median(ce[okc][np.arange(int(okc.sum())), nce[okc] - 1] / L["dt"][w][okc]))
    # steps between samples: the samples' times are step times printed in the log
    i = np.clip(np.searchsorted(t, rec["t"] - 1e-12), 0, t.size - 1)
    ok = np.abs(t[i] - rec["t"]) < 2e-10 + 1e-9 * rec["t"]
    gaps = np.diff(i[ok]) if ok.sum() > 1 else np.array([0])
    # parity: a two-step (odd-even) oscillation would split the high-pass drag of even- and odd-step samples
    k9 = np.ones(9) / 9
    hp = np.full(rec["cd"].size, np.nan)
    hp[4:-4] = rec["cd"][4:-4] - np.convolve(rec["cd"], k9, mode="valid")
    g = ok & ~np.isnan(hp)
    par = i % 2
    hps = float(np.nanstd(hp))
    parity = (float(np.nanmean(hp[g & (par == 0)]) - np.nanmean(hp[g & (par == 1)])) / hps if hps > 0
              else float("nan"))
    parity_se = 2.0 / math.sqrt(max(int(g.sum()), 1))       # SE of that difference for independent samples
    # onset / end of the high-residual state: 1-c/U medians of the first pressure solve over the whole run,
    # and of the final pressure solve's GAMG iterations
    kb = np.floor(t / tc).astype(int)
    nb = int(kb[-1])
    np_all = L["n_p"].astype(int)
    fin_all = np.where(np_all > 0, L["p_it"][np.arange(t.size), np.maximum(np_all - 1, 0)], -1)
    med, fin1 = np.full(nb, np.nan), np.full(nb, np.nan)
    for k in range(nb):
        mk = kb == k
        if mk.any():
            med[k] = np.median(L["p_init"][mk, 0])
            fin1[k] = np.median(fin_all[mk])
    hi = np.nonzero(med > R_HIGH)[0]
    # the README's proposed 'clean' test over the last CLEAN_CU c/U (and the earlier rule's two extra quantities)
    w10 = (t >= t[-1] - CLEAN_CU * tc) & (L["n_p"] >= 4)
    f10, n10 = L["p_init"][w10, 0], L["n_p"][w10].astype(int)
    r10 = rec["t_all"] >= rec["t_all"][-1] - CLEAN_CU * tc
    x10 = rec["cd_all"][r10]
    fs10 = tc / float(np.median(np.diff(rec["t_all"][r10])))
    clean = dict(med=float(np.median(f10)), frac=float(np.mean(f10 > R_HIGH)), sw=sigma_white(x10, fs10),
                 outer2=float(np.median(L["p_init"][np.nonzero(w10)[0], n10 // 2] / f10)), jump=jump_lag(x10)[0])
    clean["clean"] = clean["med"] < CLEAN_MED and clean["frac"] < CLEAN_FRAC and clean["sw"] < CLEAN_SW
    clean["earlier"] = clean["med"] < CLEAN_MED and clean["outer2"] < 0.8 and (clean["sw"] < CLEAN_SW or
                                                                              clean["jump"] < 0.5)
    return dict(first_med=float(np.median(first)), frac_hi=float(np.mean(first > R_HIGH)),
                no_first=no_first, no_last=no_last, clean=clean,
                contraction=float(np.median(lastc / first)), outer2=float(np.median(outer2 / first)),
                n_hi=int(hi.size), fin_it=float(np.median(fin_it)),
                dt_med=float(np.median(dt)), dlogdt=float(dl.std()), co_p1=float(np.percentile(co, 1)),
                co_p99=float(np.percentile(co, 99)), gap_min=int(gaps.min()), gap_max=int(gaps.max()),
                matched=int(ok.sum()), onset=(int(hi[0]) if hi.size else None),
                end=(int(hi[-1]) + 1 if hi.size else None), n_steps=int(t.size), med1=med,
                parity=parity, parity_se=parity_se, fin1=fin1, cont_first=cont_first, cont_last=cont_last,
                omega_bounded=int(L["omega_bounded"][w].sum()), k_bound_share=float(np.mean(~np.isnan(L["k_max"][w]))))


# ------------------------------------------------------------------------------------------------ fields
def fields(c, L):
    d = c["dir"]
    tname = sorted((p.name for p in d.iterdir() if p.is_dir() and re.fullmatch(r"[\d.eE+-]+", p.name)
                    and p.name != "0"), key=float)[-1]
    m = F.mesh(d)
    g = F.geometry(m)
    walls = [p for p in ("blade", "bladeEnds") if p in m["patches"]]
    nin = m["neighbour"].size
    o, n = m["owner"][:nin], m["neighbour"]
    C, Cf, Sf = g["C"], g["Cf"][:nin], g["Sf"][:nin]
    dt = float(L["dt"][-1])
    U, U0 = F.internal(d, tname, "U"), F.internal(d, tname, "U_0")
    phi, phi0 = F.internal(d, tname, "phi"), F.internal(d, tname, "phi_0")
    # wall faces: centres, area vectors, mean pressure, pressure variance, mean wall shear stress
    wf = [(m["patches"][p][0], m["patches"][p][1], p) for p in walls]
    wCf = np.vstack([g["Cf"][s:s + k] for s, k, _ in wf])
    wSf = np.vstack([g["Sf"][s:s + k] for s, k, _ in wf])
    pm = np.concatenate([F.patch_values(d, tname, "pMean", p) for _, _, p in wf])
    pv = np.concatenate([F.patch_values(d, tname, "pPrime2Mean", p) for _, _, p in wf])
    tau = np.vstack([F.patch_values(d, tname, "wallShearStressMean", p) for _, _, p in wf])
    tree = cKDTree(wCf[:, :2])
    dwall, _ = tree.query(C[:, :2])
    # step-to-step velocity change over the last step
    a = np.linalg.norm(U - U0, axis=1) / dt
    near, far = dwall < 1.3e-3, dwall > 6e-3
    imax = int(np.argmax(a))
    kc, dc = nearest_corner(c, C[imax, :2])
    # that cell's smallest extent: twice the distance from its centre to each side face (not the front and back
    # faces of the one-cell-deep mesh), the least of them
    fc = np.concatenate([np.nonzero(m["owner"] == imax)[0], np.nonzero(n == imax)[0]])
    nh = g["Sf"][fc] / np.linalg.norm(g["Sf"][fc], axis=1)[:, None]
    side = np.abs(nh[:, 2]) < 0.5
    h_imax = float((2 * np.abs(np.einsum("ij,ij->i", nh[side], g["Cf"][fc][side] - C[imax]))).min())
    # every-step time mean of the drag from the fieldAverage fields (window = the record's window)
    dd = np.array(c["P"]["dragDir"])
    Fp = (pm[:, None] * wSf).sum(0)
    Fv = (-tau * np.linalg.norm(wSf, axis=1)[:, None]).sum(0)
    qA = c["q"] * c["P"]["Aref"]
    rms = np.sqrt(np.maximum(pv, 0)) / c["q"]
    js = int(np.argmax(rms))
    ks, ds = nearest_corner(c, wCf[js, :2])
    # ddtCorr coupling coefficient (v2606 ddtScheme.C): standard 1 - min(|phi - Sf.U_f| / |phi|, 1), and the
    # Courant-normalised alternative (fvcDdtPhiCoeffExperimental: 1 - min(|phi - Sf.U_f| dt deltaCoeff / |Sf|, 1))
    magSf = np.linalg.norm(Sf, axis=1)
    wl = np.abs(np.einsum("ij,ij->i", Sf, C[n] - Cf))
    wl = wl / (np.abs(np.einsum("ij,ij->i", Sf, Cf - C[o])) + wl)
    def flux(X):
        return np.einsum("ij,ij->i", wl[:, None] * X[o] + (1 - wl[:, None]) * X[n], Sf)
    dcoef = 1.0 / np.linalg.norm(C[n] - C[o], axis=1)       # mesh.deltaCoeffs(): 1 / |C_N - C_P|
    D0, D1 = np.abs(phi0 - flux(U0)), np.abs(phi - flux(U))
    cs0 = 1 - np.minimum(D0 / (np.abs(phi0) + 1e-300), 1)
    cs1 = 1 - np.minimum(D1 / (np.abs(phi) + 1e-300), 1)
    ce0 = 1 - np.minimum(D0 * dt * dcoef / magSf, 1)
    ce1 = 1 - np.minimum(D1 * dt * dcoef / magSf, 1)
    fdw, _ = tree.query(Cf[:, :2])
    flick = np.abs(cs1 - cs0) > 0.5
    # mesh check: cell volumes against the polygonal far field minus the section
    nfar = m["patches"]["farfield"][1]
    rfar = c["info"]["r_farfield_m"]
    vol_ref = (0.5 * nfar * rfar ** 2 * math.sin(2 * math.pi / nfar) - c["info"]["frame"]["area_m2"]) * \
        c["P"]["dz"]
    return dict(time=tname, dt=dt, a_near_p99=float(np.percentile(a[near], 99)), a_near_max=float(a[near].max()),
                a_far_p99=float(np.percentile(a[far], 99)), a_far_max=float(a[far].max()), a_max=float(a[imax]),
                a_max_wall_mm=1e3 * float(dwall[imax]), a_max_corner=kc, a_max_corner_mm=1e3 * dc,
                a_max_U=float(np.linalg.norm(U[imax])), a_max_h=h_imax,
                cd_every=float((Fp + Fv) @ dd / qA), cdp_every=float(Fp @ dd / qA), cdv_every=float(Fv @ dd / qA),
                prms_med=float(np.median(rms)), prms_max=float(rms[js]), prms_corner=ks, prms_corner_mm=1e3 * ds,
                flicker=int(flick.sum()), flicker_near=int((flick & (fdw < 1.3e-3)).sum()),
                cexp_min=float(ce0.min()), cexp_dmax=float(np.abs(ce1 - ce0).max()), vol=float(g["V"].sum()),
                vol_ref=vol_ref)


# ------------------------------------------------------------------------------------------------ screen
def sample_log(path, frac0, nchunk=40, size=1 << 18):
    """First-pressure-solve initial residuals of the steps in nchunk 256-kB pieces of the log after frac0."""
    st = path.stat().st_size
    out = []
    with open(path, "rb") as fh:
        for k in range(nchunk):
            off = int(st * (frac0 + (1 - frac0) * (k + 0.5) / nchunk))
            fh.seek(max(0, off - size // 2))
            for blk in fh.read(size).split(b"\nTime = ")[1:-1]:
                mm = re.search(rb"Solving for p, Initial residual = ([\d.eE+-]+)", blk)
                if mm:
                    out.append(float(mm.group(1)))
    return np.array(out)


def screen():
    rows = []
    for stage in ("section2d", "stage2"):
        for d in sorted((REPO / "cfd" / stage / "runs").iterdir()):
            if d.name.startswith("_") and d.name != "_cont_a270_tex0_n10":
                continue
            if not (d / "case.json").exists() or not (d / "postProcessing" / "forceCoeffs1").exists():
                continue
            P = json.loads((d / "case.json").read_text())
            if P.get("model") != "SST" or abs(P.get("Uinf", 0) - 23.0) > 1e-9:
                continue
            c = dict(tc=P["convTime"], win=float(P["restart"]["added_conv"]) if "restart" in P else float(P["nAvg"]))
            _, fc = S.read_table(d / "postProcessing" / "forceCoeffs1", "coefficient.dat")
            if fc.shape[0] < 200:
                continue
            t = fc[:, 0]
            tend = t[-1] / c["tc"]
            need = float(P.get("nConv", 150))
            if tend < need - 0.5:
                continue                                       # unfinished
            w = window(t, c)
            x = fc[w, 1]
            fs = c["tc"] / float(np.median(np.diff(t[w])))
            jr, _ = jump_lag(x)
            lg = d / "log.pimpleFoam"
            r = sample_log(lg, max(0.0, 1 - 0.9 * c["win"] / tend)) if lg.exists() else np.array([])
            rows.append(dict(stage=stage, name=d.name, maxCo=P["maxCo"], cd=float(x.mean()), cd_std=float(x.std()),
                             jump=jr, sw=sigma_white(x, fs), res=float(np.median(r)) if r.size else float("nan"),
                             frac=float(np.mean(r > R_HIGH)) if r.size else float("nan"), nres=int(r.size)))
    return rows


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", help="directory for parsed solver logs (.npz); none: parse every run")
    ap.add_argument("--all", action="store_true", help="list every screened run in T6")
    args = ap.parse_args()

    missing = [rel for _, rel, _ in CASES if not (REPO / rel / "log.pimpleFoam").exists()]
    if missing:
        raise SystemExit("run folders not on this machine (git-ignored): " + ", ".join(missing))
    C, REC, SOL, FLD = {}, {}, {}, {}
    for key, rel, _ in CASES:
        c = load(rel)
        C[key] = c
        REC[key] = records(c)
        L = scan(c["dir"] / "log.pimpleFoam", args.cache)
        SOL[key] = solver(c, L, REC[key])
        FLD[key] = fields(c, L)
        print(f"  read {key:14s} {SOL[key]['n_steps']:8d} steps, last time {FLD[key]['time']}", file=sys.stderr)
    checks = []

    print("T1. Sampling and time step over each record's window (measured): steps between samples, sample spacing, "
          "r.m.s. step-to-step change of ln dt, Co_max/maxCo (1st-99th percentile),\n    even-step minus odd-step "
          "mean of the high-pass drag / its r.m.s. (with 1 SE), s/step (results.json; ranks)")
    print(f"{'case':14s} {'maxCo':>6s} {'dt c/U':>9s} {'steps/sample':>12s} {'sample dt c/U':>15s} "
          f"{'sd dln(dt)':>10s} {'Co/maxCo':>12s} {'parity (SE)':>14s} {'s/step':>12s}  role")
    for key, _, role in CASES:
        c, r, s = C[key], REC[key], SOL[key]
        sp = np.diff(r["t"]) / c["tc"]
        sps = c["R"].get("s_per_step")
        sps = f"{sps:.4f} ({c['P']['nProcs']})" if sps else "-"
        print(f"{key:14s} {c['P']['maxCo']:6.4g} {s['dt_med']:9.2e} {s['gap_min']:5d}-{s['gap_max']:<6d} "
              f"{sp.min():7.4f}-{sp.max():.4f} {s['dlogdt']:10.1e} {s['co_p1']:5.3f}-{s['co_p99']:.3f} "
              f"{s['parity']:+7.3f} ({s['parity_se']:.3f}) {sps:>12s}  {role}")

    print("\nT2. Drag record (measured): jump ratio and lag-1 (record_health), white-noise floor sigma_w (PSD at St "
          "10-25), variance share above St 5, PSD St15-25 / St5-15, largest PSD peak at St 2-25 (St, x band median,\n"
          "    share of the St 2-25 variance); pressure and viscous drag (forces1); probe high-pass r.m.s. / q "
          "(deviation from a 9-sample mean) at 1 c behind the section and 2 c upstream")
    print(f"{'case':14s} {'Cd':>7s} {'Cd rms':>7s} {'jump':>5s} {'lag1':>6s} {'sigma_w':>8s} {'HF>St5':>6s} "
          f"{'flat':>5s} {'peak St, x, share':>18s} | {'Cd_p jump/lag1':>14s} {'Cd_v jump/lag1':>14s} | "
          f"{'p 1c':>8s} {'p up 2c':>8s}")
    k9 = np.ones(9) / 9
    for key, _, _ in CASES:
        c, r = C[key], REC[key]
        jr, l1 = jump_lag(r["cd"])
        jp, lp = jump_lag(r["cdp"])
        jv, lv = jump_lag(r["cdv"])
        hp = [float(np.std(x[4:-4] - np.convolve(x, k9, mode="valid"))) / c["q"] for x in r["probes"].T]
        i_up = int(np.argmax(r["probe_loc"] @ np.array([math.cos(math.radians(c["P"]["alphaDeg"])),
                                                          math.sin(math.radians(c["P"]["alphaDeg"]))]) * -1))
        i_1c = 0
        pk = hf_peak(r["cd"], r["fs"])
        print(f"{key:14s} {r['cd'].mean():7.4f} {r['cd'].std():7.4f} {jr:5.2f} {l1:+6.2f} {sigma_white(r['cd'], r['fs']):8.5f} "
              f"{hf_share(r['cd'], r['fs']):6.3f} {flatness(r['cd'], r['fs']):5.2f} {pk[0]:5.1f} {pk[1]:6.1f} {pk[2]:5.2f} | "
              f"{jp:6.2f}/{lp:+6.2f} {jv:6.2f}/{lv:+6.2f} | {hp[i_1c]:8.1e} {hp[i_up]:8.1e}")
    print("    probe high-pass r.m.s. / q against distance (probes 0-8 at 1, 2, 4 c behind on the wake axis and "
          "+-0.5 c, probe 9 at 2 c upstream); lowest lag-1 of the nine wake probes:")
    for key in ("S180 Co0.625", "S180 Co0.3125", "T270 t0 cont", "T90 t0"):
        c, r = C[key], REC[key]
        hp = [float(np.std(x[4:-4] - np.convolve(x, k9, mode="valid"))) / c["q"] for x in r["probes"].T]
        l1w = min(jump_lag(x)[1] for x in r["probes"].T[:9])
        print(f"      {key:14s} " + " ".join(f"{v:.1e}" for v in hp) + f"   wake lag-1 >= {l1w:.3f}")
    print("    largest peak at St 2-25 in lift and in the probes 1 c behind and 2 c upstream (St, x band median, "
          "share):")
    for key in NOISY:
        c, r = C[key], REC[key]
        i_up = int(np.argmax(-(r["probe_loc"] @ np.array([math.cos(math.radians(c["P"]["alphaDeg"])),
                                                          math.sin(math.radians(c["P"]["alphaDeg"]))]))))
        out = []
        for name, x in (("Cl", r["cl"]), ("p 1c", r["probes"][:, 0]), ("p up", r["probes"][:, i_up])):
            pk = hf_peak(x, r["fs"])
            out.append(f"{name} St {pk[0]:4.1f} x{pk[1]:5.1f} {pk[2]:.2f}")
        print(f"      {key:14s} " + "; ".join(out))
    print("    the peak measure on white noise of the noisy records' lengths (50 realisations, seed 0): x band median "
          "and share, median (95th percentile)")
    rng = np.random.default_rng(0)
    for n in sorted({REC[k]["cd"].size for k in NOISY}):
        v = np.array([hf_peak(rng.standard_normal(n), 50.0) for _ in range(50)])
        print(f"      {n:6d} samples: x {np.median(v[:, 1]):.2f} ({np.percentile(v[:, 1], 95):.2f}), share "
              f"{np.median(v[:, 2]):.3f} ({np.percentile(v[:, 2], 95):.3f})")

    print(f"\nT3. Solver log over each window (measured): the step's first pressure solve, normalised initial "
          f"residual (median, share > {R_HIGH}); initial residual of the second outer iteration's first solve and of "
          "the last corrector's first solve,\n    each over the step's first (medians); final-solve GAMG iterations; "
          "1-c/U blocks of the whole run with median > 0.1 (first-last, count)")
    print("    continuity error per unit time (volume-weighted mean |div phi|, 1/s) after the first and the last "
          "corrector (medians); steps with 'bounding omega'; share of steps with 'bounding k'")
    print(f"{'case':14s} {'p res med':>9s} {'>0.1':>5s} {'outer2/1':>8s} {'last/first':>10s} {'pFinal it':>9s} "
          f"{'blocks > 0.1':>16s} {'cont 1st':>9s} {'cont last':>9s} {'omega':>5s} {'k':>5s}")
    for key, _, _ in CASES:
        s = SOL[key]
        st = "none" if s["onset"] is None else f"{s['onset']}-{s['end']} ({s['n_hi']})"
        print(f"{key:14s} {s['first_med']:9.2e} {s['frac_hi']:5.2f} {s['outer2']:8.2f} {s['contraction']:10.2f} "
              f"{s['fin_it']:9.0f} {st:>16s} {s['cont_first']:9.1e} {s['cont_last']:9.1e} {s['omega_bounded']:5d} "
              f"{s['k_bound_share']:5.2f}")
    print("    stage-2 cases (nNonOrthogonalCorrectors 1, so 8 pressure solves per step): each corrector's second solve "
          "starts at this share of its first (median; first corrector, last corrector)")
    print("      " + "; ".join(f"{k} {SOL[k]['no_first']:.3f}, {SOL[k]['no_last']:.3f}" for k, _, _ in CASES
                               if not math.isnan(SOL[k]["no_first"])))
    print("    runs that left the state for good: around the exit (per c/U: first-solve residual median, final-solve "
          "iterations, drag r.m.s., drag mean),\n    the state's span with its block medians and largest drag r.m.s. "
          "per c/U, and the drag at the exit, at 50 c/U and over the last 10 c/U (mean, r.m.s.)")
    for key in LEFT:
        c, s, r = C[key], SOL[key], REC[key]
        tt, cd = r["t_all"] / c["tc"], r["cd_all"]
        blk = [cd[(tt >= k) & (tt < k + 1)] for k in range(int(tt[-1]) + 1)]
        print(f"      {key:14s} " + " | ".join(f"{k}: {s['med1'][k]:.1e} {s['fin1'][k]:.0f} {blk[k].std():.3f} "
                                              f"{blk[k].mean():.3f}" for k in range(s["end"] - 4, s["end"] + 2)))
        span = range(s["onset"], s["end"])
        last = cd[tt >= tt[-1] - CLEAN_CU]
        print(f"      {'':14s} state {s['onset']}-{s['end'] - 1} c/U ({s['n_hi']} blocks): medians "
              f"{min(s['med1'][k] for k in span):.2f}-{max(s['med1'][k] for k in span):.2f}, drag r.m.s. up to "
              f"{max(blk[k].std() for k in span):.2f}; Cd {blk[s['end']].mean():.4f} at {s['end']} c/U, "
              f"{blk[50].mean():.4f} at 50 c/U, {last.mean():.4f} (r.m.s. {last.std():.4f}) over the last 10 c/U")

    print("\nT4. Final step's fields (measured): |U - U_0| / dt within 1.3 mm of the wall and beyond 6 mm (m/s2), "
          "location of the largest; surface p r.m.s. over the window / q (fieldAverage, every step);\n"
          "    ddtCorr coupling coefficient: faces where the standard one changes by > 0.5 between the last two "
          "steps (within 1.3 mm), and the Courant-normalised one's minimum and largest change")
    print(f"{'case':14s} {'near p99':>9s} {'near max':>9s} {'far p99':>8s} {'far max':>8s} | {'largest at':>28s} | "
          f"{'p rms med':>9s} {'max':>6s} {'at':>15s} | {'flicker':>12s} {'c_exp min':>9s} {'dc_exp':>8s}")
    for key, _, _ in CASES:
        f = FLD[key]
        loc = f"{f['a_max_corner']} {f['a_max_corner_mm']:.2f} mm, |U| {f['a_max_U']:.1f}"
        print(f"{key:14s} {f['a_near_p99']:9.1e} {f['a_near_max']:9.1e} {f['a_far_p99']:8.1e} {f['a_far_max']:8.1e} | "
              f"{loc:>28s} | {f['prms_med']:9.3f} {f['prms_max']:6.3f} {f['prms_corner'] + ' ' + format(f['prms_corner_mm'], '.2f') + ' mm':>15s} | "
              f"{f['flicker']:5d} ({f['flicker_near']:5d}) {f['cexp_min']:9.4f} {f['cexp_dmax']:8.1e}")
    print("    largest change, noisy records (calculated): wall distance; steps for the cell to change by its own "
          "velocity, |U| / (a dt); implied length |U|^2 / a\n    (the length over which the flow would change if the "
          "acceleration were advective, a = U^2 / L); the cell's smallest extent (mesh); their ratio")
    for key in NOISY:
        f = FLD[key]
        L_adv = f["a_max_U"] ** 2 / f["a_max"]
        print(f"      {key:14s} {f['a_max_wall_mm']:.3f} mm; {f['a_max_U'] / (f['a_max'] * f['dt']):.1f} steps; "
              f"{1e6 * L_adv:.1f} um; cell {1e6 * f['a_max_h']:.1f} um; ratio {L_adv / f['a_max_h']:.3f}")

    print("\nT5. Time means (measured/calculated): sampled window mean (forceCoeffs1, one sample per 0.02 c/U), "
          "the same window's every-step mean (pMean and wallShearStressMean on the wall), batch SE (10 batches),\n"
          "    range of 10-c/U block means")
    print(f"{'case':14s} {'sampled':>8s} {'every step':>10s} {'diff':>8s} {'batch SE':>8s} {'10-c/U blocks':>16s}")
    for key, _, _ in CASES:
        r, f = REC[key], FLD[key]
        se = batch_se(r["cd"])
        blk = [r["cd"][j:j + 500].mean() for j in range(0, r["cd"].size - 499, 500)]
        diff = f["cd_every"] - r["cd"].mean()
        print(f"{key:14s} {r['cd'].mean():8.4f} {f['cd_every']:10.4f} {diff:+8.4f} {se:8.4f} {min(blk):7.4f}-{max(blk):.4f}")
        checks.append((f"{key}: every-step mean = sampled mean within 2 batch SE + 2e-4", diff,
                       abs(diff) <= 2 * se + 2e-4))
    c, s, r = C["T180 t0"], SOL["T180 t0"], REC["T180 t0"]
    tt, cd_all, cl_all = r["t_all"] / c["tc"], r["cd_all"], r["cl_all"]
    a1 = s["end"]
    mc = (tt >= a1 + 1) & (tt <= tt[-1] + 1e-9)
    ref, se_ref, cl_ref, cl_se_ref = cd_all[mc].mean(), batch_se(cd_all[mc]), cl_all[mc].mean(), batch_se(cl_all[mc])
    print(f"    T180 t0 left the state at {a1} c/U, after its start-up: clean and steady over {a1 + 1}-{tt[-1]:.0f} c/U, "
          f"Cd {ref:.4f} +- {se_ref:.4f}, Cl {cl_ref:+.4f} +- {cl_se_ref:.4f}. Noisy-state means over a0-{a1} c/U by "
          f"window start a0:\n      Cd +- batch SE, shift (in combined SE); Cl shift in combined SE")
    out = []
    for a0 in (20, 25, 30, 35, 40, 50):
        mn = (tt >= a0) & (tt < a1)
        x, se, y = cd_all[mn], batch_se(cd_all[mn]), cl_all[mn]
        out.append(f"{a0}: {x.mean():.4f} +- {se:.4f}, {100 * (x.mean() / ref - 1):+.1f} % "
                   f"({(x.mean() - ref) / math.hypot(se, se_ref):+.2f}); Cl {(y.mean() - cl_ref) / math.hypot(batch_se(y), cl_se_ref):+.1f}")
    print("      " + " | ".join(out))
    x = cd_all[(tt >= 25) & (tt < a1)]
    print(f"      over 25-{a1} c/U: median {np.median(x):.4f} ({100 * (np.median(x) / ref - 1):+.1f} %), skewness "
          f"{((x - x.mean()) ** 3).mean() / x.std() ** 3:.1f}; start-up content: Cd {cd_all[(tt >= 20) & (tt < 25)].mean():.4f} "
          f"over 20-25 c/U")
    # the 20 um wall's alpha-180 texture change (t 0.20 against t 0): over the record window (as b2_tex_levels.csv
    # and the report) and over 70-150 c/U, after the reference left the noisy state (cfd/analysis/2026-12-06/README.md)
    ct = load(ST2 + "a180.0_U23.0_SST_tex0.200_s1_n10_Tu1.0_Co2.5n2")
    rt = records(ct)
    ttt = rt["t_all"] / ct["tc"]
    d_win = 100 * (rt["cd"].mean() / r["cd"].mean() - 1)
    d_70 = 100 * (rt["cd_all"][(ttt >= 70) & (ttt <= ttt[-1] + 1e-9)].mean() / cd_all[(tt >= 70) & (tt <= tt[-1] + 1e-9)].mean() - 1)
    print(f"    texture t 0.20 against t 0, alpha 180, 20 um wall: {d_win:+.2f} % over {tt[-1] - C['T180 t0']['win']:.0f}-"
          f"{tt[-1]:.0f} c/U, {d_70:+.2f} % over 70-{tt[-1]:.0f} c/U")
    t180 = [q for q in csv.DictReader(open(REPO / "cfd/analysis/2026-12-06/out/b2_tex_levels.csv"))
            if float(q["alpha"]) == 180.0 and int(q["nseg"]) == 10 and abs(float(q["t_mm"]) - 0.2) < 1e-9
            and int(q["seed"]) == 1]
    if t180:
        checks.append((f"alpha-180 texture change over the window = b2_tex_levels.csv ({t180[0]['dCd_pct']} %)",
                       round(d_win, 4), abs(d_win - float(t180[0]["dCd_pct"])) < 0.01))

    rows = screen()
    sig = [r for r in rows if r["frac"] > 0.05]
    print(f"\nT6. Screen of the {len(rows)} finished SST runs at 23 m/s (section2d, stage2): first-pressure-solve "
          f"residual from 40 samples of each window's log; {len(sig)} carry the signature (more than 5 % of the "
          f"sampled steps above {R_HIGH})")
    print(f"{'run':58s} {'maxCo':>6s} {'p res med':>9s} {'>0.1':>5s} {'sigma_w':>8s} {'Cd rms':>7s} {'jump':>5s}")
    for r in sorted(rows if args.all else sig, key=lambda r: -r["res"]):
        print(f"{r['name']:58s} {r['maxCo']:6.4g} {r['res']:9.2e} {r['frac']:5.2f} {r['sw']:8.5f} {r['cd_std']:7.4f} "
              f"{r['jump']:5.2f}")
    clean = sorted((r for r in rows if r["frac"] <= 0.05), key=lambda r: r["sw"])
    if clean:
        print(f"    runs without the signature ({len(clean)}): sigma_w {clean[0]['sw']:.1e} to {clean[-1]['sw']:.1e} "
              f"(largest: {clean[-1]['name']}, Cd rms {clean[-1]['cd_std']:.3f}); median {clean[len(clean) // 2]['sw']:.1e}")
    # the October alpha-0 fine run: its jump blocks (1-c/U intervals with a sample-to-sample drag change above 0.5,
    # cfd/analysis/2026-10-13/RESULTS.md, addendum) against the first-solve residual of the same blocks (every step)
    c0 = load(SEC + "a000.0_U23.0_SST_fine_Tu1.0_Co2.5n2")
    L0 = scan(c0["dir"] / "log.pimpleFoam", args.cache)
    nm0, f0 = S.read_table(c0["dir"] / "postProcessing" / "forceCoeffs1", "coefficient.dat")
    t0, cd0 = f0[:, 0] / c0["tc"], f0[:, nm0.index("Cd")]
    kb0 = np.floor(L0["t"] / c0["tc"]).astype(int)
    jb, med0 = [], {}
    for k in range(1, int(t0[-1])):                           # from 1 c/U: block 0 holds the impulsive start
        mk = (t0 >= k) & (t0 < k + 1)
        med0[k] = float(np.median(L0["p_init"][kb0 == k, 0]))
        if mk.sum() > 1 and np.abs(np.diff(cd0[mk])).max() > 0.5:
            jb.append(k)
    mj = np.array([med0[k] for k in jb])
    before = [med0[k] for k in med0 if k < jb[0]]
    after = [med0[k] for k in med0 if k > jb[-1]]
    print(f"    October alpha-0 fine run (maxCo 2.5), 1-c/U median of the first-solve residual: in its {len(jb)} jump "
          f"blocks ({jb[0]}-{jb[-1]} c/U) {np.median(mj):.2f} (quartiles {np.percentile(mj, 25):.2f}-"
          f"{np.percentile(mj, 75):.2f}; {int((mj > R_HIGH).sum())} above {R_HIGH:g}); before them at most "
          f"{max(before):.3f}, after them at most {max(after):.3f}")

    print("\nT7. Rough wall function at alpha 180 (maxCo 2.5; carries the signature intermittently): paired drag "
          "change from Ks 0 over the window, its batch SE, and the white-noise part of that SE")
    pr0 = load(ST2 + "a180.0_U23.0_SST_wf_Ks0_Tu1.0_Co2.5n2")
    r0 = records(pr0)
    for ks in (25, 38, 90):
        ck = load(ST2 + f"a180.0_U23.0_SST_wf_Ks{ks}_Tu1.0_Co2.5n2")
        rk = records(ck)
        nn = min(r0["cd"].size, rk["cd"].size)
        dif = rk["cd"][:nn] - r0["cd"][:nn]
        wn = math.hypot(sigma_white(r0["cd"], r0["fs"]), sigma_white(rk["cd"], rk["fs"])) / math.sqrt(nn)
        print(f"    Ks {ks:3d}: {dif.mean():+.5f} ({100 * dif.mean() / r0['cd'][:nn].mean():+.3f} %), batch SE "
              f"{batch_se(dif):.5f}, white-noise part {wn:.5f}")

    print(f"\nT8. The README's 'clean' test for the restarts, applied to each run's last {CLEAN_CU:g} c/U (calculated): "
          f"median first-solve residual < {CLEAN_MED:g}, share of steps above {R_HIGH:g} < {CLEAN_FRAC:g},\n"
          f"    sigma_w < {CLEAN_SW:g}; and the earlier rule (median < {CLEAN_MED:g}, outer 2 / outer 1 < 0.8, and sigma_w "
          f"< {CLEAN_SW:g} or jump ratio < 0.5), against the state the run ends in (T2-T4)")
    print(f"{'case':14s} {'p res med':>9s} {'>0.1':>5s} {'sigma_w':>8s} {'outer2/1':>8s} {'jump':>5s} {'earlier':>9s} "
          f"{'clean test':>10s}  {'state':>9s}")
    for key, _, _ in CASES:
        q = SOL[key]["clean"]
        word = {True: "clean", False: "not clean"}
        print(f"{key:14s} {q['med']:9.2e} {q['frac']:5.2f} {q['sw']:8.5f} {q['outer2']:8.2f} {q['jump']:5.2f} "
              f"{word[q['earlier']]:>9s} {word[q['clean']]:>10s}  {word[CLEAN_EXPECT[key]]:>9s}")
        checks.append((f"{key}: the clean test over the last {CLEAN_CU:g} c/U gives the state of T2-T4 "
                       f"({word[CLEAN_EXPECT[key]]})", q["clean"], q["clean"] == CLEAN_EXPECT[key]))

    # ------------------------------------------------------------------------------------------ checks
    ts = {(float(r["alpha"]), float(r["maxCo"])): r for r in
          csv.DictReader(open(REPO / "cfd/analysis/2026-12-06/out/b2_timestep.csv"))}
    tl = [r for r in csv.DictReader(open(REPO / "cfd/analysis/2026-12-06/out/b2_tex_levels.csv"))
          if float(r["alpha"]) == 270.0 and int(r["nseg"]) == 10]
    for key, a, co in (("S180 Co0.625", 180.0, 0.625), ("S180 Co0.3125", 180.0, 0.3125), ("S90 Co0.3125", 90.0, 0.3125)):
        jr, l1 = B2.record_health(C[key]["dir"])
        ref = ts[(a, co)]
        ok = abs(jr - float(ref["Cd_jump_ratio"])) < 1e-4 * abs(float(ref["Cd_jump_ratio"])) + 1e-6 and \
            abs(l1 - float(ref["Cd_lag1"])) < 1e-4 * abs(float(ref["Cd_lag1"])) + 1e-6
        checks.append((f"{key}: record_health = b2_timestep.csv ({ref['Cd_jump_ratio']}, {ref['Cd_lag1']})",
                       (round(jr, 6), round(l1, 6)), ok))
    jr, l1 = B2.record_health(C["T270 t0 cont"]["dir"], window=300.0)
    if tl:
        ok = abs(jr - float(tl[0]["ref_jump_ratio"])) < 1e-4 and abs(l1 - float(tl[0]["ref_lag1"])) < 1e-4
        checks.append((f"T270 t0 cont: record_health = b2_tex_levels.csv ({tl[0]['ref_jump_ratio']}, "
                       f"{tl[0]['ref_lag1']})", (round(jr, 6), round(l1, 6)), ok))
    for key, _, _ in CASES:
        jr2, l12 = jump_lag(REC[key]["cd"])
        jr1, l11 = B2.record_health(C[key]["dir"], window=C[key]["win"])
        checks.append((f"{key}: own jump ratio and lag-1 = record_health", (round(jr2, 4), round(l12, 4)),
                       abs(jr2 - jr1) < 1e-9 and (abs(l12 - l11) < 1e-9 if l11 == l11 else True)))
        n_res = C[key]["R"].get("n_steps")
        if n_res:
            checks.append((f"{key}: steps in the log = results.json n_steps ({n_res})", SOL[key]["n_steps"],
                           SOL[key]["n_steps"] == int(n_res)))
        checks.append((f"{key}: every window sample matched to a logged step", SOL[key]["matched"],
                       SOL[key]["matched"] == REC[key]["n"]))
        f = FLD[key]
        checks.append((f"{key}: cell volumes = polygonal far field minus section", f["vol"],
                       abs(f["vol"] / f["vol_ref"] - 1) < 1e-4))
    print()
    for name, val, ok in checks:
        if not ok:
            print(f"CHECK FAILED: {name}: {val}")
    print(f"{sum(ok for _, _, ok in checks)} of {len(checks)} checks pass")
    if not all(ok for _, _, ok in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
