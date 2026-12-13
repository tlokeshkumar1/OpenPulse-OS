"""Device identity response decoder."""

from openpulse.exceptions import DecodeError
from openpulse.models import DeviceInfo
from openpulse.protocol.protobuf import get_field
from openpulse.protocol.commands import validate_response

from .battery import decode_battery_message


def decode_text(message, number):

    try:
        value = get_field(
            message, number, 2
        ).decode("utf-8", errors="strict")

    except UnicodeDecodeError as exc:
        raise DecodeError("Invalid device text") from exc

    if not value:
        raise DecodeError("Empty device text")

    return value


def decode_device_info(payload):

    validate_response(payload, 32)

    device = get_field(payload, 4, 2)
    info = get_field(device, 1, 2)

    return DeviceInfo(
        firmware_version=decode_text(info, 1),
        equipment_id=decode_text(info, 2),
        mac_address=decode_text(info, 3).upper(),
        serial_number=decode_text(info, 4),
        battery=decode_battery_message(
            get_field(info, 5, 2)
        )
    )
