"""Continuous heart rate response decoder."""

from openpulse.models import (
    HeartRateData,
    SemanticStatus
)

from .common import (
    _fitness_message_parsed,
    decode_series
)


def _decode_heart_rate_parsed(
    payload,
    expected_identifier=None,
    parsed_payload=None
):

    identifier, message = _fitness_message_parsed(
        payload,
        6,
        2,
        expected_identifier,
        parsed_payload=parsed_payload
    )

    return HeartRateData(
        identifier=identifier,
        raw_payload=payload,
        series=decode_series(
            message, 2, 3,
            unit="bpm",
            semantic_status=SemanticStatus.CANDIDATE
        )
    )


def decode_heart_rate(
    payload, expected_identifier=None
):

    return _decode_heart_rate_parsed(
        payload, expected_identifier
    )
