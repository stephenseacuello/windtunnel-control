"""
test_keyence_december.py: the December Keyence scan reader.

    cd tests && python3 -m pytest test_keyence_december.py -v

On the 1 Oct scans (`keyence readings 20261001/`; those tests skip if the folder is absent),
reports/roughness_2026-09/src/keyence_december.py must reproduce every cell of the 1 Oct
report's reports/roughness_2026-09/build/derived/surface_roughness.csv except the rotor label
and the fuzzy-skin thickness: scans, columns, profiles, Pa, Ra, their spreads, and the layer
period as the reader's spectral peak (203, 101.5 and 101.7 um; none for FS 0.20, whose two
fields' peaks disagree). Its scan height k must agree with the 7 Oct meeting notes
(reports/roughness_2026-09/MEETING_2026-10-07_Jahangiri.md: about 38 um for Plain, FS 0.05 and
FS 0.10; 84-97 um for FS 0.20). Synthetic files in the same export format test the docs/13
naming, the output files, the header and field-size checks, the set peak rule, and k on
surfaces of known height.
"""
import csv
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "reports" / "roughness_2026-09" / "src"
sys.path.insert(0, str(SRC))
import keyence  # noqa: E402
import keyence_december as kd  # noqa: E402

OCT1_DIR = ROOT / "keyence readings 20261001"
PUBLISHED_CSV = SRC.parent / "build" / "derived" / "surface_roughness.csv"
DOC13 = ROOT / "docs" / "13_december_round.md"
DX = 1.853

# surface_roughness.csv as published (float_format %.4g), by docs/13 code, under the reader's
# column names: the published layer_period_um is the reader's spectral_peak_um, and
# Pa_scan_spread_um and Ra_scan_spread_um are its Pa_spread_um and Ra_spread_um.
PUBLISHED = {
    "Plain1": dict(scans="1", columns="1054", profiles="1036", Pa_um="19.01", Ra_lc025_um="12.74",
                   spectral_peak_um="203", Pa_spread_um="", Ra_spread_um=""),
    "FS005": dict(scans="1", columns="1053", profiles="1035", Pa_um="13.92", Ra_lc025_um="9.376",
                  spectral_peak_um="101.5", Pa_spread_um="", Ra_spread_um=""),
    "FS010": dict(scans="1", columns="1056", profiles="1037", Pa_um="13.18", Ra_lc025_um="8.21",
                  spectral_peak_um="101.7", Pa_spread_um="", Ra_spread_um=""),
    "FS020": dict(scans="2", columns="2197", profiles="2085", Pa_um="28.66", Ra_lc025_um="10.34",
                  spectral_peak_um="", Pa_spread_um="4.818", Ra_spread_um="1.968"),
}
PUBLISHED_SETS = {"Plain": "Plain1", "FS 0.05": "FS005", "FS 0.10": "FS010", "FS 0.20": "FS020"}
PUBLISHED_COLS = {"layer_period_um": "spectral_peak_um", "Pa_scan_spread_um": "Pa_spread_um",
                  "Ra_scan_spread_um": "Ra_spread_um"}


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_published_table_transcribed():
    """PUBLISHED is surface_roughness.csv: every cell but the rotor label and fuzzy skin."""
    if not PUBLISHED_CSV.is_file():
        pytest.skip("build/derived/surface_roughness.csv is not present")
    pub = {}
    for r in read_csv(PUBLISHED_CSV):
        code = PUBLISHED_SETS[r.pop("rotor")]
        r.pop("fuzzy_skin_mm")
        pub[code] = {PUBLISHED_COLS.get(c, c): v for c, v in r.items()}
    assert pub == PUBLISHED


# ─────────────────────────────────────────────────────────── 1 Oct scans ──

@pytest.fixture(scope="module")
def oct1(tmp_path_factory):
    if not OCT1_DIR.is_dir():
        pytest.skip("keyence readings 20261001/ is not present")
    return kd.run(OCT1_DIR, tmp_path_factory.mktemp("oct1"))


def test_oct1_sets_as_published(oct1):
    rows = {r["set"]: r for r in read_csv(oct1["files"][1])}
    assert list(rows) == list(PUBLISHED)
    wrong = [(code, c, rows[code][c], v) for code, pub in PUBLISHED.items()
             for c, v in pub.items() if rows[code][c] != v]
    assert not wrong, f"(set, column, reader, published): {wrong}"


