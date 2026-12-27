"""Device identity response decoder."""

from openpulse.exceptions import DecodeError
from openpulse.models import DeviceInfo
from openpulse.protocol.protobuf import (
    ParsedMessage,
    parse_message
)
from openpulse.protocol.commands import (
    parse_and_validate_response
)

from .battery import decode_battery_message


def decode_text(message, number):

    parsed = (
        message
        if isinstance(message, ParsedMessage)
        else parse_message(message)
    )

    try:
        value = parsed.get(
            number, 2
        ).decode("utf-8", errors="strict")

    except UnicodeDecodeError as exc:
        raise DecodeError("Invalid device text") from exc

    if not value:
        raise DecodeError("Empty device text")

    return value


def _decode_device_info_parsed(
    payload, parsed_payload=None
):

    if parsed_payload is None:
        _, parsed_payload = parse_and_validate_response(
            payload, 32
        )

    device = parse_message(parsed_payload.get(4, 2))
    info = parse_message(device.get(1, 2))

    return DeviceInfo(
        firmware_version=decode_text(info, 1),
        equipment_id=decode_text(info, 2),
        mac_address=decode_text(info, 3).upper(),
        serial_number=decode_text(info, 4),
        battery=decode_battery_message(
            info.get(5, 2)
        )
    )


def decode_device_info(payload):

    return _decode_device_info_parsed(payload)
