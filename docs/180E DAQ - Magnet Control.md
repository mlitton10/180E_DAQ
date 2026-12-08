---
tags:
  - 180E-DAQ
  - magnets
  - field-calculation
aliases:
  - Magnets tab
  - Field line calculation
---

# Magnet Control

Back to [[180E DAQ]] · Pi side: [[180E DAQ - Raspberry Pi Magnet Server]]

The **Magnets** tab predicts the vacuum magnetic field of the 180E device for three power-supply currents. It is also meant to send those currents to the supplies through a Raspberry Pi, but that link is not wired up yet.

Code: `gui_tester/widgets/MagnetControl.py` and `gui_tester/widgets/magnet_control_widgets/`.

## Layout

```text
┌──────────────────────────────────────────────────────────────┐
│ Field Lines  (z [m] vs r [m]: coils, wall, cathode, lines)   │
├──────────────────────────────┬───────────────────────────────┤
│ On Axis Field Strength       │ Set Magnet PSU Currents       │
│ (B_z [G] vs z [m] at r = 0)  │ PSU 1 | PSU 2 | PSU 3 (read)  │
│                              ├───────────────────────────────┤
│                              │ Current 1 | Current 2 | 3 [A] │
│                              │ [Set Current]  ☐ Plot only    │
└──────────────────────────────┴───────────────────────────────┘
```

## Using it

1. Enter **Current 1, 2, 3** in amps (0–100 A each).
2. Press **Set Current**.
   - With **Plot only** checked, only the field calculation runs.
   - Unchecked, the widget *also* emits `currentSet`, but **that signal is not connected to anything**, so no current is sent to the supplies.
3. The calculation runs in a worker thread. The current inputs are greyed out until it finishes, and then both plots update.

The *PSU 1/2/3* boxes are display-only and always show `0`. Nothing updates them yet.

> [!warning] The calculation fails when launched from the repo root
> `FieldCalculation.py` opens `./data/magnet_information/*.pkl` relative to the **current directory**, while `main.py` must run from the repo root, where the folder is `gui_tester/data/…`. The result is a *"Load Error"* dialog with `FileNotFoundError`. Workaround: `ln -s gui_tester/data data` in the repo root. Fix: pass the directory down, as `MagnetGeometry` already does.

## The field model

### Coil geometry

Coil geometry is loaded from `section_{1,2,3}_geometry.pkl` by `MagnetGeometry`. Each coil entry holds `position (z, r)`, `width`, `depth`, `n_turns` and `current` (always 1). Each section is driven by one supply: **Current *n* → section *n***.

| Section | Coils | z centres [m] | r centre [m] | width × depth [mm] | turns/coil |
| --- | --- | --- | --- | --- | --- |
| 1 | M1_1 … M1_7 | 0.000, 0.090, 0.385, 0.590, 0.795, 0.995, 1.200 | 0.308 | 57.15 × 88.9 | 305 |
| 2 | M2_1 … M2_8 | 1.355, 1.615, 1.855, 2.050, 2.250, 2.480, 2.635, 2.705 | 0.297 | 57.15 × 69.85 | 236 |
| 3 | M3_1 … M3_6 | 2.93 → 3.03 in 20 mm steps | 0.328 | 15.05–20.5 × 88.9 | 18 |

### Field maps and superposition

- `coordinate_system.pkl` holds `[z, r]`: 500 points over 0–3.5 m and 100 points over 0–0.3 m.
- `section_n_fields.pkl` holds `Br`, `Bz` arrays of shape (500, 100) for each coil and a `total` entry, all computed for **1 A**. The plot multiplies by 10⁴ to get gauss, so the maps are in tesla per amp.
- The total field is a linear superposition:

$$
\mathbf{B}(z, r) = \sum_{n=1}^{3} I_n \, \mathbf{B}^{(n)}_{\text{total}}(z, r)
$$

The maps were generated elsewhere; the generating script is not in this repo. To change the coil layout you need new pickles in the same format.

### Field-line tracing

Field lines satisfy $dr/dz = B_r / B_z$. `FieldLines` (`workers/FieldCalculation.py:60`) works as follows:

1. Interpolates $B_r/B_z$ on the grid with `scipy.interpolate.RegularGridInterpolator` (linear, extrapolating outside the grid).
2. Starts **10 lines** at $z = z_{\min} + 1$ mm, with radii evenly spaced from 0 to `r_wall = 0.2` m.
3. Integrates each line with a fixed-step **4th-order Runge–Kutta** (`rungeKuttaBound`, step $h = 1$ cm) until it leaves $0 \le z \le 3.5$ m or $0 \le r \le 0.3$ m.
4. Traces one extra **cathode line** (drawn in red) *backwards* ($h = -1$ cm) from $(z, r) = (2.992, 0.075)$ m. That point is the cathode edge: `3.45 − 0.158 − 0.3` m. The line shows which flux tube maps onto the cathode.

Where $B_z \to 0$ the ratio diverges, so lines near a field null are unreliable.

### What the plots show

- **Field Lines:**
  - coils as red rectangles
  - the chamber wall as a black outline from z = 0 to 3.155 m at r = 0.2 m
  - the cathode as a magenta 4 cm × 7.8 cm block at z ≈ 2.99 m
  - field lines in black, the cathode line in red
- **On Axis Field Strength:** $B_z(z, r=0)$ in gauss.

## Threads and workers

| Object | Thread | Role |
| --- | --- | --- |
| `FieldCalculationWorker` | short-lived `QThread` via `run_worker_async` | Loads the pickles, superposes, traces lines, emits `finished(dict)` with `total_field`, `solutions`, `solution_cathode`, `coordinates` |
| `RaspberryPiController` | persistent `pi_thread` started with the tab | Opens TCP to `magnet_control:5000` (2 s timeout) and provides `set_outputs(I1, I2, I3)`, `get_status()`, `stop()` |

`RaspberryPiController` speaks the **legacy** JSON protocol (`{"command": "set_outputs", "values": [...]}`) described in [[180E DAQ - Raspberry Pi Magnet Server#A. Legacy threaded server (port 5000)]]. Its `connected`, `failed` and `statusReceived` signals are not connected, so connection failures are invisible.

### Wiring still needed to actually set currents

1. Connect `CurrentControlWidget.currentSet` to `RaspberryPiController.set_outputs`. Do it through a signal so the call runs on `pi_thread`, not the GUI thread.
2. Connect `failed` / `connected` to something visible, for example the PSU boxes or a status LED.
3. Poll `get_status()` and show the outputs in `CurrentDisplay`.
4. Decide which server protocol to standardise on (see the Pi note).

Related: [[180E DAQ - Known Issues]], [[180E DAQ - Architecture]]
