"""Offline blood oxygen response decoder."""

from openpulse.models import (
    BloodOxygenData,
    SemanticStatus
)

from .common import (
    _fitness_message_parsed,
    decode_timed_samples
)


def _decode_blood_oxygen_parsed(
    payload,
    expected_identifier=None,
    parsed_payload=None
):

    identifier, message = _fitness_message_parsed(
        payload,
        9,
        5,
        expected_identifier,
        parsed_payload=parsed_payload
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


def decode_blood_oxygen(
    payload, expected_identifier=None
):

    return _decode_blood_oxygen_parsed(
        payload, expected_identifier
    )
