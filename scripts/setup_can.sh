#!/usr/bin/env bash
# Bring the CAN interface up. Safe to run more than once.
# Usage: ./scripts/setup_can.sh [interface] [bitrate]
set -euo pipefail

IFACE="${1:-can0}"
BITRATE="${2:-125000}"

if [ ! -d "/sys/class/net/${IFACE}" ]; then
    echo "ERROR: ${IFACE} does not exist, so the MCP2515 was not detected at boot." >&2
    echo "Check wiring and power, then read docs/TROUBLESHOOTING.md" >&2
    echo "Hint: dmesg | grep -i mcp251x" >&2
    exit 1
fi

sudo ip link set "${IFACE}" down 2>/dev/null || true
# restart-ms 100: if the controller ever goes "bus-off" it recovers by itself after 100 ms
sudo ip link set "${IFACE}" up type can bitrate "${BITRATE}" restart-ms 100
sudo ip link set "${IFACE}" txqueuelen 1000

echo "${IFACE} is up at ${BITRATE} bit/s:"
ip -details link show "${IFACE}" | sed -n '1,4p'
