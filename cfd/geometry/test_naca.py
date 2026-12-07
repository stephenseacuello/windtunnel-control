"""Tests for cfd/geometry/naca.py.

    python3 -m pytest cfd/geometry/test_naca.py -q
    python3 cfd/geometry/test_naca.py              # without pytest

The equations are checked against properties that do not depend on this code: the 0012 thickness,
the 4412 and 23012 camber positions, thin-aerofoil theory for the mean lines (NACA 2412 zero-lift
angle -2.077 deg and quarter-chord moment -0.053; every 5-digit line's design lift coefficient 0.3;
zero moment for the reflex lines). The files are written, read back and compared. The fit is checked
on the real section (rebuild against section_v1.csv) and on synthetic NACA shapes it must recover.
"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import naca  # noqa: E402

trapezoid = getattr(np, "trapezoid", None) or np.trapz


def thin_aerofoil(spec, n=400001):
    """Thin-aerofoil theory: ideal lift coefficient, quarter-chord moment, zero-lift angle."""
    th = np.linspace(0.0, np.pi, n)
    _, dy, _ = naca.mean_line(0.5 * (1 - np.cos(th)), spec)
    A1 = 2 / np.pi * trapezoid(dy * np.cos(th), th)
    A2 = 2 / np.pi * trapezoid(dy * np.cos(2 * th), th)
    a_L0 = -1 / np.pi * trapezoid(dy * (np.cos(th) - 1), th)
    return {"cl_ideal": np.pi * A1, "cm_c4": np.pi / 4 * (A2 - A1), "alpha_L0_deg": np.degrees(a_L0)}


# ----------------------------------------------------------------------------- designations
def test_parse_designations():
    s = naca.parse("NACA 4412")
    assert (s.family, s.m, s.p, s.t) == (4, 0.04, 0.4, 0.12)
    assert naca.parse("0012").symmetric
    s = naca.parse("23012")
    assert (s.family, s.p, s.r, s.reflex) == (5, 0.15, 0.2025, False) and abs(s.cl - 0.3) < 1e-12
    s = naca.parse("naca23112")
    assert s.reflex and s.r == 0.2170 and s.k2_k1 == 0.00677
    s = naca.parse("43012")                       # L = 4: design lift coefficient 0.6, k1 doubled
    assert abs(s.cl - 0.6) < 1e-12 and abs(s.k1 - 2 * 15.957) < 1e-9
    for bad in ("4012", "0412", "0000", "12", "123456", "21112", "26012", "03012", "23212", "0012-34", "abcd"):
        try:
            naca.parse(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad} should be refused")


def test_cosine_spacing():
    x = naca.cosine_spacing(121)
    assert x[0] == 0.0 and x[-1] == 1.0 and np.all(np.diff(x) > 0)
    d = np.diff(x)
    assert d[0] < d[60] / 50 and d[-1] < d[60] / 50       # clustered at both edges
    assert np.allclose(x + x[::-1], 1.0)                   # symmetric about mid-chord


# ----------------------------------------------------------------------------- equations
def test_0012_max_half_thickness_is_006c_near_030c():
    for closed in (False, True):
        x = np.linspace(0, 1, 200001)
        yt = naca.half_thickness(x, 0.12, closed)
        i = int(np.argmax(yt))
        assert abs(yt[i] - 0.06) < 1e-4, yt[i]
        assert abs(x[i] - 0.30) < 0.005, x[i]
        prof = naca.profile("0012", 121, closed)
        assert np.allclose(prof.upper[:, 0], prof.lower[:, 0]) and np.allclose(prof.upper[:, 1], -prof.lower[:, 1])
        j = int(np.argmax(prof.upper[:, 1]))              # the generated points themselves
        assert abs(prof.upper[j, 1] - 0.06) < 2e-4 and abs(prof.upper[j, 0] - 0.30) < 0.01


def test_4412_mean_line_max_is_004c_at_040c():
    spec = naca.parse("4412")
    yc, dy, _ = naca.mean_line(np.array([0.4]), spec)
    assert abs(yc[0] - 0.04) < 1e-15 and abs(dy[0]) < 1e-15
    x = np.linspace(0, 1, 100001)
    yc = naca.mean_line(x, spec)[0]
    assert abs(yc.max() - 0.04) < 1e-12 and abs(x[np.argmax(yc)] - 0.4) < 1e-4
    assert abs(yc[0]) < 1e-15 and abs(yc[-1]) < 1e-15


def test_23012_mean_line_max_near_015c():
    x = np.linspace(0, 1, 200001)
    yc = naca.mean_line(x, naca.parse("23012"))[0]
    assert abs(x[np.argmax(yc)] - 0.15) < 0.002, x[np.argmax(yc)]
    assert abs(yc.max() - 0.0184) < 0.0002, yc.max()      # 1.84 % camber


def test_every_5digit_mean_line_peaks_at_its_p_and_ends_on_the_chord():
    x = np.linspace(0, 1, 400001)
    for code, (p, r, k1, k21) in naca.FIVE_DIGIT_MEAN_LINES.items():
        spec = naca.parse(f"{code}12")
        yc, dy, _ = naca.mean_line(x, spec)
        tol = 0.0005 if k21 else 0.0002
        assert abs(x[np.argmax(yc)] - p) < tol, (code, x[np.argmax(yc)])
        assert abs(yc[0]) < 1e-14 and abs(yc[-1]) < 1e-12, code
        # value and slope continuous at x = r
        a, b = naca.mean_line(np.array([r - 1e-9, r + 1e-9]), spec)[:2]
        assert abs(a[0] - a[1]) < 1e-8 and abs(b[0] - b[1]) < 1e-6, code


def test_5digit_constants_give_design_lift_03_and_reflex_zero_moment():
    for code, (p, r, k1, k21) in naca.FIVE_DIGIT_MEAN_LINES.items():
        th = thin_aerofoil(naca.parse(f"{code}12"))
        assert abs(th["cl_ideal"] - 0.3) < 0.01, (code, th["cl_ideal"])   # 0.300-0.308 from the tables
        if k21:
            assert abs(th["cm_c4"]) < 0.0015, (code, th["cm_c4"])          # reflex: designed for zero
        else:
            assert th["cm_c4"] < -0.003, (code, th["cm_c4"])
    assert abs(thin_aerofoil(naca.parse("23012"))["cl_ideal"] - 0.3) < 0.001
    assert abs(thin_aerofoil(naca.parse("43012"))["cl_ideal"] - 0.6) < 0.002


def test_2412_thin_aerofoil_values():
    th = thin_aerofoil(naca.parse("2412"))
    assert abs(th["alpha_L0_deg"] + 2.077) < 0.005, th          # textbook thin-aerofoil values
    assert abs(th["cm_c4"] + 0.053) < 0.001, th


def test_closed_trailing_edge_points_coincide():
    for des in ("0012", "4412", "23012", "23112"):
        prof = naca.profile(des, 121, closed_te=True)
        assert np.array_equal(prof.upper[-1], prof.lower[-1]) and np.array_equal(prof.upper[-1], [1.0, 0.0])
        loop = prof.loop()
        assert np.array_equal(loop[0], loop[-1])
        op = naca.profile(des, 121, closed_te=False)        # open: 0.021 t thick at x = 1
        gap = np.linalg.norm(op.upper[-1] - op.lower[-1])
        assert abs(gap - 0.021 * 0.12) < 1e-9, gap


def test_loop_order_and_points():
    n = 121
    for des in ("4412", "23012"):
        for closed in (False, True):
            prof = naca.profile(des, n, closed)
            loop = prof.loop()
            assert len(loop) == 2 * n - 1
            assert np.array_equal(loop[n - 1], [0.0, 0.0])             # leading edge once, in the middle
            assert np.all(prof.upper[1:-1, 1] > prof.lower[1:-1, 1])    # upper surface listed first
            x, y = loop[:, 0], loop[:, 1]
            assert 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) > 0   # counter-clockwise
            inner = loop[1:-1]
            assert len(np.unique(inner, axis=0)) == len(inner)          # no repeats inside the loop
            sw = naca.solidworks_loop(loop)
            assert np.array_equal(sw[0], sw[-1])                        # closed in SolidWorks
            assert len(sw) == (2 * n - 1 if closed else 2 * n)          # one repeat, only where needed
            assert np.all(np.abs(np.diff(sw, axis=0)).max(axis=1) > 0)  # consecutive points distinct


def test_fold_ratio():
    assert naca.fold_ratio(naca.parse("4412")) < 0.2
    assert naca.fold_ratio(naca.parse("23012")) < 0.2
    assert naca.fold_ratio(naca.parse("9140")) > 1.0                     # a valid designation can fold
    a, b = (naca.fold_ratio(naca.parse(d)) for d in ("2412", "2424"))
    assert abs(b / a - 2.0) < 1e-9                                       # proportional to t


# ----------------------------------------------------------------------------- placement and files
def test_placement():
    P = np.array([[0.0, 0.0], [1.0, 0.0], [0.25, 0.1]])
    Q = naca.place(P, 100.0, 90.0)
    assert np.allclose(Q[:, :2], [[0, 0], [0, 100], [-10, 25]]) and np.all(Q[:, 2] == 0)
    Q = naca.place(P, 50.0, -10.0, pivot=0.25, offset=(1.0, 2.0, 3.0))
    assert np.allclose(naca.place(np.array([[0.25, 0.0]]), 50.0, -10.0, 0.25, (1, 2, 3)), [[13.5, 2.0, 3.0]])
    assert Q[0, 1] > 2.0 and Q[1, 1] < 2.0                               # negative angle: nose up
    assert np.allclose(np.linalg.norm(Q[1, :2] - Q[0, :2]), 50.0)


def _run_cli(args):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = naca.main(args)
    return code, out.getvalue()


def test_files_parse_back():
    with tempfile.TemporaryDirectory() as tmp:
        cases = [("4412", ["--chord", "100", "--n", "121", "--closed-te"], True, (0, 0, 0)),
                 ("0012", ["--chord", "48", "--n", "61"], False, (0, 0, 0)),
                 ("23112", ["--chord", "75", "--n", "81", "--angle", "-12", "--pivot", "0.25",
                            "--offset", "5", "-3", "20", "--open-te"], False, (5, -3, 20))]
        for des, extra, closed, off in cases:
            code, text = _run_cli([des, *extra, "--out", tmp])
            assert code == 0 and "wrote" in text
            n = int(extra[extra.index("--n") + 1])
            chord = float(extra[extra.index("--chord") + 1])
            angle = float(extra[extra.index("--angle") + 1]) if "--angle" in extra else 0.0
            pivot = float(extra[extra.index("--pivot") + 1]) if "--pivot" in extra else 0.0
            spec = naca.parse(des)
            stem, dat_stem = naca.stems(spec, chord, n, closed, angle, pivot, off)
            prof = naca.profile(des, n, closed)
            loop = prof.loop()
            placed = naca.place(loop, chord, angle, pivot, off)
            # SolidWorks: X<tab>Y<tab>Z, mm, CRLF, closed loop
            swp = Path(tmp) / f"{stem}_solidworks.txt"
            raw = swp.read_bytes()
            lines = raw.split(b"\r\n")
            assert lines[-1] == b"" and all(b"\n" not in ln and ln.count(b"\t") == 2 for ln in lines[:-1])
            sw = naca.read_solidworks(swp)
            assert len(sw) == (2 * n - 1 if closed else 2 * n)
            assert np.allclose(sw[:2 * n - 1], placed, atol=1e-6) and np.array_equal(sw[0], sw[-1])
            assert np.allclose(sw[:, 2], off[2])
            # Selig: name line, then the unit-chord loop
            name, sel = naca.read_selig(Path(tmp) / f"{dat_stem}.dat")
            assert name.startswith(f"NACA {des}") and not name[0].isdigit()
            assert sel.shape == (2 * n - 1, 2) and np.allclose(sel, loop, atol=1e-6)
            assert abs(sel[:, 0].max() - 1.0) < 1e-3 and abs(sel[n - 1]).max() == 0.0
            # CSV: header and both coordinate sets
            c = naca.read_csv(Path(tmp) / f"{stem}.csv")
            assert tuple(c) == naca.CSV_COLUMNS and len(c["i"]) == 2 * n - 1
            assert c["surface"][0] == "upper" and c["surface"][n - 1] == "le" and c["surface"][-1] == "lower"
            assert np.allclose(np.c_[c["x_over_c"], c["y_over_c"]], loop, atol=1e-9)
            assert np.allclose(np.c_[c["x_mm"], c["y_mm"], c["z_mm"]], placed, atol=1e-6)
            assert np.allclose(c["x_station"], prof.stations(), atol=1e-9)


def test_cli_refuses_bad_input():
    for args in (["2012"], ["4412", "--offset", "1"], []):
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                naca.main(args)
            except SystemExit as e:
                assert e.code == 2
                continue
        raise AssertionError(f"{args} should exit with an error")


# ----------------------------------------------------------------------------- section fit
def test_section_rebuild_matches_section_csv_and_json():
    sec = naca.load_section(HERE / "section_v1.json")
    d = json.loads((HERE / "section_v1.json").read_text())
    assert sec["csv_check"]["n_points"] == d["outline_csv"]["n_points"]
    assert sec["csv_check"]["max_distance_m"] < 1e-8               # CSV points lie on the rebuilt outline
    fr = naca.chord_frame(sec, "B")
    assert abs(fr["c"] - d["dimensions"]["chord_other_definitions_m"]["midline_tip_to_tip (end-face midpoints)"]) < 1e-9
    L = np.linalg.norm(np.diff(sec["mean"], axis=0), axis=1).sum()
    assert abs(L - d["dimensions"]["arc_length_m"]["midline"]) < 1e-7
    desc = naca.describe_mean_line(fr)
    assert abs(desc["turning_deg"] - d["dimensions"]["tangent_turning_tip_to_tip_deg"]) < 0.01
    w = np.linalg.norm(sec["outer"] - sec["inner"], axis=1)
    assert np.allclose(w, d["model"]["wall_m"], rtol=1e-12)


def test_fit_recovers_known_profiles():
    for m, p, t in ((0.04, 0.4, 0.12), (0.30, 0.25, 0.05)):
        line = naca.naca4_line(m, p, 801)
        got = naca.fit_mean_line(line)
        assert abs(got["m"] - m) < 0.002 and abs(got["p"] - p) < 0.005, (m, p, got)
        assert got["rms_over_c"] < 2e-4
        ring = naca.naca4_ring(m, p, t, 201)
        starts = [(mm, pp, tt) for mm in (0.1, 0.4) for pp in (0.2, 0.5, 0.8) for tt in (0.04, 0.1)]
        mf, pf, tf = naca.fit_outline(ring, starts)
        assert abs(mf - m) < 0.003 and abs(pf - p) < 0.01 and abs(tf - t) < 0.003, (m, p, t, mf, pf, tf)
    h = 0.02
    t_lin = naca.fit_thickness(h)
    x = np.linspace(0, 1, 10001)
    f = naca.half_thickness(x, 1.0)
    assert abs(np.sum((t_lin * f - h) * f)) < 1e-9                    # normal equation holds


def test_committed_fit_and_doc_agree():
    """The fit JSON is generated; NACA.md quotes it. If either changes alone, this fails."""
    fj = HERE / "naca_out" / "fit_section_v1.json"
    doc = HERE / "NACA.md"
    if not fj.exists():
        return
    r = json.loads(fj.read_text())
    b = r["best"]
    o = r["orientations"][f"le_at_{b['le_end']}"]
    assert r["representable"] is False and b["m"] > 0.095
    assert r["source"]["sha256"] == hashlib.sha256((HERE / "section_v1.json").read_bytes()).hexdigest()
    if not doc.exists():
        return
    text = doc.read_text()
    nf, cd, ml = o["fit_outline_no_fold"], o["closest_valid_designation"], o["mean_line"]
    quoted = [f"{b['m']:.3f}", f"{b['p']:.3f}", f"{b['t']:.3f}", f"{100 * b['rms_over_c']:.2f}",
              f"{100 * b['max_over_c']:.1f}", f"{b['fold_ratio']:.1f}",
              f"{nf['m']:.3f}", f"{nf['p']:.3f}", f"{nf['t']:.3f}", f"{100 * nf['rms_over_c']:.2f}",
              f"NACA {cd['designation']}", f"{100 * cd['rms_over_c']:.1f}",
              f"{ml['max_camber_over_c']:.3f}", f"{ml['turning_deg']:.1f}",
              f"{r['section']['chord_line']['chord_mm']:.2f}", f"{100 * r['section']['thickness']['t_over_c']:.2f}"]
    missing = [q for q in quoted if q not in text]
    assert not missing, f"NACA.md does not quote {missing} from {fj.name}"


if __name__ == "__main__":
    tests = [(k, v) for k, v in globals().items() if k.startswith("test_") and callable(v)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except Exception as exc:                # report every failure, then exit non-zero
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(tests) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
