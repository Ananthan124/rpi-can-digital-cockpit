import protocol


def test_round_trip_normal_values():
    data = protocol.encode(43.4, 65.6, 27.2)
    assert data == bytes([43, 66, 27])
    frame = protocol.decode(data)
    assert (frame.distance_cm, frame.humidity_pct, frame.temperature_c) == (43, 66, 27)


def test_matches_original_first_version_for_positive_values():
    # the first version sent [int(d), int(h), int(t)] for 43 / 66 / 27
    assert protocol.encode(43, 66, 27) == bytes([43, 66, 27])


def test_distance_is_capped_at_254():
    assert protocol.decode(protocol.encode(999, 50, 20)).distance_cm == 254


def test_negative_temperature_survives():
    # the first version crashed here ("bytes must be in range(0, 256)")
    assert protocol.decode(protocol.encode(10, 50, -12.4)).temperature_c == -12


def test_missing_readings_become_none():
    frame = protocol.decode(protocol.encode(None, None, None))
    assert (frame.distance_cm, frame.humidity_pct, frame.temperature_c) == (None, None, None)


def test_short_frame_is_rejected():
    try:
        protocol.decode(bytes([1, 2]))
    except ValueError:
        return
    raise AssertionError("expected ValueError")
