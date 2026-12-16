#!/usr/bin/env python3
"""
december_session_check.py — the check after each December sweep (docs/13_december_round.md §9.1).

    python3 scripts/december_session_check.py v1_Plain2_m2_20261218 \\
        --previous v1_Plain2_m1_20261218 \\
        --logger logs/tacho_20261218/sweep_v1_Plain2_m2_20261218_RPM.csv

For one run, from its sweep files (`logs/sweep_<run>_{summary,points,trace}.csv`, written by
src/blade_sweep.py) and the mounting's logger export, it reports:

  1. docs/13 §9's Protocol, Drive, Load, Set points, `limited_by` and Air rows, from the run's
     header and summary;
  2. the clock alignment of the logger with the sweep, made as tacho.py made it for 1 Oct;
  3. rotor speed at every load step from the tachometer pulses, and the set points with too few
     pulses to give a speed (§9's Rotor speed row);
  4. peak power per set point as docs/13 §10 specifies: P_max is the largest step power, as in
     the 1 Oct report, with the rig's fit `p_max_fit_w` alongside;
  5. for a Plain2 run, the stop rule of docs/13 §9 against the Plain2 run before it: the LEVEL of
     src/compare_blades.py within ±3.0 %.

Not checked: §9's Fan row (its fan-current command), the coast-down and the spins.

Exit status: 0 nothing to act on; 1 a check failed (the report says what docs/13 §9 asks);
2 a file is missing or cannot be read, or --previous is not an earlier Plain2 run; 3 the check
itself failed (a traceback is printed). Needs numpy and pandas: run it with the system python3,
as the other checks of docs/13 §9 (the repository's venv has no pandas).

Reused unchanged
  reports/roughness_2026-09/src/tacho.py   pulses (threshold, double-trigger filter, missed-pulse
      repair), align_by_voltage, fit_offset, generator_fit, rig_to_daq, speed_at, dwells,
      WINDOW_S, EARLY_S, MIN_SEGMENT_S, THRESHOLD_V
  reports/roughness_2026-09/src/data.py    read_sweep, peaks (largest step, as the 1 Oct report),
      wind (from the commanded fan rpm, docs/13 §6)
  src/sweep_core.py      SUMMARY_HEADER, POINTS_HEADER, CAMPAIGN (set points, dwell),
      ROTOR_RADIUS_M, RPM_PULSES_PER_REV
  src/compare_blades.py  load, pick_column, paired, analyse (the stop rule's LEVEL)

Repeated, because the original takes a 1 Oct run name, not a file
  read_logger() is tacho.load_raw with a path: load_raw looks only in the 1 Oct folder and only
  for .csv.gz. speeds() repeats the per-step part of tacho.run_table, which reads only 1 Oct
  runs. tests/test_december_session_check.py checks both against tacho.py on the 1 Oct files.

Added, with the 1 Oct values behind each limit (the values measured, the limits proposed)
  · A step has no speed when the pulses around its window have a gap longer than 1.6 local pulse
    intervals, tacho.pulses' own missed-pulse threshold. tacho's `speed_ok` compares a step with
    its neighbours, so a gap they share passes: on 1 Oct it passed 5 steps whose window spans a
    1.3-2.5 s gap, with speeds 22-95 % below what the terminal voltage implies, and a channel
    silent through a whole set point passes every step at about 2 rpm.
  · A set point has too few pulses to give a speed when under 75 % of its steps have one
    (1 Oct, eight runs, with the gap check: 84.6 % or more, 22 of 26 at the worst set point).
  · A set point's median speed is within 15 % of the speed its terminal voltage implies,
    V = k·n − R·I + b fitted by tacho.generator_fit over the run's steps that keep a speed
    (inferred; 1 Oct: −0.8 to +6.4 %). tacho fits every step; one set point of false speeds
    then pulls the fit and fails the comparison at other set points.
  · The fitted k is within 10 % of 1 Oct's 31.28-31.49 mV/rpm (generator_by_run.csv): two pulses
    per revolution, the wrong channel or half the pulses missed move it by a factor of 2 or 3.
  · The alignment correlates at r ≥ 0.99 (1 Oct: 0.9992-0.9995) and is not at the edge of
    tacho's ±10 s search. The speed-model alignment (tacho.fit_offset) is printed beside it; more
    than 1.0 s from it is a NOTE (1 Oct: 0.72 s at most). When the alignment fails, the best
    voltage match is searched, for diagnosis only, within ±15 min of the logger's time stamps and
    of whole-hour shifts of them up to ±5 h (a logger clock set to another time zone).
  · The header rows match §9 exactly: drive_actual_signals 5310=103;5311=104, instrument_check
    ok, air_temp_c and air_pressure_pa present with an offset that is not NOT SET.
  · For a Plain2 run, --previous must name another Plain2 run that started before it (exit 2
    otherwise). One that is not the latest such run is a NOTE: §9 compares a repeat after a
    failed check with the run before the failed one.
"""

from __future__ import annotations

import argparse
import gzip
import re
import sys
import time
import traceback
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "src", ROOT / "reports" / "roughness_2026-09" / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import compare_blades as cb     # noqa: E402  the stop rule's LEVEL
import data as D                # noqa: E402  the 1 Oct report: read_sweep, peaks, wind
import sweep_core as sc         # noqa: E402  file layout, set points, radius
import tacho                    # noqa: E402  the 1 Oct report: pulses, alignment, speed

LOGS = ROOT / "logs"

# docs/13 §9: the 1 Oct protocol, drive signals and load, as in every 1 Oct header
EXPECTED = {"protocol": "94bed28333f7", "protocol_full": "b5ac081ac5c0"}
DRIVE_OK = "5310=103;5311=104"
INSTRUMENT_1OCT = "Chroma,63004-150-60,630041501113,2.01"
SET_POINTS = list(range(int(sc.CAMPAIGN["start_rpm"]), int(sc.CAMPAIGN["stop_rpm"]) + 1,
                        int(sc.CAMPAIGN["rpm_step"])))
LIMITED_BY_OK = ("power-rolloff", "load-cutout", "rotor")   # docs/13 §9; `ceiling` is not
STOP_RULE_PCT = 3.0                                          # docs/13 §9
PLAIN2 = re.compile(r"^v1_Plain2_m\d+[a-z]?_\d{8}$")        # docs/13 §3.8

