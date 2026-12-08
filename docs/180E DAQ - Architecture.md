---
tags:
  - 180E-DAQ
  - internals
  - architecture
aliases:
  - DAQ architecture
---

# Architecture

Back to [[180E DAQ]]

## Component map

```mermaid
flowchart TD
    main["app.py<br/>MainWindow (QTabWidget)"]
    main --> EC["ExperimentControl tab"]
    main --> MW["MagnetWidget tab"]

    subgraph experiment ["Experiment tab"]
        EC --> CAN["MyMplCanvas"]
        EC --> PC["PositionControls"]
        EC --> AC["AcquisitionControls"]
        EC --> SCH["ScopeChannel"]
        EC --> ST["StatusWidget"]
        EC --> DS["DeviceSpecification"]
        EC --> MM["MotorMovement"]
        EC -. worker .-> LMW["LoadMachineWorker"]
        EC -. worker .-> EW["ExperimentWorker"]
    end

    subgraph magnets ["Magnets tab"]
        MW --> FL["FieldLine"]
        MW --> FS["FieldStrength"]
        MW --> CD["CurrentDisplay"]
        MW --> CCW["CurrentControlWidget"]
        MW -. worker .-> FCW["FieldCalculationWorker"]
        MW -. persistent thread .-> RPC["RaspberryPiController"]
    end

    subgraph devices ["devices/"]
        PD["ProbeDriveXY"] --> MOT["Motor x2"] --> MC["MotorClient<br/>TCP 7776"]
        WS["WaveSurfer"] --> WSC["WaveSurferClient<br/>VISA VICP"]
        H5["HDF5FileHandler"]
    end

    MM --> PD
    EW --> PD
    EW --> WS
    EW --> H5
    RPC --> PI[("Raspberry Pi<br/>TCP 5000")]
```

## Layers

| Layer | Location | Contents |
| --- | --- | --- |
| Packaging | `pyproject.toml` | Package name, dependencies, the `daq180e` command (→ `daq180e.app:main`), version from git tags ([[180E DAQ - Versioning and Releases]]) |
| Entry point | `src/daq180e/app.py` | Parses `--config` / `--version`, builds `QApplication`, applies the style, reads `AppConfig`, creates `MainWindow` with two tabs, calls each tab's `shutdown()` in `closeEvent`. Also reachable through `__main__.py` (`python -m daq180e`) and the root `main.py` launcher. |
| Package infrastructure | `src/daq180e/__init__.py`, `paths.py`, `provenance.py` | `__version__`; absolute locations of bundled files; `software_provenance()` / `version_label()` for data files and the window title |
| Configuration | `src/daq180e/config.py`, `src/daq180e/utils/file_util.py` | `AppConfig.device_ip(name)`; `list_data_files(dir)` returns sorted `*.csv` paths |
| Transport clients | `src/daq180e/devices/clients/` | `DeviceClient` ABC (`connect`, `disconnect`, `is_connected`) and its implementations `MotorClient`, `WaveSurferClient`, `PiClient` |
| Instruments | `src/daq180e/devices/` | `Motor`, `ProbeDriveXY`, `WaveSurfer`. They know the command set; the clients only move bytes. |
| Edge code | `src/daq180e/devices/edge_code/` | Runs on the Raspberry Pi, not on the DAQ PC |
| GUI base classes | `src/daq180e/widgets/basic_templates/` | Tab, panel and worker templates and form-row widgets (below) |
| Panels | `src/daq180e/widgets/experiment_page_widgets/`, `magnet_control_widgets/` | One class per group box |
| Workers | `…/workers/` | Code that runs off the GUI thread |
| Schemas | `…/schemas/schemas.py` | `QuickExperimentRunConfig` dataclass passed from GUI to worker |

The **client / instrument split** is the main design idea. To support a different scope or motor, write a new client (or reuse one) and a new instrument class with the same public methods.

## Base classes

### `ApplicationTab(QWidget)`

File: `basic_templates/basic_application_tab.py`

- A tab is expected to implement `_build_layout()`, `_connect_signals()` and `_initialize_tab()`.
- `run_worker_async(worker, finished_call, failed_call, widget=None)`:
  - creates a `QThread` and moves the worker onto it
  - connects `started → worker.run`, `worker.finished → finished_call` and `worker.failed → failed_call`
  - quits the thread and calls `deleteLater` on both the worker and the thread when the worker is done
  - finally calls `on_thread_finished(widget)`, which re-enables `widget`
- It tracks **one** worker at a time in `self.thread` / `self.worker`.
- `shutdown()` quits and waits for that thread.

### `BasicAppWidget(QGroupBox)`

File: `basic_templates/basic_application_widget.py`

