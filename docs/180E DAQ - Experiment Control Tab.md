---
tags:
  - 180E-DAQ
  - user-guide
aliases:
  - ExperimentControl
  - Probe scan GUI
---

# Experiment Control Tab

Back to [[180E DAQ]] · Internals: [[180E DAQ - Data Run Workflow]] · Code: `src/daq180e/widgets/experimentcontrol.py`

This is the first tab of the main window. You use it to move the probe, define a scan grid and run the acquisition.

## Layout

```text
┌──────────────────────────────────────┬───────────────────────────────┐
│                                      │                               │
│   Position plot (canvas)             │   Scope screenshot            │
│                                      │   (scope_screen_dump.png)     │
│                                      │                               │
├───────────────────┬──────────────────┼───────────────┬───────────────┤
│ Motor Movement    │ Set up DAQ       │ Acquisition   │ Channel       │
│ Control           │ position         │ controls      │ descriptions  │
│                   │                  ├───────────────┼───────────────┤
│                   │                  │ Status        │ Select Device │
└───────────────────┴──────────────────┴───────────────┴───────────────┘
```

### Position plot

| Marker | Meaning |
| --- | --- |
| Red ★ | Current probe position from the **encoders**, refreshed every 500 ms (paused during a run, then updated after each move) |
| Blue ● | Planned grid, drawn when you press **Confirm Input** |
| Green ● | Positions finished during the current run |
| Grey disc | Chamber cross-section, using the `radius` of the selected machine configuration |

> [!note] Both axes are drawn reversed
> `update_axis()` swaps its limits, so +x points left and +y points down once a machine configuration is loaded. This may or may not be intended; see [[180E DAQ - Known Issues]].

### Scope screenshot

This shows `scope_screen_dump.png` from the directory you launched the app in. The image is refreshed after every record of a run.

## Panels

### Motor Movement Control

| Control | Action | Eventually sends |
| --- | --- | --- |
| *Move x / y motor to* (cm) + **Move Motor** | Absolute move of both axes, then waits for motion to finish | `ME`, `FP<steps>` ×2, `RS` polling, `MD` |
| *Set x / y velocity to* + **Set Velocity** | Sets the move speed of each drive | `VE<value>` |
| **Set Zero** | Asks for confirmation, then makes the current position (0, 0) | `EP0`, `IE`, `SP0`, `IP` |
| **Stop Motor** | Immediate stop of both axes | `ST` |
| *Current probe position* | Encoder readout `(x, y)` in cm, overwritten every 500 ms | `EP` |
| **Get motor speed** | Reads back the configured velocity | `VE` |

> [!danger] Stop Motor cannot interrupt a manual move
> **Move Motor** runs on the GUI thread and blocks it until both axes report no motion, for up to 5 minutes. During that time the whole window, including **Stop Motor**, is frozen. Use the drive's own stop or power if a manual move goes wrong. During a *data run* the GUI stays responsive and **Stop Motor** does work, but it only halts the current move. The run then continues to the next point (see [[180E DAQ - Data Run Workflow#Stopping a run]]).

> [!note] Velocity units
> The box is labelled *rpm*, but Applied Motion's command reference specifies `VE` in **revolutions per second**. With the 1 mm/rev lead screw assumed in the code, 1 rev/s is 1 mm/s. Check this against your drive manual before relying on the label.

**Set Zero** shows *"Probe position is now (0,0)"* **before** sending the commands. Whether the zeroing actually succeeded is printed only to the terminal (`Set encoder to zero` / `Fail to set …`).

### Set up DAQ position

| Field (Cartesian) | Field (Polar) | Range |
| --- | --- | --- |
| Max x / Min x (cm) | Max r / Min r (cm) | ±100 cm, or 0–100 cm in polar |
| Max y / Min y (cm) | Max θ / Min θ (deg) | ±100 cm, or 0–360° in polar |
| Nx | N_r | 1–100 |
| Ny | N_θ | 1–100 |

- **Select Coordinate System** relabels the fields.
- **Confirm Input** only draws the planned grid. A run always uses whatever values are in the boxes when you press **Start**, whether or not you confirmed them.