def test_oct1_k_as_published(oct1):
    k = {(r["set"], r["scan"]): r["k_um"] for r in oct1["scans"]}
    for code in ("Plain1", "FS005", "FS010"):
        assert abs(k[(code, 1)] - 38) < 1, (code, k[(code, 1)])        # "about 38 um"
    assert [round(k[("FS020", i)]) for i in (1, 2)] == [84, 97]          # "84-97 um"
    fs020 = next(s for s in oct1["sets"] if s["set"] == "FS020")
    assert (round(fs020["k_min_um"]), round(fs020["k_max_um"])) == (84, 97)


def test_oct1_fs020_peaks(oct1):
    """FS 0.20's two fields peak at 285 and 229 um (docs/13 section 3.5) and differ by 21 % of
    their mean, so the set is given no peak, as the published file gives it no layer period."""
    peaks = [r["spectral_peak_um"] for r in oct1["scans"] if r["set"] == "FS020"]
    assert [round(p) for p in peaks] == [285, 229]
    assert np.ptp(peaks) / np.mean(peaks) == pytest.approx(0.215, abs=0.001)


def test_oct1_equal_keyence(oct1):
    """The reader adds to keyence.py: per scan it gives analyse's values unchanged, and per set
    by_rotor's, except FS020's spectral peak, which by_rotor gives as the mean of the two fields'
    peaks (257 um) and the reader leaves blank."""
    br = keyence.by_rotor(OCT1_DIR)
    assert sorted(br) == sorted(kd.OCT1_CODES)
    scans = {r["file"]: r for r in oct1["scans"]}
    sets = {s["set"]: s for s in oct1["sets"]}
    for rotor, code in kd.OCT1_CODES.items():
        b, s = br[rotor], sets[code]
        for a in b["scans"]:
            r = scans[a["file"]]
            assert (r["Ra_lc025_um"], r["Pa_um"], r["spectral_peak_um"], r["columns"],
                    r["profiles"], r["eval_length_um"]) == \
                (a["Ra"], a["Pa"], a["pitch_um"], a["n_columns"], a["n_profiles"], a["eval_um"])
        assert (s["scans"], s["profiles"]) == (b["n_scans"], b["n_profiles"])
        for mine, theirs in (("Pa_um", "Pa"), ("Ra_lc025_um", "Ra"), ("Pa_spread_um", "Pa_spread"),
                             ("Ra_spread_um", "Ra_spread"), ("spectral_peak_um", "pitch_um")):
            if (code, mine) == ("FS020", "spectral_peak_um"):
                assert s[mine] is None and b[theirs] == pytest.approx(257.04, abs=0.01)
            elif b[theirs] is None:
                assert s[mine] is None, (code, mine)
            else:
                assert s[mine] == pytest.approx(b[theirs], rel=1e-12), (code, mine)


def test_oct1_reads_the_report_scans_only(oct1):
    assert sorted(r["file"] for r in oct1["scans"]) == sorted(keyence.SCANS)
    assert oct1["skipped"] == ["unk 1_Height.csv"]          # v1_unk, excluded from the report
    assert oct1["failed"] == []
    assert all(r["settings"] == "as 1 Oct" for r in oct1["scans"])     # fields 1053-1100 x 769-773
    assert all((r["blade"], r["face"]) == ("", "") for r in oct1["scans"])
    assert kd.checks(oct1) == ["skipped, name not recognised: unk 1_Height.csv"]


# ─────────────────────────────────────────────────────── synthetic scans ──

SMALL = "field 100 x 771 pixels (1 Oct 1053-1100 x 769-774)"     # flag of the default map below
OCT1_HEADER = {k: list(v) for k, v in kd.SETTINGS_OCT1.items()}


def surface(amp_um, periods, ny=771, nx=100, gaps=True):
    """Heights (um) with layer lines across the profile: amp*cos with a whole number of periods
    down each column, on a tilt and a chordwise curvature that column levelling removes. With
    gaps, columns 0-9 have no data and column 20 a 10-pixel gap."""
    i = np.arange(ny)[:, None]
    j = np.arange(nx)[None, :]
    z = amp_um * np.cos(2 * np.pi * periods * i / ny) + 0.06 * i + 0.02 * (j - nx / 2) ** 2
    if gaps:
        z[:, :10] = np.nan
        z[300:310, 20] = np.nan
    return z


