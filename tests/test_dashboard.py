"""Runs the dashboard logic and a virtual CAN bus on a normal PC (no Raspberry Pi needed)."""

import can

import canbus
import config
import protocol
import receiver


class FakeLcd:
    def __init__(self):
        self.lines = {}

    def text(self, text, line):
        self.lines[line] = text

    def clear(self):
        self.lines.clear()


class FakeLed:
    def __init__(self):
        self.on = False

    def set(self, on):
        self.on = on

    def close(self):
        pass


def make_dash():
    lcd, led = FakeLcd(), FakeLed()
    return receiver.Dashboard(lcd, led), lcd, led


def test_lcd_text_fits_16_columns():
    dash, lcd, _ = make_dash()
    dash.show(protocol.SensorFrame(254, 100, -40))
    assert all(len(line) <= config.LCD_COLS for line in lcd.lines.values())
    assert lcd.lines[1].startswith("D:254cm T:-40C")
    assert lcd.lines[2].startswith("Humidity: 100%")


def test_led_hysteresis():
    dash, _, led = make_dash()
    dash.show(protocol.SensorFrame(20, 50, 20))
    assert not led.on
    dash.show(protocol.SensorFrame(9, 50, 20))   # closer than 10 -> on
    assert led.on
    dash.show(protocol.SensorFrame(11, 50, 20))  # wobble just above 10 -> stays on
    assert led.on
    dash.show(protocol.SensorFrame(12, 50, 20))  # 10 + 2 -> off
    assert not led.on


def test_invalid_values_show_dashes_and_keep_led_state():
    dash, lcd, led = make_dash()
    dash.show(protocol.SensorFrame(5, 50, 20))
    assert led.on
    dash.show(protocol.SensorFrame(None, None, None))
    assert lcd.lines[1].startswith("D:--cm T:--C")
    assert led.on  # no reading is not the same as "far away"


def test_no_data_turns_led_off_and_warns():
    dash, lcd, led = make_dash()
    dash.show(protocol.SensorFrame(5, 50, 20))
    dash.show_no_data()
    assert not led.on
    assert lcd.lines[1].startswith("No CAN data")


def test_frame_travels_over_a_virtual_can_bus():
    config.CAN_BUSTYPE = "virtual"
    config.CAN_CHANNEL = "pytest-bus"
    tx = canbus.open_bus()
    rx = canbus.open_bus()
    canbus.only_our_frames(rx)  # python-can filters are applied in software for virtual buses
    try:
        tx.send(can.Message(arbitration_id=0x123, data=[1, 2, 3], is_extended_id=False))  # other node
        tx.send(can.Message(arbitration_id=config.CAN_ID, data=protocol.encode(43, 66, 27),
                            is_extended_id=False))
        msg = rx.recv(timeout=1)
        assert msg is not None and msg.arbitration_id == config.CAN_ID  # the 0x123 frame was filtered out
        frame = protocol.decode(msg.data)
        assert (frame.distance_cm, frame.humidity_pct, frame.temperature_c) == (43, 66, 27)
    finally:
        tx.shutdown()
        rx.shutdown()
