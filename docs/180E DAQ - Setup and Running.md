---
tags:
  - 180E-DAQ
  - setup
aliases:
  - DAQ Setup
---

# Setup and Running

Back to [[180E DAQ]]

## Requirements

- **Python ≥ 3.10.** The code uses `X | Y` type unions. The repo's `venv/` is Python 3.13.
- **Python packages:** declared in `pyproject.toml` and installed automatically by `pip`:
  - `PyQt6` (GUI)
  - `numpy`, `scipy` (field-line interpolation), `matplotlib` (plots)
  - `h5py` (data files)
  - `pyvisa` (scope)
- **A VISA backend that speaks VICP.** You need one of the two options below.

| Option | Install | Notes |
| --- | --- | --- |
| A. NI-VISA + LeCroy *VICP Passport* | Install NI-VISA, then Teledyne LeCroy's VICP Passport plug-in | This is what the original 2016 code comments assume (Windows). |
| B. pyvisa-py | Comes with the `[vicp]` extra below | Pure Python, works on Linux. PyVISA falls back to it automatically when no NI/IVI library is installed. |

## Installing

The program is a Python **package** named `daq180e`. Installing it in *editable* mode (`-e`) means Python runs the code directly from `src/daq180e/`, so your edits take effect the next time you start it, without reinstalling.

```bash
git clone https://github.com/mlitton10/180E_DAQ.git     # or use your existing checkout
cd 180E_DAQ
python3 -m venv venv
source venv/bin/activate                 # Windows: venv\Scripts\activate
pip install -e ".[vicp]"                 # use  pip install -e .  with option A (NI-VISA)
daq180e --version                        # check it worked
```

