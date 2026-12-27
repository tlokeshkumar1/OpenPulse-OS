"""Offline pressure/stress response decoder."""

from openpulse.models import (
    StressData,
    SemanticStatus
)

from .common import (
    _fitness_message_parsed,
    decode_timed_samples
)


def _decode_stress_parsed(
    payload,
    expected_identifier=None,
    parsed_payload=None
):

    identifier, message = _fitness_message_parsed(
        payload,
        11,
        7,
        expected_identifier,
        parsed_payload=parsed_payload
    )

    return StressData(
        identifier=identifier,
        raw_payload=payload,
        samples=decode_timed_samples(
            message,
            semantic_status=SemanticStatus.CANDIDATE
        )
    )


def decode_stress(
    payload, expected_identifier=None
):

    return _decode_stress_parsed(
        payload, expected_identifier
    )
