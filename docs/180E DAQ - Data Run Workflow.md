---
tags:
  - 180E-DAQ
  - internals
aliases:
  - Data run
  - ExperimentWorker
---

# Data Run Workflow

Back to [[180E DAQ]] · User guide: [[180E DAQ - Experiment Control Tab]]

This note follows one acquisition from the **Start Data Acquisition** click to the closed HDF5 file. Line numbers refer to commit `612c345`.

## Overview

```mermaid
sequenceDiagram
    actor User
    participant GUI as ExperimentControl (GUI thread)
    participant W as ExperimentWorker (QThread)
    participant PD as ProbeDriveXY
    participant S as WaveSurfer
    participant F as HDF5FileHandler
    User->>GUI: Start Data Acquisition
    GUI->>GUI: save dialog, build position list
    GUI->>W: run_worker_async(ExperimentWorker)
    W-->>GUI: started (controls frozen)
    W->>S: connect() - VICP, *IDN?, probe trace names
    W->>F: open(), write_meta_data()
    W->>S: max_samples(), displayed_traces(), TRIG_MODE NORM
    loop every record (position x shot)
        opt position differs from the last one
            W->>PD: enable(), move_to_position(x, y)
            PD-->>W: returns when no axis status contains M
            W->>PD: current_probe_position()
            W-->>GUI: position_changed(x_enc, y_enc)
            W->>PD: disable()
        end
        W->>S: arm_scope() - TRIG_MODE SINGLE, wait for STOP
        W->>S: acquire_displayed_traces()
        W->>S: TRIG_MODE NORM
        W->>F: append(position, data, headers)
        W-->>GUI: finished_position(x, y)
        W->>S: screen_dump()
        W-->>GUI: new_screen_dump
    end
    W->>F: close()
    W->>S: disconnect()
    W-->>GUI: finished - "Data acquisition complete"
```

## 1. GUI side: `ExperimentControl.start_data_run()`

`gui_tester/widgets/experimentcontrol.py:229`

