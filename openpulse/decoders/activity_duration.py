"""Activity duration response decoder."""

from openpulse.models import ActivityDurationData

from .common import fitness_message, decode_series


def decode_activity_duration(
    payload, expected_identifier=None
):

    identifier, message = fitness_message(
        payload, 15, 12, expected_identifier
    )

    return ActivityDurationData(
        identifier=identifier,
        raw_payload=payload,
        series=decode_series(message, 2, 3)
    )