def write_scan(path, z_um, name=None, date="2026-12-18 10:00:00", header=None):
    """A height file in the 1 Oct export format: quoted CSV, CRLF, heights in mm to 0.001."""
    ny, nx = z_um.shape
    z_mm = np.round(z_um / 1000.0, 3)
    hdr = {"Measured date": date, "Model": "VR-6000", "Measurement unit model": "VR-6100",
           "Data type": "ImageDataCsv", "File version": "1000",
           "Measurement data name": name or path.name[:-len("_Height.csv")],
           "Viewer capture method": "Manual", "Camera magnification": "High magnification",
           "Magnification": "160", "Capture image type": "Normal",
           "Height measurement mode": "White resin", "Measurement direction": "Both sides",
           "XY Calibration": (f"{DX}", "um"), "Output image data": "Height",
           "Horizontal": str(nx), "Vertical": str(ny),
           "Minimum value": f"{np.nanmin(z_mm):.3f}", "Maximum value": f"{np.nanmax(z_mm):.3f}",
           "Unit": "mm", "Reference data name": ""}
    hdr.update(header or {})
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
        for k, v in hdr.items():
            w.writerow([k, *v] if isinstance(v, tuple) else [k, v])
        f.write("\r\n")
        w.writerow(["Height"])
        for row in z_mm:
            w.writerow(["" if np.isnan(v) else f"{v:.3f}" for v in row])


@pytest.fixture
def december(tmp_path):
    d = tmp_path / "keyence readings 20261218"
    d.mkdir()
    write_scan(d / "FS040_B2_convex_1_Height.csv", surface(20, 14))
    write_scan(d / "FS040_B3_concave_2_Height.csv", surface(40, 7))
    write_scan(d / "Plain2_B1_convex_1_Height.csv", surface(10, 7))
    (d / "FS040_B2_convex_1.png").write_bytes(b"\x89PNG\r\n")
    shutil.copy(d / "Plain2_B1_convex_1_Height.csv", d / "FS04_B2_convex_1_Height.csv")  # typo
    (d / "notes.txt").write_text("not a scan\n")
    return d


@pytest.mark.parametrize("name, ok", [
    ("FS040_B2_convex_1_Height.csv", True),
    ("FS0025_B1_concave_12_Height.csv", True),
    ("Plain2_B3_convex_2_Height.csv", True),
    ("Plain1_B1_concave_1_Height.csv", True),
    ("FS04_B2_convex_1_Height.csv", False),       # not a set code
    ("FS040_B4_convex_1_Height.csv", False),      # three blades
    ("FS040_B2_side_1_Height.csv", False),        # convex or concave
    ("FS040_B2_Convex_1_Height.csv", False),      # lower case
    ("FS040_B2_convex_0_Height.csv", False),      # fields from 1
    ("FS040_B2_convex_1.csv", False),             # the export adds _Height
    ("FS040_B2_convex_1_Height.png", False),
    ("baseline_Height.csv", False),               # 1 Oct name: only in the 1 Oct session
])
def test_naming(name, ok):
    assert bool(kd.NAME.fullmatch(name)) is ok


def test_session_files(december, tmp_path):
    res = kd.run(december, tmp_path / "out")
    assert res["session"] == "20261218"
    assert [(r["set"], r["blade"], r["face"], r["scan"]) for r in res["scans"]] == [
        ("Plain2", "B1", "convex", 1), ("FS040", "B2", "convex", 1), ("FS040", "B3", "concave", 2)]
    assert res["skipped"] == ["FS04_B2_convex_1_Height.csv"]
    assert res["failed"] == []
    assert [p.name for p in res["files"]] == ["keyence_20261218_scans.csv",
                                             "keyence_20261218_sets.csv"]

    scans = read_csv(res["files"][0])
    assert list(scans[0]) == kd.SCAN_COLS
    assert [r["screenshot"] for r in scans] == ["", "FS040_B2_convex_1.png", ""]
    assert all(r["settings"] == SMALL for r in scans)         # 100 columns: not a 1 Oct field

    sets = {r["set"]: r for r in read_csv(res["files"][1])}
    assert list(sets) == ["Plain2", "FS040"]
    assert list(sets["FS040"]) == kd.SET_COLS
    assert (sets["FS040"]["scans"], sets["FS040"]["blades"], sets["FS040"]["faces"]) == \
        ("2", "B2 B3", "concave convex")
    plain2 = sets["Plain2"]
    assert (plain2["Ra_spread_um"], plain2["k_min_um"]) == ("", plain2["k_um"])
    k = [float(r["k_um"]) for r in scans if r["set"] == "FS040"]
    assert float(sets["FS040"]["k_min_um"]) == pytest.approx(min(k), rel=1e-3)
    assert float(sets["FS040"]["k_max_um"]) == pytest.approx(max(k), rel=1e-3)
    # FS040's fields peak at 7 and 14 periods per profile, 204 and 102 um: no set peak.
    assert plain2["spectral_peak_um"] == scans[0]["spectral_peak_um"]
    assert sets["FS040"]["spectral_peak_um"] == ""
    assert float(sets["FS040"]["spectral_peak_spread_um"]) == pytest.approx(771 * DX / 14,
                                                                             rel=1e-3)
    assert kd.checks(res) == [f"{f}: settings differ from 1 Oct: {SMALL}" for f in (
        "Plain2_B1_convex_1_Height.csv", "FS040_B2_convex_1_Height.csv",
        "FS040_B3_concave_2_Height.csv")] + [
        "skipped, name not recognised: FS04_B2_convex_1_Height.csv"]