> [!bug] Polar scans do not run
> The polar position generator returns two arrays instead of a list of points, so a polar data run fails immediately. Polar mode currently works only for previewing a grid. See [[180E DAQ - Known Issues]].

#### Cartesian scan order

Points are visited **row by row in y**, from `ymin` to `ymax`. The x direction reverses on every row (a "snake" or boustrophedon raster), so the probe never has to fly back across the chamber. Each point is repeated *shots per position* times before moving on. Example with Nx = 3, Ny = 2:

```text
y1:   (x0,y1) ← (x1,y1) ← (x2,y1)      ← row 2, right-to-left
                                ↑
y0:   (x0,y0) → (x1,y0) → (x2,y0)      ← row 1, left-to-right
```

`np.linspace` includes both end points. With N = 1 only the *Min* value is used.

### Acquisition controls

| Control | Status |
| --- | --- |
| **Start Data Acquisition** | Opens a save dialog, then runs the scan. See [[180E DAQ - Data Run Workflow]]. |
| **Take Single Test Shot** | ⛔ **Crashes the application.** It references a class `TestShotThread` that no longer exists. |
| *Shots per position* (1–200) | Number of records taken at each grid point |
| *Number of total runs* (1–100) | Read but **ignored** by the current code |

### Channel descriptions

Free-text labels for C1–C4.

> [!bug] Descriptions are not saved
> The descriptions are passed to the worker but never written to the HDF5 file. Record them in your lab notebook until this is fixed. Also, if a **math, memory or zoom trace** (F1, M1, …) is displayed on the scope, the run fails with `KeyError`, because descriptions exist only for C1–C4.

### Status

This panel shows four LEDs (Motor, Oscilloscope, Acquisition, Saving) and a message line. **Nothing updates it yet**: the run's status messages are printed to the terminal instead.

### Select Device

This dropdown lists every CSV in `src/daq180e/data/machine_configurations/` by file name, without the `.csv`. Choosing one loads it in a worker thread and redraws the chamber outline.

## Running a scan, step by step

1. **Power and network:** both motor drives and the scope are on and reachable ([[180E DAQ - Setup and Running#Bring-up checks]]).
2. Start `daq180e` in a terminal and keep the terminal visible (errors appear there). Check that the version in the window title is the one you expect, then select the **device** configuration.
3. **Set up the scope by hand:**
   - Display the channels you want saved (**C1–C4 only**; turn off math and memory traces).
   - Set timebase, record length, vertical scales and the trigger.
   - Every displayed channel is saved at the scope's current record length.
4. **Zero the probe** if needed: move it to your reference point (e.g. the chamber axis), then press **Set Zero**. Zero lives in the drives' encoders, so re-zero after power-cycling a drive.
5. Optionally set the **velocity**.
6. Enter the grid, press **Confirm Input**, and check the blue points lie where you expect relative to the chamber outline.
7. Set **Shots per position**. Type the **channel descriptions**, and also note them elsewhere, because they are not saved.
8. Press **Start Data Acquisition** and pick a file name **ending in `.h5`**. Without the extension the run aborts. An existing file with the same name is overwritten.
9. While the run is going:
   - The controls are greyed out.
   - Each move updates the red star.
   - Each finished record adds a green point and refreshes the scope screenshot.
10. At the end a *"Data acquisition complete"* dialog appears.

> [!warning] Restart the program before the next run
> After a run finishes (or fails), the canvas is left in a broken state. Starting another run in the **same session** crashes the application when the first point completes. Close and relaunch `main.py` between runs until this is fixed ([[180E DAQ - Known Issues]]).

> [!tip] When a run fails
> A failed run shows *"Data acquisition cancelled."*, usually followed by *"Data acquisition complete."*. Neither dialog contains the error. The full traceback is printed in the terminal.

## Related

- [[180E DAQ - HDF5 File Format]]: what ends up in the file
- [[180E DAQ - Probe Drive]]: units, zeroing, motor commands
- [[180E DAQ - LeCroy Scope]]: how traces are read
