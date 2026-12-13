"""Offline pressure/stress response decoder."""

from openpulse.models import (
    StressData,
    SemanticStatus
)

from .common import (
    fitness_message,
    decode_timed_samples
)


def decode_stress(
    payload, expected_identifier=None
):

    identifier, message = fitness_message(
        payload, 11, 7, expected_identifier
    )

    return StressData(
        identifier=identifier,
        raw_payload=payload,
        samples=decode_timed_samples(
            message,
            semantic_status=SemanticStatus.CANDIDATE
        )
    )
