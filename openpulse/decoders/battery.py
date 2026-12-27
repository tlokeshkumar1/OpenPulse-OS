"""Battery response decoder."""

from openpulse.exceptions import DecodeError
from openpulse.models import BatteryInfo
from openpulse.protocol.protobuf import (
    ParsedMessage,
    parse_message
)
from openpulse.protocol.commands import (
    parse_and_validate_response
)


def decode_battery_message(message):

    parsed = (
        message
        if isinstance(message, ParsedMessage)
        else parse_message(message)
    )

    percentage = parsed.get(1, 0)
    charge_state = parsed.get(2, 0)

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


def _decode_battery_parsed(
    payload, parsed_payload=None
):

    if parsed_payload is None:
        _, parsed_payload = parse_and_validate_response(
            payload, 33
        )

    device = parse_message(parsed_payload.get(4, 2))

    return decode_battery_message(
        device.get(2, 2)
    )


def decode_battery(payload):

    return _decode_battery_parsed(payload)
