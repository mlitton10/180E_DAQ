---
tags:
  - 180E-DAQ
  - data-format
  - analysis
aliases:
  - DAQ HDF5 format
  - 180E data files
---

# HDF5 File Format

Back to [[180E DAQ]] · Writer: `src/daq180e/widgets/experiment_page_widgets/workers/file_handler.py`

Every data run writes one `.h5` file. The layout below is **format 1.1**, written by daq180e v0.1.0 and later. It was confirmed by running `HDF5FileHandler` with synthetic data and inspecting the result with `h5py`. For older files, see [[#Format versions]].

## Layout

```text
run.h5                                       attrs file_format_version, software_version,
│                                                  git_commit, git_describe  (see below)
├── positions                                float64 (N, 2)       x, y [cm] of each record (commanded)
├── Acquisition/                             attr run_time = time.ctime() at file creation
│   └── LeCroy_scope/                        attr ScopeType = scope *IDN? string
│       ├── C1, C2, …                        float64 (N, n_samples)   volts, one dataset per displayed trace
│       ├── time                             float64 (n_samples,)     ⚠ never written: all zeros
│       └── Headers/
│           └── C1, C2, …                    |V364 (N,)               raw LeCroy WAVEDESC per record
└── Control/
    └── Positions/
        └── positions_requested              float64 (N_planned, 2)   attr shotperpos (int)
```

- **N** is the number of records actually written. For a complete run that is (grid points × shots per position).
- **Row *i*** of `positions`, of every trace dataset and of every `Headers/*` dataset all belong to the same record.
- `positions_requested` is the full planned list, written at the start, with one row per shot (repeated points). If the run ended early, `N < N_planned`.
- Trace datasets are named with the **short** LeCroy names (`C1`, not `Channel1`). Only traces that were displayed on the scope when the run started are present.
- Data are already converted to volts with the scope's gain and offset, so you do not need the header for amplitude.
- Header and time datasets use gzip level 9 and Fletcher-32 checksums. Trace datasets are uncompressed and chunked by h5py automatically.

## Root attributes: which code wrote the file

| Attribute | Example | Meaning |
| --- | --- | --- |
| `file_format_version` | `1.1` | Layout version; see [[#Format versions]] |
| `software_version` | `0.1.0` | Installed daq180e version |
| `git_commit` | `ecf1230cacf0…` | Exact commit that was running, or `unknown` for a wheel install |
| `git_describe` | `v0.1.0`, `v0.1.0-2-g1a2b3c4-dirty` | Nearest tag and commits since it; `-dirty` means uncommitted edits |

```python
with h5py.File("run.h5") as f:
    print(dict(f.attrs))
```

How these are produced, and how to get back to that exact code, is covered in [[180E DAQ - Versioning and Releases#Data file provenance]].

## Format versions

| Format | Written by | How to recognise it | Changes |
| --- | --- | --- | --- |
| legacy | 2017–2018 scripts (`archived/`) | datasets named `Channel1` … | See [[#Differences from the legacy (2017–2018) format]] |
| 1.0 | `gui_tester` code, before v0.1.0 | `C1`-style datasets, **no** `file_format_version` attribute | Layout above, without root attributes |
| 1.1 | daq180e v0.1.0 → | `file_format_version = "1.1"` | Adds the four root attributes. Readers for 1.0 still work. |

In analysis code: `fmt = f.attrs.get("file_format_version", "1.0")`.

When the writer changes, bump `FILE_FORMAT_VERSION` in `file_handler.py` and add a row here. The rules are in [[180E DAQ - Versioning and Releases#When to bump the file format version]].

## Caveats when analysing

> [!bug] `time` is all zeros
> The dataset is created with the right length, but nothing is ever written into it. Rebuild the time axis from a stored header: `t[i] = horiz_offset + i * horiz_interval`. The reader below does this.

> [!bug] Every trace's header is the header of the *last* trace read
> `acquire_displayed_traces()` reads all traces first and only then collects headers. By that point the buffer holds the last trace's header, so `Headers/C1`, `Headers/C2`, … are identical within a record. The `wave_source` field tells you which channel it really came from.
> - **Time fields** (`horiz_interval`, `horiz_offset`) are still right for all channels, because the scope's channels share one timebase.
> - **Per-channel fields** (`vertical_gain`, `vertical_offset`, coupling) are only right for the last channel.

> [!note] Header records are 364 bytes, not 346
> The writer declares `V364` (a typo for the 346-byte WAVEDESC). The first 346 bytes are the real header and the last 18 are zero padding.

> [!note] What is *not* in the file
> - Channel descriptions typed in the GUI, and the `recorded` / `shots per position` per-trace flags
> - The **encoder** positions read after each move. `positions` holds the *commanded* positions.
> - Scope settings beyond what is in WAVEDESC, and the motor velocity
> - The magnet currents

## Reading a file in Python

This reader needs only `h5py` and `numpy`. It was tested against a file produced by the real `HDF5FileHandler`.

```python
import struct
import h5py
import numpy as np

WAVEDESC_SIZE = 346  # real LeCroy header length; stored records are zero-padded to 364 bytes


def parse_header(raw: bytes) -> dict:
    """Pull the commonly needed fields out of a stored LeCroy WAVEDESC header."""
    raw = bytes(raw)[:WAVEDESC_SIZE]

    def get(fmt, offset):
        return struct.unpack_from("<" + fmt, raw, offset)[0]

    return {
        "comm_type": get("h", 32),        # 0 = 8-bit samples, 1 = 16-bit samples
        "sweeps_per_acq": get("l", 148),
        "vertical_gain": get("f", 156),
        "vertical_offset": get("f", 160),
        "horiz_interval": get("f", 176),  # sample spacing dt [s]
        "horiz_offset": get("d", 180),    # time of first sample relative to trigger [s]
        "wave_source": get("h", 344),     # 0=C1, 1=C2, 2=C3, 3=C4
    }


def load_run(path):
    with h5py.File(path, "r") as f:
        scope = f["Acquisition/LeCroy_scope"]
        traces = [k for k, v in scope.items() if isinstance(v, h5py.Dataset) and k != "time"]
        data = {tr: scope[tr][...] for tr in traces}       # each (n_records, n_samples), volts
        positions = f["positions"][...]                     # (n_records, 2) requested x, y [cm]
        shots_per_pos = int(f["Control/Positions/positions_requested"].attrs["shotperpos"])
        hdr = parse_header(scope["Headers"][traces[0]][0].tobytes())
        n_samples = data[traces[0]].shape[1]
        t = hdr["horiz_offset"] + hdr["horiz_interval"] * np.arange(n_samples)
    return t, positions, data, shots_per_pos
```

Usage example: group the shots at each position and average them.

```python
t, pos, data, spp = load_run("run.h5")

n_complete = (len(pos) // spp) * spp          # drop a trailing partial position
c1 = data["C1"][:n_complete].reshape(-1, spp, len(t))   # (n_positions, shots, samples)
xy = pos[:n_complete:spp]                                 # (n_positions, 2)
c1_mean = c1.mean(axis=1)
```

The byte offsets in `parse_header` come from the format string `WAVEDESC_FMT` in `src/daq180e/devices/wavesurfer.py`. They match LeCroy's standard WAVEDESC template. The acquisition code assumes little-endian data, as the reader does. The full field list is in [[180E DAQ - LeCroy Scope#WAVEDESC header]].

## Differences from the legacy (2017–2018) format

Analysis scripts written for files from `archived/Acquire_Scope_Data_2D.py` need adjusting:

| | Legacy files | Current files |
| --- | --- | --- |
| Trace dataset names | `Channel1` … `Channel4` (expanded names) | `C1` … `C4` |
| Trace attributes | `description`, `recorded` on each dataset | none |
| Dataset allocation | pre-sized `(NPos, NTimes)` | grows one row per record |
| Planned positions | `/Control/Positions/positions_setup_array`, attributes `xpos`, `ypos` | `/Control/Positions/positions_requested`, attribute `shotperpos` |
| Per-record positions | (index into setup array) | root-level `/positions` |
| `time` | written | all zeros (bug) |
| Headers | correct per trace (`V346`) | last trace's header for all traces (`V364`) |
| Source code snapshot | `/Meta/Python/Files/*` | none |

Related: [[180E DAQ - Data Run Workflow]], [[180E DAQ - Known Issues]]
