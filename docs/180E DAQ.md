---
tags:
  - 180E-DAQ
  - plasma-lab
  - software
aliases:
  - 180E DAQ Home
  - DAQ and Controls
---

# 180E DAQ

**180E_DAQ** is the data-acquisition and experiment-control program for the 180E plasma device. It is a PyQt6 desktop application with two tabs:

| Tab | What it does |
| --- | --- |
| **ExperimentControl** | Moves a two-axis (XY) probe drive through a grid of positions. At each position it captures every displayed trace on a LeCroy WaveSurfer oscilloscope over VISA (VICP) and appends it to an HDF5 file. |
| **Magnets** | Computes and plots the vacuum magnetic field (field lines and on-axis $B_z$) for three magnet power-supply currents. Setting the currents through a Raspberry Pi is still being built. |

> [!info] These notes are versioned with the code
> The notes live in the repository's `docs/` folder, so the copy inside a release tag describes that release. This copy describes **v0.1.0**. What changed between versions is in [[180E DAQ - Changelog]]. How releases work is in [[180E DAQ - Versioning and Releases]].
>
> The notes were written from a code review (2026-12-08) plus off-line tests of the HDF5 writer and the packaging. No hardware was attached, so behaviour that depends on the instruments is described from the code, not observed.

## Notes in this set

| Note | Read it when you want to… |
| --- | --- |
| [[180E DAQ - Setup and Running\|Setup and Running]] | Install, configure IP addresses, launch the app, run bring-up checks |
| [[180E DAQ - Experiment Control Tab\|Experiment Control Tab]] | Use the GUI to set up and run a probe scan |
| [[180E DAQ - Data Run Workflow\|Data Run Workflow]] | Know exactly what happens, in order, during an acquisition |
| [[180E DAQ - HDF5 File Format\|HDF5 File Format]] | Read the data files in analysis code (includes a tested reader) |
| [[180E DAQ - Probe Drive\|Probe Drive]] | Understand the motors, the eSCL protocol, units and zeroing |
| [[180E DAQ - LeCroy Scope\|LeCroy Scope]] | Understand the scope interface, waveform transfer and the WAVEDESC header |
| [[180E DAQ - Magnet Control\|Magnet Control]] | Understand the field-line calculation and the Magnets tab |
| [[180E DAQ - Raspberry Pi Magnet Server\|Raspberry Pi Magnet Server]] | Work on the Pi that drives the magnet supplies |
| [[180E DAQ - Architecture\|Architecture]] | Change the code: layers, threading, signals |
| [[180E DAQ - Known Issues\|Known Issues]] | Check for bugs that affect your data, crashes and planned fixes |
| [[180E DAQ - Versioning and Releases\|Versioning and Releases]] | Make a change, release a version, install a version, find which code wrote a file |
| [[180E DAQ - Changelog\|Changelog]] | See what changed in each version |
| [[180E DAQ - Legacy Code\|Legacy Code]] | Find the pre-2026 scripts, which are now only in git history |

## System at a glance

```mermaid
flowchart LR
    PC["DAQ PC<br/>daq180e"]
    XM["X motor drive<br/>192.168.0.71"]
    YM["Y motor drive<br/>192.168.0.81"]
    SC["LeCroy WaveSurfer<br/>192.168.0.15"]
    PI["Raspberry Pi<br/>192.168.0.5"]
    PSU["Magnet PSUs 1-3"]
    H5[("HDF5 run file")]
    PC -- "TCP 7776 · eSCL" --> XM
    PC -- "TCP 7776 · eSCL" --> YM
    PC -- "VICP (TCP 1861) · VISA" --> SC
    PC -- "TCP 5000 · JSON lines" --> PI
    PI -- "PWM → RC filter → analog control" --> PSU
    PC --> H5
```

The IP addresses come from `src/daq180e/config/network_setup.json`. See [[180E DAQ - Setup and Running#Network configuration]].

## Quick start

```bash
cd ~/programming_projects/180E_DAQ
source venv/bin/activate
pip install -e ".[vicp]"     # once, and again after pulling dependency changes
daq180e                      # works from any directory; also: python -m daq180e
```

Full instructions are in [[180E DAQ - Setup and Running]].

> [!warning] Before your first run, read [[180E DAQ - Known Issues]]
> The Cartesian scan path is complete in code. However, the files it writes have a few problems you need to know about when you analyse them, for example the stored `time` axis is all zeros. Several buttons also crash the application. The **Test Shot** button and **Polar** scans are among them, and so is starting a *second* run in the same session.

## Repository layout

```text
180E_DAQ/
├── pyproject.toml               ← package definition: dependencies, daq180e command, versioning
├── README.md
├── main.py                      ← three-line launcher, same as the daq180e command
├── .github/pull_request_template.md   ← checklist shown on every pull request
├── docs/                        ← these notes (Obsidian vault folder)
├── src/daq180e/                 ← the application package
│   ├── __init__.py              ← __version__
│   ├── __main__.py              ← python -m daq180e
│   ├── app.py                   ← entry point: MainWindow with two tabs, --config, --version
│   ├── paths.py                 ← where bundled files live
│   ├── provenance.py            ← version + git commit stamped into data files
│   ├── config.py                ← AppConfig: reads network_setup.json
│   ├── config/network_setup.json
│   ├── data/
│   │   ├── machine_configurations/*.csv   ← chamber length/radius per machine
│   │   └── magnet_information/*.pkl       ← coil geometry + unit-current field maps
│   ├── devices/
│   │   ├── clients/             ← transport layer (TCP sockets, VISA)
│   │   ├── motor.py             ← one Applied Motion drive (eSCL commands)
│   │   ├── probe_drive.py       ← ProbeDriveXY: two motors, cm ↔ steps
│   │   ├── wavesurfer.py        ← LeCroy scope driver + WAVEDESC parser
│   │   └── edge_code/rpi_magnet_controller.py   ← runs on the Raspberry Pi
│   ├── resources/styles/dark.qss
│   ├── utils/file_util.py
│   └── widgets/
│       ├── experimentcontrol.py               ← ExperimentControl tab
│       ├── MagnetControl.py                   ← Magnets tab
│       ├── basic_templates/                   ← base classes, reusable inputs
│       ├── experiment_page_widgets/           ← panels + DataRunWorker, file_handler
│       └── magnet_control_widgets/            ← plots + FieldCalculation, Pi worker
└── venv/                        ← Python 3.13 virtual environment (not in git)
```

## Glossary

| Term | Meaning here |
| --- | --- |
| **Record** | One row in the HDF5 datasets: one scope acquisition at one position. A position with *n* shots produces *n* records. |
| **Shot** | One trigger of the scope (one plasma discharge or pulse). |
| **Trace** | A LeCroy waveform source: `C1`–`C4` (channels), `F1`–`F8` (math), `M1`–`M4` (memories), `TA`–`TD`. |
| **eSCL** | Applied Motion's Ethernet version of their Serial Command Language. The motors speak it. |
| **VICP** | LeCroy's TCP instrument protocol (port 1861), used here through a VISA library. |
| **WAVEDESC** | The 346-byte binary header LeCroy sends in front of every waveform. |
| **Machine configuration** | A CSV with the chamber `length,radius`, used to draw the chamber outline. |

## Credits

The scope driver comes from Patrick's 2016 `LeCroy_Scope.py`. The probe-drive code descends from Yuchen Qian's 2017 `Motor_Control_2D` and `Data_Run_GUI`. Both were refactored in 2026, first as the `gui_tester` package and then as `daq180e`.
