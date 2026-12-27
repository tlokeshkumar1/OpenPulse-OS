"""Shared measurement decoding helpers."""

import struct
from datetime import datetime, timezone

from openpulse.exceptions import (
    DecodeError,
    IdentifierMismatchError
)

from openpulse.protocol.protobuf import (
    ParsedMessage,
    parse_message
)

from openpulse.protocol.commands import (
    parse_and_validate_response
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


def _extract_fitness_message(
    payload,
    field_number,
    fitness_type,
    expected_identifier=None,
    parsed_payload=None
):

    if parsed_payload is None:
        _, parsed_payload = parse_and_validate_response(
            payload, 113
        )

    fitness = parse_message(parsed_payload.get(9, 2))
    message_bytes = fitness.get(field_number, 2)
    parsed_message = parse_message(message_bytes)

    identifier = decode_identifier(
        parsed_message.get(1, 2)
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

    return identifier, message_bytes, parsed_message


def _fitness_message_parsed(
    payload,
    field_number,
    fitness_type,
    expected_identifier=None,
    parsed_payload=None
):

    identifier, _, parsed_message = (
        _extract_fitness_message(
            payload,
            field_number,
            fitness_type,
            expected_identifier,
            parsed_payload=parsed_payload
        )
    )

    return identifier, parsed_message


def fitness_message(
    payload,
    field_number,
    fitness_type,
    expected_identifier=None
):

    identifier, message_bytes, _ = (
        _extract_fitness_message(
            payload,
            field_number,
            fitness_type,
            expected_identifier
        )
    )

    return identifier, message_bytes


def decode_series(
    message,
    frequency_field,
    data_field,
    width=1,
    unit=None,
    semantic_status=SemanticStatus.RAW
):

    parsed = (
        message
        if isinstance(message, ParsedMessage)
        else parse_message(message)
    )

    frequency = parsed.get(frequency_field, 0)
    raw = parsed.get(data_field, 2)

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

    parsed = (
        message
        if isinstance(message, ParsedMessage)
        else parse_message(message)
    )

    sample_list = parse_message(parsed.get(2, 2))

    samples = []
    append = samples.append
    fromtimestamp = datetime.fromtimestamp
    utc = timezone.utc
    parse_msg = parse_message
    sample_cls = TimedSample

    for raw in sample_list.repeated(1, 2):

        sample = parse_msg(raw)
        timestamp = sample.get(1, 0)
        value = sample.get(2, 0)

        try:
            timestamp = fromtimestamp(
                timestamp, tz=utc
            )

        except (ValueError, OverflowError, OSError) as exc:
            raise DecodeError(
                "Invalid measurement timestamp"
            ) from exc

        append(
            sample_cls(
                timestamp=timestamp,
                value_raw=value,
                raw=raw,
                unit=unit,
                semantic_status=semantic_status
            )
        )

    return tuple(samples)
