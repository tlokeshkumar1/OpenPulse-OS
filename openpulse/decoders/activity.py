"""Daily activity response decoder."""

from openpulse.models import (
    DailyActivity,
    SemanticStatus
)

from .common import (
    _fitness_message_parsed,
    decode_series
)


def _decode_daily_activity_parsed(
    payload,
    expected_identifier=None,
    parsed_payload=None
):

    identifier, message = _fitness_message_parsed(
        payload,
        4,
        0,
        expected_identifier,
        parsed_payload=parsed_payload
    )

    return DailyActivity(
        identifier=identifier,
        raw_payload=payload,

        steps=decode_series(
            message, 2, 3, width=2,
            unit="steps",
            semantic_status=SemanticStatus.SOURCE_VERIFIED
        ),

        distance=decode_series(
            message, 4, 5, width=2
        ),

        calories=decode_series(
            message, 6, 7, width=2
        )
    )


def decode_daily_activity(
    payload, expected_identifier=None
):

    return _decode_daily_activity_parsed(
        payload, expected_identifier
    )
