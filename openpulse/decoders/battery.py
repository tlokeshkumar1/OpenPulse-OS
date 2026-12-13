"""Battery response decoder."""

from openpulse.exceptions import DecodeError
from openpulse.models import BatteryInfo
from openpulse.protocol.protobuf import get_field
from openpulse.protocol.commands import validate_response


def decode_battery_message(message):

    percentage = get_field(message, 1, 0)
    charge_state = get_field(message, 2, 0)

    if not 0 <= percentage <= 100:
        raise DecodeError("Invalid battery percentage")

    return BatteryInfo(
        percentage=percentage,
        charge_state_raw=charge_state,
        charge_state=(
            "Not charging" if charge_state == 2
            else None
        ),
        charge_state_verified=False
    )


def decode_battery(payload):

    validate_response(payload, 33)

    device = get_field(payload, 4, 2)

    return decode_battery_message(
        get_field(device, 2, 2)
    )
