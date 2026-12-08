---
tags:
  - 180E-DAQ
  - hardware
  - motors
aliases:
  - ProbeDriveXY
  - XY probe drive
  - eSCL motors
---

# Probe Drive

Back to [[180E DAQ]]

The probe is moved by two Applied Motion Products motor drives with Ethernet, one per axis, controlled over TCP with Applied Motion's **eSCL** (Ethernet Serial Command Language).

## Code layers

| Layer | Class | File | Responsibility |
| --- | --- | --- | --- |
| Transport | `MotorClient` | `src/daq180e/devices/clients/motor_client.py` | TCP socket, packet framing, retries, lock |
| Instrument | `Motor` | `src/daq180e/devices/motor.py` | One drive: eSCL command vocabulary, response parsing |
| System | `ProbeDriveXY` | `src/daq180e/devices/probe_drive.py` | Two drives as one XY stage: cm ↔ steps, wait for motion |
| GUI | `MotorMovement` | `src/daq180e/widgets/experiment_page_widgets/MotorMovement_ui.py` | Buttons, owns the `ProbeDriveXY` |

## Network protocol

- **Port:** TCP 7776 (`MotorClient.MOTOR_SERVER_PORT`), one connection per drive.
- **Request packet:** `0x00 0x07` + ASCII command + `0x0D` (CR).
- **Response:** `0x00 0x07` + ASCII reply + CR, e.g. `\x00\x07EP=12345\r`. Numeric replies are parsed with `float(resp[5:])`, which skips the two header bytes and the `XX=` prefix.
- **Locking:** `send_command()` holds a `threading.Lock` around the send/receive pair, so the GUI and the worker thread can share one connection.
- **Connecting:** `connect()` tries 30 times, 1 s apart, then raises `ConnectionError`. `send_command()` reconnects automatically if the client is not connected.
- **Limitations:**
  - There is no socket timeout, so a drive that stops answering blocks the caller indefinitely.
  - Each reply is read with a single `recv(1024)`, which assumes it arrives in one packet.

## eSCL commands used

| `Motor` method | Command | Meaning |
| --- | --- | --- |
| `set_position(step)` | `FP<n>` | Feed to (absolute) Position, then `sleep(0.5)` |
| `stop_now()` | `ST` | Stop motion |
| `current_position()` | `EP` | Read encoder position (retries the parse up to 30× if the reply isn't numeric) |
| `set_zero()` | `EP0` → `IE` → `SP0` → `IP` | Set encoder to 0, verify immediate encoder, set commanded position to 0, verify |
| `steps_per_rev(n)` | `EG<n>` | Electronic gearing (steps per motor revolution) |
| `set_speed(v)` / `motor_velocity()` | `VE<v>` / `VE` | Set / read the move velocity |
| `instant_velocity()` | `IV` | Read actual velocity |
| `set_acceleration(a)` / `set_deceleration(d)` | `AC<a>` / `DE<d>` | Accel/decel (not called by the GUI) |
| `check_status()` | `RS` | Request status string (letters below) |
| `reset_motor()` | `RE` | Restart/reset the drive (not called by the GUI) |
| `inhibit()` / `enable()` | `MD` / `ME` | Motor disable / enable |
| `set_input_usage(u)` | `SI<u>` | Input usage configuration (`SI3` is sent at startup) |

Check the drive's *Host Command Reference* for exact units. Applied Motion documents `VE` in rev/s and `IV` in rpm.

### Status letters

These come from the `RS` reply, as listed in the comment in `motor.py`:

| Letter | Meaning |
| --- | --- |
| A | Alarm code present (`AL` to read, `AR` to clear) |
| D | Disabled |
| E | Drive fault (must be reset with `AR`) |
| F | Motor moving |
| H | Homing |
| J | Jogging |
| **M** | **Motion in progress**: the only letter the code checks |
| P | In position |
| R | Ready |
| S | Stopping |
| T | Wait time |
| W | Wait input |

`ProbeDriveXY.wait_for_motion_complete()` polls `RS` on both drives every ~0.2 s and returns once neither reply contains `M`. It raises `TimeoutError` after 300 s. Alarms and faults (`A`, `E`) are **not** checked, so a faulted drive looks the same as a finished move.

## Units and conversions

```text
EG = 20 000 steps/rev   (sent at startup)
lead screw = 1 mm/rev   (assumed in the code comment)
⇒ steps_per_cm = 200 000

command:   steps = int(x_cm × 200 000)                (truncates toward zero)
readback:  x_cm  = encoder_counts / 200 000 × 5       ("1 encoder unit = 5 motor steps")
```

The readback factor of 5 implies 4 000 encoder counts per revolution, about 0.25 µm per count with a 1 mm lead. If you change `EG`, the lead screw or the encoder, update **both** `steps_per_cm` (`probe_drive.py:26`) and the `× 5` factor (`probe_drive.py:108-109`).

## Coordinates and zero

- **Motor coordinates are used directly as the user's x, y.** No geometric transformation is applied.
- **The zero is stored in the drives** (encoder and position registers set by **Set Zero**), not in the software or the HDF5 file. Re-zero after a drive power cycle, and note your reference point for each run.
- `probe_drive.py:47-67` keeps a **commented-out** conversion for a pivoting probe through a ball valve, using two distances:
  - `d_outside = 75.0 cm`: ball valve to the motor's motion channel
  - `d_inside = 35.5 cm`: ball valve to the chamber centre (0, 0)

  ```text
  user → motor:  my = d_outside · dy / (dx + d_inside)
                 mx = dy · sqrt(my² + d_outside²) / my − d_inside
  motor → user:  dy = (mx + d_inside) · my / sqrt(my² + d_outside²)
                 dx = d_outside · dy / my − d_inside
  ```
  If the drive is mounted as a pivoting (ball-valve) drive, these need to be re-enabled. Otherwise the grid you enter is not the grid the probe tip visits.

## `ProbeDriveXY` API

| Method | Behaviour |
| --- | --- |
| `connect()` / `disconnect()` | Both drives |
| `move_to_position(x_cm, y_cm)` | `FP` to X, then to Y. **Blocks** until both report no motion. |
| `current_probe_position()` | `(x_cm, y_cm)` from the encoders |
| `stop_now()` | `ST` both |
| `set_zero()` | Zero both |
| `enable()` / `disable()` | `ME` / `MD` both |
| `set_velocity(vx, vy)` / `ask_velocity()` | `VE` |
| `set_steps_per_rev(xs, ys)` | `EG` |
| `set_input_usage(u)` | `SI` both |
| `reset_motor()` | `RE` both |

During a data run the drives are **enabled only while moving** and disabled (`MD`) while the scope acquires. See [[180E DAQ - Data Run Workflow]].

Related: [[180E DAQ - Experiment Control Tab#Motor Movement Control]], [[180E DAQ - Known Issues]]
