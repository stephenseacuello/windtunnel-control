"""
test_december_session_check.py — the December session check, tested on the 1 Oct files.

    cd tests && python3 -m pytest test_december_session_check.py -v

scripts/december_session_check.py runs at the tunnel after each December sweep
(docs/13_december_round.md §9.1). No December file exists yet, so it is tested on the 1 Oct
session, whose results are published in
reports/roughness_2026-09/out/URI_VAWT_Texture_Data_2026-10-01_rev2/4_derived/:

  · rotor speed at every load step, rotor_speed_by_dwell.csv, all eight runs. The table is
    written to 6 significant figures, so speeds must agree within 1e-5 relative, and the steps
    without a speed must be the same steps;
  · peak power, peak_power_by_run.csv: P_max (the largest step) exactly; the summary's
    p_max_fit_w within 1e-4 W of the table's p_fit_w, which the 1 Oct report refitted from the
    4-decimal points file (the rig fitted unrounded readings);
  · clock offsets and generator constants, generator_by_run.csv;
  · the stop rule: the four same-mounting LEVELs that docs/13 §9 quotes.

Every 1 Oct run passes every row but Air: no tunnel node was connected on 1 Oct.

The failure modes are made from 1 Oct files. In memory, from a 1 Oct record: a silent set point,
a record that stops early or pauses, a clock 120 s, 1200 s or 5 h 40 s off, two pulses per
revolution, half the pulses at one set point, no pulses, no voltage channel. As copies of 1 Oct run files under
December names: a changed protocol, `limited_by` values §9 does not accept, the Drive, Load and
Air rows, a header written before the sweep finished, a wrong --previous, and empty or cut files.

Needs pandas, so it runs with the system python3; skipped where pandas is missing (the
repository's venv).
"""

import csv
import gzip
import re
import shlex
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

pd = pytest.importorskip("pandas")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import december_session_check as dsc    # noqa: E402
import data as D                         # noqa: E402  on sys.path through the script
import sweep_core as sc                  # noqa: E402
import tacho                             # noqa: E402

DERIVED = (ROOT / "reports" / "roughness_2026-09" / "out"
           / "URI_VAWT_Texture_Data_2026-10-01_rev2" / "4_derived")
RUNS = [f"v1_{s}{r}_20261001" for s in ("smooth", "Ra20", "Ra40", "Ra80")
        for r in ("", "_repeat")]
# docs/13 §9, Basis: compare_blades on each set's run 1 against its run 2, on one mounting
LEVELS_1OCT = {"smooth": 0.96, "Ra20": -1.06, "Ra40": 0.83, "Ra80": 0.99}
BASE = "v1_Ra40_20261001"           # FS 0.10 run 1: no missed pulses, the failure tests' base
FS010 = "v1_FS010_m1_20261218"      # BASE's files under a December name
# Made up: the air lines blade_sweep.py writes with the tunnel node connected
# (sweep_core.ambient_meta), in place of 1 Oct's "air,not recorded — no tunnel node connected"
NODE = {"air": None, "air_temp_c": "21.40", "air_pressure_pa": "101250",
        "air_density_kg_m3": "1.2040", "air_temp_offset": "-19.60 C applied"}


@pytest.fixture(scope="module")
def checked():
    """The check on every 1 Oct run with its logger record."""
    return {stem: dsc.check(stem, logger=tacho.raw_path(stem)) for stem in RUNS}


@pytest.fixture(scope="module")
def published():
    return {n: pd.read_csv(DERIVED / f"{n}.csv")
            for n in ("rotor_speed_by_dwell", "peak_power_by_run", "generator_by_run")}


@pytest.fixture(scope="module")
def base():
    raw = dsc.read_logger(tacho.raw_path(BASE))
    return raw, dsc.check(BASE, logger=raw)


def statuses(res):
    return {c.name: c.status for c in res["checks"]}


def fails(res):
    return {c.name for c in res["checks"] if c.status == "FAIL"}


def text(res, name):
    return next(c.text for c in res["checks"] if c.name == name)


def action(res, name):
    return next(c.action for c in res["checks"] if c.name == name)


