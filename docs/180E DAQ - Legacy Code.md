---
tags:
  - 180E-DAQ
  - legacy
aliases:
  - DAQ legacy scripts
---

# Legacy Code

Back to [[180E DAQ]]

None of these folders is imported by `main.py`. They are kept for reference.

## `archived/`: original 2016–2018 programs

These are the scripts the lab used before the PyQt6 rewrite (added to git in 2020 and moved here on 2026-06-16). They use PyQt5 and flat module imports, so run them from inside `archived/`.

| File | Purpose |
| --- | --- |
| `Data_Run_GUI.py` | PyQt5 GUI (Yuchen Qian, Oct 2017) for an **axial (cm) / θ (degree)** probe drive |
| `Data_Run_GUI_xy.py` | The same GUI for the **XY** drive; the ancestor of today's Experiment Control tab |
| `Data_Run_2D.py` | Script driver: builds the positions array, picks the file name (tkinter dialog), sets IPs and channel descriptions |
| `Acquire_Scope_Data_2D.py` | The acquisition loop and the **legacy HDF5 format** (see [[180E DAQ - HDF5 File Format#Differences from the legacy (2017–2018) format]]). Also stores the Python source in `/Meta/Python/Files`. |
| `LeCroy_Scope.py` | Patrick's 2016 LeCroy driver; became `gui_tester/devices/wavesurfer.py` |
| `Motor_Control_2D.py` / `Motor_Control_2D_xy.py` | Two-axis control (axial/θ and XY variants); became `ProbeDriveXY` |
| `Single_Motor_Control.py` | Applied Motion eSCL client for one drive; became `MotorClient` + `Motor` |
| `find_ip_addr.py` | Finds motor IPs by running `nmap` and matching the network-adapter manufacturer. The results were cached in `motor_server_ip_address_cache.tmp`. Replaced by the fixed IPs in `network_setup.json`. |
| `wavegen_control.py` | Socket client for a waveform generator (not used by the new code) |
| `scope_screen_dump.png` | Example screenshot |

## `cleanup/`: intermediate refactor (June 2026)

These are copies of the `archived/` files with PEP 8-style renames (`LecroyScope.py`, `MotorControl2d.py`, `MotorControl2d` class), unused imports removed and small fixes. This was the step between `archived/` and `gui_tester/`. Everything here has since been reworked into `gui_tester/`.

## `src/machineDaqApp/`: placeholder

This is the skeleton of a planned `src/`-layout package (`app.py`, `ui/main_window.py`, `ui/widgets/*.py`). Every file is **empty**, except `main.py`, which imports a non-existent `myapp.app`.

## `test_environment/file_reader_test.py`

Despite the name, this is not an HDF5 reader. It is a self-contained **PyQt5 prototype** of the "dropdown → worker `QThread` → matplotlib plot" pattern. It writes three demo CSVs to a temporary directory and plots whichever one you choose. The pattern became `DeviceSpecification` + `LoadMachineWorker` + `ApplicationTab.run_worker_async()`.

To read real data files, use the reader in [[180E DAQ - HDF5 File Format#Reading a file in Python]].
