"""Continuous heart rate response decoder."""

from openpulse.models import (
    HeartRateData,
    SemanticStatus
)

from .common import fitness_message, decode_series


def decode_heart_rate(
    payload, expected_identifier=None
):

    identifier, message = fitness_message(
        payload, 6, 2, expected_identifier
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