# The logger export of 1 Oct (docs/13 §3.7): channel 3 the tachometer, channel 1 the voltage
LOGGER_HEADER = ["Relative Time", "Date", "Time Stamp UTC"] + ["Volt"] * 5 + ["Chn 1 Events"]
FS_1OCT_HZ = 359.97

# Limits (proposed) and the 1 Oct values behind them (measured; 4_derived/generator_by_run.csv)
R_VOLTAGE_MIN = 0.99          # 1 Oct 0.9992-0.9995
SEARCH_HALF_S = 10.0          # tacho.align_by_voltage: ±10 s around the logger's time stamps
OFFSET_AGREE_S = 1.0          # 1 Oct: the two alignments agree within 0.72 s
K_1OCT_V_PER_RPM = (0.0312762, 0.0314862)
K_TOL = 0.10
GAP_MAX = 1.6                 # tacho.pulses' missed-pulse threshold, in local intervals
MIN_WITH_SPEED = 0.75         # 1 Oct: 84.6 % or more (22 of 26)
VS_VOLTAGE_MAX = 0.15         # 1 Oct: −0.8 to +6.4 %
WIDE_SEARCH_S = 900.0         # diagnosis only: ±15 min around the logger's stamps ...
WIDE_HOURS = 5                # ... and around whole-hour shifts of them, up to ±5 h

TACHO_ACTION = ("the power data stand. Fix the tachometer before the next run; repeat this run "
                "after run 15, under a new name, if time allows (§9, for J7 only)")


class InputError(Exception):
    """A file is missing or cannot be read, or --previous is wrong: exit status 2."""


@dataclass
class Check:
    name: str
    status: str               # PASS, FAIL, NOTE or NOT CHECKED
    text: str
    action: str = ""


# ── the run files ─────────────────────────────────────────────────────────

def _read(path):
    """data.read_sweep; InputError when the file is empty, cut short or not text."""
    try:
        return D.read_sweep(path)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError, OSError) as e:
        raise InputError(f"{path.name} cannot be read ({type(e).__name__}: {str(e)[:100]})")


def read_run(run, logs=LOGS):
    """The sweep's summary, points and trace (data.read_sweep), checked against sweep_core's
    column lists. The summary and points must be readable and have rows (InputError otherwise);
    an unreadable trace is kept as `trace_error`, for a NOTE."""
    logs = Path(logs)
    files = {k: logs / f"sweep_{run}_{k}.csv" for k in ("summary", "points", "trace")}
    for k in ("summary", "points"):
        if not files[k].is_file():
            raise InputError(f"{files[k]} not found")
    meta, summary = _read(files["summary"])
    _, points = _read(files["points"])
    for k, df, cols in (("summary", summary, sc.SUMMARY_HEADER),
                        ("points", points, sc.POINTS_HEADER)):
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise InputError(f"{files[k].name}: no column {', '.join(missing)} "
                             f"(sweep_core.{k.upper()}_HEADER)")
        if df.empty:
            raise InputError(f"{files[k].name}: no rows")
    trace = trace_error = None
    if files["trace"].is_file():
        try:
            trace = _read(files["trace"])[1]
        except InputError as e:
            trace_error = str(e)
    return dict(stem=run, meta=meta, summary=summary, points=points, trace=trace,
                trace_error=trace_error, files=files)


def first_t(run):
    """The run's first load step, unix s (host clock)."""
    return float(pd.to_numeric(run["points"].t_unix, errors="coerce").min())


def dwell_s(meta):
    m = re.search(r"dwell=([0-9.]+)", meta.get("protocol_detail", ""))
    return float(m.group(1)) if m else float(sc.CAMPAIGN["dwell"])


def check_header(meta):
    """docs/13 §9's Drive, Load and Air rows, from the header lines its grep shows. One `header`
    FAIL instead when none of them is there: the header written during the sweep, before
    blade_sweep.py adds them."""
    if not any(k in meta for k in ("drive_actual_signals", "instrument_check", "air",
                                   "air_temp_c")):
        return [Check("header", "FAIL", "no drive, load or air line: blade_sweep.py writes them "
                      "last, before it prints `protocol fingerprint: …`",
                      "wait for `protocol fingerprint: …` and run the check again (§5)")]
    d = meta.get("drive_actual_signals", "")
    drive = (Check("drive", "PASS", f"drive_actual_signals {d}") if d == DRIVE_OK else
             Check("drive", "FAIL", f"drive_actual_signals {d or 'not in the header'}, expected "
                   f"{DRIVE_OK}", "record it on the run sheet; the run stands. After the "
                   "session, correct 5310/5311 as §9's Drive row says"))
    ic, ins = meta.get("instrument_check", ""), meta.get("instrument", "")
    said = f"instrument_check {ic or 'not in the header'}; instrument {ins or 'not in the header'}"
    if ic == "ok":
        load = Check("load", "PASS", said)
    elif ic.startswith("MISMATCH"):
        load = Check("load", "FAIL", said, "void the run; never pass --allow-instrument-change "
                     "(§9, Load)")
    elif ic == "no recorded identity" and ins == INSTRUMENT_1OCT:
        load = Check("load", "FAIL", said + ", as on 1 Oct: the run stands",
                     "restore `load.identity` in data/tunnel.json from the committed file before "
                     "the next run (§9, Load)")
    elif ic == "no recorded identity":
        load = Check("load", "FAIL", said + f", not 1 Oct's {INSTRUMENT_1OCT}",
                     "the run stands only on 1 Oct's load (§9, Load): check the load, and restore "
                     "`load.identity` in data/tunnel.json from the committed file")
    else:
        load = Check("load", "FAIL", said, "check the header against §9's Load row")
    t, pa, off = (meta.get(k, "") for k in ("air_temp_c", "air_pressure_pa", "air_temp_offset"))
    ok = bool(t and pa and off) and not off.startswith("NOT SET")
    said = (f"air_temp_c {t or '-'}, air_pressure_pa {pa or '-'}, air_temp_offset "
            f"{off.split(' —')[0] or '-'}" if t or pa or off else
            meta.get("air") or "no air line in the header")
    air = Check("air", "PASS" if ok else "FAIL", said, "" if ok else
                "write the air temperature and pressure from the reference thermometer and "
                "barometer on the run sheet now (§3.7); fix the node before the next run "
                "(§9, Air)")
    return [drive, load, air]


