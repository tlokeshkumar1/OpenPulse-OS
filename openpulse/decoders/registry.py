"""Allowlisted response decoder registry."""

from types import MappingProxyType

from openpulse.exceptions import (
    UnsupportedFitnessTypeError,
    ProtocolError
)

from openpulse.protocol.commands import (
    validate_response
)

from openpulse.protocol.identifiers import (
    decode_identifier_list,
    FitnessIdentifier
)

from .device import decode_device_info
from .battery import decode_battery
from .activity import decode_daily_activity
from .heart_rate import decode_heart_rate
from .blood_oxygen import decode_blood_oxygen
from .stress import decode_stress
from .standing import decode_standing
from .activity_duration import decode_activity_duration


FITNESS_DECODERS = MappingProxyType({
    0: decode_daily_activity,
    2: decode_heart_rate,
    5: decode_blood_oxygen,
    7: decode_stress,
    11: decode_standing,
    12: decode_activity_duration
})


def decode_fitness_record(
    payload, expected_identifier
):

    validate_response(payload, 113)

    if not isinstance(
        expected_identifier, FitnessIdentifier
    ):
        raise ProtocolError(
            "Expected fitness identifier required"
        )

    decoder = FITNESS_DECODERS.get(
        expected_identifier.fitness_type
    )

    if decoder is None:
        raise UnsupportedFitnessTypeError(
            expected_identifier.fitness_type
        )

    return decoder(payload, expected_identifier)


def decode_response(
    payload,
    expected_command,
    expected_identifier=None
):

    command = validate_response(
        payload, expected_command
    )

    if command == 113:
        return decode_fitness_record(
            payload, expected_identifier
        )

    if expected_identifier is not None:
        raise ProtocolError(
            "Unexpected fitness identifier"
        )

    if command == 32:
        return decode_device_info(payload)

    if command == 33:
        return decode_battery(payload)

    if command == 112:
        return decode_identifier_list(payload)

    raise ProtocolError("Unsupported response")
