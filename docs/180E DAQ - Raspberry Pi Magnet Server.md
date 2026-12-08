---
tags:
  - 180E-DAQ
  - magnets
  - raspberry-pi
  - edge-code
aliases:
  - Magnet server
  - rpi_magnet_controller
---

# Raspberry Pi Magnet Server

Back to [[180E DAQ]] · GUI side: [[180E DAQ - Magnet Control]]

A Raspberry Pi on the lab network (`192.168.0.5` in `network_setup.json`) turns current set-points into analog control voltages for the magnet power supplies:

```text
GUI ──TCP/JSON──▶ Pi ──PWM (GPIO)──▶ RC low-pass filter ──0–3.3 V──▶ PSU analog program input ──▶ magnet section
```

Code that runs **on the Pi**: `src/daq180e/devices/edge_code/rpi_magnet_controller.py`. Its Python packages are listed in `requirements-pi.txt` in the same folder (`pip install -r requirements-pi.txt` on the Pi). The Pi does not need the `daq180e` package itself. To deploy a specific version, copy the file from a tagged checkout (e.g. `git show v0.1.0:src/daq180e/devices/edge_code/rpi_magnet_controller.py > rpi_magnet_controller.py`) and note the tag.

Client code that runs **on the DAQ PC**:
- `src/daq180e/widgets/magnet_control_widgets/workers/RaspberryPiController.py`, used by the GUI
- `src/daq180e/devices/clients/rpi_client.py`, a standalone client for the newer server

> [!warning] Work in progress: the server file does not run as committed
> `rpi_magnet_controller.py` holds **two server designs**, part-way through a migration from the first to the second.
> - The second `main()` replaces the first and uses `Channel`, `PigpioPWM` and `MockPWM`. None of these classes is defined.
> - Importing the module calls `RPi.GPIO` and builds a `Controller()` straight away. On a non-Pi machine the import fails. On a Pi it fails too, because `GPIO.PWM` is created before `setmode`/`setup`.
>
> The two designs are documented separately below so either one can be finished.

## A. Legacy threaded server (port 5000)

This design consists of the `PWMPin`, `PSUController` and `Controller` classes, `handle_command()`, `handle_client()` and the *first* `main()`. **The GUI's `RaspberryPiController` speaks this protocol.**

- **Transport:** TCP `0.0.0.0:5000`, one thread per client, newline-delimited JSON.
- **PWM:** `RPi.GPIO` software PWM at 1 kHz, initially 0 % duty.
- **Scaling:** duty % = 100 × I / I_max.

| PSU | Pin (`GPIO.BOARD` numbering) | I_max |
| --- | --- | --- |
| 1 | 19 | 10 A |
| 2 | 20 | 10 A |
| 3 | 21 | 100 A |

> [!bug] Pin numbering
> In `BOARD` (physical) numbering, **pin 20 is a ground pin**, so PSU 2 cannot work as written. The numbers 19/20/21 look like BCM GPIO numbers. Switch to `GPIO.setmode(GPIO.BCM)` (physical pins 35/38/40), or change the pins.

### Protocol

| Request | Reply |
| --- | --- |
| `{"command": "set_outputs", "values": [I1, I2, I3]}` | `{"status": "ok", "outputs": [I1, I2, I3]}` |
| `{"command": "get_status"}` | `{"status": "ok", "outputs": [...], "running": true}` |
| `{"command": "stop"}` | `{"status": "ok", "outputs": [0, 0, 0]}` |
| anything else / exception | `{"status": "error", "message": "..."}` |

The server checks that `values` holds exactly three numbers, each between **0 and 100**. That range does not match I_max for PSU 1 and PSU 2: a request of, say, 50 A gives a 500 % duty cycle, which `RPi.GPIO` rejects. On shutdown (Ctrl-C) all outputs are set to 0.

## B. New asyncio server (port 5025)

This design consists of the `MagnetServer` class and the *second* `main()`. **`rpi_client.PiClient` is written for this one.** It is the more robust design:
- set-points are in **volts** at the filter output
- outputs are slew-rate limited
- status is streamed continuously
- hardware PWM is used through the `pigpio` daemon

### Command line