def check_run_files(run):
    """docs/13 §9's Protocol, Drive, Load, Set points, `limited_by` and Air rows, in its order."""
    meta, s = run["meta"], run["summary"]
    bad = [f"{k} {meta.get(k) or 'missing'}, expected {v}" for k, v in EXPECTED.items()
           if meta.get(k) != v]
    out = [Check("protocol", "FAIL" if bad else "PASS",
                 "; ".join(bad) or f"{EXPECTED['protocol']} / {EXPECTED['protocol_full']}",
                 "void: check the flags and repeat the run (§9, §4)" if bad else "")]
    head = check_header(meta)
    out += [c for c in head if c.name != "air"]
    have = sorted({int(round(float(x))) for x in s.fan_rpm_cmd})
    missing = [r for r in SET_POINTS if r not in have]
    out.append(Check("set points", "FAIL" if missing else "PASS",
                     f"{len(SET_POINTS) - len(missing)} of {len(SET_POINTS)}"
                     + (f"; missing {', '.join(map(str, missing))} rpm" if missing else ""),
                     "repeat once on the same mounting under a new name; if it happens again, "
                     "keep the run and compare on the common set points (§9)" if missing else ""))
    lim = s.limited_by.fillna("").astype(str)
    counts = ", ".join(f"{n} {k or 'blank'}" for k, n in lim.value_counts().items())
    odd = ~lim.isin(LIMITED_BY_OK)
    acts = (["`ceiling`: repeat with a higher --max-amps (§9)"] if (lim == "ceiling").any()
            else [])
    other = sorted(set(lim[odd & (lim != "ceiling")]))
    if other:
        acts.append(", ".join(v or "blank" for v in other) + ": not a value §9 names; check the "
                    "run's summary and terminal output")
    out.append(Check("limited_by", "FAIL" if odd.any() else "PASS", counts
                     + ("; not accepted at " + ", ".join(
                         f"{int(r.fan_rpm_cmd)} rpm ({v or 'blank'})"
                         for r, v in zip(s[odd].itertuples(), lim[odd])) if odd.any() else ""),
                     "; ".join(acts)))
    out += [c for c in head if c.name == "air"]
    return out


# ── the logger record ─────────────────────────────────────────────────────

def _open_text(path):
    if str(path).endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8-sig", errors="replace")
    return open(path, encoding="utf-8-sig", errors="replace")


def read_logger(path):
    """tacho.load_raw for a file named by path: the export as saved (.csv) or as stored (.csv.gz).

    Same columns, same segment anchoring (each "Resume" starts a segment, anchored at its first
    time stamp; segments under tacho.MIN_SEGMENT_S dropped), same arrays. Adds the segments and
    the five channels' ranges, for the report."""
    path = Path(path)
    if not path.is_file():
        raise InputError(f"{path} not found")
    try:
        with _open_text(path) as fh:
            head = [h.strip() for h in fh.readline().rstrip("\r\n").split(",")]
    except (OSError, EOFError) as e:
        raise InputError(f"{path.name} cannot be read ({type(e).__name__}: {str(e)[:100]})")
    if head != LOGGER_HEADER:
        raise InputError(f"{path.name}: header {','.join(head)!r} is not the 1 Oct export "
                         f"{','.join(LOGGER_HEADER)!r} (docs/13 §3.7)")
    try:
        d = pd.read_csv(path, low_memory=False)
        d.columns = ["rel", "date", "ts", "c1", "c2", "c3", "c4", "c5", "ev"]
        wall = pd.to_datetime(d.date + " " + d.ts, format="%m/%d/%Y %I:%M:%S %p")
    except (ValueError, TypeError, OSError, EOFError) as e:
        raise InputError(f"{path.name}: cannot be read as a logger export ({str(e)[:120]})")
    if len(d) < 2:
        raise InputError(f"{path.name}: no samples")
    wall = wall.values.astype("datetime64[s]").astype("int64")
    rel = d.rel.to_numpy(float)
    starts = [0] + d.index[d.ev.astype(str).str.contains("Resume")].tolist()
    t = np.full(len(rel), np.nan)
    segments = []
    for a, b in zip(starts, starts[1:] + [len(rel)]):
        kept = bool(rel[b - 1] - rel[a] >= tacho.MIN_SEGMENT_S)
        if kept:
            t[a:b] = wall[a] + (rel[a:b] - rel[a])
        if b > a:
            segments.append(dict(t_start=float(wall[a]), seconds=float(rel[b - 1] - rel[a]),
                                 kept=kept))
    keep = ~np.isnan(t)
    if keep.sum() < 2:
        raise InputError(f"{path.name}: no recording segment of "
                         f"{tacho.MIN_SEGMENT_S:.0f} s or more")
    return dict(t=t[keep], tach=d.c3.to_numpy(float)[keep], v_daq=d.c1.to_numpy(float)[keep],
                fs=1 / np.median(np.diff(rel[:1000])), segments=segments, path=path,
                channels={c: (float(d[c].min()), float(d[c].max()))
                          for c in ("c1", "c2", "c3", "c4", "c5")})


def find_pulses(raw):
    """tacho.pulses with and without its repair; empty when channel 3 has no pulses (where
    tacho.pulses raises IndexError)."""
    try:
        tp, fixes = tacho.pulses(raw)
        tp0, _ = tacho.pulses(raw, repair=False)
    except IndexError:
        return np.array([]), np.array([]), 0
    return tp, tp0, fixes


# ── the clock alignment ───────────────────────────────────────────────────

def _try_align(raw, q, hint):
    """tacho.align_by_voltage over the steps q, its ±10 s search centred on the logger's time
    stamps moved by `hint`. None when no offset in the search covers 90 % of the steps (where
    tacho.align_by_voltage raises TypeError)."""
    try:
        f = tacho.align_by_voltage(dict(raw, t=raw["t"] - hint), q)
    except TypeError:
        return None
    if f is None:
        return None
    f["offset"] += hint
    return f


def _good(f, hint):
    return (f is not None and f["r_voltage"] >= R_VOLTAGE_MIN
            and abs(f["offset"] - hint) < SEARCH_HALF_S - 0.5)


