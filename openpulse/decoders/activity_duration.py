"""Activity duration response decoder."""

from openpulse.models import ActivityDurationData

from .common import (
    _fitness_message_parsed,
    decode_series
)


def _decode_activity_duration_parsed(
    payload,
    expected_identifier=None,
    parsed_payload=None
):

    identifier, message = _fitness_message_parsed(
        payload,
        15,
        12,
        expected_identifier,
        parsed_payload=parsed_payload
    )

    return ActivityDurationData(
        identifier=identifier,
        raw_payload=payload,
        series=decode_series(message, 2, 3)
    )


def decode_activity_duration(
    payload, expected_identifier=None
):

    return _decode_activity_duration_parsed(
        payload, expected_identifier
    )
