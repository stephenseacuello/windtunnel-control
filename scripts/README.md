# scripts/

Standalone, no dependency on the rest of the package, except `december_session_check.py`, which imports
`src/` (`sweep_core`, `compare_blades`) and `reports/roughness_2026-09/src/` (`tacho`, `data`).

## december_session_check.py

The check to run right after each December sweep (`docs/13_december_round.md` §9.1): rotor speed at every
load step from the tachometer logger, set points without a speed, peak power, and the Plain2 stop rule. Needs
numpy and pandas (the system python3; the repo venv has no pandas). Tests: `tests/test_december_session_check.py`.

## rpm.py

```bash
pip install pymodbus pyserial
python rpm.py
```

```
rpm> 600      set 600 rpm
rpm> ?        read back actual
rpm> 0        stop
rpm> q        quit (always stops the fan)
```

130 lines, one file. Settings are the six constants at the top.

Use this when you want to spin the tunnel and nothing else. Use `src/run.py`
or the dashboard when you want profiles, logging, calibration, or gusts.

### Four things in it that look removable and are not

**The keep-alive thread.** Parameters 3018/3019 make the drive fault and stop
if it stops hearing from the host. That watchdog is what makes it safe to run a
15 HP fan from a laptop — but something has to keep talking while you sit at
the prompt. Delete it and the fan stops on its own after 3 seconds, and you
will think the script is broken.

**The `try/finally`.** Ramps down on every exit path including Ctrl-C. The
alternative is a fan still turning after you have closed the terminal.

**Reference before run, then READY→RUN.** Send the run bit first and the fan
accelerates toward whatever setpoint the previous session left in the register.
And the drive latches on the *rising* edge of the run bit — if the control word
already reads 0x047F from a session that died badly, writing it again does
nothing while every write reports success.

**The clamp.** `RPM_MAX = 1700` is the top of the tested band, not the drive's
capability.

### The one unverified number

`RPM_PER_HZ = 29.17` assumes a 4-pole 1750 rpm / 60 Hz motor on a direct drive.
It is self-consistent with the Feb 13 data but has not been checked against the
hardware. One anemometer reading settles it — see `verify` in the playbook.
Change that constant and everything else follows.

## section_balance_logger.py and section_balance_analyze.py

The blade-section force test: two load cells on a Nano 33 BLE Sense running
`firmware/section_balance/`. Wiring, procedure and conventions are in
`firmware/section_balance/README.md`.

```bash
python scripts/section_balance_logger.py --set Plain --session a_sweep
python scripts/section_balance_analyze.py logs/section_balance/<session> --rig rig.yaml
```

The logger records dwells (wind-off zeros, wind points, support tares,
calibration loads, accelerometer bursts) and never commands the fan; the
analysis gives Cd and Cl with uncertainty, the CFD overlaid. `--simulate`
runs the logger against a simulated board with known forces. Neither imports
anything from `src/`; the analysis imports the logger's file-format
definitions so the two cannot drift apart.