def inside_record(raw, q, hint, margin=SEARCH_HALF_S):
    """Steps inside the record, with the search's margin, at offset `hint`."""
    t = q.t_unix.to_numpy(float) + hint
    return (t - 1.0 - margin >= raw["t"][0]) & (t + margin <= raw["t"][-1])


def align(raw, p, hint=0.0):
    """Clock offset, DAQ time = host time + offset, as tacho.run_table finds it: channel 1
    against the rig's terminal voltage over every load step, drift fixed at zero. If the record
    does not cover 90 % of the steps (a late start or an early stop), the same search over the
    steps it covers. Returns (fit, the steps used) or (None, why)."""
    f = _try_align(raw, p, hint)
    if _good(f, hint):
        return f, p
    inside = inside_record(raw, p, hint)
    if 20 <= inside.sum() < len(p):
        g = _try_align(raw, p[inside], hint)
        if _good(g, hint):
            return g, p[inside]
    if f is None:
        return None, "no offset within ±10 s of the logger's time stamps covers the load steps"
    edge = abs(f["offset"] - hint) >= SEARCH_HALF_S - 0.5
    return None, (f"best offset {f['offset']:+.2f} s, r {f['r_voltage']:.4f}: "
                  + ("at the edge of the ±10 s search" if edge
                     else f"correlation below {R_VOLTAGE_MIN}"))


def wide_search(raw, p, hint=0.0, half=WIDE_SEARCH_S, step=15.0, hours=WIDE_HOURS):
    """Diagnosis only, when align() fails: the best voltage match within ±`half` s of the
    logger's stamps (moved by `hint`) and of whole-hour shifts of them up to ±`hours` h, as from
    a logger clock set to another time zone."""
    best = None
    for c in hint + 3600.0 * np.arange(-hours, hours + 1):
        for h in c + np.arange(-half, half + step / 2, step):
            inside = inside_record(raw, p, h)
            if inside.sum() < max(20, 0.25 * len(p)):
                continue
            f = _try_align(raw, p[inside], h)
            if f is not None and (best is None or f["r_voltage"] > best["r_voltage"]):
                best = f
    return best


def generator(tp, steps, fit):
    """tacho.generator_fit (V = k n − R I + b) over the steps that keep a speed. tacho fits every
    step and relies on one robust refit; a set point of false speeds (a silent channel reads
    about 2 rpm) still pulls that fit, and with it the voltage comparison at other set points.
    None when no fit can be made."""
    try:
        return tacho.generator_fit(tp, steps[steps.has_speed], fit)
    except (TypeError, ValueError, IndexError, np.linalg.LinAlgError):
        return None


def cross_check(tp, q, hint):
    """tacho.fit_offset, the speed-model alignment, centred as align()."""
    try:
        f = tacho.fit_offset(tp - hint, q)
    except (TypeError, ValueError, IndexError, np.linalg.LinAlgError):
        return None
    if f is None:
        return None
    f["offset"] += hint
    return f


# ── rotor speed ───────────────────────────────────────────────────────────

def gap_ratio(tp, ends, w=tacho.WINDOW_S):
    """For each window (end − w, end]: the longest interval between the pulses that bracket it,
    over the local median interval (9 intervals, as tacho.pulses). NaN outside the pulses."""
    out = np.full(len(ends), np.nan)
    if len(tp) < 4:
        return out
    dt = np.diff(tp)
    med = pd.Series(dt).rolling(9, center=True, min_periods=3).median().to_numpy()
    lo = np.searchsorted(tp, ends - w, side="right") - 1
    hi = np.searchsorted(tp, ends, side="left")
    for i, (a, b) in enumerate(zip(lo, hi)):
        if a >= 0 and b < len(tp) and b > a:
            out[i] = np.max(dt[a:b] / med[a:b])
    return out


def speeds(p, tp, fit):
    """Rotor speed at every load step: the per-step part of tacho.run_table, unchanged
    (`rotor_rpm_tacho`, `speed_ok`), then the gap check (`has_speed`, `rotor_rpm`)."""
    p = p.copy()
    ends = tacho.rig_to_daq(p.t_unix.to_numpy(float), fit)
    if len(tp) >= 2:
        p["rotor_rpm"] = tacho.speed_at(tp, ends, tacho.WINDOW_S)
        p["rotor_rpm_early"] = tacho.speed_at(tp, ends - tacho.EARLY_S[1],
                                              tacho.EARLY_S[0] - tacho.EARLY_S[1])
    else:
        p["rotor_rpm"] = np.nan
        p["rotor_rpm_early"] = np.nan
    p["rpm_window"] = p.rotor_rpm
    # as tacho.run_table: speed_ok against the rolling median of the set point's steps
    ref = p.groupby("fan_rpm").rotor_rpm.transform(
        lambda x: x.rolling(5, center=True, min_periods=3).median())
    p["speed_ok"] = (np.abs(p.rotor_rpm / ref - 1) <= 0.2) & p.rotor_rpm.notna()
    p.loc[~p.speed_ok, ["rotor_rpm", "rotor_rpm_early"]] = np.nan
    bad_early = np.abs(p.rotor_rpm_early / p.rotor_rpm - 1) > 0.2
    p.loc[bad_early, "rotor_rpm_early"] = np.nan
    p = p.rename(columns={"rotor_rpm": "rotor_rpm_tacho",
                          "rotor_rpm_early": "rotor_rpm_early_tacho"})
    # added: the pulses around each window
    p["t_daq"] = ends
    p["gap_ratio"] = gap_ratio(tp, ends)
    p["has_speed"] = p.speed_ok & (p.gap_ratio <= GAP_MAX)
    p["rotor_rpm"] = p.rotor_rpm_tacho.where(p.has_speed)
    p["rotor_rpm_early"] = p.rotor_rpm_early_tacho.where(p.has_speed)
    why = np.where(p.rpm_window.isna(), "no pulses around it",
                   np.where(p.gap_ratio > GAP_MAX, "pulse gap", "over 20 % from its neighbours"))
    p["why_no_speed"] = np.where(p.has_speed, "", why)
    v = D.wind(p.fan_rpm.to_numpy(float))
    p["wind_mps"] = v
    p["tip_speed_ratio"] = 2 * np.pi * p.rotor_rpm / 60 * sc.ROTOR_RADIUS_M / v
    return p


