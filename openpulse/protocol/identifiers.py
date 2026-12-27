"""Preserve original hardware fitness identifiers."""

from dataclasses import dataclass
from datetime import datetime

from openpulse.protocol.protobuf import (
    get_field,
    message_field,
    parse_fields,
    repeated_fields,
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

    fields = parse_fields(raw)

    if len(fields) != 2:
        raise DecodeError(
            "Unexpected identifier fields"
        )

    if (
        fields[0].number != 1
        or fields[0].wire_type != 2
        or fields[1].number != 2
        or fields[1].wire_type != 0
    ):
        raise DecodeError(
            "Unexpected identifier field structure"
        )

    time_message = fields[0].value
    fitness_type = fields[1].value

    time_fields = parse_fields(time_message)

    if len(time_fields) != 6:
        raise DecodeError(
            "Unexpected fitness timestamp fields"
        )

    for expected_number, field in enumerate(
        time_fields, start=1
    ):
        if (
            field.number != expected_number
            or field.wire_type != 0
        ):
            raise DecodeError(
                "Unexpected fitness timestamp field structure"
            )

    try:

        timestamp = datetime(
            time_fields[0].value,
            time_fields[1].value,
            time_fields[2].value,
            time_fields[3].value,
            time_fields[4].value,
            time_fields[5].value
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
