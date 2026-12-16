"""Keyence VR-6000 height maps of one scan session, read the day they are taken.

Written for the December 2026 round (docs/13_december_round.md section 3.5). From the
repository root, with numpy and scipy:

    python3 reports/roughness_2026-09/src/keyence_december.py "keyence readings 20261218"

Every height file of the folder named <set>_B<n>_<face>_<k>_Height.csv (docs/13 sections 3.5
and 3.8: a set code of docs/13 section 2, blade B1-B3, face convex or concave in lower case,
<k> the field number from 1) is read with keyence.load and keyence.analyse, unchanged, and the
scan height k is added. Written to reports/roughness_2026-09/build/keyence/ (--out for another
folder):

    keyence_<YYYYMMDD>_scans.csv   one row per scan
    keyence_<YYYYMMDD>_sets.csv    one row per set: means over its scans, spreads (max - min)
                                   as keyence.by_rotor, and the smallest and largest k

Other CSV files of the folder are listed and skipped. A file that cannot be read is listed and
the others are still written. Exit status 1 when a file cannot be read or no scan is found;
skipped files and the flags of the settings column leave it at 0.

Columns, all calculated from the instrument files:
  scan                the field number <k> of the file name
  Ra_lc025_um, Pa_um, spectral_peak_um, columns, profiles, eval_length_um
      keyence.analyse; spectral_peak_um is its pitch_um, the wavelength between 60 and 320 um
      at which the profiles' mean power spectrum peaks. The peak is a layer period only where
      the map shows layer lines: the 1 Oct report gives it as one for Plain, FS 0.05 and
      FS 0.10, and none for FS 0.20, whose two fields peak at 285 and 229 um. The sets file
      leaves a set's peak blank when its fields' peaks differ by more than 10 % of their mean
      (proposed). On 1 Oct that blanks FS020, as in the published file; keyence.by_rotor gives
      the mean, 257 um.
  k_um
      Half the 1-99 % range of all heights of the map, each column levelled by a least-squares
      line as keyence.display_map does, unclipped. The code behind the 7 Oct values (meeting
      notes) was not found in the repository. This definition gives 38.4, 38.6 and 38.6 um for
      Plain, FS 0.05 and FS 0.10 and 83.7 and 96.6 um for the two FS 0.20 fields (calculated),
      consistent with the published "about 38" and "84-97" (inferred method). Levelled as in
      analyse (columns with 90 % valid points) the FS 0.20 fields give 82.6 and 96.9 um;
      unlevelled, 85.5 and 111.5 um (calculated).
  kept_column_frac    columns analyse keeps / columns of the map (1 Oct report, App. B)
  valid_pixel_frac    pixels with a height / pixels of the map
  rows, columns       size of the map read, pixels
  settings            "as 1 Oct", or what differs from the 1 Oct files: a header field of the
                      settings table of docs/13 section 3.5 (instrument, magnification,
                      capture, mode, direction, XY calibration, data type, output image,
                      unit); a field outside 1053-1100 x 769-774 pixels, Horizontal x
                      Vertical, the range of the six 1 Oct files (measured); or a map read at
                      another size than its header gives, as from a file cut short
  header_name, measured, screenshot
      the file's measurement data name and date, and the .png of the same name if present.
      A data name other than the file name, or a date other than the folder's, is reported.

The 1 Oct files were named before docs/13. For that session (20261001) the files of
keyence.SCANS are read under the docs/13 codes; their blade and face were not recorded.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import keyence  # noqa: E402

OUT = HERE.parent / "build" / "keyence"

# Set codes in the order of docs/13 section 2; faces of the curved blade.
SETS = ("Plain1", "FS005", "FS010", "FS020", "Plain2", "FS040", "FS0025")
FACES = ("convex", "concave")
NAME = re.compile(rf"(?P<set>{'|'.join(SETS)})_(?P<blade>B[1-3])_(?P<face>{'|'.join(FACES)})"
                  r"_(?P<scan>[1-9][0-9]*)_Height\.csv")

# 1 Oct 2026: rotor of keyence.SCANS -> docs/13 code (docs/13 section 2).
OCT1 = "20261001"
OCT1_CODES = {"v1_smooth": "Plain1", "v1_Ra20": "FS005", "v1_Ra40": "FS010", "v1_Ra80": "FS020"}

# Header fields shared by every 1 Oct file (docs/13 section 3.5, settings table).
SETTINGS_OCT1 = {
    "Model": ["VR-6000"], "Measurement unit model": ["VR-6100"],
    "Camera magnification": ["High magnification"], "Magnification": ["160"],
    "Viewer capture method": ["Manual"], "Capture image type": ["Normal"],
    "Height measurement mode": ["White resin"], "Measurement direction": ["Both sides"],
    "XY Calibration": ["1.853", "um"], "Data type": ["ImageDataCsv"],
    "Output image data": ["Height"], "Unit": ["mm"],
}
# Field of the six 1 Oct files, header Horizontal and Vertical in pixels (measured; the Field
# row of the same table). A stitched or cropped field changes the profile length and the area
# behind Ra and k.
FIELD_OCT1 = {"Horizontal": (1053, 1100), "Vertical": (769, 774)}

# A set's spectral peak is given when its fields' peaks differ (max - min) by at most this
# fraction of their mean (proposed); otherwise the mean is not where the fields peak.
PEAK_AGREE = 0.10

SCAN_COLS = ["session", "set", "blade", "face", "scan", "Ra_lc025_um", "Pa_um", "k_um",
             "spectral_peak_um", "kept_column_frac", "valid_pixel_frac", "columns", "profiles",
             "rows", "eval_length_um", "dx_um", "file", "header_name", "measured", "screenshot",
             "settings"]
SET_COLS = ["session", "set", "scans", "blades", "faces", "Ra_lc025_um", "Ra_spread_um", "Pa_um",
            "Pa_spread_um", "k_um", "k_min_um", "k_max_um", "spectral_peak_um",
            "spectral_peak_spread_um", "kept_column_frac", "valid_pixel_frac", "columns",
            "profiles"]


def oct1_table():
    """{file: identity} for the 1 Oct files of keyence.SCANS, fields numbered in table order."""
    out, n = {}, {}
    for fn, rotor in keyence.SCANS.items():
        code = OCT1_CODES[rotor]
        n[code] = n.get(code, 0) + 1
        out[fn] = dict(set=code, blade="", face="", scan=n[code])
    return out


def find_scans(folder, session):
    """([(path, identity)] in set order, [names of the other CSV files]) for a session folder."""
    oct1 = oct1_table() if session == OCT1 else {}
    found, skipped = [], []
    for p in sorted(Path(folder).iterdir()):
        if not p.is_file() or p.suffix.lower() != ".csv":
            continue
        m = NAME.fullmatch(p.name)
        if m:
            found.append((p, dict(set=m["set"], blade=m["blade"], face=m["face"],
                                  scan=int(m["scan"]))))
        elif p.name in oct1:
            found.append((p, oct1[p.name]))
        else:
            skipped.append(p.name)
    found.sort(key=lambda f: (SETS.index(f[1]["set"]), f[1]["blade"], f[1]["face"], f[1]["scan"]))
    return found, skipped


def scan_height(path):
    """k (um): half the 1-99 % range of the map levelled column by column, unclipped."""
    z, _ = keyence.display_map(path, clip_um=np.inf)
    lo, hi = np.nanpercentile(z, [1, 99])
    return float(hi - lo) / 2


def settings_differ(meta, shape):
    """What differs from the 1 Oct files, for a map of shape (rows, columns) read with header
    meta: the settings, the field against the 1 Oct range, and the size read against the header."""
    out = [f"{k}={','.join(meta.get(k, ['missing']))}"
           for k, v in SETTINGS_OCT1.items() if meta.get(k) != v]
    rows, cols = shape
    hdr = [meta.get(k, ["missing"])[0] for k in ("Horizontal", "Vertical")]
    if hdr != [str(cols), str(rows)]:
        out.append(f"header field {hdr[0]} x {hdr[1]}, read {cols} x {rows}")
    (h0, h1), (v0, v1) = FIELD_OCT1["Horizontal"], FIELD_OCT1["Vertical"]
    if not (h0 <= cols <= h1 and v0 <= rows <= v1):
        out.append(f"field {cols} x {rows} pixels (1 Oct {h0}-{h1} x {v0}-{v1})")
    return out


def read_scan(path, session, ident):
    """One row of the scans table."""
    grid, dx, meta = keyence.load(path)
    r = keyence.analyse(path)
    png = path.with_name(path.name[:-len("_Height.csv")] + ".png")
    return dict(session=session, **ident,
                Ra_lc025_um=r["Ra"], Pa_um=r["Pa"], k_um=scan_height(path),
                spectral_peak_um=r["pitch_um"],
                kept_column_frac=r["n_profiles"] / r["n_columns"],
                valid_pixel_frac=float(np.isfinite(grid).mean()),
                columns=r["n_columns"], profiles=r["n_profiles"], rows=grid.shape[0],
                eval_length_um=r["eval_um"], dx_um=dx, file=path.name, header_name=r["name"],
                measured=r["date"], screenshot=png.name if png.is_file() else "",
                settings="; ".join(settings_differ(meta, grid.shape)) or "as 1 Oct")


def summarise(rows):
    """One row per set, in set order."""
    out = []
    for code in SETS:
        rs = [r for r in rows if r["set"] == code]
        if not rs:
            continue

        def col(q):
            return np.array([r[q] for r in rs], float)

        def spread(q):
            return float(np.ptp(col(q))) if len(rs) > 1 else None

        px = col("rows") * col("columns")
        peak = col("spectral_peak_um")
        out.append(dict(
            session=rs[0]["session"], set=code, scans=len(rs),
            blades=" ".join(sorted({r["blade"] for r in rs} - {""})),
            faces=" ".join(sorted({r["face"] for r in rs} - {""})),
            Ra_lc025_um=float(col("Ra_lc025_um").mean()), Ra_spread_um=spread("Ra_lc025_um"),
            Pa_um=float(col("Pa_um").mean()), Pa_spread_um=spread("Pa_um"),
            k_um=float(col("k_um").mean()), k_min_um=float(col("k_um").min()),
            k_max_um=float(col("k_um").max()),
            spectral_peak_um=(float(peak.mean()) if np.ptp(peak) <= PEAK_AGREE * peak.mean()
                              else None),
            spectral_peak_spread_um=spread("spectral_peak_um"),
            kept_column_frac=float(col("profiles").sum() / col("columns").sum()),
            valid_pixel_frac=float((col("valid_pixel_frac") * px).sum() / px.sum()),
            columns=sum(r["columns"] for r in rs), profiles=sum(r["profiles"] for r in rs)))
    return out


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.4g}"            # as build/derived/surface_roughness.csv
    return str(v)


def write(path, rows, cols):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([_fmt(r[c]) for c in cols])


def session_of(folder):
    m = re.search(r"(\d{8})$", Path(folder).resolve().name)
    if not m:
        raise ValueError(f"{Path(folder).name}: the folder name does not end with <YYYYMMDD>; "
                         "pass --session")
    return m.group(1)


def run(folder, out=OUT, session=None):
    """Read a session folder and write its two CSV files (if any scan was read)."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"{folder}: no such folder")
    session = session or session_of(folder)
    if not re.fullmatch(r"\d{8}", session):
        raise ValueError(f"session {session!r} is not YYYYMMDD")
    found, skipped = find_scans(folder, session)
    rows, failed = [], []
    for path, ident in found:
        try:
            rows.append(read_scan(path, session, ident))
        except Exception as e:         # one unreadable file must not stop the session
            failed.append(f"{path.name}: {type(e).__name__}: {e}")
    sets = summarise(rows)
    files = []
    if rows:
        files = [Path(out) / f"keyence_{session}_{t}.csv" for t in ("scans", "sets")]
        write(files[0], rows, SCAN_COLS)
        write(files[1], sets, SET_COLS)
    return dict(session=session, folder=folder, scans=rows, sets=sets, skipped=skipped,
                failed=failed, files=files)


