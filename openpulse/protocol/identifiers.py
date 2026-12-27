"""Preserve original hardware fitness identifiers."""

from dataclasses import dataclass
from datetime import datetime

from openpulse.protocol.protobuf import (
    get_field,
    repeated_fields
)

from openpulse.exceptions import DecodeError


@dataclass(frozen=True)
class FitnessIdentifier:

    fitness_type: int
    timestamp: datetime
    raw: bytes

    @property
    def identifier_hex(self):
        return self.raw.hex(" ")


def decode_identifier(raw: bytes):

    time_message = get_field(raw, 1, 2)
    fitness_type = get_field(raw, 2, 0)

    try:

        timestamp = datetime(
            get_field(time_message, 1, 0),
            get_field(time_message, 2, 0),
            get_field(time_message, 3, 0),
            get_field(time_message, 4, 0),
            get_field(time_message, 5, 0),
            get_field(time_message, 6, 0)
        )

    except (ValueError, OverflowError) as exc:
        raise DecodeError(
            "Invalid fitness timestamp"
        ) from exc

    return FitnessIdentifier(
        fitness_type=fitness_type,
        timestamp=timestamp,
        raw=raw
    )


def decode_identifier_list(payload: bytes):

    if get_field(payload, 1, 0) != 112:
        raise DecodeError(
            "Expected command 112 response"
        )

    fitness = get_field(payload, 9, 2)

    identifiers = get_field(fitness, 2, 2)

    return [
        decode_identifier(raw)
        for raw in repeated_fields(
            identifiers, 1, 2
        )
    ]


def unique_identifiers(records):

    seen = set()
    result = []

    for record in records:

        if record.raw in seen:
            continue

        seen.add(record.raw)
        result.append(record)

    return result
