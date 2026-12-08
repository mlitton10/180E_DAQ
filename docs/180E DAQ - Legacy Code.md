---
tags:
  - 180E-DAQ
  - legacy
aliases:
  - DAQ legacy scripts
---

# Legacy Code

Back to [[180E DAQ]]

The pre-2026 programs and the intermediate refactors were **removed from the working tree** in commit `b3f65fb` (2026-12-08, "rename base folder"). They are not part of v0.1.0, but git keeps them. The last commit that still contains them is **`ce42368`**.

## Getting them back

```bash
git show ce42368:archived/LeCroy_Scope.py          # print one file
git ls-tree -r --name-only ce42368 archived         # list what was there
git worktree add ../180E_DAQ-legacy ce42368         # full read-only copy in a separate folder
git worktree remove ../180E_DAQ-legacy              # ...and remove it again
```

A *worktree* is a second checkout of the same repository in another folder, so you can browse or run the old code without touching your current work.

## Package name history

| When | Package folder | Import as |
| --- | --- | --- |
| until June 2026 | `archived/` (flat scripts) | `import LeCroy_Scope` etc. |
| June 2026 | `cleanup/` (renamed copies) | — |
| June – Dec 2026 | `gui_tester/` (first commit `fea1cd7`, 2026-06-23) | `from gui_tester.devices …` |
| Dec 2026 (briefly) | `src/` | `from src.devices …` |
| v0.1.0 onward | `src/daq180e/` | `from daq180e.devices …` |

## `archived/`: original 2016–2018 programs

These are the scripts the lab used before the PyQt6 rewrite. They were added to git in 2020. They use PyQt5 and flat module imports, so run them from inside `archived/`.

| File | Purpose |
| --- | --- |
| `Data_Run_GUI.py` | PyQt5 GUI (Yuchen Qian, Oct 2017) for an **axial (cm) / θ (degree)** probe drive |
| `Data_Run_GUI_xy.py` | The same GUI for the **XY** drive; the ancestor of today's Experiment Control tab |
| `Data_Run_2D.py` | Script driver: builds the positions array, picks the file name (tkinter dialog), sets IPs and channel descriptions |
| `Acquire_Scope_Data_2D.py` | The acquisition loop and the **legacy HDF5 format** (see [[180E DAQ - HDF5 File Format#Differences from the legacy (2017–2018) format]]). Also stores the Python source in `/Meta/Python/Files`. |
| `LeCroy_Scope.py` | Patrick's 2016 LeCroy driver; became `src/daq180e/devices/wavesurfer.py` |
| `Motor_Control_2D.py` / `Motor_Control_2D_xy.py` | Two-axis control (axial/θ and XY variants); became `ProbeDriveXY` |
| `Single_Motor_Control.py` | Applied Motion eSCL client for one drive; became `MotorClient` + `Motor` |
| `find_ip_addr.py` | Finds motor IPs by running `nmap` and matching the network-adapter manufacturer, caching the results in `motor_server_ip_address_cache.tmp`. Replaced by the fixed IPs in `network_setup.json`. |
| `wavegen_control.py` | Socket client for a waveform generator (not used by the new code) |

The **axial/θ drive** code (`Data_Run_GUI.py`, `Motor_Control_2D.py`) has no equivalent in `daq180e` yet. Start from these files if that drive comes back into use.

## `cleanup/`: intermediate refactor (June 2026)

These were copies of the `archived/` files with PEP 8-style renames (`LecroyScope.py`, `MotorControl2d.py`), unused imports removed and small fixes. It was the step between `archived/` and `gui_tester/`.

## `src/machineDaqApp/`: placeholder

This was an empty skeleton of a planned package layout (`app.py`, `ui/main_window.py`, `ui/widgets/*.py`). The `src/daq180e/` layout replaces it.

## `test_environment/file_reader_test.py` (local only, not in git)

Despite the name, this is not an HDF5 reader. It is a self-contained **PyQt5 prototype** of the "dropdown → worker `QThread` → matplotlib plot" pattern, which became `DeviceSpecification` + `LoadMachineWorker` + `ApplicationTab.run_worker_async()`.

To read real data files, use the reader in [[180E DAQ - HDF5 File Format#Reading a file in Python]].
