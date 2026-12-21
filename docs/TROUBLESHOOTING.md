# Troubleshooting

## `MCP251x didn't enter in conf mode after reset` / `Probe failed, err=110`

```
mcp251x spi0.0: MCP251x didn't enter in conf mode after reset
mcp251x spi0.0: Probe failed, err=110
```

**What it means, in plain words.** At boot the Pi sends the MCP2515 a "reset, then go into configuration mode" command and waits for an answer. Error 110 is a timeout: the chip never answered. Picture shouting into a room and hearing nothing back. The driver is fine. Almost always the problem is that the Pi cannot talk to the chip.

**Important:** the oscillator setting is **not** the cause of this exact error. A wrong crystal value gives a wrong bitrate later, not a silent chip. So check these in order, cheapest first:

1. **Power.** The module needs **5 V** on VCC (the transceiver on it needs 5 V). Check with a multimeter between VCC and GND on the module. If it is on 3.3 V, move it to a 5 V pin.
2. **Ground.** GND from the module must reach a Pi GND pin.
3. **The four SPI wires, one by one.** SCK to GPIO11 (pin 23), MOSI/SI to GPIO10 (pin 19), MISO/SO to GPIO9 (pin 21), CS to GPIO8 (pin 24). The usual culprit is MISO and MOSI swapped, or one loose jumper wire. Re-seat every wire. Dupont wires fail often, swap in a different one.
4. **Nothing else on SPI0 CE0.** A second SPI device (for example the TFT from `test_tft5.py`) on CE0 or on the same bus can stop the chip from answering. Disconnect the TFT, reboot, and test again. The TFT belongs on SPI1, see [HARDWARE.md](HARDWARE.md).
5. **Look at the crystal.** The silver can on the module says `8.000` or `16.000`. Your `config.txt` must match (`oscillator=8000000` or `oscillator=16000000`). Not the cause of error 110, but it must be right for the link to work afterwards.
6. **Boot power.** A weak power supply can make the chip start late. Use the official 5 V 3 A supply.

**Chip self-test with no second node:**

```bash
sudo apt install can-utils
./scripts/can_selftest.sh
```

It puts the chip in loopback mode and sends itself a frame. `PASS` means chip, SPI wires and driver are all fine, so any remaining problem is on the CAN side. `FAIL` means go back to steps 1 to 4.

**After changing wires you must reboot** (or run `sudo dtoverlay -r mcp2515-can0 && sudo dtoverlay mcp2515-can0,oscillator=8000000,interrupt=12`), because the chip is only detected at boot.

### About `spidev-test: command not found`

`spidev-test` is not installed by default and there is no apt package for it. You do not need it here. The loopback self-test above is a better check. Note also that once the `mcp2515-can0` overlay claims `spi0.0`, that chip select is owned by the CAN driver and no `/dev/spidev0.0` exists for it, so a raw SPI test on CE0 would not work anyway.

## `can0` exists but frames do not arrive on the other Pi

| Check | Command or action |
|-------|-------------------|
| Interface is up, same bitrate on both | `ip -details link show can0` on both Pis (look for `bitrate 125000`) |
| Controller state | `ip -details -statistics link show can0`. `ERROR-ACTIVE` is healthy. `ERROR-PASSIVE` or `BUS-OFF` means wiring or termination |
| See raw traffic | `candump can0` on node B while node A runs |
| Send a manual frame | `cansend can0 456#2B4201` on A, watch `candump` on B |
| Wiring | CAN H to CAN H, CAN L to CAN L, not crossed |
| Termination | about 60 ohm between CAN H and CAN L with power off, both module jumpers enabled |
| Sender prints `CAN send failed` | Nobody acknowledges the frame. The other node is off, not wired, or at another bitrate |

## `RuntimeError: can0 does not exist`

The MCP2515 was not detected at boot. Same causes as error 110 above, plus a missing or mistyped `dtoverlay=mcp2515-can0,...` line in `config.txt`. On newer Raspberry Pi OS the file is `/boot/firmware/config.txt`, not `/boot/config.txt`.

## Ultrasonic distance jumps around or is always 254 / `--`

- Echo must go through the voltage divider (HC-SR04 echo is 5 V).
- Soft or angled surfaces (clothing, a sloped box) reflect the sound away. Test against a flat wall.
- Python timing is not real-time. The code takes the median of 3 pings, which removes most spikes. For exact timing you would move this measurement to a microcontroller.
- `--` on the LCD means "no valid reading", not "far away".

## DHT22 prints `no valid reading` often

Normal now and then (checksum errors). If it is constant: check the 10 k pull-up on DATA, use 3.3 V, and do not read faster than every 2 seconds. If you use the new library, make sure `libgpiod2` is installed (`sudo apt install libgpiod2`).

## LCD stays blank, or shows blocks

- `i2cdetect -y 1` should show `27` (or `3f`). If not, check SDA, SCL, power, and that `dtparam=i2c_arm=on` is set.
- Blocks only: turn the small blue contrast screw on the backpack.
- If the address is `3f`, set `LCD_ADDRESS = 0x3F` in `src/config.py`.

## `ModuleNotFoundError`

You are probably outside the virtual environment. Run `source .venv/bin/activate` first, or call `.venv/bin/python src/sender.py` directly.

## Service does not start at boot

```bash
systemctl status cockpit-sender        # or cockpit-receiver
journalctl -u cockpit-sender -b        # the log since boot
```

The most common reason is that `can0` was not created at boot (see the first section).
