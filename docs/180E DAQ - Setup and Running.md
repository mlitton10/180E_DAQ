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
- **Python packages actually imported by the app:**
  - `PyQt6` (GUI)
  - `numpy`, `scipy` (field-line interpolation), `matplotlib` (plots)
  - `h5py` (data files)
  - `pyvisa` plus a VISA backend (scope)
- **A VISA backend that speaks VICP.** You need one of the two options below.

| Option | Install | Notes |
| --- | --- | --- |
| A. NI-VISA + LeCroy *VICP Passport* | Install NI-VISA, then Teledyne LeCroy's VICP Passport plug-in | This is what the original 2016 code comments assume (Windows). |
| B. pyvisa-py | `pip install "pyvisa-py[vicp]"` | Pure Python, works on Linux. PyVISA falls back to it automatically when no NI/IVI library is installed. |

> [!warning] `requirements.txt` is out of date
> It lists `PyQt5` and `pyqt6-sip`, but the app imports **PyQt6**, so `pip install -r requirements.txt` alone produces an environment that cannot start the GUI. Install PyQt6 explicitly. The repo `venv/` currently has PyQt6, PyVISA, h5py, numpy, scipy and matplotlib, but **not** `pyvisa-py`, so on this machine the scope only works if NI-VISA is installed.

### Fresh install

```bash
cd ~/programming_projects/180E_DAQ
python3 -m venv venv
source venv/bin/activate                 # Windows: venv\Scripts\activate
pip install PyQt6 numpy scipy matplotlib h5py pyvisa "pyvisa-py[vicp]"
```

The Raspberry Pi has its own requirements. See [[180E DAQ - Raspberry Pi Magnet Server]].

## Network configuration

All instrument addresses live in `gui_tester/config/network_setup.json`:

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

`AppConfig` (`gui_tester/config.py`) reads only the `devices` block. A missing key raises `KeyError` at startup.

## Other data files

| Path | Content | Used for |
| --- | --- | --- |
| `gui_tester/data/machine_configurations/*.csv` | One row: `length,radius` | Chamber outline on the position plot. Every `.csv` in the folder appears in the *Select Device* dropdown. |
| `gui_tester/data/magnet_information/section_{1,2,3}_geometry.pkl` | Coil positions and sizes per magnet section | Drawing the coils ([[180E DAQ - Magnet Control]]) |
| `gui_tester/data/magnet_information/section_{1,2,3}_fields.pkl` | $B_r$, $B_z$ maps per unit current | Field calculation |
| `gui_tester/data/magnet_information/coordinate_system.pkl` | `[z (500,), r (100,)]` grid in metres | Field calculation |
| `gui_tester/resources/styles/dark.qss` | Qt stylesheet | Dark theme |

Machine configurations shipped in the repo:

| File | length | radius |
| --- | --- | --- |
| `180E_DC_Cathode_Configuration.csv` | 300 | 19 |
| `180E_ICP_Configuration.csv` | 250 | 25 |
| `LAPD_Configuration.csv` | 2000 | 100 |

The position plot is in cm, so `radius` is read as cm. `length` is loaded but not used yet. To add a machine, drop another CSV with the same header into the folder.

## Launching

```bash
cd ~/programming_projects/180E_DAQ      # the repo root: paths are relative to it
source venv/bin/activate
python main.py
```

> [!important] Run from the repository root
> `main.py` opens `gui_tester/...` paths relative to the current directory. The scope screenshot `scope_screen_dump.png` is also written to, and read from, the current directory. The field calculation instead looks for `./data/magnet_information/`, which does **not** exist at the repo root ([[180E DAQ - Known Issues]]). Until that is fixed, this workaround lets the Magnets tab plot:
> ```bash
> ln -s gui_tester/data data
> ```

### What happens at startup

1. The Fusion style and `dark.qss` are applied and `network_setup.json` is read.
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

Run these from the repo root with the venv active to test each instrument without the GUI.

**Scope (VISA/VICP):**

```bash
python -c "import pyvisa; rm = pyvisa.ResourceManager(); print(rm); print(rm.open_resource('VICP::192.168.0.15').query('*IDN?'))"
```

**One motor (status query, does not move anything):**

```bash
python -c "from gui_tester.devices.clients.motor_client import MotorClient; print(repr(MotorClient('192.168.0.71').send_command('RS')))"
```

A responding drive answers with `'\x00\x07RS=…\r'`, where `…` is a set of status letters. Expect `D` (disabled), because the app disables the drives after every move; `R` means ready. The letters are listed in [[180E DAQ - Probe Drive#Status letters]].

**Raspberry Pi port open:**

```bash
python -c "import socket; socket.create_connection(('192.168.0.5', 5000), timeout=2); print('ok')"
```
