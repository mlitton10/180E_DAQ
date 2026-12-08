---
tags:
  - 180E-DAQ
  - hardware
  - oscilloscope
aliases:
  - WaveSurfer driver
  - LeCroy interface
---

# LeCroy Scope

Back to [[180E DAQ]]

The oscilloscope is a Teledyne LeCroy WaveSurfer (X-Stream family) reached over Ethernet with LeCroy's **VICP** protocol through a VISA library.

| Layer | Class | File |
| --- | --- | --- |
| Transport | `WaveSurferClient` | `src/daq180e/devices/clients/wavesurfer_client.py` |
| Instrument | `WaveSurfer` | `src/daq180e/devices/wavesurfer.py` |

The instrument code is Patrick's 2016 `LeCroy_Scope.py` with the connection split out into a client class. The original references are in the module docstring:
- LeCroy *Automation Command Reference* and *X-Stream Remote Control* manuals
- NI-VISA
- the LeCroy VICP Passport

## Connecting

```python
scope = WaveSurfer("192.168.0.15", verbose=True, timeout=5000)
scope.connect()
```

1. `WaveSurferClient` creates a `pyvisa.ResourceManager()` with the default backend: NI/IVI VISA if installed, otherwise pyvisa-py.
2. It opens `VICP::<ip>` as a `MessageBasedResource` and sends `*IDN?`. The reply is stored as `idn_string` and written to the HDF5 file as `ScopeType`.
3. `configure_scope()` then:
   - sets `timeout = 5000` ms and `chunk_size = 10 MB`
   - sends `COMM_HEADER OFF`
   - discovers the valid trace names. For each of `C1–C4, F1–F8, M1–M4, TA–TD` it sends `<tr>:TRACE?` followed by `CMR?`, and keeps the names that produce no error. **The scope beeps several times during this; that is expected.**

The VISA timeout is 5 s per operation. Very long records may need a larger `timeout`.

## Commands used

| Purpose | Command(s) | Method |
| --- | --- | --- |
| Identify | `*IDN?` | `WaveSurferClient.connect` |
| Disable reply headers | `COMM_HEADER OFF` | several |
| Is a trace on? | `<tr>:TRACE?` → `ON`/`OFF` | `displayed_channels`, `displayed_traces` |
| Error register | `CMR?` | `get_valid_traces` |
| Record length | `VBS? "return=app.Acquisition.Horizontal.NumPoints"` | `max_samples` |
| Set record length | `VBS "app.Acquisition.Horizontal.MaxSamples=N"` | `max_samples(N)` |
| Vertical scale | `VBS? "Return=app.Acquisition.<tr>.VerScale"`, `…VerScaleVariable=True`, `…VerScale=x` | `vertical_scale`, `set_vertical_scale` |
| Averaging | `VBS? / VBS "app.Acquisition.<Cn>.AverageSweeps"` | `averaging_count`, `set_averaging_count` |
| Trigger mode | `TRIG_MODE AUTO / NORM / SINGLE / STOP`, `TRIG_MODE?` | `set_trigger_mode`, `arm_scope` |
| Operation complete | `*OPC?` | `arm_scope` |
| Clear averages | `CLEAR_SWEEPS` | `wait_for_sweeps` |
| Transfer format | `COMM_FORMAT DEF9,WORD,BIN` | `acquire_trace` |
| Transfer range | `WAVEFORM_SETUP SP,0,NP,0,FP,1,SN,0` (all points, all segments) | `acquire_trace` |
| Read waveform | `<tr>:WAVEFORM?` + `read_raw()` | `acquire_trace` |
| Screenshot | `HARDCOPY_SETUP DEV, PNG, BCKG, BLACK, DEST, "REMOTE", AREA, DSOWINDOW` + `SCREEN_DUMP` | `screen_dump` |
| Message on scope screen | `MESSAGE "…"` (≤ 49 chars) | `write_status_msg` |

## Triggering in a data run

`arm_scope(timeout=10, poll_interval=0.02)`:

1. `TRIG_MODE SINGLE`
2. Poll until `TRIG_MODE?` reads `STOP` (the single acquisition happened) and `*OPC?` returns `1`.
3. Return. **Also returns silently if 10 s pass without a trigger.**

After reading the traces the worker puts the scope back in `NORM`, so the display keeps updating between records.

## Waveform transfer

`acquire_trace(trace, raw=False)`:

1. `WAVEFORM_SETUP SP,0,NP,0,FP,1,SN,0` and `COMM_FORMAT DEF9,WORD,BIN` (16-bit signed samples).
2. `<tr>:WAVEFORM?` and `read_raw()` return a byte block laid out as:

```text
┌──────────────┬─────────────────────┬─────────┬──────────┬──────────┬──────────┬───────────────────┐
│ 15-byte      │ WAVEDESC            │ USER    │ TRIGTIME │ RIS_TIME │ RES      │ WAVE_ARRAY_1      │
│ prefix       │ 346 bytes           │ TEXT    │ array    │ array    │ ARRAY1   │ samples (int16)   │
└──────────────┴─────────────────────┴─────────┴──────────┴──────────┴──────────┴───────────────────┘
                                       lengths of these four blocks are given in WAVEDESC
```