A group box with an optional title. Subclasses implement `_build_layout()`, `_connect_signals()` and `_initialize_widget()` and call the last one from `__init__`.

### `Worker(QObject)`

File: `basic_templates/generic_worker.py`

- `run()` calls `do_work()` and emits `finished(*result)`. If `do_work()` raises, it emits `failed(str(exception))` instead.
- Subclasses redefine `finished` with their own signature:
  - `LoadMachineWorker.finished(str, float, float)`
  - `FieldCalculationWorker.finished(dict)`
- `ExperimentWorker` overrides `run()` entirely and defines its own signal set.

### Form rows

File: `basic_templates/TextInputBox.py`

| Class | Widget | API |
| --- | --- | --- |
| `UserTextRow` / `UserTextColumn` | label + `QLineEdit` | `update_text()`, `read_value()` |
| `UserSpinBoxRow` | label + `QSpinBox` (default 1–100) | `set_range()`, `set_value()`, `read_value()` |
| `UserDoubleSpinBoxRow` | label + `QDoubleSpinBox` (±100, step 0.01, 2 dp, optional suffix) | same, plus `set_step_size()`, `set_decimals()` |
| `DropdownRow` | label + `QComboBox` | signal `optionSelected(str)`, `current_option()` |
| `make_form_table(rows)` | `QFormLayout` container | |

`StatusLED` (`basic_templates/status_led.py`) is a round indicator with the states `OFF`, `GREEN`, `ORANGE` and `RED`.

## Threading model

| Work | Runs on | Notes |
| --- | --- | --- |
| All widgets and plotting | GUI thread | |
| Manual **Move Motor**, **Set Zero**, **Set/Get velocity**, **Stop Motor** | GUI thread | Socket I/O blocks the UI. A move blocks until it completes (≤ 5 min). |
| 500 ms encoder poll (`QTimer`) | GUI thread | Skipped while `data_running` is true |
| Motor connect at start-up | GUI thread | Up to 30 retries per motor before the window appears |
| Machine-config CSV load | worker `QThread` | `LoadMachineWorker` |
| Data run | worker `QThread` | `ExperimentWorker`; shares the GUI's `ProbeDriveXY` |
| Field calculation | worker `QThread` | `FieldCalculationWorker` |
| Pi connection | persistent `QThread` | `RaspberryPiController`, connected when the tab is created |

Concurrency safeguards:
- `MotorClient` has an I/O lock per drive.
- `data_running` is a **module-level global** in `experimentcontrol.py`, set by `freeze_all_controls()` and cleared by `enable_all_controls()`.
- `ExperimentWorker` has a `threading.Event` for stop requests. It is not exposed in the GUI yet.

> [!tip] PyQt6 aborts on unhandled exceptions in slots
> When a Python exception escapes a slot (a button handler, or a handler for a worker's signal), PyQt6 calls `qFatal()` and the whole application exits. Several known bugs crash the app this way. See [[180E DAQ - Known Issues]].

## Unused or placeholder modules

| Module | State |
| --- | --- |
| `devices/motor_heartbeat.py` | Imports only, no code |
| `devices/clients/rpi_client.py` | Complete client for the new Pi server, not used by the GUI |
| `experiment_page_widgets/AxisConrols_ui.py` | `AxisControls` panel (axis ranges), not placed in any layout |
| `experiment_page_widgets/SoftwareVersion_ui.py` | Version/last-modified box, not placed |
| `experiment_page_widgets/status_ui.py` | Placed, but never updated |
| `version_number = "03/01/2018 12:37pm"` | Leftover constant in several widget files, not meaningful |

## Extending

- **New instrument:** add a `DeviceClient` subclass in `devices/clients/`, an instrument class in `devices/`, the IP in `network_setup.json`, and pass it into the tab like `device_ips`.
- **New panel:** subclass `BasicAppWidget`, implement the three `_…` methods, and add it to the tab's `_build_layout()`.
- **New background task:** subclass `Worker`, implement `do_work()` returning a tuple, and start it with `run_worker_async`.
- **New saved quantity:** extend `HDF5FileHandler.append()` (see [[180E DAQ - HDF5 File Format]]), pass the value from `ExperimentWorker._run_experiment()`, and bump `FILE_FORMAT_VERSION`.
- **New bundled data file:** put it under `src/daq180e/`, add a constant to `paths.py`, and commit it. Only git-tracked files are packaged.
- **New dependency:** add it to `dependencies` in `pyproject.toml`, then `pip install -e .`.

Related: [[180E DAQ - Data Run Workflow]], [[180E DAQ - Versioning and Releases]], [[180E DAQ - Legacy Code]]
