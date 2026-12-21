"""Small helpers to bring up and open the CAN interface."""

import subprocess

import can

import config


def _can_is_up(channel):
    flags_file = f"/sys/class/net/{channel}/flags"
    try:
        with open(flags_file) as f:
            return bool(int(f.read().strip(), 16) & 0x1)  # IFF_UP
    except FileNotFoundError:
        return None  # interface does not exist at all


def ensure_can_up():
    """Make sure can0 exists and is up. Only needed for real SocketCAN."""
    if config.CAN_BUSTYPE != "socketcan":
        return

    state = _can_is_up(config.CAN_CHANNEL)
    if state is None:
        raise RuntimeError(
            f"{config.CAN_CHANNEL} does not exist. The MCP2515 was not detected.\n"
            "Run: dmesg | grep -i mcp251x   and read docs/TROUBLESHOOTING.md"
        )
    if state:
        return  # already up

    cmd = [
        "sudo", "-n", "ip", "link", "set", config.CAN_CHANNEL, "up", "type", "can",
        "bitrate", str(config.CAN_BITRATE), "restart-ms", "100",
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        raise RuntimeError(
            f"Could not bring {config.CAN_CHANNEL} up ({detail.strip()}).\n"
            "Run once by hand: ./scripts/setup_can.sh"
        ) from exc


def open_bus():
    """Open the bus. Works with python-can 3.x/4.0/4.1 (bustype) and 4.2+ (interface)."""
    ensure_can_up()

    major, minor = (int(x) for x in can.__version__.split(".")[:2])
    key = "interface" if (major, minor) >= (4, 2) else "bustype"

    # For socketcan the bitrate is set on the interface (ip link), not here.
    return can.Bus(channel=config.CAN_CHANNEL, **{key: config.CAN_BUSTYPE})


def only_our_frames(bus):
    """Ask the kernel to hand us just the cockpit frames, ignore everything else."""
    bus.set_filters([{"can_id": config.CAN_ID, "can_mask": 0x7FF, "extended": False}])