3. The 15-byte prefix (block header) was determined by inspection. The header is unpacked with `WAVEDESC_FMT` into the `WAVEDESC` named tuple and kept in `self.hdr`, and the raw bytes in `self.trace_bytes`.
4. Number of samples: `wave_array_1 / 2` for 16-bit data (`comm_type = 1`), or `wave_array_1` for 8-bit data.
5. Conversion to volts:
   ```text
   v[i] = vertical_gain × raw[i] − vertical_offset
   ```
6. Time axis (`time_array()`):
   ```text
   t[i] = horiz_offset + i × horiz_interval
   ```

`acquire_displayed_traces()` calls `acquire_trace` for every displayed trace and truncates each to `max_samples()` points, because the scope sometimes returns one extra sample. It returns `(dataset, hdr_data)` dictionaries keyed by trace name.

> [!bug] Header bookkeeping
> `acquire_displayed_traces()` collects the headers in a **second** loop, after all traces have been read. Every trace therefore gets the header of the last trace read. The 2017 code (`archived/Acquire_Scope_Data_2D.py:49-51`) stored each header immediately after reading its trace. See [[180E DAQ - Known Issues]].

## WAVEDESC header

The header is 346 bytes, decoded with `WAVEDESC_FMT = '=16s16shhllllllllll16sl16shhlllllllllhhffffhhfdd48s48sfdBBBBhhfhhhhhhfhhffh'`. The offsets of the most useful fields (from the start of the header, verified with `struct.calcsize`) are:

| Offset | Field | Type | Meaning |
| ---: | --- | --- | --- |
| 32 | `comm_type` | int16 | 0 = byte samples, 1 = word samples |
| 34 | `comm_order` | int16 | byte order of the data |
| 60 | `wave_array_1` | int32 | data block length in bytes |
| 96 | `trace_label` | 16 s | user trace label |
| 116 | `wave_array_count` | int32 | number of samples |
| 148 | `sweeps_per_acq` | int32 | sweeps in this acquisition (averaging count reached) |
| 156 | `vertical_gain` | float32 | V per count |
| 160 | `vertical_offset` | float32 | V |
| 172 | `nominal_bits` | int16 | ADC bits |
| 176 | `horiz_interval` | float32 | sample spacing [s] |
| 180 | `horiz_offset` | float64 | time of first sample relative to trigger [s] |
| 196 | `vertunit` | 48 s | vertical unit string |
| 244 | `horunit` | 48 s | horizontal unit string |
| 296 | `tt_second` … `tt_year` | float64 + bytes + int16 | trigger timestamp (seconds, minutes, hours, days, months, year) |
| 312 | `acq_duration` | float32 | acquisition duration [s] |
| 316 | `record_type` | int16 | index into `RECORD_TYPES` |
| 318 | `processing_done` | int16 | index into `PROCESSING_TYPES` |
| 324 | `timebase` | int16 | index into `TIMEBASE_IDS` (per division) |
| 326 | `vert_coupling` | int16 | index into `VERT_COUPLINGS` |
| 328 | `probe_att` | float32 | probe attenuation |
| 332 | `fixed_vert_gain` | int16 | index into `VERT_GAIN_IDS` (per division) |
| 344 | `wave_source` | int16 | 0 = C1 … 3 = C4, 9 = unknown |

`wavesurfer.py` also defines lookup lists for the enum fields: `RECORD_TYPES`, `PROCESSING_TYPES`, `TIMEBASE_IDS`, `VERT_GAIN_IDS`, `VERT_COUPLINGS` and `EXPANDED_TRACE_NAMES`. A ready-to-use header parser is in [[180E DAQ - HDF5 File Format#Reading a file in Python]].

## Other methods (not used by the current GUI)

| Method | What it does | Notes |
| --- | --- | --- |
| `wait_for_sweeps(ch, n)` | `AUTO` → `CLEAR_SWEEPS` → `NORM`, then polls the 1-point waveform header (`sweeps_per_acq`, offset 148) until ≥ n, then `STOP` | Contains two old workarounds: a retry loop for VISA timeouts (the "stupid scope" messages) and a re-try when the sweep count goes *down* (the "gaaak" error, counted in `gaaak_count`) |
| `wait_for_max_sweeps()` | `wait_for_sweeps` on the displayed channel with the largest averaging count | Broken: calls `self.scope.write_status_msg` (should be `self.write_status_msg`) |
| `autoscale(trace)` | Grows V/div by √2 until < 0.5 % of samples are clipped, capped at 1 V/div | Broken: tries to assign into a tuple (`bins[1] = …`) when a bin edge collapses |
| `screen_dump(white_background, png_fn, full_screen)` | Writes the PNG to disk | Used every record in a run |
| `validate_channel`, `validate_trace`, `expanded_name` | Name helpers | |

## Lifecycle

- `disconnect()` closes the resource and the ResourceManager.
- `__del__` and `__exit__` also close them, so `WaveSurfer` works as a context manager.
- `valid_trace_names` is a **class** attribute. It is filled once per Python process and shared by every `WaveSurfer` instance.

Related: [[180E DAQ - Data Run Workflow]], [[180E DAQ - HDF5 File Format]]