def voltage_speed(steps, gen):
    """The speed the terminal voltage implies, n = (V + R I − b) / k (inferred)."""
    if gen is None:
        return pd.Series(np.nan, index=steps.index)
    return (steps.volts + gen["R"] * steps.amps - gen["b"]) / gen["k"]


def by_set_point(p, tp, tp0, dwell):
    """Per set point: steps, steps with a speed, pulses counted (before repair), repairs, the
    speed at the lightest and heaviest step, and the median difference from the voltage speed."""
    rows = []
    for cmd, g in p.groupby("fan_rpm", sort=True):
        t0, t1 = g.t_daq.min() - dwell, g.t_daq.max()
        a = tp0[(tp0 >= t0) & (tp0 <= t1)]
        b = tp[(tp >= t0) & (tp <= t1)]
        s = g[g.has_speed]
        dev = (s.rotor_rpm / s.rotor_rpm_from_voltage - 1).median() if len(s) else np.nan
        rows.append(dict(fan_rpm=int(cmd), steps=len(g), with_speed=len(s), pulses=len(a),
                         repairs=len(np.setxor1d(a, b)),
                         rpm_first=s.rotor_rpm.iloc[0] if len(s) else np.nan,
                         rpm_last=s.rotor_rpm.iloc[-1] if len(s) else np.nan,
                         vs_voltage=dev,
                         too_few_pulses=bool(len(s) < MIN_WITH_SPEED * len(g)),
                         off_voltage=bool(np.isfinite(dev) and abs(dev) > VS_VOLTAGE_MAX)))
    return pd.DataFrame(rows)


def rotor_speed(p, raw, hint, dwell, checks):
    """Alignment, speeds and the set-point table; appends the checks."""
    res = dict(logger=raw)
    tp, tp0, fixes = find_pulses(raw)
    res.update(pulses=tp, pulses_raw=tp0, repairs=fixes)
    lo, hi = raw["t"][0], raw["t"][-1]
    span = (f"record {_span(lo, hi)} UTC by its own stamps; run "
            f"{_span(p.t_unix.min() - dwell, p.t_unix.max())} UTC by the host clock")
    if raw["fs"] < FS_1OCT_HZ - 1:
        checks.append(Check("logger rate", "NOTE", f"{raw['fs']:.2f} Hz, below 1 Oct's "
                            f"{FS_1OCT_HZ} Hz: coarser per-revolution timing (§12, question 4)"))
    if len(tp0) < 10:
        ch = "; ".join(f"{c} {a:+.2f} to {b:+.2f} V"
                       for c, (a, b) in raw.get("channels", {}).items())
        checks.append(Check("rotor speed", "FAIL", f"{len(tp0)} tachometer pulses in the record "
                            f"(channel 3 rising through {tacho.THRESHOLD_V} V); channel "
                            f"ranges: {ch}", TACHO_ACTION))
        return res
    fit, used = align(raw, p, hint)
    if fit is None:
        best = wide_search(raw, p, hint)
        where = (f"±{WIDE_SEARCH_S / 60:.0f} min of the logger's time stamps"
                 + (f" moved by --clock-offset {hint:g}" if hint else "")
                 + f" or of whole-hour shifts of them up to ±{WIDE_HOURS} h")
        found = (f"; within {where}, the voltage matches best at {best['offset']:+.1f} s (r "
                 f"{best['r_voltage']:.4f}): if the clock photographs agree, rerun with "
                 f"--clock-offset {best['offset']:.1f}"
                 if best is not None and best["r_voltage"] >= R_VOLTAGE_MIN else
                 f"; no voltage match at r ≥ {R_VOLTAGE_MIN} within {where}")
        checks.append(Check("clock alignment", "FAIL", f"{used}; {span}{found}",
                            "no speed can be given until the clocks are aligned: check that this "
                            "is the mounting's logger file and that channel 1 carries the voltage"))
        return res
    steps = speeds(p, tp, fit)
    gen = generator(tp, steps.loc[used.index], fit)
    steps["rotor_rpm_from_voltage"] = voltage_speed(steps, gen)
    xc = cross_check(tp, used, hint)
    res.update(fit=dict(fit, **({} if gen is None else gen),
                        offset_speed_model=None if xc is None else xc["offset"],
                        drift_speed_model=None if xc is None else xc["drift"]),
               aligned_on=len(used))
    part = "" if len(used) == len(p) else f", on the {len(used)} of {len(p)} steps inside the record"
    checks.append(Check("clock alignment", "PASS", f"offset {fit['offset']:+.2f} s (logger minus "
                        f"host), r {fit['r_voltage']:.4f}{part}; speed model "
                        + ("no fit" if xc is None else f"{xc['offset']:+.2f} s")))
    if xc is not None and abs(xc["offset"] - fit["offset"]) > OFFSET_AGREE_S:
        checks.append(Check("alignment cross-check", "NOTE",
                            f"the speed model aligns at {xc['offset']:+.2f} s (drift "
                            f"{100 * xc['drift']:+.2f} %), {abs(xc['offset'] - fit['offset']):.2f} s "
                            "from the voltage (1 Oct: 0.72 s at most)"))
    k_ok = True
    if gen is None:
        checks.append(Check("generator constant", "NOTE",
                            "not fitted: too few steps above 500 rpm have a speed"))
    else:
        klo, khi = K_1OCT_V_PER_RPM[0] * (1 - K_TOL), K_1OCT_V_PER_RPM[1] * (1 + K_TOL)
        k_ok = klo <= gen["k"] <= khi
        checks.append(Check("generator constant", "PASS" if k_ok else "FAIL",
                            f"k {1000 * gen['k']:.2f} mV/rpm (1 Oct {1000 * K_1OCT_V_PER_RPM[0]:.2f}-"
                            f"{1000 * K_1OCT_V_PER_RPM[1]:.2f}; limit ±{100 * K_TOL:.0f} %), R "
                            f"{gen['R']:.2f} ohm, rms {gen['rms']:.2f} V over {gen['n_fit']} of "
                            f"{gen['n_dwells']} steps",
                            "" if k_ok else "the speeds are off by a factor: check that one magnet "
                            f"triggers the tachometer ({sc.RPM_PULSES_PER_REV} pulse per "
                            "revolution) and that channel 3 is the tachometer"))
    sp = by_set_point(steps, tp, tp0, dwell)
    res.update(steps=steps, set_points=sp)
    out = int(((steps.t_daq - dwell < lo) | (steps.t_daq > hi)).sum())
    pauses = _pauses(raw, steps.t_daq.min() - dwell, steps.t_daq.max())
    checks.append(Check("logger record", "NOTE" if out or pauses else "PASS",
                        f"{span}; starts {_before(steps.t_daq.min() - dwell - lo)} the first "
                        f"step, ends {_before(hi - steps.t_daq.max(), 'after')} the last"
                        + (f"; {out} steps outside it" if out else "") + pauses))
    bad = sp[sp.too_few_pulses | sp.off_voltage]
    n_with, n = int(steps.has_speed.sum()), len(steps)
    text = f"{n_with} of {n} steps have a speed"
    if len(bad) or not k_ok:
        text += "".join(f"; {r.fan_rpm} rpm: " + ", ".join(
            ([f"too few pulses to give a speed ({r.with_speed} of {r.steps} steps)"]
             if r.too_few_pulses else [])
            + ([f"median speed {100 * r.vs_voltage:+.0f} % from the voltage's"]
               if r.off_voltage else [])) for r in bad.itertuples())
        if not k_ok:
            text += "; their scale is wrong (generator constant)"
        checks.append(Check("rotor speed", "FAIL", text, TACHO_ACTION))
    else:
        checks.append(Check("rotor speed", "PASS",
                            f"{text}; at every set point {100 * MIN_WITH_SPEED:.0f} % or more do"
                            + (f", and agree with the voltage within {100 * VS_VOLTAGE_MAX:.0f} %"
                               if gen is not None else " (no voltage comparison: no fit)")))
    return res


