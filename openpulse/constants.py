"""Hardware-tested protocol constants."""

from enum import IntEnum

DEVICE_NAME = "ColorFit Pulse 2 Max"
PROTOCOL = "Apricot"

SERVICE_UUID = (
    "16186f00-0000-1000-8000-00807f9b34fb"
)

RX_UUID = (
    "16186f01-0000-1000-8000-00807f9b34fb"
)

TX_UUID = (
    "16186f02-0000-1000-8000-00807f9b34fb"
)

READY = bytes.fromhex("00 00 01 01 00 00")
COMPLETE = bytes.fromhex("00 00 01 00 00 00")

MAX_FRAGMENTS = 64
MAX_RESPONSE_BYTES = 65536

SCAN_TIMEOUT = 15.0
CONNECT_TIMEOUT = 60.0
RESPONSE_TIMEOUT = 30.0


class Command(IntEnum):

    DEVICE_INFO = 32
    BATTERY_INFO = 33
    FITNESS_IDENTIFIERS = 112
    FITNESS_RECORD = 113


class FitnessType(IntEnum):

    DAILY_ACTIVITY = 0
    CONTINUOUS_HEART_RATE = 2
    OFFLINE_BLOOD_OXYGEN = 5
    OFFLINE_STRESS = 7
    EFFECTIVE_STANDING = 11
    ACTIVITY_DURATION = 12


ALLOWED_COMMANDS = frozenset(
    command.value for command in Command
)

BLOCKED_COMMANDS = frozenset({115})

FITNESS_RESPONSE_FIELDS = {
    FitnessType.DAILY_ACTIVITY: 4,
    FitnessType.CONTINUOUS_HEART_RATE: 6,
    FitnessType.OFFLINE_BLOOD_OXYGEN: 9,
    FitnessType.OFFLINE_STRESS: 11,
    FitnessType.EFFECTIVE_STANDING: 14,
    FitnessType.ACTIVITY_DURATION: 15
}