1. A `QFileDialog` asks for the output path. Cancelling returns without doing anything.
2. The grid parameters (`PositionControls.collect_parameters()`) and run parameters (`AcquisitionControls.get_values()`) are collected.
3. `get_experiment_positions()` expands them into the full record list. For Cartesian scans that is `compute_cartesian_experiment_position_list()` (`:29`): a snake raster in which every point is repeated `num_shots` times consecutively. See [[180E DAQ - Experiment Control Tab#Cartesian scan order]].
4. A `QuickExperimentRunConfig` dataclass (`schemas/schemas.py`) bundles:
   - the scope IP
   - the output path
   - the position list
   - the shots per position
   - the channel descriptions
   - the **existing** `ProbeDriveXY` owned by the Motor Movement panel. The worker reuses the GUI's motor connections instead of opening new ones.
5. An `ExperimentWorker` is created and its signals are connected (table below). Creating it also creates the `WaveSurfer`, which opens a VISA `ResourceManager`, on the GUI thread.
6. `run_worker_async()` (`basic_templates/basic_application_tab.py:33`) moves the worker onto a new `QThread` and starts it.

| Worker signal | GUI slot | Effect |
| --- | --- | --- |
| `started` | `freeze_all_controls` | Disables the panels, sets module-global `data_running = True` (pauses the 500 ms encoder poll) |
| `position_changed(float, float)` | `update_current_position_during_data_run` | Moves the red star to the encoder readback |
| `finished_position(float, float)` | `mark_finished_positions` | Adds a green point |
| `new_screen_dump` | `update_screen_dump` | Reloads `scope_screen_dump.png` |
| `status_changed(str)` | `display_status` | `print()` to the terminal |
| `stopped` / `failed(str)` | `acquisition_canceled` | "Data acquisition cancelled." dialog, re-enables controls |
| `finished` | `data_run_finished` | "Data acquisition complete." dialog, re-enables controls, resets green points |
| `progress_changed(int)` | *(not connected)* | |

## 2. Worker side: `ExperimentWorker.run()`

`gui_tester/widgets/experiment_page_widgets/workers/DataRunWorker.py:54`

### Setup

1. **Validate** (`:165`): the position list is non-empty, the scope IP is set, and the output path ends in `.h5`.
2. **Connect scope** (`WaveSurfer.connect()`):
   - opens `VICP::<ip>` and queries `*IDN?`
   - sets a 5 s timeout, a 10 MB chunk size and `COMM_HEADER OFF`
   - probes which trace names exist on this scope
3. **Open file** (`HDF5FileHandler.open()`): creates the file in `"w"` mode, which truncates any existing file, and builds the group skeleton.
4. **Metadata**: `positions_requested` (the full list), the `shotperpos` attribute and the scope `*IDN?` string.
5. `n_times = max_samples()` (the scope's current record length), and `traces = displayed_traces()`.
6. `TRIG_MODE NORM`.

### Per record (`:96`)

1. **Stop check.** If `request_stop()` was called, emit `stopped` and return.
2. **Move, only if the position changed.** The previous position starts as (-999, -999), so the first record always moves.
   - `enable()` sends `ME` to both drives.
   - `move_to_position(x, y)`: `FP<steps>` to X, wait 0.5 s, `FP<steps>` to Y, wait 0.5 s. It then polls `RS` on both drives every ~0.2 s until neither status contains `M`. It raises `TimeoutError` after 300 s.
   - `current_probe_position()` reads the encoders (`EP`); the GUI gets `position_changed`.
   - `disable()` sends `MD`, so the motor drives are de-energised during acquisition to keep their switching noise out of the probe signals.
3. **Stop check** again.
4. **Arm and wait for a trigger:** `arm_scope()` sends `TRIG_MODE SINGLE` and polls until `TRIG_MODE?` returns `STOP` and `*OPC?` returns 1. The timeout is 10 s.
5. **Read every displayed trace:** `acquire_displayed_traces()` transfers each trace as 16-bit words, converts to volts and truncates to `n_times`. See [[180E DAQ - LeCroy Scope#Waveform transfer]].
6. `TRIG_MODE NORM`, so the scope screen keeps updating between records.
7. **Write:** `HDF5FileHandler.append()` grows every dataset by one row, writes the data and header, and calls `flush()`.
8. Emit `finished_position`.
9. **Screen dump:** `SCREEN_DUMP` is read and written to `./scope_screen_dump.png`, then `new_screen_dump` is emitted.
10. Emit `progress_changed`.

> [!warning] A missed trigger is not detected
> If no trigger arrives within 10 s, `arm_scope()` returns **silently** and the record is filled with whatever waveform is already in the scope memory, normally the previous shot. Duplicate consecutive records in a file are a sign of this. See [[180E DAQ - Known Issues]].

> [!note] Scope averaging is not awaited
> The run uses single-trigger mode. The older `wait_for_sweeps()` and `wait_for_max_sweeps()` helpers, which waited for an averaging count, are not called. If averaging is turned on at the scope, a saved trace may not contain the full average.

### Cleanup (`:178`)

The cleanup closes the HDF5 file, disconnects the scope and emits `finished`. It runs in a `finally:` block, so it also runs after an error or a stop. That is why a failed run shows *both* the "cancelled" and the "complete" dialogs.

## Timing budget per record

| Step | Cost |
| --- | --- |
| Move (only when the position changes) | travel time at the set velocity + **1.0 s** of fixed sleeps (0.5 s after each axis command) + up to 0.2 s polling granularity |
| Arm and trigger | the time until your next shot (≤ 10 s before the silent timeout) |
| Transfer | 2 bytes × record length × number of displayed traces, over VICP |
| Screen dump | one PNG (typically < 40 kB) **every record**, duplicates included |

## Stopping a run

There is currently **no stop button** for a run. `ExperimentWorker.request_stop()` exists and is thread-safe (it uses a `threading.Event`), but nothing in the GUI calls it. Your options are:

- **Stop Motor** halts the current move only. The worker then sees "not moving", takes data at the wrong position, and carries on with the next move.
- **Closing the window** calls `QThread.quit()` + `wait()`. That cannot interrupt `run()`, so the window waits for the whole scan to finish.
- **Killing the process** (Ctrl-C or `kill`) works. The file is flushed after every record, so it normally stays readable up to the last complete record. Close it in analysis code and check the dataset lengths.

## Threading notes

- The worker and the GUI share **one `ProbeDriveXY`**. `MotorClient` holds a lock around each command/response pair, so GUI and worker commands cannot interleave on a socket. The 500 ms GUI poll is also suppressed during the run through the `data_running` flag.
- Only one worker thread per tab is tracked (`ApplicationTab.thread`). `start_data_run()` does not check whether a machine-configuration load is still running, so in principle it could replace that thread reference.

Related: [[180E DAQ - Architecture]], [[180E DAQ - HDF5 File Format]]
