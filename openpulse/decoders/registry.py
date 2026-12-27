"""Allowlisted response decoder registry."""

from types import MappingProxyType

from openpulse.exceptions import (
    UnsupportedFitnessTypeError,
    ProtocolError
)

from openpulse.protocol.commands import (
    parse_and_validate_response
)

from openpulse.protocol.identifiers import (
    _decode_identifier_list_parsed,
    FitnessIdentifier
)

from .device import (
    decode_device_info,
    _decode_device_info_parsed
)
from .battery import (
    decode_battery,
    _decode_battery_parsed
)
from .activity import (
    decode_daily_activity,
    _decode_daily_activity_parsed
)
from .heart_rate import (
    decode_heart_rate,
    _decode_heart_rate_parsed
)
from .blood_oxygen import (
    decode_blood_oxygen,
    _decode_blood_oxygen_parsed
)
from .stress import (
    decode_stress,
    _decode_stress_parsed
)
from .standing import (
    decode_standing,
    _decode_standing_parsed
)
from .activity_duration import (
    decode_activity_duration,
    _decode_activity_duration_parsed
)


FITNESS_DECODERS = MappingProxyType({
    0: decode_daily_activity,
    2: decode_heart_rate,
    5: decode_blood_oxygen,
    7: decode_stress,
    11: decode_standing,
    12: decode_activity_duration
})

_PARSED_FITNESS_DECODERS = MappingProxyType({
    0: _decode_daily_activity_parsed,
    2: _decode_heart_rate_parsed,
    5: _decode_blood_oxygen_parsed,
    7: _decode_stress_parsed,
    11: _decode_standing_parsed,
    12: _decode_activity_duration_parsed
})


def _decode_fitness_record_parsed(
    payload,
    expected_identifier,
    parsed_payload=None
):

    if parsed_payload is None:
        _, parsed_payload = parse_and_validate_response(
            payload, 113
        )

    if not isinstance(
        expected_identifier, FitnessIdentifier
    ):
        raise ProtocolError(
            "Expected fitness identifier required"
        )

    decoder = _PARSED_FITNESS_DECODERS.get(
        expected_identifier.fitness_type
    )

    if decoder is None:
        raise UnsupportedFitnessTypeError(
            expected_identifier.fitness_type
        )

    return decoder(
        payload,
        expected_identifier,
        parsed_payload=parsed_payload
    )


def decode_fitness_record(
    payload, expected_identifier
):

    return _decode_fitness_record_parsed(
        payload, expected_identifier
    )


def decode_response(
    payload,
    expected_command,
    expected_identifier=None
):

    command, parsed_payload = (
        parse_and_validate_response(
            payload, expected_command
        )
    )

    if command == 113:
        return _decode_fitness_record_parsed(
            payload,
            expected_identifier,
            parsed_payload=parsed_payload
        )

    if expected_identifier is not None:
        raise ProtocolError(
            "Unexpected fitness identifier"
        )

    if command == 32:
        return _decode_device_info_parsed(
            payload, parsed_payload=parsed_payload
        )

    if command == 33:
        return _decode_battery_parsed(
            payload, parsed_payload=parsed_payload
        )

    if command == 112:
        return _decode_identifier_list_parsed(
            parsed_payload
        )

    raise ProtocolError("Unsupported response")
