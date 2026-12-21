"""Central settings for the CAN digital cockpit.

Every value can be overridden with an environment variable, so you can change a
pin without editing code, for example:

    COCKPIT_LED_PIN=27 python3 src/receiver.py

Pin numbers are BCM (GPIO) numbers, not the physical pin numbers on the header.
"""

import os


def _int(name, default):
    return int(str(os.environ.get(name, default)), 0)


def _float(name, default):
    return float(os.environ.get(name, default))


# ---------------------------------------------------------------- CAN bus
CAN_CHANNEL = os.environ.get("COCKPIT_CAN_CHANNEL", "can0")
CAN_BUSTYPE = os.environ.get("COCKPIT_CAN_BUSTYPE", "socketcan")
CAN_BITRATE = _int("COCKPIT_CAN_BITRATE", 125000)
CAN_ID = _int("COCKPIT_CAN_ID", 0x456)  # the "label" on every sensor message

# ---------------------------------------------------------- sensor node (A)
TRIG_PIN = _int("COCKPIT_TRIG_PIN", 23)  # HC-SR04 trigger
ECHO_PIN = _int("COCKPIT_ECHO_PIN", 24)  # HC-SR04 echo (through a voltage divider)
DHT_PIN = _int("COCKPIT_DHT_PIN", 17)  # DHT22 data
SEND_PERIOD_S = _float("COCKPIT_SEND_PERIOD", 1.0)  # one CAN frame per second
DHT_PERIOD_S = 2.0  # the DHT22 cannot be read faster than once every 2 s
DHT_STALE_S = 30.0  # humidity/temperature older than this is sent as "invalid"

# ------------------------------------------------------- dashboard node (B)
LED_PIN = _int("COCKPIT_LED_PIN", 17)  # warning LED
NEAR_CM = _int("COCKPIT_NEAR_CM", 10)  # LED turns on below this distance
NEAR_HYSTERESIS_CM = 2  # LED turns off again at NEAR_CM + this value
LCD_ADDRESS = _int("COCKPIT_LCD_ADDRESS", 0x27)  # check with: i2cdetect -y 1
LCD_COLS = _int("COCKPIT_LCD_COLS", 16)
LCD_ROWS = _int("COCKPIT_LCD_ROWS", 2)
NO_DATA_TIMEOUT_S = _float("COCKPIT_NO_DATA_TIMEOUT", 3.0)
