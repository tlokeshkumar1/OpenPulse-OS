"""Allowlisted retrieval command construction."""

from openpulse.constants import (
    Command,
    FitnessType,
    ALLOWED_COMMANDS,
    MAX_RESPONSE_BYTES
)

from openpulse.exceptions import (
    UnsupportedCommandError,
    UnsupportedFitnessTypeError,
    IdentifierMismatchError,
    ProtocolError,
    DecodeError
)

from openpulse.protocol.protobuf import (
    varint_field,
    message_field,
    get_field,
    parse_fields
)

from openpulse.protocol.identifiers import (
    FitnessIdentifier,
    decode_identifier,
    encode_identifier
)


def validate_command(command):

    if (
        not isinstance(command, int)
        or isinstance(command, bool)
        or command not in ALLOWED_COMMANDS
    ):
        raise UnsupportedCommandError(
            f"Command not allowed: {command!r}"
        )

    return Command(command)


def build_request(
    command,
    identifier: FitnessIdentifier | None = None
):

    command = validate_command(command)

    payload = varint_field(1, int(command))

    if command == Command.FITNESS_RECORD:

        if not isinstance(
            identifier, FitnessIdentifier
        ):
            raise ProtocolError(
                "Fitness identifier required"
            )

        verified = decode_identifier(identifier.raw)

        if verified != identifier:
            raise IdentifierMismatchError(
                "Identifier metadata mismatch"
            )

        try:
            FitnessType(verified.fitness_type)

        except ValueError as exc:
            raise UnsupportedFitnessTypeError(
                verified.fitness_type
            ) from exc

        canonical_raw = encode_identifier(
            verified.timestamp,
            verified.fitness_type
        )

        if verified.raw != canonical_raw:
            raise ProtocolError(
                "Identifier is not canonically encoded"
            )

        fitness = message_field(
            1, canonical_raw
        )

        payload += message_field(9, fitness)

    elif identifier is not None:

        raise ProtocolError(
            "Unexpected fitness identifier"
        )

    if len(payload) > MAX_RESPONSE_BYTES:
        raise ProtocolError("Request too large")

    return payload


def validate_request(payload: bytes):

    command = validate_command(
        get_field(payload, 1, 0)
    )

    fields = parse_fields(payload)

    if command == Command.FITNESS_RECORD:

        if len(fields) != 2:
            raise ProtocolError(
                "Unexpected request fields"
            )

        fitness = get_field(payload, 9, 2)

        if len(parse_fields(fitness)) != 1:
            raise ProtocolError(
                "Unexpected fitness fields"
            )

        identifier = decode_identifier(
            get_field(fitness, 1, 2)
        )

        expected = build_request(
            command, identifier
        )

    else:

        expected = build_request(command)

    if payload != expected:
        raise ProtocolError(
            "Request is not an approved encoding"
        )

    return command


def validate_response(payload, expected_command):

    expected = validate_command(expected_command)

    actual = get_field(payload, 1, 0)

    if actual != int(expected):
        raise DecodeError(
            f"Expected command {expected}, got {actual}"
        )

    return expected