To run a specific release on the lab PC, check out its tag before installing. See [[180E DAQ - Versioning and Releases#Installing a version on the lab computer]].

Re-run `pip install -e ".[vicp]"` when `pyproject.toml` changes (a new dependency) or after tagging a release (to refresh the version number).

> [!tip] PyCharm
> Select the repo's `venv` as the project interpreter. The editable install makes `import daq180e` resolve. If PyCharm still underlines the imports, right-click `src/` → *Mark Directory as* → *Sources Root*.

The Raspberry Pi has its own requirements: `src/daq180e/devices/edge_code/requirements-pi.txt`. See [[180E DAQ - Raspberry Pi Magnet Server]].

## Network configuration

By default the instrument addresses are read from `src/daq180e/config/network_setup.json`, which ships with the package. To use a different file, for example a copy with test-bench addresses, start the program with `daq180e --config path/to/my_network.json`. The file looks like this:

```json
{
  "devices": {
    "magnet_control": "192.168.0.5",
    "x_motor": "192.168.0.71",
    "y_motor": "192.168.0.81",
    "scope_1": "192.168.0.15"
  }
}
```

| Key | Used by | Port / protocol |
| --- | --- | --- |
| `x_motor`, `y_motor` | `ProbeDriveXY` → `MotorClient` | TCP 7776, Applied Motion eSCL ([[180E DAQ - Probe Drive]]) |
| `scope_1` | `ExperimentWorker` → `WaveSurfer` | VISA resource `VICP::<ip>` ([[180E DAQ - LeCroy Scope]]) |
| `magnet_control` | `MagnetWidget` → `RaspberryPiController` | TCP 5000, JSON lines ([[180E DAQ - Raspberry Pi Magnet Server]]) |

`AppConfig` (`src/daq180e/config.py`) reads only the `devices` block. A missing key raises `KeyError` at startup.

## Other data files

These ship inside the package. Their locations are defined in `src/daq180e/paths.py`. Only files tracked by git are included when the package is built, so commit new ones.

| Path | Content | Used for |
| --- | --- | --- |
| `src/daq180e/data/machine_configurations/*.csv` | One row: `length,radius` | Chamber outline on the position plot. Every `.csv` in the folder appears in the *Select Device* dropdown. |
| `src/daq180e/data/magnet_information/section_{1,2,3}_geometry.pkl` | Coil positions and sizes per magnet section | Drawing the coils ([[180E DAQ - Magnet Control]]) |
| `src/daq180e/data/magnet_information/section_{1,2,3}_fields.pkl` | $B_r$, $B_z$ maps per unit current | Field calculation |
| `src/daq180e/data/magnet_information/coordinate_system.pkl` | `[z (500,), r (100,)]` grid in metres | Field calculation |
| `src/daq180e/resources/styles/dark.qss` | Qt stylesheet | Dark theme |

Machine configurations shipped in the repo:

| File | length | radius |
| --- | --- | --- |
| `180E_DC_Cathode_Configuration.csv` | 300 | 19 |
| `180E_ICP_Configuration.csv` | 250 | 25 |
| `LAPD_Configuration.csv` | 2000 | 100 |

The position plot is in cm, so `radius` is read as cm. `length` is loaded but not used yet. To add a machine, put another CSV with the same header in the folder; the menu shows it by file name without `.csv`.

## Launching

With the venv active, from **any** directory:

```bash
daq180e                                  # or: python -m daq180e
daq180e --config ~/lab/network.json      # different instrument addresses
daq180e --version                        # print the version and exit
daq180e --help
```

`python main.py` in the repo root still works too.

The window title shows the running version, e.g. *DAQ and Controls — daq180e 0.1.0 (git v0.1.0)*. The same information is stored in every data file ([[180E DAQ - Versioning and Releases#Data file provenance]]).

> [!note] Working directory
> The scope screenshot `scope_screen_dump.png` is written to, and read from, the directory you start the program in. Start it from a scratch or data folder rather than the repository (the file is git-ignored there anyway).

### What happens at startup

1. The Fusion style and `dark.qss` are applied, and the network configuration is read (bundled file or `--config`).
2. `MagnetGeometry` loads the three coil-geometry pickles.
3. **Magnets tab:** a background thread tries to open TCP port 5000 on the Pi with a 2 s timeout. If that fails, nothing is shown.
4. **ExperimentControl tab:**
   1. `MotorMovement` creates a `ProbeDriveXY` and **connects to both motors on the GUI thread**. Each motor gets up to 30 attempts, 1 s apart.
   2. The app sends `SI3` (input usage) and `EG20000` (20 000 steps/rev) to both drives.
   3. The last `scope_screen_dump.png` (if any) is shown.
   4. The first machine configuration is loaded in a worker thread.
   5. A 500 ms timer starts polling both encoders to update the probe marker.
5. The scope is **not** contacted at startup. It is only opened when a data run starts.

> [!warning] The motors must be reachable for the app to open
> If either motor is off or unreachable, the window will not appear. The app retries for 30 s or more per motor (longer if the TCP connect itself hangs) and then exits with `ConnectionError: Unable to connect to motor at …`.

### Shutting down

Closing the window calls `shutdown()` on both tabs, which stops their worker threads. The motors are **not** explicitly disabled or disconnected; the sockets simply close with the process. If a data run is in progress, closing waits for the run to finish (see [[180E DAQ - Data Run Workflow#Stopping a run]]).

## Bring-up checks

Run these with the venv active, from any directory, to test each instrument without the GUI.

**Scope (VISA/VICP):**

```bash
python -c "import pyvisa; rm = pyvisa.ResourceManager(); print(rm); print(rm.open_resource('VICP::192.168.0.15').query('*IDN?'))"
```

**One motor (status query, does not move anything):**

```bash
python -c "from daq180e.devices.clients.motor_client import MotorClient; print(repr(MotorClient('192.168.0.71').send_command('RS')))"
```

A responding drive answers with `'\x00\x07RS=…\r'`, where `…` is a set of status letters. Expect `D` (disabled), because the app disables the drives after every move; `R` means ready. The letters are listed in [[180E DAQ - Probe Drive#Status letters]].

**Raspberry Pi port open:**

```bash
python -c "import socket; socket.create_connection(('192.168.0.5', 5000), timeout=2); print('ok')"
```
