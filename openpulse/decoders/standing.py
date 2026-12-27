"""Effective standing response decoder."""

from openpulse.models import StandingData

from .common import (
    _fitness_message_parsed,
    decode_series
)


def _decode_standing_parsed(
    payload,
    expected_identifier=None,
    parsed_payload=None
):

    identifier, message = _fitness_message_parsed(
        payload,
        14,
        11,
        expected_identifier,
        parsed_payload=parsed_payload
    )

    return StandingData(
        identifier=identifier,
        raw_payload=payload,
        series=decode_series(message, 2, 3)
    )


def decode_standing(
    payload, expected_identifier=None
):

    return _decode_standing_parsed(
        payload, expected_identifier
    )