@pytest.mark.parametrize("amp, periods", [(10, 7), (20, 14), (40, 7)])
def test_known_surface(tmp_path, amp, periods):
    """k is the amplitude A of the layer lines, after levelling; Pa = 2A/pi over whole periods;
    Ra is analyse's; the spectral peak is the period written; the two valid fractions count the
    missing columns and pixels."""
    d = tmp_path / "keyence readings 20261218"
    d.mkdir()
    z = surface(amp, periods)
    write_scan(d / "FS0025_B1_convex_1_Height.csv", z)
    (r,) = kd.run(d, tmp_path / "out")["scans"]

    assert r["k_um"] == pytest.approx(amp, abs=0.6)           # heights written to 1 um
    raw = np.nanpercentile(z, [1, 99])
    assert (raw[1] - raw[0]) / 2 > amp + 20                     # unlevelled, k would be larger
    assert r["Pa_um"] == pytest.approx(2 * amp / np.pi, abs=0.05)
    # Ra is evaluated over a part period after the lambda_c/2 trims, so it is not checked
    # against a formula here; the 1 Oct tests check it against the published values.
    assert r["Ra_lc025_um"] == keyence.analyse(d / "FS0025_B1_convex_1_Height.csv")["Ra"]
    assert r["Ra_lc025_um"] < r["Pa_um"]
    assert r["spectral_peak_um"] == pytest.approx(771 * DX / periods, rel=1e-9)
    assert (r["columns"], r["profiles"], r["rows"]) == (100, 90, 771)
    assert r["kept_column_frac"] == pytest.approx(0.9)
    assert r["valid_pixel_frac"] == pytest.approx(1 - (10 * 771 + 10) / (771 * 100))


@pytest.mark.parametrize("peaks, given", [
    ((203.0,), True),                     # one field: its peak
    ((203.0, 202.6), True),               # two fields on the same spectral line
    ((100.0, 110.0), True),               # spread 9.5 % of the mean
    ((100.0, 112.0), False),              # 11.3 %
    ((285.7, 238.1), False),              # 18 %: two coarse fields (review example for FS040)
    ((284.6, 229.5), False),              # 21 %: FS 0.20 on 1 Oct
])
def test_set_spectral_peak(peaks, given):
    rows = [dict(session="20261218", set="FS040", blade="B2", face="convex", scan=i + 1,
                 Ra_lc025_um=10.0, Pa_um=15.0, k_um=40.0, spectral_peak_um=p, columns=1054,
                 profiles=1036, rows=771, valid_pixel_frac=0.99) for i, p in enumerate(peaks)]
    (s,) = kd.summarise(rows)
    assert s["spectral_peak_um"] == (pytest.approx(np.mean(peaks)) if given else None)
    assert s["spectral_peak_spread_um"] == (pytest.approx(np.ptp(peaks)) if len(peaks) > 1
                                            else None)


@pytest.mark.parametrize("cols, rows, flagged", [
    (1054, 771, False), (1053, 769, False), (1100, 774, False),    # the 1 Oct range and its ends
    (1052, 771, True), (1101, 771, True), (1054, 768, True), (1054, 775, True),
    (1500, 2200, True),                                             # a stitched field
    (527, 386, True),                                               # a cropped field
])
def test_field_range(cols, rows, flagged):
    meta = dict(OCT1_HEADER, Horizontal=[str(cols)], Vertical=[str(rows)])
    want = [f"field {cols} x {rows} pixels (1 Oct 1053-1100 x 769-774)"] if flagged else []
    assert kd.settings_differ(meta, (rows, cols)) == want