def _before(dt, word="before"):
    """'40 s before', or '85 s after' when the record starts after the first step."""
    other = {"before": "after", "after": "before"}[word]
    return f"{dt:.0f} s {word}" if dt >= 0 else f"{-dt:.0f} s {other}"


def _pauses(raw, t0, t1):
    kept = [s for s in raw.get("segments", []) if s["kept"]]
    gaps = [(a["t_start"] + a["seconds"], b["t_start"]) for a, b in zip(kept, kept[1:])]
    return "".join(f"; recording paused {b - a:.0f} s at {_utc(a)} UTC, during the run"
                   for a, b in gaps if a < t1 and b > t0)


def _utc(t):
    return time.strftime("%H:%M:%S", time.gmtime(float(t)))


def _stamp(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(float(t)))


def _span(a, b):
    """'2026-10-01 21:42:33-21:51:02', with both dates when they differ."""
    (d0, t0), (d1, t1) = _stamp(a).split(), _stamp(b).split()
    return f"{d0} {t0}-{t1}" if d0 == d1 else f"{d0} {t0} to {d1} {t1}"


# ── peak power ────────────────────────────────────────────────────────────

def peak_table(run, steps=None):
    """docs/13 §10: P_max is the largest step power (data.peaks: the steps that tracked their
    demand with current above zero), the rig's p_max_fit_w alongside, and the rotor speed and
    λ at the P_max step."""
    try:
        pk = D.peaks(dict(summary=run["summary"], points=run["points"]))
    except ValueError as e:
        raise InputError(f"peak power: a set point in the summary has no load steps ({e})")
    rows = []
    for r in pk.itertuples():
        rpm = lam = np.nan
        if steps is not None:
            g = steps[steps.fan_rpm == r.fan_rpm_cmd]
            if len(g):
                k = int(np.argmax(g.watts.to_numpy()))    # the step data.peaks takes
                rpm, lam = g.rotor_rpm.iloc[k], g.tip_speed_ratio.iloc[k]
        rows.append(dict(fan_rpm=int(r.fan_rpm_cmd), wind_mps=r.wind_mps, p_max_w=r.p_max_w,
                         i_at_p_max_a=r.i_at_p_max_a, p_max_raw_w=r.logged_p_max_w,
                         p_max_fit_w=r.logged_p_fit_w, limited_by=r.stop, clean=r.clean,
                         rotor_rpm=rpm, tsr=lam))
    return pd.DataFrame(rows)


# ── the stop rule ─────────────────────────────────────────────────────────

def stop_rule(run, previous, logs=LOGS):
    """docs/13 §9: compare_blades' LEVEL of this run against the Plain2 run before it, from the
    fitted peaks when both runs have them; within ±3.0 % the block between them is accepted.
    Returns (Check, details or None)."""
    paths = [Path(logs) / f"sweep_{s}_summary.csv" for s in (previous, run)]
    for f in paths:
        if not f.is_file():
            raise InputError(f"{f} not found")
    try:
        A, B = cb.load(str(paths[0])), cb.load(str(paths[1]))
    except SystemExit as e:
        raise InputError(str(e))
    stop = ("STOP (§9): check the seating, the blades and the magnet, and the fan current and "
            "air temperature in the headers; remount Plain2, run it again under a new name and "
            f"check that run against {previous}")
    fa, fb = A["meta"].get("protocol"), B["meta"].get("protocol")
    if fa != fb:
        return Check("stop rule", "FAIL", f"not comparable: protocol {fb} against {fa}",
                     stop), None
    la, lb = A["meta"].get("protocol_full"), B["meta"].get("protocol_full")
    if la and lb and la != lb:
        return Check("stop rule", "FAIL", f"not comparable: protocol_full {lb} against {la}",
                     stop), None
    try:
        col_a, col_b, why = cb.pick_column(A, B)
    except SystemExit as e:
        raise InputError(str(e))
    pts = cb.paired(A, B, col_a, col_b)
    if len(pts) < 4:
        return Check("stop rule", "FAIL", f"only {len(pts)} matched set points", stop), None
    r = cb.analyse(pts)
    level = round(100 * r["level"], 2)         # as compare_blades prints it
    lo, hi = 100 * (r["level"] - 1.96 * r["se_level"]), 100 * (r["level"] + 1.96 * r["se_level"])
    ok = abs(level) <= STOP_RULE_PCT
    n = f"{r['n']} matched set points" + ("" if r["n"] == len(SET_POINTS) else
                                          " (§9: compared on the common set points)")
    text = (f"{run} against {previous}: LEVEL {level:+.2f} % [{lo:+.2f}, {hi:+.2f}] over {n}, "
            f"{col_b}: " + ("within" if ok else "OUTSIDE") + f" ±{STOP_RULE_PCT:.1f} %"
            + (", the block between them is accepted" if ok else ""))
    detail = dict(level_pct=level, ci_pct=(lo, hi), n=r["n"], column=col_b, why=why,
                  dirty=[q["rpm"] for q in pts if not q["clean"]])
    return Check("stop rule", "PASS" if ok else "FAIL", text, "" if ok else stop), detail


