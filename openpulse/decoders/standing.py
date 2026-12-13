"""Effective standing response decoder."""

from openpulse.models import StandingData

from .common import fitness_message, decode_series


def decode_standing(
    payload, expected_identifier=None
):

    identifier, message = fitness_message(
        payload, 14, 11, expected_identifier
    )

    return StandingData(
        identifier=identifier,
        raw_payload=payload,
        series=decode_series(message, 2, 3)
    )
