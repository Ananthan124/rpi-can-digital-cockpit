#!/usr/bin/env bash
# Tests the MCP2515 chip and SPI wiring WITHOUT needing a second node.
# In loopback mode the chip talks to itself, so this passes even with CANH/CANL unconnected.
# Usage: ./scripts/can_selftest.sh [interface]
set -euo pipefail

IFACE="${1:-can0}"

command -v candump >/dev/null || { echo "Install can-utils first: sudo apt install can-utils" >&2; exit 1; }

sudo ip link set "${IFACE}" down 2>/dev/null || true
sudo ip link set "${IFACE}" up type can bitrate 125000 loopback on

timeout 3 candump "${IFACE}" > /tmp/can_selftest.log &
sleep 0.5
cansend "${IFACE}" 456#2B4101
wait || true

if grep -q "456" /tmp/can_selftest.log; then
    echo "PASS: the chip, the SPI wires and the driver work. If the two nodes still do not talk,"
    echo "      the problem is the CAN bus side (CANH, CANL, 120 ohm termination, other node)."
else
    echo "FAIL: no loopback frame seen. Check SPI wiring, 5V power and the oscillator value." >&2
fi

# put it back to normal mode
sudo ip link set "${IFACE}" down
sudo ip link set "${IFACE}" up type can bitrate 125000 restart-ms 100
