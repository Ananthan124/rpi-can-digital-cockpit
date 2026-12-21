#!/usr/bin/env python3
"""Node B, the dashboard node.

Listens on the CAN bus, shows distance / temperature / humidity on a 16x2 I2C LCD
and lights a warning LED when something is closer than NEAR_CM.

    python3 src/receiver.py              # real LCD and LED
    python3 src/receiver.py --simulate   # print to the console instead (no Pi needed)
"""

import argparse
import signal
import sys
import time

import config
import protocol
from canbus import open_bus, only_our_frames


# ---------------------------------------------------------------- hardware
class Lcd:
    """16x2 I2C character LCD (PCF8574 backpack) through the rpi_lcd library."""

    def __init__(self):
        from rpi_lcd import LCD

        self._lcd = LCD(address=config.LCD_ADDRESS, bus=1,
                        width=config.LCD_COLS, rows=config.LCD_ROWS)

    def text(self, text, line):
        self._lcd.text(text[:config.LCD_COLS], line)

    def clear(self):
        self._lcd.clear()


class Led:
    def __init__(self, pin):
        import RPi.GPIO as GPIO

        self.GPIO = GPIO
        self.pin = pin
        GPIO.setwarnings(False)  # must come before setup, the old code had it after
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)

    def set(self, on):
        self.GPIO.output(self.pin, on)

    def close(self):
        self.GPIO.cleanup(self.pin)


class ConsoleLcd:
    def text(self, text, line):
        print(f"[LCD line {line}] {text}")

    def clear(self):
        pass


class ConsoleLed:
    def __init__(self):
        self._state = None

    def set(self, on):
        if on != self._state:
            self._state = on
            print(f"[LED] {'ON' if on else 'off'}")

    def close(self):
        pass


# --------------------------------------------------------------- dashboard
class Dashboard:
    """Turns sensor frames into LCD text and LED state. No hardware knowledge in here."""

    def __init__(self, lcd, led):
        self.lcd = lcd
        self.led = led
        self.led_on = False
        self._shown = {}
        self.no_data_shown = False

    def _write(self, line, text):
        text = text.ljust(config.LCD_COLS)[:config.LCD_COLS]
        if self._shown.get(line) != text:  # only touch the LCD when something changed
            self._shown[line] = text
            self.lcd.text(text, line)

    def update_led(self, distance_cm):
        # Hysteresis: on below NEAR_CM, off again only above NEAR_CM + 2.
        # Without it the LED flickers when the distance wobbles around the threshold.
        if distance_cm is None:
            return
        if not self.led_on and distance_cm < config.NEAR_CM:
            self.led_on = True
        elif self.led_on and distance_cm >= config.NEAR_CM + config.NEAR_HYSTERESIS_CM:
            self.led_on = False
        self.led.set(self.led_on)

    def show(self, frame):
        self.no_data_shown = False
        d = "--" if frame.distance_cm is None else str(frame.distance_cm)
        t = "--" if frame.temperature_c is None else str(frame.temperature_c)
        h = "--" if frame.humidity_pct is None else str(frame.humidity_pct)
        self._write(1, f"D:{d}cm T:{t}C")
        self._write(2, f"Humidity: {h}%")
        self.update_led(frame.distance_cm)
        print(f"RX distance={d} cm  humidity={h} %  temperature={t} C  led={'ON' if self.led_on else 'off'}")

    def show_waiting(self):
        self._write(1, "Welcome")
        self._write(2, "Dashboard")

    def show_no_data(self):
        if not self.no_data_shown:
            self.no_data_shown = True
            self._write(1, "No CAN data")
            self._write(2, "Check sensor node")
            self.led_on = False
            self.led.set(False)
            print("No CAN frames received (is the sensor node running and the bus wired?)")


# -------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--simulate", action="store_true", help="print instead of using LCD/LED")
    args = parser.parse_args()

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # clean stop under systemd

    lcd, led = (ConsoleLcd(), ConsoleLed()) if args.simulate else (Lcd(), Led(config.LED_PIN))
    dash = Dashboard(lcd, led)
    bus = open_bus()
    only_our_frames(bus)

    dash.show_waiting()
    print(f"Dashboard started: listening for CAN ID 0x{config.CAN_ID:X} on {config.CAN_CHANNEL}. "
          "Ctrl+C to stop.")

    last_rx = time.monotonic()
    try:
        while True:
            msg = bus.recv(timeout=0.5)  # wake up twice a second even if the bus is silent
            if msg is None:
                if time.monotonic() - last_rx > config.NO_DATA_TIMEOUT_S:
                    dash.show_no_data()
                continue
            if msg.arbitration_id != config.CAN_ID or msg.is_extended_id or msg.is_remote_frame:
                continue
            try:
                frame = protocol.decode(msg.data)
            except ValueError as exc:
                print(f"Ignoring bad frame: {exc}")
                continue
            last_rx = time.monotonic()
            dash.show(frame)
    except KeyboardInterrupt:
        print("\nStopped by user.")
    finally:
        try:
            lcd.clear()
            led.set(False)
            led.close()
        finally:
            bus.shutdown()
        print("Bus shut down cleanly.")


if __name__ == "__main__":
    main()