def earlier_plain2(run, logs, t0):
    """Plain2 runs in `logs` whose first load step is before t0 (unix s), oldest first. Files
    that cannot be read are skipped."""
    out = []
    for f in Path(logs).glob("sweep_v1_Plain2_*_points.csv"):
        stem = f.name[len("sweep_"):-len("_points.csv")]
        if stem == run or not PLAIN2.match(stem):
            continue
        try:
            t = float(pd.to_numeric(_read(f)[1].t_unix, errors="coerce").min())
        except (InputError, AttributeError):
            continue
        if np.isfinite(t) and t < t0:
            out.append((t, stem))
    return [s for _, s in sorted(out)]


def check_previous(run, previous, logs, R):
    """--previous: never this run, and its files readable. For a Plain2 run, another Plain2 run
    whose first load step is before this run's (InputError otherwise). A NOTE when it is not the
    latest such run, which is right only for a repeat after a failed stop rule: §9 compares that
    repeat with the run before the failed one."""
    if previous == run:
        raise InputError(f"--previous {previous} is this run")
    P = read_run(previous, logs)
    if not PLAIN2.match(run):
        return None
    if not PLAIN2.match(previous):
        raise InputError(f"--previous {previous} is not a Plain2 run (§3.8: "
                         "v1_Plain2_m<k>_<YYYYMMDD>)")
    t0, t_prev = first_t(R), first_t(P)
    if not t_prev < t0:
        raise InputError(f"--previous {previous} started at {_stamp(t_prev)} UTC, not before "
                         f"this run ({_stamp(t0)} UTC)")
    before = earlier_plain2(run, logs, t0)
    if before and before[-1] != previous:
        return Check("previous", "NOTE", f"{previous} is not the latest Plain2 run before this "
                     f"one, {before[-1]}: right only for a repeat after a failed stop rule, which "
                     f"§9 compares with the run before the failed one; otherwise rerun with "
                     f"--previous {before[-1]}")
    return None


# ── one run ───────────────────────────────────────────────────────────────

def check(run, logger=None, previous=None, logs=LOGS, clock_offset=0.0):
    """Every check on one run. `logger` is the export's path, or a record read_logger returned.
    Returns a dict of the checks and the tables behind them."""
    R = read_run(run, logs)
    p = tacho.dwells(R["points"])
    if p.empty:
        raise InputError(f"{R['files']['points'].name}: no load step tracked its demand with "
                         "current above zero")
    prev_note = check_previous(run, previous, logs, R) if previous else None
    res = dict(run=run, files=R["files"], checks=check_run_files(R), logger=None, steps=None,
               set_points=None, fit=None, stop_rule=None)
    checks = res["checks"]
    dwell = dwell_s(R["meta"])

    tr = R["trace"]
    cnt = (pd.Series(dtype=float) if tr is None or "rpm_pulses" not in tr else
           pd.to_numeric(tr.rpm_pulses, errors="coerce").dropna())
    checks.append(Check("rig pulse input", "NOTE",
                        f"trace unreadable: {R['trace_error']}" if R["trace_error"] else
                        "no trace file" if tr is None else
                        "no pulse count in the trace" if cnt.empty else
                        f"count constant at {int(cnt.iloc[0])}: not connected, as on 1 Oct"
                        if cnt.max() == cnt.min() else
                        f"{int(cnt.max() - cnt.min())} counts during the run; the rig's own speed is "
                        "in points.turbine_rpm (src/check_rotor.py), not used here"))

    if logger is None:
        checks.append(Check("rotor speed", "NOT CHECKED",
                            "no --logger: rerun with the mounting's logger file once it is saved"))
    else:
        raw = logger if isinstance(logger, dict) else read_logger(logger)
        res.update(rotor_speed(p, raw, clock_offset, dwell, checks))

    pk = res["peaks"] = peak_table(R, res["steps"])
    diff = pk[(pk.p_max_w - pk.p_max_raw_w).abs() > 5e-5]
    checks.append(Check("peak power", "NOTE" if len(diff) else "PASS",
                        f"P_max at {len(pk)} set points, the largest step"
                        + (f"; differs from the summary's p_max_raw_w at "
                           f"{', '.join(map(str, diff.fan_rpm))} rpm" if len(diff) else
                           ", equal to the summary's p_max_raw_w at every one")))

    if previous:
        if prev_note is not None:
            checks.append(prev_note)
        c, res["stop_rule"] = stop_rule(run, previous, logs)
        if not PLAIN2.match(run):       # §9's rule is for Plain2 runs: report, do not act
            c = Check("comparison", "NOTE", c.text + " (not a Plain2 run: no stop rule)")
        checks.append(c)
    elif PLAIN2.match(run):
        before = earlier_plain2(run, logs, first_t(R))
        checks.append(Check("stop rule", "FAIL", "no --previous; Plain2 runs before this one: "
                            + ", ".join(before), "give --previous, the Plain2 run before this "
                            "one (§9)") if before else
                      Check("stop rule", "NOTE", f"the first Plain2 run in {Path(logs).name}/: "
                            "nothing to compare with"))
    return res


# ── the report ────────────────────────────────────────────────────────────

def _f(x, fmt):
    return "" if x is None or (isinstance(x, float) and not np.isfinite(x)) else format(x, fmt)


