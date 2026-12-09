"""J3 from the B2 rotor surface runs (priorityG_mechanisms.txt, surf=1): where the near-wall flow reverses on each
blade face through the turn, and the face pressures, Ks 400 against Ks 0 (same rough wall function), at lambda
0.10 and 0.12. Medium mesh: indicative, since the rotor gain's size is mesh-dependent (B1).

Reads (read only):
  cfd/rotor2d/runs/<case>/surface_phase.csv   written by cfd/post/rotor_surface.py (run it on each case first)
Writes cfd/analysis/2026-12-06/out/ and fig/:
  b2_rotor_surface.csv          case x azimuth bin: leading tip, face-mean Cp (convex, concave) with 2u, and the
                                reversed-flow fraction of each long face
  b2_rotor_surface_sectors.csv  lambda x sector: Ks 0 and Ks 400 means and their differences
  fig/b2_rotor_surface.png/.pdf lambda 0.10: Cf = 0 lines on the blade loop through the turn (Ks 0 grey, Ks 400
                                navy; shaded where the Ks-400 near-wall flow runs against the loop direction) and
                                the Ks-400 change in Cp

Definitions (conventions of rotor_surface.py: Cp = p / (0.5 U^2); Cf > 0 where the near-wall flow runs along +s,
from tip A toward tip B on both long faces).
  Leading tip: the tip nearer the stagnation point, taken as the face of largest Cp in the bin (endA: A, endB: B;
  on a long face, A if it lies in the half nearer tip A).
  Reversed-flow fraction of a long face: the share of its length where Cf has the sign opposite to flow from the
  leading tip (Cf < 0 when A leads, Cf > 0 when B leads). It summarises separation; it is not a separation point.
  Sectors as rotor_analysis.py: advancing 60-120 deg, downwind 150-210, returning 240-300, upwind 330-30.
  Blade: the three-blade mean ('mean' rows); with --blade 1 (for a short test run) blade 1 alone.
"""
import argparse
import csv
import math
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[1]
REPO = BASE.parents[2]
RUNS = REPO / "cfd/rotor2d/runs"
OUT, FIG = BASE / "out", BASE / "fig"
P = "A_rot_U23.0_lam{lam}_SST_medium_Ks{ks}_senseCCW_rev50a45_surf"
CASES = [(lam, ks, P.format(lam=lam, ks=ks)) for lam in ("0.100", "0.120") for ks in (0, 400)]
SECTORS = {"advancing": (60, 120), "downwind": (150, 210), "returning": (240, 300), "upwind": (330, 30)}


def in_sector(th, lohi):
    lo, hi = lohi
    return lo <= th < hi if lo < hi else (th >= lo or th < hi)


def load(path, blade):
    by = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if r["blade"] != blade or r["Cp"] in ("", None) or r["Cf"] in ("", None):
                continue
            by.setdefault(float(r["theta_mid_deg"]), []).append(r)
    return by


def lengths(s):
    """Face lengths (in c) from the face-centre arc lengths: half the gaps to the neighbours, ends extended."""
    s = np.asarray(s, float)
    if len(s) == 1:
        return np.array([1.0])
    e = np.concatenate([[s[0] - (s[1] - s[0]) / 2], (s[1:] + s[:-1]) / 2, [s[-1] + (s[-1] - s[-2]) / 2]])
    return np.diff(e)


