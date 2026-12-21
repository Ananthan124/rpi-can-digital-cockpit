"""The sensor message that travels on the CAN bus.

One frame, ID 0x456 (standard 11 bit ID), 3 data bytes:

    byte 0  distance in cm       0..254, 255 means "no valid reading"
    byte 1  relative humidity %  0..100, 255 means "no valid reading"
    byte 2  temperature in C     signed 8 bit (-127..127), -128 means "no valid reading"

For normal (positive) temperatures this is identical to the first version of
the project, so old and new sender/receiver files can be mixed.
"""

from dataclasses import dataclass
from typing import Optional

DIST_MAX = 254
INVALID_U8 = 255
INVALID_I8 = -128


@dataclass(frozen=True)
class SensorFrame:
    distance_cm: Optional[int]
    humidity_pct: Optional[int]
    temperature_c: Optional[int]


def encode(distance_cm, humidity_pct, temperature_c) -> bytes:
    """Turn sensor readings (floats or None) into the 3 data bytes."""
    if distance_cm is None:
        d = INVALID_U8
    else:
        d = max(0, min(DIST_MAX, int(round(distance_cm))))

    if humidity_pct is None:
        h = INVALID_U8
    else:
        h = max(0, min(100, int(round(humidity_pct))))

    if temperature_c is None:
        t = INVALID_I8
    else:
        t = max(-127, min(127, int(round(temperature_c))))

    return bytes([d, h, t & 0xFF])


def decode(data) -> SensorFrame:
    """Turn the 3 data bytes back into readings (None where invalid)."""
    if len(data) < 3:
        raise ValueError(f"expected at least 3 data bytes, got {len(data)}")

    d, h, t = data[0], data[1], data[2]
    t = t - 256 if t > 127 else t  # two's complement

    return SensorFrame(
        distance_cm=None if d == INVALID_U8 else d,
        humidity_pct=None if h == INVALID_U8 else h,
        temperature_c=None if t == INVALID_I8 else t,
    )
