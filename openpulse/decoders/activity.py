"""Daily activity response decoder."""

from openpulse.models import (
    DailyActivity,
    SemanticStatus
)

from .common import fitness_message, decode_series


def decode_daily_activity(
    payload, expected_identifier=None
):

    identifier, message = fitness_message(
        payload, 4, 0, expected_identifier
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