def print_report(res, steps=False, out=None):
    def w(s=""):
        print(s, file=out or sys.stdout)
    w(f"\n  December session check: {res['run']}   (docs/13 §9.1)")
    w(f"  sweep files: {res['files']['summary'].parent}/sweep_{res['run']}_*.csv")
    if res["logger"] is not None:
        raw = res["logger"]
        w(f"  logger file: {raw.get('path', '(in memory)')}  ({raw['fs']:.2f} Hz, "
          f"{sum(s['kept'] for s in raw.get('segments', []))} segment(s) kept)")

    sp = res["set_points"]
    if sp is not None:
        w("\n  Rotor speed: tachometer pulses, 0.6 s before each step's stamp (tacho.py)")
        w(f"  {'fan rpm':>8} {'steps':>6} {'speed':>6} {'pulses':>7} {'repaired':>9} "
          f"{'rpm first':>10} {'rpm last':>9} {'vs V %':>7}  set point")
        for r in sp.itertuples():
            flag = ", ".join((["TOO FEW PULSES"] if r.too_few_pulses else [])
                             + (["SPEED NOT AS VOLTAGE"] if r.off_voltage else [])) or (
                "ok" if r.with_speed == r.steps else f"{r.steps - r.with_speed} without a speed")
            w(f"  {r.fan_rpm:>8} {r.steps:>6} {r.with_speed:>6} {r.pulses:>7} {r.repairs:>9} "
              f"{_f(r.rpm_first, '.1f'):>10} {_f(r.rpm_last, '.1f'):>9} "
              f"{_f(100 * r.vs_voltage, '+.1f'):>7}  {flag}")
        st = res["steps"]
        miss = st[~st.has_speed]
        if 0 < len(miss) <= 20:
            w("  steps without a speed:")
            for r in miss.itertuples():
                why = (f"pulse gap of {r.gap_ratio:.1f} local intervals"
                       if r.why_no_speed == "pulse gap" else r.why_no_speed)
                w(f"    {r.fan_rpm} rpm, {str(r.t_local)[11:]}, {r.amps:.4f} A: {why}")
        elif len(miss):
            w(f"  {len(miss)} steps without a speed: --steps lists them")
        if steps:
            w(f"\n  {'fan rpm':>8} {'host time':>9} {'amps':>7} {'volts':>7} {'watts':>7} "
              f"{'rotor rpm':>9} {'early':>7} {'lambda':>7}  no speed because")
            for r in st.itertuples():
                w(f"  {r.fan_rpm:>8} {str(r.t_local)[11:]:>9} {r.amps:>7.4f} {r.volts:>7.3f} "
                  f"{r.watts:>7.4f} {_f(r.rotor_rpm, '.1f'):>9} {_f(r.rotor_rpm_early, '.1f'):>7} "
                  f"{_f(r.tip_speed_ratio, '.3f'):>7}  {r.why_no_speed}")

    w("\n  Peak power (docs/13 §10): P_max the largest step; the rig's fit alongside")
    w(f"  {'fan rpm':>8} {'m/s':>6} {'P_max W':>8} {'at A':>7} {'rotor rpm':>9} {'lambda':>7} "
      f"{'P_fit W':>8}  limited_by")
    for r in res["peaks"].itertuples():
        w(f"  {r.fan_rpm:>8} {r.wind_mps:>6.2f} {r.p_max_w:>8.4f} {r.i_at_p_max_a:>7.4f} "
          f"{_f(r.rotor_rpm, '.1f'):>9} {_f(r.tsr, '.3f'):>7} {r.p_max_fit_w:>8.4f}  "
          f"{r.limited_by}")

    w("\n  Checks")
    for c in res["checks"]:
        w(f"  {c.status:<11} {c.name}: {c.text}")
    w("\n  Not checked here: §9's Fan row; run its fan-current command.")
    fails = [c for c in res["checks"] if c.status == "FAIL"]
    if fails:
        w("\n  Before the next mounting:")
        for c in fails:
            w(f"  - {c.name}: {c.action}")
    else:
        w("  Nothing to act on.")
    w()


def write_steps(res, path):
    """The per-step table: rotor_rpm is blank where the step has no speed; rotor_rpm_tacho and
    speed_ok_tacho are tacho.py's, as in the 1 Oct rotor_speed_by_dwell.csv."""
    cols = ["fan_rpm", "wind_mps", "t_unix", "t_local", "demand_a", "volts", "amps", "watts",
            "rotor_rpm", "rotor_rpm_early", "tip_speed_ratio", "has_speed", "why_no_speed",
            "gap_ratio", "speed_ok", "rotor_rpm_tacho", "rotor_rpm_from_voltage", "t_daq"]
    t = res["steps"][cols].rename(columns={"fan_rpm": "fan_rpm_cmd", "speed_ok": "speed_ok_tacho"})
    t.insert(0, "run_name", res["run"])
    t.to_csv(path, index=False, float_format="%.6f")


def build_parser():
    ap = argparse.ArgumentParser(
        description="The check after each December sweep (docs/13 §9.1): rotor speed at every "
                    "load step, peak power, and the Plain2 stop rule.")
    ap.add_argument("run", help="the run name given to blade_sweep.py --blade")
    ap.add_argument("--logger", help="the mounting's logger export (.csv, or .csv.gz)")
    ap.add_argument("--previous", help="for a Plain2 run: the Plain2 run before it (§9)")
    ap.add_argument("--logs", default=str(LOGS), help="folder of the sweep files (default logs/)")
    ap.add_argument("--clock-offset", type=float, default=0.0, dest="clock_offset",
                    help="logger clock minus host clock, seconds, from the clock photographs; "
                         "needed only when they differ by more than about 10 s")
    ap.add_argument("--steps", action="store_true", help="print every load step")
    ap.add_argument("--csv", help="write the per-step table to this file")
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        res = check(a.run, logger=a.logger, previous=a.previous, logs=a.logs,
                    clock_offset=a.clock_offset)
        print_report(res, steps=a.steps)
    except InputError as e:
        print(f"\n  cannot check {a.run}: {e}\n", file=sys.stderr)
        return 2
    except Exception:
        traceback.print_exc()
        print(f"\n  the check itself failed on {a.run} (exit 3), not the run: make the checks of "
              "docs/13 §9 by hand\n", file=sys.stderr)
        return 3
    if a.csv:
        if res["steps"] is None:
            print("  --csv: no per-step speeds to write\n")
        else:
            try:
                write_steps(res, a.csv)
                print(f"  wrote {a.csv}\n")
            except OSError as e:
                print(f"  --csv: cannot write {a.csv} ({e})\n", file=sys.stderr)
    return 1 if any(c.status == "FAIL" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
