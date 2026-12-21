#!/usr/bin/env python3
"""Node A, the sensor node.

Reads an HC-SR04 ultrasonic sensor and a DHT22 temperature/humidity sensor and
broadcasts the values on the CAN bus once per second.

    python3 src/sender.py              # real sensors
    python3 src/sender.py --simulate   # fake sensor values, handy to test the CAN link alone
    python3 src/sender.py --no-can     # real sensors, only print (test the sensors before CAN works)
"""

import argparse
import math
import signal
import sys
import time

import can

import config
import protocol
from canbus import open_bus


# ------------------------------------------------------------------ sensors
class HcSr04:
    """Ultrasonic distance sensor. Returns centimetres, or None if no echo."""

    ECHO_TIMEOUT_S = 0.03  # 400 cm round trip is about 23 ms

    def __init__(self, trig_pin, echo_pin):
        import RPi.GPIO as GPIO

        self.GPIO = GPIO
        self.trig = trig_pin
        self.echo = echo_pin
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.trig, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(self.echo, GPIO.IN)
        time.sleep(0.1)  # let the sensor settle

    def _once(self):
        gpio = self.GPIO
        gpio.output(self.trig, True)
        time.sleep(0.00001)  # 10 microsecond trigger pulse
        gpio.output(self.trig, False)

        # Wait for the echo line to go high. Give up after a timeout instead of
        # hanging forever (the old code could freeze here if a wire came loose).
        deadline = time.monotonic() + self.ECHO_TIMEOUT_S
        while gpio.input(self.echo) == 0:
            if time.monotonic() > deadline:
                return None
        start = time.monotonic()

        while gpio.input(self.echo) == 1:
            if time.monotonic() - start > self.ECHO_TIMEOUT_S:
                return None
        return (time.monotonic() - start) * 17150.0  # speed of sound / 2, in cm per s

    def read(self, samples=3):
        """Median of a few pings. Python timing is a bit jittery, the median hides that."""
        values = []
        for _ in range(samples):
            value = self._once()
            if value is not None and 2.0 <= value <= 400.0:  # HC-SR04 datasheet range
                values.append(value)
            time.sleep(0.03)  # let the previous echo die out
        if not values:
            return None
        values.sort()
        return values[len(values) // 2]

    def close(self):
        self.GPIO.cleanup([self.trig, self.echo])


class Dht22:
    """DHT22 temperature and humidity. Works with either DHT library."""

    def __init__(self, pin):
        self.pin = pin
        self._legacy = None
        self._device = None
        try:
            import Adafruit_DHT  # old library (deprecated, but fine if it already works for you)

            self._legacy = Adafruit_DHT
        except ImportError:
            import adafruit_dht  # new library: pip install adafruit-circuitpython-dht
            import board

            self._device = adafruit_dht.DHT22(getattr(board, f"D{pin}"))

    def read(self):
        """Return (humidity, temperature) or None when this attempt failed."""
        humidity = temperature = None
        if self._legacy:
            humidity, temperature = self._legacy.read(self._legacy.DHT22, self.pin)
        else:
            try:
                humidity = self._device.humidity
                temperature = self._device.temperature
            except RuntimeError:
                return None  # checksum errors are normal with a DHT22, just retry later

        if humidity is None or temperature is None:
            return None
        if not (0 <= humidity <= 100 and -40 <= temperature <= 80):
            return None  # outside the sensor's physical range, so it is a glitch
        return humidity, temperature

    def close(self):
        if self._device:
            self._device.exit()


class FakeSensors:
    """Pretend sensors for --simulate. A slow wave, so you can watch values change."""

    def __init__(self):
        self.t0 = time.monotonic()

    def distance(self):
        t = time.monotonic() - self.t0
        return 30 + 25 * math.sin(t / 4)  # swings between 5 and 55 cm

    def dht(self):
        t = time.monotonic() - self.t0
        return 55 + 10 * math.sin(t / 30), 24 + 3 * math.sin(t / 20)


# --------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--simulate", action="store_true", help="use fake sensor values")
    parser.add_argument("--no-can", action="store_true", help="do not open the CAN bus, just print")
    args = parser.parse_args()

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # clean stop under systemd

    if args.simulate:
        fake = FakeSensors()
        read_distance, read_dht, closers = fake.distance, fake.dht, []
    else:
        ultrasonic = HcSr04(config.TRIG_PIN, config.ECHO_PIN)
        dht = Dht22(config.DHT_PIN)
        read_distance, read_dht, closers = ultrasonic.read, dht.read, [ultrasonic.close, dht.close]

    bus = None if args.no_can else open_bus()
    print(f"Sensor node started: CAN ID 0x{config.CAN_ID:X} on {config.CAN_CHANNEL}, "
          f"one frame every {config.SEND_PERIOD_S} s. Ctrl+C to stop.")

    humidity = temperature = None
    last_dht_try = 0.0
    last_dht_good = 0.0
    next_tick = time.monotonic()

    try:
        while True:
            distance = read_distance()

            now = time.monotonic()
            if now - last_dht_try >= config.DHT_PERIOD_S:
                last_dht_try = now
                reading = read_dht()
                if reading:
                    humidity, temperature = reading
                    last_dht_good = now
                else:
                    print("DHT22: no valid reading this time (will retry)")
            if now - last_dht_good > config.DHT_STALE_S:
                humidity = temperature = None  # do not keep sending very old values

            data = protocol.encode(distance, humidity, temperature)
            frame = protocol.decode(data)
            print(f"TX distance={frame.distance_cm} cm  humidity={frame.humidity_pct} %  "
                  f"temperature={frame.temperature_c} C")

            if bus is not None:
                try:
                    bus.send(can.Message(arbitration_id=config.CAN_ID, data=data,
                                         is_extended_id=False), timeout=1.0)
                except can.CanError as exc:
                    # Usually: no other node ACKs the frame (not wired, no termination, other Pi off).
                    print(f"CAN send failed: {exc}")

            next_tick += config.SEND_PERIOD_S
            time.sleep(max(0.0, next_tick - time.monotonic()))
    except KeyboardInterrupt:
        print("\nStopped by user.")
    finally:
        for close in closers:
            try:
                close()
            except Exception:
                pass
        if bus is not None:
            bus.shutdown()


if __name__ == "__main__":
    main()
