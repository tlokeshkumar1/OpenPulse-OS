"""Shared measurement decoding helpers."""

import struct
from datetime import datetime, timezone

from openpulse.exceptions import (
    DecodeError,
    IdentifierMismatchError
)

from openpulse.protocol.protobuf import (
    get_field,
    repeated_fields
)

from openpulse.protocol.commands import (
    validate_response
)

from openpulse.protocol.identifiers import (
    decode_identifier,
    FitnessIdentifier
)

from openpulse.models import (
    SampleSeries,
    TimedSample,
    SemanticStatus
)


def fitness_message(
    payload,
    field_number,
    fitness_type,
    expected_identifier=None
):

    validate_response(payload, 113)

    fitness = get_field(payload, 9, 2)
    message = get_field(fitness, field_number, 2)

    identifier = decode_identifier(
        get_field(message, 1, 2)
    )

    if identifier.fitness_type != fitness_type:
        raise IdentifierMismatchError(
            "Unexpected fitness category"
        )

    if expected_identifier is not None:

        if not isinstance(
            expected_identifier, FitnessIdentifier
        ):
            raise TypeError("Invalid expected identifier")

        if identifier != expected_identifier:
            raise IdentifierMismatchError(
                "Response identifier differs from request"
            )

    return identifier, message


def decode_series(
    message,
    frequency_field,
    data_field,
    width=1,
    unit=None,
    semantic_status=SemanticStatus.RAW
):

    frequency = get_field(
        message, frequency_field, 0
    )

    raw = get_field(message, data_field, 2)

    if frequency <= 0:
        raise DecodeError("Invalid sample frequency")

    if width == 1:

        values = tuple(raw)

    elif width == 2:

        if len(raw) % 2:
            raise DecodeError(
                "Invalid uint16 sample length"
            )

        values = tuple(
            value[0]
            for value in struct.iter_unpack(">H", raw)
        )

    else:
        raise DecodeError("Unsupported sample width")

    return SampleSeries(
        values=values,
        frequency_raw=frequency,
        raw=raw,
        unit=unit,
        sample_interval_minutes_candidate=frequency,
        semantic_status=semantic_status
    )


def decode_timed_samples(
    message,
    unit=None,
    semantic_status=SemanticStatus.RAW
):

    sample_list = get_field(message, 2, 2)

    samples = []

    for raw in repeated_fields(sample_list, 1, 2):

        timestamp = get_field(raw, 1, 0)
        value = get_field(raw, 2, 0)

        try:
            timestamp = datetime.fromtimestamp(
                timestamp, tz=timezone.utc
            )

        except (ValueError, OverflowError, OSError) as exc:
            raise DecodeError(
                "Invalid measurement timestamp"
            ) from exc

        samples.append(
            TimedSample(
                timestamp=timestamp,
                value_raw=value,
                raw=raw,
                unit=unit,
                semantic_status=semantic_status
            )
        )

    return tuple(samples)
