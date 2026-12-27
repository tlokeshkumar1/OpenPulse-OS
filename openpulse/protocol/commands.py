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
    parse_message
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


def _encode_request_bytes(
    command: Command,
    verified: FitnessIdentifier | None = None
):

    payload = varint_field(1, int(command))

    if command == Command.FITNESS_RECORD:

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

    if len(payload) > MAX_RESPONSE_BYTES:
        raise ProtocolError("Request too large")

    return payload


def build_request(
    command,
    identifier: FitnessIdentifier | None = None
):

    command = validate_command(command)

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

        return _encode_request_bytes(
            command, verified
        )

    if identifier is not None:

        raise ProtocolError(
            "Unexpected fitness identifier"
        )

    return _encode_request_bytes(command)


def validate_request(payload: bytes):

    parsed = parse_message(payload)

    command = validate_command(
        parsed.get(1, 0)
    )

    if command == Command.FITNESS_RECORD:

        if len(parsed) != 2:
            raise ProtocolError(
                "Unexpected request fields"
            )

        fitness = parse_message(
            parsed.get(9, 2)
        )

        if len(fitness) != 1:
            raise ProtocolError(
                "Unexpected fitness fields"
            )

        identifier = decode_identifier(
            fitness.get(1, 2)
        )

        expected = _encode_request_bytes(
            command, identifier
        )

    else:

        expected = _encode_request_bytes(command)

    if payload != expected:
        raise ProtocolError(
            "Request is not an approved encoding"
        )

    return command


def parse_and_validate_response(
    payload, expected_command
):

    expected = validate_command(expected_command)

    parsed = parse_message(payload)
    actual = parsed.get(1, 0)

    if actual != int(expected):
        raise DecodeError(
            f"Expected command {expected}, got {actual}"
        )

    return expected, parsed


def validate_response(payload, expected_command):

    expected, _ = parse_and_validate_response(
        payload, expected_command
    )

    return expected