def bin_metrics(rows):
    faces = {}
    for r in rows:
        faces.setdefault(r["face"], []).append(r)
    for k in faces:
        faces[k].sort(key=lambda r: float(r["s_over_c"]))
    if "convex" not in faces or "concave" not in faces:
        return None
    top = max(rows, key=lambda r: float(r["Cp"]))
    if top["face"] in ("endA", "endB"):
        lead = top["face"][-1]
    else:
        sf = [float(r["s_over_c"]) for r in faces[top["face"]]]
        lead = "A" if float(top["s_over_c"]) - sf[0] < (sf[-1] - sf[0]) / 2 else "B"
    out = dict(lead_tip=lead, n_rev_min=min(int(r["n_rev"]) for r in rows))
    for face in ("convex", "concave"):
        fr = faces[face]
        s = [float(r["s_over_c"]) for r in fr]
        w = lengths(s)
        cp = np.array([float(r["Cp"]) for r in fr])
        cf = np.array([float(r["Cf"]) for r in fr])
        cpu = np.array([float(r["Cp_2u"]) if r["Cp_2u"] not in ("", None) else np.nan for r in fr])
        rev = (cf < 0) if lead == "A" else (cf > 0)
        out[f"Cp_{face}"] = float(np.sum(w * cp) / np.sum(w))
        # 2u of a length-weighted mean of face values, faces taken as fully correlated (upper bound)
        out[f"Cp_{face}_2u"] = float(np.sum(w * cpu) / np.sum(w)) if np.all(np.isfinite(cpu)) else ""
        out[f"frev_{face}"] = float(np.sum(w * rev) / np.sum(w))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blade", default="mean", help="'mean' (default) or a blade number for a short test run")
    ap.add_argument("--case", action="append", help="case folder name(s) instead of the four B2 cases (test)")
    a = ap.parse_args()
    cases = [("test", 0, c) for c in a.case] if a.case else CASES
    rows, have = [], {}
    for lam, ks, case in cases:
        p = RUNS / case / "surface_phase.csv"
        if not p.exists():
            print(f"missing: {p.relative_to(REPO)} (pull the case and run cfd/post/rotor_surface.py on it)")
            continue
        by = load(p, a.blade)
        have[(lam, ks)] = by
        for th in sorted(by):
            m = bin_metrics(by[th])
            if m:
                rows.append(dict(case=case, lam=lam, Ks_um=ks, theta_mid_deg=th, **m))
    OUT.mkdir(exist_ok=True)
    cols = ["case", "lam", "Ks_um", "theta_mid_deg", "lead_tip", "n_rev_min", "Cp_convex", "Cp_convex_2u",
            "Cp_concave", "Cp_concave_2u", "frev_convex", "frev_concave"]
    with open(OUT / "b2_rotor_surface.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})
    sec = []
    for lam in sorted({r["lam"] for r in rows}):
        for name, lohi in SECTORS.items():
            rec = dict(lam=lam, sector=name)
            for ks in (0, 400):
                sel = [r for r in rows if r["lam"] == lam and r["Ks_um"] == ks and in_sector(r["theta_mid_deg"], lohi)]
                for k in ("Cp_convex", "Cp_concave", "frev_convex", "frev_concave"):
                    rec[f"{k}_Ks{ks}"] = float(np.mean([r[k] for r in sel])) if sel else ""
                rec[f"n_bins_Ks{ks}"] = len(sel)
            for k in ("Cp_convex", "Cp_concave", "frev_convex", "frev_concave"):
                a0, a4 = rec.get(f"{k}_Ks0", ""), rec.get(f"{k}_Ks400", "")
                rec[f"d_{k}"] = a4 - a0 if a0 != "" and a4 != "" else ""
            for face in ("convex", "concave"):
                b0 = {r["theta_mid_deg"]: r for r in rows if r["lam"] == lam and r["Ks_um"] == 0 and in_sector(r["theta_mid_deg"], lohi)}
                b4 = {r["theta_mid_deg"]: r for r in rows if r["lam"] == lam and r["Ks_um"] == 400 and in_sector(r["theta_mid_deg"], lohi)}
                nres = 0
                for th in b0:
                    if th in b4 and b0[th][f"Cp_{face}_2u"] != "" and b4[th][f"Cp_{face}_2u"] != "":
                        d = b4[th][f"Cp_{face}"] - b0[th][f"Cp_{face}"]
                        nres += abs(d) > math.hypot(b0[th][f"Cp_{face}_2u"], b4[th][f"Cp_{face}_2u"])
                rec[f"n_resolved_Cp_{face}"] = nres
            sec.append(rec)
    scols = ["lam", "sector"] + [f"{k}_Ks{ks}" for ks in (0, 400) for k in ("Cp_convex", "Cp_concave", "frev_convex",
                                                                         "frev_concave")] \
        + ["n_bins_Ks0", "n_bins_Ks400"] + [f"d_{k}" for k in ("Cp_convex", "Cp_concave", "frev_convex", "frev_concave")] \
        + ["n_resolved_Cp_convex", "n_resolved_Cp_concave"]
    with open(OUT / "b2_rotor_surface_sectors.csv", "w", newline="") as f:   # always rewritten: no stale rows
        w = csv.DictWriter(f, fieldnames=scols, lineterminator="\n")
        w.writeheader()
        for r in sec:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})
    # figure: lambda 0.10, Cf = 0 on the loop through the turn, and the Ks-400 change in Cp
    if ("0.100", 0) in have and ("0.100", 400) in have:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        # the report's figure style (reports/cfd_verification_2026-12/make_figures.py), which copies this figure as Fig. 4
        plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
                             "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                             "axes.edgecolor": "#52514E", "axes.labelcolor": "#0B0B0B", "xtick.color": "#52514E",
                             "ytick.color": "#52514E", "axes.titleweight": "bold", "axes.titlesize": 10.5})

        def grid(by, col, sign_loop):
            th = sorted(by)
            loop = sorted({float(r["loop_over_c"]) for r in by[th[0]]})
            Z = np.full((len(loop), len(th)), np.nan)
            for j, t in enumerate(th):
                d = {float(r["loop_over_c"]): r for r in by[t]}
                for i, l in enumerate(loop):
                    r = d.get(l)
                    if r is not None:
                        v = float(r[col])
                        if sign_loop and r["face"] in ("concave", "endA"):
                            v = -v
                        Z[i, j] = v
            return np.array(th), np.array(loop), Z

        FIG.mkdir(exist_ok=True)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.3, 2.25), gridspec_kw={"wspace": 0.34})
        for ks, col in ((0, "#8A8F98"), (400, "#1F3A5F")):
            th, loop, Z = grid(have[("0.100", ks)], "Cf", True)
            if ks == 400:   # shaded where the Ks-400 near-wall flow runs against the loop direction (Z < 0)
                ax1.contourf(th, loop, Z, levels=[-1e9, 0.0], colors=[col], alpha=0.12)
            ax1.contour(th, loop, Z, levels=[0.0], colors=[col], linewidths=0.9)
        th0, loop0, P0 = grid(have[("0.100", 0)], "Cp", False)
        th4, loop4, P4 = grid(have[("0.100", 400)], "Cp", False)
        if P0.shape == P4.shape and np.allclose(loop0, loop4):
            m = ax2.pcolormesh(th0, loop0, P4 - P0, cmap="RdBu_r", vmin=-0.3, vmax=0.3, shading="nearest")
            cb = fig.colorbar(m, ax=ax2, fraction=0.05, pad=0.02)
            cb.set_label("ΔCp (Ks 400 − 0)", fontsize=7.5)
            cb.ax.tick_params(labelsize=7)
            cb.outline.set_edgecolor("#52514E")
        for ax, t in ((ax1, "(a) Cf = 0, λ 0.10: grey Ks 0, navy Ks 400 µm\n(shaded: Ks 400 flow against the loop)"),
                      (ax2, "(b) Change in Cp (Ks 400 − 0), λ 0.10")):
            ax.set_xlabel("Azimuth θ (deg)", fontsize=8)
            ax.set_ylabel("Loop position / c", fontsize=8)
            ax.set_title(t, loc="left", fontsize=8.5)
            ax.set_xticks(range(0, 361, 90))
            ax.tick_params(labelsize=7)
            for x in (60, 120):
                ax.axvline(x, color="#C9A227", lw=0.6, ls=":")

        cvx = [float(r["loop_over_c"]) for r in have[("0.100", 0)][sorted(have[("0.100", 0)])[0]] if r["face"] == "convex"]
        ccv = [float(r["loop_over_c"]) for r in have[("0.100", 0)][sorted(have[("0.100", 0)])[0]] if r["face"] == "concave"]
        for ax in (ax1, ax2):
            for lo_, hi_, lab in ((min(cvx), max(cvx), "convex face"), (min(ccv), max(ccv), "concave face")):
                if ax is ax1:
                    ax.annotate(lab, xy=(1.01, (lo_ + hi_) / 2), xycoords=("axes fraction", "data"), rotation=90,
                                va="center", ha="left", fontsize=6.5, color="#555B66")
                else:
                    ax.text(6, hi_ - 0.05, lab, va="top", ha="left", fontsize=6.3, color="#222222",
                            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
            ax.axhline(max(cvx), color="#555B66", lw=0.4, ls="--")
            ax.axhline(min(ccv), color="#555B66", lw=0.4, ls="--")
        for ext in ("png", "pdf"):   # no creation date in the PDF, so a rebuild from the same data is byte-identical
            fig.savefig(FIG / f"b2_rotor_surface.{ext}", dpi=200, bbox_inches="tight",
                        **({"metadata": {"CreationDate": None}} if ext == "pdf" else {}))
    print(f"{len(rows)} bins over {len(have)} cases; sectors: {len(sec)}")
    for r in sec:
        print("  " + ", ".join(f"{k} {v:.3f}" if isinstance(v, float) else f"{k} {v}" for k, v in r.items()
                               if k in ("lam", "sector") or k.startswith("d_")))


if __name__ == "__main__":
    main()
