# Hardware and wiring

All GPIO numbers below are **BCM** numbers (the "GPIO" number), with the physical header pin in brackets.

## Read this first: voltage levels

The Raspberry Pi's GPIO pins are **3.3 V only**. Several parts in this project are 5 V parts.

- **MCP2515 module**: the TJA1050 CAN transceiver on the common blue module needs **5 V** to work. Power the module from 5 V. Its MISO (SO) pin then outputs 5 V logic into a Pi pin that only tolerates 3.3 V. Many people run it that way and it survives, but the safe way is a level shifter or a simple divider (1 k in series, 2 k to ground) on the MISO line, and the same on INT.
- **HC-SR04**: powered from 5 V, and its ECHO output is 5 V. Put a divider on ECHO: ECHO, then 1 k ohm, then the GPIO24 pin, and from that pin a 2 k ohm to GND. That gives about 3.3 V.
- **I2C LCD backpack**: most have pull-up resistors to 5 V on SDA and SCL. If your LCD works, fine, but a level shifter is the clean solution.
- **DHT22**: runs fine from 3.3 V.

## Node A: sensor Pi

| Part | Part pin | Pi pin |
|------|----------|--------|
| MCP2515 | VCC | 5 V (pin 2) |
| MCP2515 | GND | GND (pin 6) |
| MCP2515 | SCK | GPIO11 SCLK (pin 23) |
| MCP2515 | SI / MOSI | GPIO10 MOSI (pin 19) |
| MCP2515 | SO / MISO | GPIO9 MISO (pin 21) |
| MCP2515 | CS | GPIO8 CE0 (pin 24) |
| MCP2515 | INT | GPIO12 (pin 32) |
| HC-SR04 | VCC | 5 V (pin 4) |
| HC-SR04 | GND | GND (pin 9) |
| HC-SR04 | TRIG | GPIO23 (pin 16) |
| HC-SR04 | ECHO | GPIO24 (pin 18), through the 1 k / 2 k divider |
| DHT22 | VCC (+) | 3.3 V (pin 1) |
| DHT22 | GND (-) | GND (pin 14) |
| DHT22 | DATA | GPIO17 (pin 11), with a 10 k pull-up to 3.3 V if your DHT22 is a bare 4-pin sensor (3-pin modules already have one) |

## Node B: dashboard Pi

| Part | Part pin | Pi pin |
|------|----------|--------|
| MCP2515 | VCC, GND, SCK, SI, SO, CS | exactly the same as node A |
| MCP2515 | INT | GPIO12 (pin 32) |
| LCD (I2C) | VCC | 5 V (pin 4) |
| LCD (I2C) | GND | GND (pin 9) |
| LCD (I2C) | SDA | GPIO2 SDA (pin 3) |
| LCD (I2C) | SCL | GPIO3 SCL (pin 5) |
| LED | anode (long leg) | GPIO17 (pin 11) through a 330 ohm resistor |
| LED | cathode (short leg) | GND (pin 14) |

Check the LCD address with `i2cdetect -y 1`. Most backpacks are `0x27`, some are `0x3F`. Change `LCD_ADDRESS` in `src/config.py` if yours differs.

## The CAN bus between the nodes

```
Node A MCP2515                Node B MCP2515
  CAN H  ------------------------  CAN H
  CAN L  ------------------------  CAN L
  GND    ------------------------  GND     (recommended when the two Pis have separate power supplies)
```

- Use a **twisted pair** if the wires are longer than a few centimetres.
- A CAN bus needs a **120 ohm resistor at each of its two ends**. The common MCP2515 module has one built in, enabled by a jumper (often marked J1). With two nodes, enable it on **both** modules.
- If you measure between CAN H and CAN L with the power off, a correct two-node bus reads about **60 ohm** (two 120 ohm resistors in parallel).
- The bitrate (125 kbit/s) must be the same on both nodes.

## Running both programs on one Pi (for testing)

You can test everything on a single Pi, because the Linux kernel hands a node's own frames back to the other programs on the same `can0` (loopback). Two things to know:

- GPIO17 is used by both the DHT22 (sender) and the LED (receiver). Move one of them, for example `COCKPIT_LED_PIN=27 python3 src/receiver.py` and wire the LED to GPIO27.
- This does not prove the real bus works. Only two nodes talking over CAN H and CAN L prove that.

## Optional: 1.8 inch TFT (ST7735)

The MCP2515 owns SPI0 chip select CE0, so the TFT goes on the Pi's **second SPI bus (SPI1)**. Add `dtoverlay=spi1-1cs` to `config.txt`.

| TFT pin | Pi pin |
|---------|--------|
| VCC and backlight (LED/BL) | 3.3 V |
| GND | GND |
| SCK | GPIO21 (pin 40) |
| SDA / MOSI | GPIO20 (pin 38) |
| CS | GPIO27 (pin 13) |
| A0 / DC / RS | GPIO25 (pin 22) |
| RESET | GPIO24 (pin 18) |

Run `python3 src/tft_hello.py`. This is a display demo only, the dashboard still uses the LCD to show the data. Use it on node B. If you put it on node A, GPIO24 clashes with the HC-SR04 echo pin, so move the TFT reset to another free GPIO.

## Pin map at a glance

| GPIO | Used for |
|------|----------|
| 2, 3 | I2C LCD (node B) |
| 8, 9, 10, 11 | SPI0 to the MCP2515 |
| 12 | MCP2515 interrupt |
| 17 | DHT22 data (A) / warning LED (B) |
| 20, 21, 27, 25, 24 | optional TFT on SPI1 (B) |
| 23, 24 | HC-SR04 trigger, echo (A) |
