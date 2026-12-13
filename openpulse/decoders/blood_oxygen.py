"""Offline blood oxygen response decoder."""

from openpulse.models import (
    BloodOxygenData,
    SemanticStatus
)

from .common import (
    fitness_message,
    decode_timed_samples
)


def decode_blood_oxygen(
    payload, expected_identifier=None
):

    identifier, message = fitness_message(
        payload, 9, 5, expected_identifier
    )

    return BloodOxygenData(
        identifier=identifier,
        raw_payload=payload,
        samples=decode_timed_samples(
            message,
            unit="percent",
            semantic_status=SemanticStatus.CANDIDATE
        )
    )