def same(a, b, rtol):
    """Equal within rtol where both are numbers, and blank in the same places."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return (np.array_equal(np.isnan(a), np.isnan(b))
            and np.allclose(a[~np.isnan(a)], b[~np.isnan(b)], rtol=rtol, atol=0))


def copy_run(logs, src, dst, header=NODE, summary=None):
    """The 1 Oct run `src` as `dst` in the folder `logs`. Its summary's header lines are set
    from `header` ({key: value}; None drops the line) and each summary row is passed to
    `summary` (a function on the row's dict)."""
    for k in ("summary", "points", "trace"):
        shutil.copy(dsc.LOGS / f"sweep_{src}_{k}.csv", logs / f"sweep_{dst}_{k}.csv")
    f = logs / f"sweep_{dst}_summary.csv"
    lines = f.read_text(encoding="utf-8").splitlines(True)
    head = [x for x in lines if x.startswith("#")
            and x[1:].split(",", 1)[0].strip() not in header]
    head += [f'# {k},"{v}"\n' if "," in v else f"# {k},{v}\n"
             for k, v in header.items() if v is not None]
    rows = list(csv.DictReader([x for x in lines if not x.startswith("#")]))
    for r in rows if summary else ():
        summary(r)
    with f.open("w", newline="", encoding="utf-8") as fh:
        fh.writelines(head)
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return logs


# ═══════════════════════════════════════════════════════════════════════════
# THE 1 OCT FILES: what was published must come back
# ═══════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("stem", ["v1_Ra20_repeat_20261001", "v1_smooth_repeat_20261001"])
def test_logger_reader_is_tacho_load_raw(stem, tmp_path):
    """read_logger repeats tacho.load_raw with a path: same arrays, also from the export as
    saved (.csv). Ra20 run 2 has two "Resume" segments; Plain run 2 is named without _RPM."""
    ref = tacho.load_raw(stem)
    plain = tmp_path / "export.csv"
    with gzip.open(tacho.raw_path(stem), "rb") as src, open(plain, "wb") as dst:
        shutil.copyfileobj(src, dst)
    for path in (tacho.raw_path(stem), plain):
        raw = dsc.read_logger(path)
        for k in ("t", "tach", "v_daq"):
            assert np.array_equal(raw[k], ref[k]), (path.name, k)
        assert raw["fs"] == ref["fs"]


def test_speeds_reproduce_the_published_table(checked, published):
    pub = published["rotor_speed_by_dwell"]
    total = 0
    for stem, res in checked.items():
        st, q = res["steps"], pub[pub.run_name == stem].reset_index(drop=True)
        assert len(st) == len(q), stem
        assert (st.fan_rpm.to_numpy() == q.fan_rpm_cmd.to_numpy()).all(), stem
        for c in ("demand_a", "volts", "amps", "watts"):
            assert same(st[c], q[c], 1e-9), (stem, c)
        assert same(st.rotor_rpm_tacho, q.rotor_rpm, 1e-5), stem
        assert same(st.rotor_rpm_early_tacho, q.rotor_rpm_early, 1e-5), stem
        assert (st.speed_ok.to_numpy() == q.speed_ok.to_numpy()).all(), stem
        lam = (2 * np.pi * st.rotor_rpm_tacho / 60 * sc.ROTOR_RADIUS_M
               / D.wind(st.fan_rpm.to_numpy(float)))
        assert same(lam, q.tip_speed_ratio, 1e-5), stem
        total += len(st)
    assert total == 2754 == len(pub)                  # docs/13 §1: 2,754 load steps


def test_alignment_and_generator_match_the_published_fits(checked, published):
    gen = published["generator_by_run"].set_index("run_name")
    for stem, res in checked.items():
        f, g = res["fit"], gen.loc[stem]
        assert abs(f["offset"] - g.clock_offset_s) < 0.005, stem
        assert abs(f["offset_speed_model"] - g.clock_offset_speed_model_s) < 0.005, stem
        assert abs(f["r_voltage"] / g.r_voltage - 1) < 1e-5, stem
        # the published k is fitted over every step, the check's over the steps that keep a
        # speed: identical where every step keeps one, within 0.5 % elsewhere
        every = bool(res["steps"].has_speed.all())
        assert abs(f["k"] / g.k_v_per_rpm - 1) < (1e-5 if every else 5e-3), stem
        # the speed-model offset is printed beside the voltage's
        assert f"speed model {f['offset_speed_model']:+.2f} s" in text(res, "clock alignment")


def test_peak_power_reproduces_the_published_table(checked, published):
    pub = published["peak_power_by_run"]
    for stem, res in checked.items():
        pk, q = res["peaks"], pub[pub.run_name == stem].reset_index(drop=True)
        assert (pk.fan_rpm.to_numpy() == q.fan_rpm_cmd.to_numpy()).all(), stem
        assert np.array_equal(pk.p_max_w.to_numpy(), q.p_max_w.to_numpy()), stem
        assert np.array_equal(pk.i_at_p_max_a.to_numpy(), q.i_at_p_max_a.to_numpy()), stem
        assert np.abs(pk.p_max_fit_w.to_numpy() - q.p_fit_w.to_numpy()).max() < 1e-4, stem
        assert np.array_equal(pk.p_max_w.to_numpy(), pk.p_max_raw_w.to_numpy()), stem
        assert statuses(res)["peak power"] == "PASS"


def test_every_1oct_run_passes_but_air(checked):
    """1 Oct had no tunnel node: Air fails, with §9's action. Every other row passes."""
    for stem, res in checked.items():
        s = statuses(res)
        assert fails(res) == {"air"}, (stem, s)
        assert text(res, "air") == "not recorded — no tunnel node connected"
        assert "reference thermometer and barometer" in action(res, "air")
        for name in ("protocol", "drive", "load", "set points", "limited_by", "clock alignment",
                     "generator constant", "logger record", "rotor speed", "peak power"):
            assert s[name] == "PASS", (stem, name)
        assert "not connected" in text(res, "rig pulse input")


def test_the_gap_check_on_the_1oct_files(checked):
    """The numbers docs/13 §9.1 quotes. Five steps that tacho's speed_ok keeps span a long
    pulse gap; their speeds are 22-95 % below what the voltage implies. Without them, every set
    point keeps 84.6 % or more of its steps (22 of 26 at the worst; the limit is 75 %) and agrees
    with the voltage within -0.8 to +6.4 % (the limit is 15 %)."""
    removed, fractions, vs_v = [], [], []
    for stem, res in checked.items():
        st, sp = res["steps"], res["set_points"]
        for r in st[st.speed_ok & ~st.has_speed].itertuples():
            removed.append((stem, r.fan_rpm, r.gap_ratio, r.t_daq,
                            r.rotor_rpm_tacho / r.rotor_rpm_from_voltage - 1, res["pulses"]))
        fractions += list(sp.with_speed / sp.steps)
        vs_v += list(sp.vs_voltage)
    assert len(removed) == 5
    assert {r[0].split("_")[1] for r in removed} == {"smooth", "Ra20"}      # Plain, FS 0.05
    assert {r[1] for r in removed} == {1700}
    for stem, rpm, ratio, t_daq, dev, tp in removed:
        assert ratio > 10, stem
        k = np.searchsorted(tp, t_daq)                 # the gap around the window
        assert 1.3 < np.diff(tp[k - 8:k + 8]).max() < 2.5, stem
        assert -0.95 < dev < -0.22, stem
    assert min(fractions) == 22 / 26
    assert -0.008 < min(vs_v) and max(vs_v) < 0.064


@pytest.mark.parametrize("rotor", sorted(LEVELS_1OCT))
def test_stop_rule_gives_the_docs13_levels(rotor):
    c, d = dsc.stop_rule(f"v1_{rotor}_repeat_20261001", f"v1_{rotor}_20261001")
    assert d["level_pct"] == LEVELS_1OCT[rotor]
    assert c.status == "PASS" and d["n"] == 14 and d["column"] == "p_max_fit_w"


# ═══════════════════════════════════════════════════════════════════════════
# THE STOP RULE ON PLAIN2 RUNS: copies of the 1 Oct Plain files under December names
# ═══════════════════════════════════════════════════════════════════════════

def plain2(logs, scale=None):
    """Plain run 1 (15:50 EDT) as v1_Plain2_m1_20261218 and Plain run 2 (16:50) as m2, with m2's
    p_max_fit_w multiplied by `scale`."""
    copy_run(logs, "v1_smooth_20261001", "v1_Plain2_m1_20261218")
    copy_run(logs, "v1_smooth_repeat_20261001", "v1_Plain2_m2_20261218",
             summary=None if scale is None else lambda r: r.update(
                 p_max_fit_w=f"{float(r['p_max_fit_w']) * scale:.6f}"))
    return logs


@pytest.mark.parametrize("scale, level, status", [(1.0, 0.96, "PASS"), (1.02, 2.98, "PASS"),
                                                  (1.03, 3.99, "FAIL"), (0.96, -3.08, "FAIL")])
def test_stop_rule_on_plain2(tmp_path, capsys, scale, level, status):
    logs = plain2(tmp_path, scale)
    res = dsc.check("v1_Plain2_m2_20261218", previous="v1_Plain2_m1_20261218", logs=logs)
    assert res["stop_rule"]["level_pct"] == pytest.approx(level, abs=0.011)
    assert statuses(res)["stop rule"] == status
    code = dsc.main(["v1_Plain2_m2_20261218", "--previous", "v1_Plain2_m1_20261218",
                     "--logs", str(logs)])
    out = capsys.readouterr().out
    assert code == (0 if status == "PASS" else 1)
    assert ("STOP (§9)" in out) == (status == "FAIL")


def test_plain2_without_previous(tmp_path):
    logs = plain2(tmp_path)
    (logs / "sweep_v1_Plain2_m0_20261218_points.csv").write_bytes(b"")    # unreadable: skipped
    later = dsc.check("v1_Plain2_m2_20261218", logs=logs)
    assert statuses(later)["stop rule"] == "FAIL"
    assert text(later, "stop rule").endswith(": v1_Plain2_m1_20261218")
    first = dsc.check("v1_Plain2_m1_20261218", logs=logs)
    assert statuses(first)["stop rule"] == "NOTE"


def test_previous_must_be_an_earlier_plain2_run(tmp_path, capsys):
    """A typo in --previous must neither pass the stop rule nor stop the session: this run, a run
    of another set, a later run or a missing one is exit 2."""
    logs = plain2(tmp_path)
    copy_run(logs, BASE, FS010)
    m1, m2 = "v1_Plain2_m1_20261218", "v1_Plain2_m2_20261218"
    for run, prev, why in ((m2, m2, "is this run"),
                           (m2, FS010, "is not a Plain2 run"),
                           (m1, m2, "not before this run"),
                           (m2, "v1_Plain2_m9_20261218", "not found")):
        assert dsc.main([run, "--previous", prev, "--logs", str(logs)]) == 2, prev
        assert why in capsys.readouterr().err, prev


def test_a_previous_other_than_the_latest_is_a_note(tmp_path):
    """§9 compares a repeat after a failed stop rule with the Plain2 run before the failed one:
    allowed, with a NOTE that names the latest."""
    logs = plain2(tmp_path)
    copy_run(logs, "v1_Ra20_20261001", "v1_Plain2_m3_20261218")         # starts after m2
    res = dsc.check("v1_Plain2_m3_20261218", previous="v1_Plain2_m1_20261218", logs=logs)
    s = statuses(res)
    assert s["previous"] == "NOTE"
    assert "not the latest Plain2 run before this one, v1_Plain2_m2_20261218" in text(
        res, "previous")
    assert s["stop rule"] in ("PASS", "FAIL") and res["stop_rule"]["n"] == 14
    latest = dsc.check("v1_Plain2_m3_20261218", previous="v1_Plain2_m2_20261218", logs=logs)
    assert "previous" not in statuses(latest)


def test_a_comparison_of_other_runs_is_not_a_stop():
    res = dsc.check("v1_Ra40_repeat_20261001", previous="v1_Ra40_20261001")
    assert statuses(res)["comparison"] == "NOTE" and "stop rule" not in statuses(res)


# ═══════════════════════════════════════════════════════════════════════════
# THE RUN FILES: copies of a 1 Oct run under a December name
# ═══════════════════════════════════════════════════════════════════════════

def test_a_changed_protocol_fingerprint(tmp_path, capsys):
    logs = copy_run(tmp_path, BASE, FS010, header=dict(NODE, protocol="8cfbc0b85199"))
    assert dsc.main([FS010, "--logs", str(logs)]) == 1
    out = capsys.readouterr().out
    assert re.search(r"FAIL +protocol: protocol 8cfbc0b85199, expected 94bed28333f7", out)
    assert "- protocol: void: check the flags and repeat the run" in out


def test_limited_by_values_section_9_does_not_accept(tmp_path):
    """`ceiling` gets §9's action (a higher --max-amps); any other value, here a blank, is to be
    checked, not repeated that way."""
    def odd(r):
        r["limited_by"] = {900: "ceiling", 1000: ""}.get(int(float(r["fan_rpm_cmd"])),
                                                         r["limited_by"])
    res = dsc.check(FS010, logs=copy_run(tmp_path, BASE, FS010, summary=odd))
    assert fails(res) == {"limited_by"}
    assert text(res, "limited_by").endswith("not accepted at 900 rpm (ceiling), 1000 rpm (blank)")
    assert action(res, "limited_by") == (
        "`ceiling`: repeat with a higher --max-amps (§9); blank: not a value §9 names; check the "
        "run's summary and terminal output")


@pytest.mark.parametrize("lines, row, status, says", [
    ({}, "air", "FAIL", "reference thermometer and barometer"),
    (NODE, "air", "PASS", ""),
    (dict(NODE, air_temp_offset="NOT SET — this board reads ~20 C high"), "air", "FAIL",
     "reference thermometer and barometer"),
    (dict(NODE, drive_actual_signals="5310=102;5311=104  ⚠ EXPECTED 103 (OUTPUT FREQ)."),
     "drive", "FAIL", "the run stands"),
    (dict(NODE, instrument_check="no recorded identity"), "load", "FAIL",
     "restore `load.identity`"),
    (dict(NODE, instrument_check="no recorded identity",
          instrument="Chroma,63004-150-60,630041501115,2.01"), "load", "FAIL",
     "the run stands only on 1 Oct's load"),
    (dict(NODE, instrument_check="MISMATCH — recorded 630041501113, ran on 630041501115"),
     "load", "FAIL", "void the run"),
])
def test_the_header_rows(tmp_path, lines, row, status, says):
    """§9's Drive, Load and Air rows, from the header lines its grep shows ({}: 1 Oct's)."""
    res = dsc.check(FS010, logs=copy_run(tmp_path, BASE, FS010, header=lines))
    assert statuses(res)[row] == status
    assert fails(res) == ({row} if status == "FAIL" else set())
    assert says in action(res, row)


def test_a_header_read_before_the_sweep_finished(tmp_path):
    """During the sweep, the files carry sweep_core.protocol's header; blade_sweep.py adds the
    drive, load and air lines just before `protocol fingerprint: …`. One FAIL says so."""
    during = sc.protocol(sc.settings(), 0.5, "low")
    assert [c.name for c in dsc.check_header(during)] == ["header"]
    logs = copy_run(tmp_path, BASE, FS010, header={k: None for k in (
        "air", "instrument_check", "drive_actual_signals")})
    res = dsc.check(FS010, logs=logs)
    assert fails(res) == {"header"} and not {"drive", "load", "air"} & set(statuses(res))
    assert "protocol fingerprint" in action(res, "header")


def test_empty_or_cut_files(tmp_path, capsys):
    """blade_sweep.py rewrites the trace after `clean shutdown`: an empty one is a NOTE. An empty,
    header-only or cut summary or points file is exit 2, not a traceback."""
    logs = copy_run(tmp_path, BASE, FS010)
    trace = logs / f"sweep_{FS010}_trace.csv"
    trace.write_bytes(b"")
    res = dsc.check(FS010, logs=logs)
    assert text(res, "rig pulse input").startswith("trace unreadable")
    assert dsc.main([FS010, "--logs", str(logs)]) == 0
    trace.write_text("# blade,v1_Ra40\n", encoding="utf-8")
    assert text(dsc.check(FS010, logs=logs), "rig pulse input").startswith("trace unreadable")

    def hashes(b):
        return b"".join(x for x in b.splitlines(True) if x.startswith(b"#"))

    def columns_only(b):
        return b[:b.index(b"\n", b.index(b"fan_rpm_cmd")) + 1]

    def cut_in_a_character(b):
        return b[:b.index("—".encode()) + 1]

    for k, cut, why in (("summary", hashes, "EmptyDataError"),
                        ("summary", columns_only, "no rows"),
                        ("summary", cut_in_a_character, "UnicodeDecodeError"),
                        ("points", lambda b: b"", "EmptyDataError")):
        copy_run(tmp_path, BASE, FS010)
        f = logs / f"sweep_{FS010}_{k}.csv"
        f.write_bytes(cut(f.read_bytes()))
        assert dsc.main([FS010, "--logs", str(logs)]) == 2, (k, why)
        err = capsys.readouterr().err
        assert "cannot check" in err and why in err and "Traceback" not in err, (k, why)


# ═══════════════════════════════════════════════════════════════════════════
# WHAT GOES WRONG WITH A TACHOMETER, made from a 1 Oct record
# ═══════════════════════════════════════════════════════════════════════════

def set_point_span(res, rpm):
    g = res["steps"][res["steps"].fan_rpm == rpm]
    return g.t_daq.min() - 2.0, g.t_daq.max() + 0.5


def test_a_silent_set_point_has_too_few_pulses(base):
    """tacho's speed_ok passes every step of a silent set point (about 2 rpm, interpolated across
    the gap); the gap check gives none, and the other set points are unaffected."""
    raw, ok = base
    a, b = set_point_span(ok, 1200)
    tach = raw["tach"].copy()
    tach[(raw["t"] >= a) & (raw["t"] <= b)] = -1.5
    res = dsc.check(BASE, logger=dict(raw, tach=tach))
    st = res["steps"][res["steps"].fan_rpm == 1200]
    assert st.speed_ok.all() and (st.rotor_rpm_tacho < 5).all()
    assert not st.has_speed.any()
    sp = res["set_points"].set_index("fan_rpm")
    assert sp.too_few_pulses.to_dict() == {r: r == 1200 for r in dsc.SET_POINTS}
    assert not sp.off_voltage.any()
    s = statuses(res)
    assert s["rotor speed"] == "FAIL" and s["generator constant"] == "PASS"
    assert "1200 rpm: too few pulses" in text(res, "rotor speed")


def test_half_the_pulses_at_one_set_point(base):
    """Every other pulse lost through one set point: the local interval doubles with it, so the
    gap check keeps every step, but the speed is half what the voltage implies."""
    raw, ok = base
    a, b = set_point_span(ok, 1200)
    x, t = raw["tach"].copy(), raw["t"]
    up = np.where((x[:-1] < tacho.THRESHOLD_V) & (x[1:] >= tacho.THRESHOLD_V))[0] + 1
    for i in up[(t[up] >= a) & (t[up] <= b)][::2]:
        while x[i] >= tacho.THRESHOLD_V:
            x[i] = -1.5
            i += 1
    res = dsc.check(BASE, logger=dict(raw, tach=x))
    sp = res["set_points"].set_index("fan_rpm")
    assert sp.off_voltage.to_dict() == {r: r == 1200 for r in dsc.SET_POINTS}
    assert not sp.too_few_pulses.any() and abs(sp.vs_voltage[1200] + 0.5) < 0.02
    assert abs(res["fit"]["k"] / ok["fit"]["k"] - 1) < 0.005       # the robust fit drops them
    s = statuses(res)
    assert s["rotor speed"] == "FAIL" and s["generator constant"] == "PASS"
    assert "1200 rpm: median speed -50 % from the voltage's" in text(res, "rotor speed")


def test_the_set_point_limits():
    """by_set_point's two limits, just inside and just outside: 75 % of a set point's steps with
    a speed, and their median speed within 15 % of the voltage's. Made-up steps, 20 a set point."""
    rows = [dict(fan_rpm=cmd, t_daq=float(i), has_speed=i < n,
                 rotor_rpm=100.0 * ratio if i < n else np.nan, rotor_rpm_from_voltage=100.0)
            for cmd, n, ratio in ((500, 15, 1.0), (600, 14, 1.0), (700, 20, 0.86),
                                  (800, 20, 0.84), (900, 20, 1.14), (1000, 20, 1.16))
            for i in range(20)]
    sp = dsc.by_set_point(pd.DataFrame(rows), np.array([]), np.array([]), 1.0)
    assert sp.set_index("fan_rpm").too_few_pulses.to_dict() == {
        500: False, 600: True, 700: False, 800: False, 900: False, 1000: False}
    assert sp.set_index("fan_rpm").off_voltage.to_dict() == {
        500: False, 600: False, 700: False, 800: True, 900: False, 1000: True}


def test_a_record_that_stops_early(base):
    raw, ok = base
    keep = raw["t"] < set_point_span(ok, 1600)[0]
    res = dsc.check(BASE, logger=dict(raw, t=raw["t"][keep], tach=raw["tach"][keep],
                                      v_daq=raw["v_daq"][keep]))
    assert abs(res["fit"]["offset"] - ok["fit"]["offset"]) <= 0.05   # on the steps it covers
    sp = res["set_points"].set_index("fan_rpm")
    assert sp.too_few_pulses.to_dict() == {r: r >= 1600 for r in dsc.SET_POINTS}
    assert statuses(res)["rotor speed"] == "FAIL"
    assert "steps outside it" in text(res, "logger record")


def test_a_recording_pause(base):
    """A pause through most of a set point: its steps lose their speed to the pulse gap (the
    record holds no samples there), and the record check says where the pause was."""
    raw, ok = base
    a, b = set_point_span(ok, 1000)
    a, b = a + 4.0, b - 2.0
    keep = (raw["t"] < a) | (raw["t"] > b)
    segs = [dict(t_start=raw["t"][0], seconds=a - raw["t"][0], kept=True),
            dict(t_start=b, seconds=raw["t"][-1] - b, kept=True)]
    res = dsc.check(BASE, logger=dict(raw, t=raw["t"][keep], tach=raw["tach"][keep],
                                      v_daq=raw["v_daq"][keep], segments=segs))
    sp = res["set_points"].set_index("fan_rpm")
    assert sp.too_few_pulses.to_dict() == {r: r == 1000 for r in dsc.SET_POINTS}
    assert statuses(res)["logger record"] == "NOTE"
    assert "recording paused" in text(res, "logger record")


@pytest.mark.parametrize("shift", [120.0, 5 * 3600 + 40.0])
def test_a_logger_clock_off(base, shift):
    """120 s off, or 5 h 40 s (a clock on another time zone): the check fails, prints where the
    voltage matches, and passes with that --clock-offset."""
    raw, ok = base
    late = dict(raw, t=raw["t"] + shift)
    res = dsc.check(BASE, logger=late)
    assert statuses(res)["clock alignment"] == "FAIL" and res["steps"] is None
    m = re.search(r"--clock-offset (\S+)", text(res, "clock alignment"))
    assert m and abs(float(m.group(1)) - (shift + ok["fit"]["offset"])) < 0.1
    fixed = dsc.check(BASE, logger=late, clock_offset=float(m.group(1)))
    assert fails(fixed) == {"air"}
    assert same(fixed["steps"].rotor_rpm, ok["steps"].rotor_rpm, 1e-6)


def test_a_logger_clock_off_beyond_the_search(base):
    raw, _ = base
    res = dsc.check(BASE, logger=dict(raw, t=raw["t"] + 1200.0))
    assert text(res, "clock alignment").endswith(
        "no voltage match at r ≥ 0.99 within ±15 min of the logger's time stamps or of "
        "whole-hour shifts of them up to ±5 h")


def test_two_pulses_per_revolution(base):
    raw, _ = base
    tp0, _ = tacho.pulses(raw, repair=False)
    tach = raw["tach"].copy()
    for i in np.searchsorted(raw["t"], (tp0[:-1] + tp0[1:]) / 2):
        tach[i - 1], tach[i:i + 4] = -1.5, 0.0
    res = dsc.check(BASE, logger=dict(raw, tach=tach))
    assert abs(res["fit"]["k"] / 0.0314 - 0.5) < 0.02
    s = statuses(res)
    assert s["generator constant"] == "FAIL" and s["rotor speed"] == "FAIL"


def test_no_pulses(base):
    raw, _ = base
    res = dsc.check(BASE, logger=dict(raw, tach=np.full_like(raw["tach"], -1.5)))
    assert statuses(res)["rotor speed"] == "FAIL"
    assert text(res, "rotor speed").startswith("0 tachometer pulses")


def test_no_voltage_channel(base):
    raw, _ = base
    noise = np.random.default_rng(1).normal(0, 0.01, len(raw["t"]))
    res = dsc.check(BASE, logger=dict(raw, v_daq=noise))
    assert statuses(res)["clock alignment"] == "FAIL"


# ═══════════════════════════════════════════════════════════════════════════
# THE COMMAND LINE AND THE DOCUMENT
# ═══════════════════════════════════════════════════════════════════════════

def test_command_line(tmp_path, capsys, monkeypatch):
    logger = str(tacho.raw_path(BASE))
    out_csv = tmp_path / "steps.csv"
    logs = copy_run(tmp_path, BASE, BASE)                          # with the node's air lines
    assert dsc.main([BASE, "--logger", logger, "--logs", str(logs), "--csv", str(out_csv)]) == 0
    out = capsys.readouterr().out
    assert re.search(r"PASS +rotor speed", out)
    assert "Not checked here: §9's Fan row; run its fan-current command.\n  Nothing to act on." in out
    t = pd.read_csv(out_csv)
    assert len(t) == 345 and t.has_speed.all() and t.run_name.eq(BASE).all()

    assert dsc.main([BASE, "--logger", logger]) == 1               # 1 Oct: no air lines
    out = capsys.readouterr().out
    assert "Before the next mounting:\n  - air: write the air temperature" in out

    assert dsc.main([BASE, "--logs", str(logs)]) == 0              # no logger: not checked
    assert "NOT CHECKED rotor speed" in capsys.readouterr().out

    assert dsc.main(["v1_none_20261001"]) == 2                     # no sweep files
    bad = tmp_path / "other_export.csv"
    bad.write_text("Time,Volt\n0,1\n")
    assert dsc.main([BASE, "--logger", str(bad)]) == 2             # not the 1 Oct export
    assert "not the 1 Oct export" in capsys.readouterr().err

    def broken(*a, **k):
        raise RuntimeError("a bug")
    monkeypatch.setattr(dsc, "peak_table", broken)
    assert dsc.main([BASE]) == 3                                   # the check itself failed
    err = capsys.readouterr().err
    assert "RuntimeError: a bug" in err and "the check itself failed" in err


def test_the_documented_commands_parse():
    doc = (ROOT / "docs" / "13_december_round.md").read_text(encoding="utf-8")
    cmds = re.findall(r"^python3 scripts/december_session_check\.py ((?:[^\n]*\\\n)*[^\n]*)",
                      doc, re.M)
    assert len(cmds) >= 2
    for c in cmds + [dsc.__doc__.split("december_session_check.py ", 2)[2].split("\n\n")[0]]:
        a = dsc.build_parser().parse_args(shlex.split(c.replace("\\\n", " ").replace("\\\\", "")))
        assert a.run.startswith("v1_Plain2_")


def test_constants_agree_with_their_sources(published):
    """The fingerprints, drive signals and load docs/13 §9 requires are what sweep_core's
    campaign produces and every 1 Oct header holds; the radius, set points and 1 Oct generator
    constants are those of the code and the published table."""
    meta = sc.protocol(sc.settings(), 0.5, "low")
    assert {k: meta[k] for k in dsc.EXPECTED} == dsc.EXPECTED
    doc = (ROOT / "docs" / "13_december_round.md").read_text(encoding="utf-8")
    assert all(f"{k},{v}" in doc for k, v in dsc.EXPECTED.items())
    assert f"drive_actual_signals,{dsc.DRIVE_OK}" in doc and f"`{dsc.INSTRUMENT_1OCT}`" in doc
    for f in dsc.LOGS.glob("sweep_v1_*_20261001_summary.csv"):
        head = D.read_sweep(f)[0]
        assert head["instrument"] == dsc.INSTRUMENT_1OCT, f.name
        assert head["drive_actual_signals"] == dsc.DRIVE_OK, f.name
    assert sc.ROTOR_RADIUS_M == D.R_M == 0.1016
    assert dsc.SET_POINTS == list(range(500, 1801, 100))
    k = published["generator_by_run"].k_v_per_rpm
    assert dsc.K_1OCT_V_PER_RPM == (round(k.min(), 7), round(k.max(), 7))
