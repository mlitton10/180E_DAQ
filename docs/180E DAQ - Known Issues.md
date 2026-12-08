---
tags:
  - 180E-DAQ
  - bugs
  - todo
aliases:
  - DAQ bugs
  - DAQ TODO
---

# Known Issues

Back to [[180E DAQ]]

This list started from a code review on 2026-12-08. Items marked **(verified)** were reproduced off-line. The others follow directly from the code but were not exercised on hardware. Line numbers refer to v0.1.0 and drift as the code changes; the function names are the stable reference.

When you fix an item:
1. Tick it, add *(fixed in vX.Y.Z)*, and move it to [[#Fixed]] at the bottom.
2. Add a line to [[180E DAQ - Changelog]].

## 1. Affects the data you save

- [ ] **`time` dataset is never written (all zeros)** (verified)
  - **Where:** `workers/file_handler.py:97-102` creates `Acquisition/LeCroy_scope/time` but nothing assigns to it.
  - **Fix:** create it with `data=time` instead of `shape=`.
  - **Workaround:** rebuild the time axis from the header ([[180E DAQ - HDF5 File Format#Reading a file in Python]]).
- [ ] **Every trace gets the last trace's WAVEDESC header**
  - **Where:** `devices/wavesurfer.py:507-513`. The headers are collected in a second loop, after all traces have been read.
  - **Effect:** per-channel `vertical_gain`, `vertical_offset`, coupling and `wave_source` are wrong for all but the last channel. Time fields are unaffected.
  - **Fix:** store `numpy.void(self.header_bytes())` right after each `acquire_trace()`, as the 2017 code did.
- [ ] **Missed trigger → stale data saved silently**
  - **Where:** `wavesurfer.py:624-630`. `arm_scope()` returns without error after its 10 s timeout, and the previous waveform is read and saved as a new record.
  - **Fix:** raise `TimeoutError`, or retry, and/or record a per-record "triggered" flag.
- [ ] **Channel descriptions are not saved**
  - **Where:** `workers/DataRunWorker.py:130-133` puts `description`, `recorded` and `shots per position` into the dict, but `HDF5FileHandler.append()` ignores them.
  - **Fix:** write them as attributes on each trace dataset when it is created.
- [ ] **Encoder positions are not saved**
  - **Where:** only commanded positions go into `/positions`. The encoder readback from `current_probe_position()` is only sent to the GUI.
  - **Fix:** add an `/encoder_positions` dataset.
- [ ] **Header dtype size typo** (verified)
  - **Where:** `file_handler.py:75` uses `WAVEDESC_SIZE=364`, but the header is 346 bytes, so records are zero-padded.
  - **Fix:** `from daq180e.devices.wavesurfer import WAVEDESC_SIZE`.
- [ ] **Scope averaging is not awaited.** A single trigger is taken per record. If the scope's averaging is on, the saved trace may be a partial average. Either document "averaging off", or call `wait_for_sweeps()` when the averaging count is > 1.

## 2. Crashes the application or a feature doesn't work

- [ ] **A second data run in the same session crashes the GUI** (verified matplotlib part)
  - **Where:**
    - `experimentcontrol.py:282-283` calls `canvas.clear_visited_probe_position()` and then `canvas.initialize_visited_points()` *without storing the result*.
    - On the next run, `canvas_ui.py:164` removes the already-removed artist again → `ValueError` → PyQt6 abort.
  - **Fix:** `self.canvas.visited_points, self.canvas.finished_x, self.canvas.finished_y = self.canvas.initialize_visited_points()`.
  - **Workaround:** restart the app between runs.
- [ ] **"Take Single Test Shot" crashes the GUI**
  - **Where:** `experimentcontrol.py:314` uses `TestShotThread`, which no longer exists → `NameError` in a slot → abort.
  - **Fix:** implement a `TestShotWorker` (arm, acquire, screen dump, no file) or hide the button.
- [ ] **Polar scans fail**
  - **Where:** `experimentcontrol.py:58-80`. `compute_polar_experiment_position_list()` returns `(X, Y)` arrays instead of a list of `[x, y]` points and ignores `num_shots`.
  - **Fix:** return `[[x, y]] * num_shots` per point, as the Cartesian version does.
- [ ] **"Set Current" doesn't set any current**
  - **Where:** `CurrentControlWidget.currentSet` is emitted (`CurrentControlWidget.py:32`) but never connected. `RaspberryPiController.set_outputs()` is never called.
  - **Next steps:** see [[180E DAQ - Magnet Control#Wiring still needed to actually set currents]].
- [ ] **Pi server script cannot start.** Undefined `Channel`/`PigpioPWM`/`MockPWM`, duplicate `main()` and `__main__` blocks, GPIO set up at import with `GPIO.PWM` before `setup`, and `BOARD` pin 20 is ground. See [[180E DAQ - Raspberry Pi Magnet Server]].
- [ ] **`PiClient` cannot connect** (verified `Thread` part)
  - `threading.Thread(self._reader, …)` must be `target=self._reader`.
  - Also: `__enter__` returns `None`, `connected` fails before the first status, `wait_settled` is missing `abs()`, and the `set` message format doesn't match the server.
- [ ] **Legacy Pi server range check vs PSU limits.** The server accepts 0–100 for every PSU, but PSU 1 and 2 have I_max = 10 A, so a request above 10 A gives a duty cycle above 100 % and an error.

## 3. Safety and control

- [ ] **No way to abort a data run**
  - `ExperimentWorker.request_stop()` exists but no button calls it.
  - Closing the window waits for the run to finish.
  - **Fix:** add a *Stop Acquisition* button wired to `request_stop()`, and make `shutdown()` call it before `wait()`.
- [ ] **Stop Motor during a run doesn't abort the run.** It halts the current move; the worker then acquires at the wrong position and continues. It should also call `request_stop()`.
- [ ] **Manual moves block the GUI**
  - **Where:** `MotorMovement.move_to_position()` runs on the GUI thread, which is frozen until the move completes (≤ 5 min).
  - **Effect:** **Stop Motor cannot be pressed during a manual move.**
  - **Fix:** run manual moves in a worker, and keep Stop on the GUI thread (the client lock allows `ST` between polls).
- [ ] **Drive faults are not detected.** `wait_for_motion_complete()` only looks for `M` in the status, so a drive in alarm or fault (`A`/`E`) is treated as "arrived".
- [ ] **No socket timeouts on motor connections.** A drive that stops responding hangs the caller (the GUI thread, for polls and manual moves) indefinitely.
- [ ] **App won't open without both motors.** `MotorMovement.__init__` connects synchronously, with 30 retries per motor. Consider connecting lazily or in a worker, with a status LED.

## 4. Usability

- [ ] Failed runs show *"Data acquisition cancelled."* with no reason, followed by *"Data acquisition complete."*. Show the `failed(str)` message, and don't emit `finished` on failure (or don't connect both slots to dialogs).
- [ ] The Status panel is never updated. Connect `status_changed` to `StatusWidget.set_status`, `progress_changed` to a progress bar, and drive the LEDs.
- [ ] Displaying a math or memory trace (F1, M1, …) makes the run fail with `KeyError` (`DataRunWorker.py:131`). Either skip non-channel traces or allow descriptions for them.
- [ ] *Number of total runs* is collected and ignored.
- [ ] The velocity boxes say **rpm**, but eSCL `VE` is rev/s (check the drive manual). The spin box also allows negative values.
- [ ] **Set Zero** reports success before sending anything; the real result goes to the terminal only.
- [ ] Both canvas axes are inverted after loading a machine configuration. `update_axis(x1, y1, x2, y2)` calls `set_xlim(x2, x1)`. Confirm whether this was meant to match a physical viewing direction.
- [ ] The current-position box is editable but overwritten every 500 ms. Make it read-only.
- [ ] A screen dump is taken after **every** record, duplicates included. Consider doing it once per position.
- [ ] Output paths without `.h5` are rejected only after the dialog. Use `QFileDialog` `defaultSuffix`, or append `.h5` automatically.
- [ ] `start_data_run()` doesn't check whether another worker (the machine-config load) is still running.

## 5. Code health

- [ ] `WaveSurfer.wait_for_max_sweeps()` calls `self.scope.write_status_msg` (should be `self.write_status_msg`).
- [ ] `WaveSurfer.autoscale()` assigns into a tuple (`bins[1] = …`).
- [ ] `WaveSurferClient.disconnect()` raises `AttributeError` when `connection` is `None` (currently swallowed by the worker's cleanup). `ConnectionError` messages are built from tuples.
- [ ] `wavesurfer.py`'s `__main__` block refers to the old class name `LecroyScope`, and the module imports `pylab` (an unused GUI dependency).
- [ ] `MotorClient` reads each reply with one `recv(1024)`. Read until CR instead.
- [ ] `MotorClient.MSIPA_CACHE_FN` and `motor_heartbeat.py` are leftovers.
- [ ] `data_running` is a module-level global. Make it an attribute of `ExperimentControl`.
- [ ] Unused panels (`AxisControls`, `SoftwareVersion`) and the `version_number` constants. The `SoftwareVersion` panel could now show `daq180e.provenance.version_label()`.
- [ ] No automated tests. The probe-position generator, the HDF5 writer and the WAVEDESC parsing are all easy to unit-test without hardware.

## Fixed

- [x] **Magnet field calculation couldn't find its data** *(fixed in v0.1.0)*. `FieldCalculation.py` opened `./data/magnet_information/…` relative to the current directory. It now uses `paths.MAGNET_DATA_DIR`.
- [x] **App had to be started from the repository root** *(fixed in v0.1.0)*. All bundled files are now located through `src/daq180e/paths.py`.
- [x] **`requirements.txt` listed PyQt5 instead of PyQt6** *(fixed in v0.1.0)*. Dependencies are now declared in `pyproject.toml`.
- [x] **Stale and untracked `__pycache__` files, no `.gitignore`** *(fixed in v0.1.0)*.
- [x] **Empty `src/machineDaqApp/` placeholder** *(removed before v0.1.0)*.

Related: [[180E DAQ - Architecture]], [[180E DAQ - Data Run Workflow]], [[180E DAQ - Changelog]]