```bash
sudo pigpiod                                    # once, starts the pigpio daemon
python3 rpi_magnet_controller.py --channel psu1=18 --channel psu2=19 --channel psu3=13
python3 rpi_magnet_controller.py --channel coil1=18 --mock -v   # no GPIO, logs duty cycles
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--host` | `0.0.0.0` | Listen address |
| `--port` | `5025` | TCP port |
| `--channel NAME=GPIO` | *(required, repeatable)* | Named output on a BCM GPIO. Hardware-PWM capable pins: 12, 13, 18, 19 |
| `--pwm-freq` | 50 000 Hz | PWM carrier (match the RC filter) |
| `--vref` | 3.3 V | Filter output at 100 % duty |
| `--max-volts` | 3.3 V | Hard clamp on set-points (must be ≤ `vref`) |
| `--slew` | 0.5 V/s | Maximum rate of change of each output (protects the magnets) |
| `--status-hz` | 10 | Status stream rate |
| `--on-disconnect` | `hold` | `hold` the last set-points, or ramp to `zero`, when the last client leaves |
| `--mock` | off | Use a fake PWM backend |
| `-v` | off | Debug logging |

### Behaviour

- On start-up every channel's duty cycle is set to 0.
- `ramp_loop` runs every 20 ms. It moves each channel's `output` toward its `setpoint` by at most `slew × dt` and writes `duty = output / vref`.
- On connect, a client gets a `hello` message and then a `status` message every `1/status_hz` seconds.
- On SIGINT/SIGTERM the server stops accepting clients, sets every set-point to 0, waits for the ramp to reach 0 (at most `max_volts/slew + 2` s) and closes the backend.

### Protocol

Client → server:

```json
{"cmd": "set", "channel": "psu1", "volts": 1.25}
{"cmd": "set_many", "setpoints": {"psu1": 1.25, "psu2": 0.0}}
{"cmd": "get"}
{"cmd": "ping"}
```

Server → client:

```json
{"type": "hello", "channels": {"psu1": 18}, "limits": {"max_volts": 3.3, "slew_v_per_s": 0.5}}
{"type": "status", "t": 1765200000.0, "setpoints": {"psu1": 1.25}, "outputs": {"psu1": 0.42}}
{"type": "ack", "cmd": "set", "channel": "psu1", "volts": 1.25}
{"type": "error", "error": "ValueError: 4.0 V outside 0..3.3 V"}
```

- `set_many` validates **every** entry before applying any of them (all-or-nothing).
- `setpoints` are the last commanded values; `outputs` are the slew-limited values actually being driven.

### What must be added to make it run

These are inferred from how the classes are used:

| Missing name | Needs to provide |
| --- | --- |
| `Channel(name, gpio)` | Attributes `name`, `gpio`, and mutable floats `setpoint = 0.0`, `output = 0.0` |
| `PigpioPWM(freq)` | `set_duty(gpio, fraction_0_to_1)` using `pigpio.pi().hardware_PWM(gpio, freq, int(fraction * 1e6))`, and `close()` |
| `MockPWM(freq)` | Same interface; logs instead of driving pins |

In addition:
- move the `RPi.GPIO` import and the global `controller = Controller()` out of module scope, or delete design A
- remove the duplicate `if __name__ == "__main__":` block

### Converting amps to volts

Design B works in volts at the filter output. Each PSU's amps-per-volt on its analog program input still has to be applied somewhere, either in the client or as a per-channel scale on the server.

## `PiClient` (DAQ-PC side, for design B)

`src/daq180e/devices/clients/rpi_client.py`:
- a background reader thread parses `hello`, `status` and reply messages
- `_command()` waits on a `threading.Condition` for the reply, with a 3 s timeout
- `status` returns the latest streamed status
- `connected` is true while status messages keep arriving (stale after 2 s)
- `wait_settled(tol)` blocks until the outputs reach the set-points

It also has a small CLI:

```bash
python -m daq180e.devices.clients.rpi_client 192.168.0.5 psu1=1.2 psu2=0.5   # set and wait to settle
python -m daq180e.devices.clients.rpi_client 192.168.0.5 --monitor           # print status every second
```

> [!bug] `PiClient` will not run as written
> - `threading.Thread(self._reader, daemon=True)` passes the function as `group`, which raises `AssertionError: group argument must be None for now`. Use `target=self._reader`.
> - `__enter__ = connect` returns `None`, so `with PiClient(...) as client:` binds `None`. `__init__` has also already connected once.
> - `connected` raises `TypeError` before the first status message, because `_status_rx` is `None`.
> - `wait_settled` compares `outputs − setpoint <= tol` without `abs()`.
> - `set()` sends `{"psu": ..., "current": ...}`, but the server expects `{"channel": ..., "volts": ...}`.

Related: [[180E DAQ - Known Issues]]