def test_size_read_against_header():
    meta = dict(OCT1_HEADER, Horizontal=["1054"], Vertical=["771"])
    assert kd.settings_differ(meta, (771, 1054)) == []
    assert kd.settings_differ(meta, (472, 1054)) == [
        "header field 1054 x 771, read 1054 x 472",
        "field 1054 x 472 pixels (1 Oct 1053-1100 x 769-774)"]
    del meta["Horizontal"]
    assert kd.settings_differ(meta, (771, 1054)) == ["header field missing x 771, read 1054 x 771"]


def test_oct1_sized_map_and_the_file_cut_short(tmp_path):
    """A synthetic map of a 1 Oct size reads 'as 1 Oct'; the same file cut short, as by an
    interrupted copy, is flagged."""
    d = tmp_path / "keyence readings 20261218"
    d.mkdir()
    p = d / "Plain2_B1_convex_1_Height.csv"
    write_scan(p, surface(10, 7, ny=771, nx=1054))
    (r,) = kd.run(d, tmp_path / "out")["scans"]
    assert (r["columns"], r["rows"], r["settings"]) == (1054, 771, "as 1 Oct")

    lines = p.read_bytes().split(b"\r\n")
    p.write_bytes(b"\r\n".join(lines[:-300]))                  # the last 299 rows lost
    res = kd.run(d, tmp_path / "out")
    (r,) = res["scans"]
    assert (r["columns"], r["rows"]) == (1054, 771 - 299)
    assert r["settings"] == ("header field 1054 x 771, read 1054 x 472; "
                             "field 1054 x 472 pixels (1 Oct 1053-1100 x 769-774)")
    assert kd.checks(res) == [f"{p.name}: settings differ from 1 Oct: {r['settings']}"]


def test_header_checks(tmp_path):
    d = tmp_path / "keyence readings 20261218"
    d.mkdir()
    write_scan(d / "FS0025_B1_convex_1_Height.csv", surface(10, 7), name="FS0025_B1_convex_2",
               date="2026-12-17 16:00:00", header={"Magnification": "80"})
    res = kd.run(d, tmp_path / "out")
    (r,) = res["scans"]
    assert r["settings"] == f"Magnification=80; {SMALL}"
    notes = kd.checks(res)
    assert len(notes) == 3
    assert "'FS0025_B1_convex_2'" in notes[0]
    assert "2026-12-17 16:00:00, not on 20261218" in notes[1]
    assert "Magnification=80" in notes[2]


def test_unreadable_file_is_listed_and_the_rest_written(tmp_path, capsys):
    d = tmp_path / "keyence readings 20261218"
    d.mkdir()
    write_scan(d / "Plain2_B1_convex_1_Height.csv", surface(10, 7))
    write_scan(d / "Plain2_B2_convex_1_Height.csv", surface(10, 7), header={"Unit": "um"})
    out = tmp_path / "out"
    assert kd.main([str(d), "--out", str(out)]) == 1
    text = capsys.readouterr().out
    assert "not read: Plain2_B2_convex_1_Height.csv: AssertionError" in text
    assert [r["blade"] for r in read_csv(out / "keyence_20261218_scans.csv")] == ["B1"]


def test_folder_errors(tmp_path, capsys):
    assert kd.main([str(tmp_path / "missing")]) == 2
    (tmp_path / "scans").mkdir()
    assert kd.main([str(tmp_path / "scans")]) == 2               # no date in the folder name
    assert kd.main([str(tmp_path / "scans"), "--session", "2026-12-18"]) == 2
    assert kd.main([str(tmp_path / "scans"), "--session", "20261218",
                    "--out", str(tmp_path / "out")]) == 1        # no scans
    assert not (tmp_path / "out").exists()


def test_docs13_command_runs(december, tmp_path):
    """The command in docs/13 section 3.5 runs from the repository root; flags and skipped files
    leave the exit status at 0."""
    cmds = [shlex.split(line.strip()) for line in DOC13.read_text(encoding="utf-8").splitlines()
            if line.strip().startswith("python3 reports/roughness_2026-09/src/keyence_december.py")]
    assert cmds, "docs/13 gives no keyence_december.py command"
    for c in cmds:
        args = [str(december) if a.startswith("keyence readings") else a for a in c[2:]]
        r = subprocess.run([sys.executable, c[1], *args, "--out", str(tmp_path / "out")],
                           cwd=ROOT, capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "check: " in r.stdout
        assert (tmp_path / "out" / "keyence_20261218_sets.csv").is_file()
