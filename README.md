# Raspberry Pi CAN Digital Cockpit

A small two-node CAN bus network built from two Raspberry Pi 4 boards. One Pi reads sensors, the other one is a "dashboard" that shows the values and raises a warning. They talk to each other over a real CAN bus using MCP2515 modules and Linux SocketCAN.

It is a miniature version of what happens inside a modern vehicle: sensors on one electronic control unit (ECU), a cockpit display on another, and a CAN bus in between.

![Both nodes running: sensor node on the right, dashboard node on the left](docs/images/result-terminals.jpg)

## What it does

- **Sensor node (A)** measures distance (HC-SR04 ultrasonic) and temperature and humidity (DHT22), and sends them on the CAN bus once per second.
- **Dashboard node (B)** receives them, shows them on a 16x2 I2C LCD, and switches a warning LED on when something is closer than 10 cm.
- If the sensor node goes quiet, the dashboard shows `No CAN data` instead of freezing on old values.

## How it works, in plain words

Think of the CAN bus as **one shared group chat in a meeting room**. There is no "to" field. Whoever has something to say speaks, and everyone hears it. Each message starts with a short label (the CAN ID) that says what kind of message it is. Listeners ignore labels they do not care about.

Here the label is `0x456`, which means "cockpit sensor data".

```mermaid
flowchart LR
    US[HC-SR04<br/>ultrasonic] --> A
    DHT[DHT22<br/>temp + humidity] --> A
    subgraph A [Node A: sensor Pi]
        PA[sender.py] -->|SPI| MA[MCP2515]
    end
    MA <-->|CAN H / CAN L<br/>125 kbit/s| MB
    subgraph B [Node B: dashboard Pi]
        MB[MCP2515] -->|SPI| PB[receiver.py]
    end
    PB -->|I2C| LCD[16x2 LCD]
    PB -->|GPIO| LED[Warning LED]
```

**The message** (one frame, ID `0x456`, 3 data bytes):

| Byte | Content | Range | "No reading" value |
|------|---------|-------|--------------------|
| 0 | Distance in cm | 0 to 254 | 255 |
| 1 | Humidity in % | 0 to 100 | 255 |
| 2 | Temperature in C (signed) | -127 to 127 | -128 |

Example: the frame `456 [3] 2B 42 1B` means 43 cm, 66 % humidity, 27 C.

**The two programs**

1. `src/sender.py` pings the ultrasonic sensor 3 times and takes the middle value (this hides random jitter), reads the DHT22 every 2 seconds, packs the three numbers into 3 bytes (`src/protocol.py`) and sends them.
2. `src/receiver.py` waits for frames with ID `0x456`, unpacks them, updates the LCD (only when text changed, so it does not flicker), and controls the LED.

## Hardware

Per node: Raspberry Pi 4, MCP2515 CAN module (TJA1050 transceiver), jumper wires.

| Node | Extra parts |
|------|-------------|
| A (sensor) | HC-SR04, DHT22, resistors 1 k and 2 k for the echo voltage divider |
| B (dashboard) | 16x2 LCD with I2C backpack (address 0x27), LED and 330 ohm resistor |

Full wiring tables and warnings (5 V logic levels!) are in [docs/HARDWARE.md](docs/HARDWARE.md).

## Build order (how to build it step by step)

Do the steps in this order. Each step proves one thing works before the next one depends on it, so when something breaks you know where to look.

| Step | Goal | How you know it works |
|------|------|-----------------------|
| 1 | Test the ultrasonic sensor on its own (the project started on an Arduino Uno, see `docs/images/arduino-sensor-test.jpg`) | Serial monitor shows sensible distances |
| 2 | Set up each Pi: OS, SPI on, I2C on, packages | `ls /dev/i2c-1` and `ls /sys/bus/spi/devices` work |
| 3 | Test each sensor and the LCD alone, before CAN is involved | `python3 src/sender.py --no-can` prints real distance, humidity, temperature. `i2cdetect -y 1` shows `27`, and the LCD one-liner in step 6 shows text |
| 4 | Bring up the CAN controller on each Pi | `ip link show can0` exists, `scripts/can_selftest.sh` says PASS |
| 5 | Connect the two nodes (CAN H to CAN H, CAN L to CAN L, common ground) | `candump can0` on node B shows frames from node A |
| 6 | Run `sender.py` on A and `receiver.py` on B | LCD shows live values, LED reacts to your hand |
| 7 | Make it start at boot | Reboot, the LCD comes alive without touching anything |

## Setup

### 1. Enable the interfaces

On **both** Pis, add the lines from [`config/config.txt.example`](config/config.txt.example) to `/boot/firmware/config.txt` (older OS: `/boot/config.txt`), then reboot. Check the `oscillator=` value against the number printed on the silver crystal of your CAN module (8.000 means `8000000`, 16.000 means `16000000`).

Quick check after the reboot:

