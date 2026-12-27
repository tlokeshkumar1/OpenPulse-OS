"""Preserve original hardware fitness identifiers."""

from dataclasses import dataclass
from datetime import datetime

from openpulse.protocol.protobuf import (
    ParsedMessage,
    message_field,
    parse_message,
    varint_field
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


def encode_identifier(
    timestamp: datetime,
    fitness_type: int
) -> bytes:

    time_message = (
        varint_field(1, timestamp.year)
        + varint_field(2, timestamp.month)
        + varint_field(3, timestamp.day)
        + varint_field(4, timestamp.hour)
        + varint_field(5, timestamp.minute)
        + varint_field(6, timestamp.second)
    )

    return (
        message_field(1, time_message)
        + varint_field(2, fitness_type)
    )


def decode_identifier(raw: bytes):

    parsed = parse_message(raw)

    if len(parsed) != 2:
        raise DecodeError(
            "Unexpected identifier fields"
        )

    time_bytes = parsed.get(1, 2)
    fitness_type = parsed.get(2, 0)
    time_message = parse_message(time_bytes)

    if len(time_message) != 6:
        raise DecodeError(
            "Unexpected fitness timestamp fields"
        )

    try:

        timestamp = datetime(
            time_message.get(1, 0),
            time_message.get(2, 0),
            time_message.get(3, 0),
            time_message.get(4, 0),
            time_message.get(5, 0),
            time_message.get(6, 0)
        )

    except (ValueError, OverflowError) as exc:
        raise DecodeError(
            "Invalid fitness timestamp"
        ) from exc

    canonical = encode_identifier(
        timestamp, fitness_type
    )

    if raw != canonical:
        raise DecodeError(
            "Identifier is not canonically encoded"
        )

    return FitnessIdentifier(
        fitness_type=fitness_type,
        timestamp=timestamp,
        raw=canonical
    )


def _decode_identifier_list_parsed(
    parsed: ParsedMessage
):

    fitness = parse_message(parsed.get(9, 2))
    identifiers = parse_message(fitness.get(2, 2))

    return [
        decode_identifier(raw)
        for raw in identifiers.repeated(1, 2)
    ]


def decode_identifier_list(payload: bytes):

    parsed = parse_message(payload)

    if parsed.get(1, 0) != 112:
        raise DecodeError(
            "Expected command 112 response"
        )

    return _decode_identifier_list_parsed(parsed)


def unique_identifiers(records):

    seen = set()
    result = []

    for record in records:

        if record.raw in seen:
            continue

        seen.add(record.raw)
        result.append(record)

    return result