def checks(res):
    """Lines to read before leaving the instrument."""
    notes = []
    for r in res["scans"]:
        if r["header_name"] + "_Height.csv" != r["file"]:
            notes.append(f"{r['file']}: measurement data name in the file is '{r['header_name']}'")
        if r["measured"][:10].replace("-", "") != res["session"]:
            notes.append(f"{r['file']}: measured {r['measured']}, not on {res['session']}")
        if r["settings"] != "as 1 Oct":
            notes.append(f"{r['file']}: settings differ from 1 Oct: {r['settings']}")
    notes += [f"skipped, name not recognised: {n}" for n in res["skipped"]]
    notes += [f"not read: {f}" for f in res["failed"]]
    return notes


def report(res):
    def g(v):
        return "-" if v is None else f"{v:.1f}"

    print(f"{res['folder']}: session {res['session']}, {len(res['scans'])} scans of "
          f"{len(res['sets'])} sets")
    print(f"{'set':7} {'blade':5} {'face':7} {'scan':>4} {'Ra':>6} {'Pa':>6} {'k':>6} "
          f"{'peak':>6} {'kept':>6} {'valid':>6}   (um; fractions)")
    for r in res["scans"]:
        print(f"{r['set']:7} {r['blade'] or '-':5} {r['face'] or '-':7} {r['scan']:>4} "
              f"{r['Ra_lc025_um']:6.1f} {r['Pa_um']:6.1f} {r['k_um']:6.1f} "
              f"{r['spectral_peak_um']:6.1f} {r['kept_column_frac']:6.3f} "
              f"{r['valid_pixel_frac']:6.3f}")
    print(f"{'set':7} {'scans':>5} {'Ra':>6} {'spread':>6} {'Pa':>6} {'spread':>6} {'k':>6} "
          f"{'k range':>11}")
    for s in res["sets"]:
        rng = "-" if s["scans"] == 1 else f"{s['k_min_um']:.1f}-{s['k_max_um']:.1f}"
        print(f"{s['set']:7} {s['scans']:>5} {s['Ra_lc025_um']:6.1f} {g(s['Ra_spread_um']):>6} "
              f"{s['Pa_um']:6.1f} {g(s['Pa_spread_um']):>6} {s['k_um']:6.1f} {rng:>11}")
    for f in res["files"]:
        print(f"written: {f}")
    for n in checks(res):
        print(f"check: {n}")


def build_parser():
    p = argparse.ArgumentParser(description="Surface parameters and scan height k for every scan "
                                "of a Keyence session folder (docs/13_december_round.md 3.5).")
    p.add_argument("folder", help='scan folder, for example "keyence readings 20261218"')
    p.add_argument("--out", default=str(OUT), help=f"output folder (default {OUT})")
    p.add_argument("--session", help="YYYYMMDD, if the folder name does not end with it")
    return p


def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        res = run(a.folder, a.out, a.session)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    report(res)
    return 0 if res["scans"] and not res["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