```bash
ls /sys/bus/spi/devices        # should list spi0.0 and spi0.1
dmesg | grep -i mcp251x        # should NOT say "Probe failed"
ip link show can0              # the can0 interface should exist
```

If you see `MCP251x didn't enter in conf mode after reset`, go to [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

### 2. Get the code

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/Ananthan124/rpi-can-digital-cockpit.git
cd rpi-can-digital-cockpit
```

### 3. Install system packages

```bash
sudo apt install -y can-utils python3-venv python3-can python3-rpi.gpio python3-smbus i2c-tools libgpiod2
```

### 4. Create the Python environment

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 5. Test the CAN chip, then the link

```bash
./scripts/can_selftest.sh          # chip + SPI wiring test, needs no second node
./scripts/setup_can.sh             # bring can0 up at 125 kbit/s
candump can0                       # on node B: leave this running and watch for frames
```

### 6. Run it

On the **sensor Pi (A)**:

```bash
python3 src/sender.py              # add --simulate to send fake values without sensors
```

On the **dashboard Pi (B)**:

```bash
python3 src/receiver.py            # add --simulate to print instead of using the LCD/LED
```

Quick LCD check on node B: `python3 -c "from rpi_lcd import LCD; LCD().text('Hello', 1)"`. Sensor check on node A without CAN: `python3 src/sender.py --no-can`.

Stop either one with `Ctrl+C`. Pins and thresholds can be changed in `src/config.py` or with environment variables, for example `COCKPIT_LED_PIN=27 python3 src/receiver.py`.

### 7. Start automatically at boot

```bash
./scripts/install_services.sh sender      # on the sensor Pi
./scripts/install_services.sh receiver    # on the dashboard Pi
journalctl -u cockpit-sender -f           # watch the log (use cockpit-receiver on B)
```

This uses systemd instead of `.bashrc` or desktop autostart, because it also works without a logged-in user, restarts the program if it crashes, and shows a proper log.

## Testing without hardware

The protocol and the dashboard logic have automated tests that run on any normal computer using a virtual CAN bus:

```bash
pip install python-can pytest
python3 -m pytest -q
```

Hardware test checklist (tick these off after you have run it on your Pis):

- [ ] `can_selftest.sh` passes on node A
- [ ] `can_selftest.sh` passes on node B
- [ ] Frames from A visible in `candump can0` on B
- [ ] LCD shows distance, temperature, humidity
- [ ] LED switches on below 10 cm and off above 12 cm
- [ ] Unplugging node A makes the LCD show `No CAN data` after 3 seconds
- [ ] Both services start after a reboot

## Project layout

```
src/
  sender.py        node A: read sensors, send frames
  receiver.py      node B: receive frames, LCD + LED
  protocol.py      the 3-byte message format (shared by both)
  canbus.py        open the CAN bus, bring can0 up
  config.py        pins, thresholds, CAN settings
  tft_hello.py     optional: 1.8" TFT demo on the second SPI bus
scripts/           setup_can.sh, can_selftest.sh, install_services.sh
systemd/           service files for start at boot
config/            lines to add to config.txt
docs/              hardware wiring, troubleshooting, GitHub guide
tests/             tests that run without hardware
```

## What changed from the first version

The first version worked on the bench (see the screenshot). These fixes make it more robust:

| Area | Problem in the first version | Fix |
|------|------------------------------|-----|
| Sender | Ultrasonic loops could hang forever if the echo never came | Timeouts, median of 3 pings, `None` when there is no echo |
| Sender | Crashed if the DHT22 returned nothing (`int(None)`) | Skips the failed read, keeps the last good value for up to 30 s |
| Sender | Crashed on negative temperatures (a CAN byte cannot be negative) | Temperature sent as a signed byte |
| Sender | 6 seconds per loop because of sleeps | One frame per second, DHT22 read every 2 s |
| Receiver | `time.sleep(1)` blocked the whole loop when the LED turned on | No blocking, LED uses hysteresis so it does not flicker |
| Receiver | Waited forever if the sensor node died | 0.5 s receive timeout, shows `No CAN data` |
| Receiver | LCD line 2 had 17 characters on a 16 character display | Shorter text, trimmed to the LCD width |
| Both | `os.system("sudo ip link ...")` with no error check | `scripts/setup_can.sh` plus a clear error message |
| TFT test | Used an undefined variable (`disp`), a removed Pillow call (`getsize`), a pin that does not exist (`CE0_1`), and the CAN bitrate as SPI speed | Rewritten for SPI1 (see file header) |

## Roadmap

- [ ] Show the dashboard on the TFT instead of the LCD
- [ ] More sensors from the original design: fuel level, wheel speed (reed switch)
- [ ] One CAN ID per sensor type, plus a message definition file (DBC)
- [ ] Log frames to a file on the dashboard node

## Author

Ananthakrishnan Raju Nair.

## License

[MIT](LICENSE)
