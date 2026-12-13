"""Bounded Protobuf wire-format implementation."""

from dataclasses import dataclass

from openpulse.exceptions import DecodeError

MAX_MESSAGE_BYTES = 65536
MAX_FIELDS = 4096
MAX_FIELD_NUMBER = (1 << 29) - 1
MAX_UINT64 = (1 << 64) - 1


@dataclass(frozen=True)
class Field:

    number: int
    wire_type: int
    value: int | bytes


def encode_varint(value: int) -> bytes:

    if type(value) is not int:
        raise ValueError("Expected integer")

    if not 0 <= value <= MAX_UINT64:
        raise ValueError("Varint outside uint64 range")

    output = bytearray()

    while value >= 128:
        output.append((value & 127) | 128)
        value >>= 7

    output.append(value)

    return bytes(output)


def decode_varint(data: bytes, offset: int = 0):

    if not 0 <= offset < len(data):
        raise DecodeError("Invalid varint offset")

    value = 0

    for index in range(10):

        if offset >= len(data):
            raise DecodeError("Truncated varint")

        byte = data[offset]
        offset += 1

        if index == 9 and byte > 1:
            raise DecodeError("Varint overflow")

        value |= (byte & 127) << (index * 7)

        if not byte & 128:
            return value, offset

    raise DecodeError("Varint exceeds ten bytes")


def encode_key(number: int, wire_type: int):

    if not 1 <= number <= MAX_FIELD_NUMBER:
        raise ValueError("Invalid field number")

    if wire_type not in (0, 1, 2, 5):
        raise ValueError("Unsupported wire type")

    return encode_varint(
        (number << 3) | wire_type
    )


def varint_field(number: int, value: int):

    return (
        encode_key(number, 0)
        + encode_varint(value)
    )


def message_field(number: int, payload: bytes):

    if not isinstance(payload, bytes):
        raise TypeError("Expected bytes")

    if len(payload) > MAX_MESSAGE_BYTES:
        raise ValueError("Message exceeds limit")

    return (
        encode_key(number, 2)
        + encode_varint(len(payload))
        + payload
    )


def parse_fields(data: bytes):

    if not isinstance(data, bytes):
        raise TypeError("Expected bytes")

    if len(data) > MAX_MESSAGE_BYTES:
        raise DecodeError("Message exceeds limit")

    fields = []
    offset = 0

    while offset < len(data):

        if len(fields) >= MAX_FIELDS:
            raise DecodeError("Too many fields")

        key, offset = decode_varint(data, offset)

        number = key >> 3
        wire_type = key & 7

        if not 1 <= number <= MAX_FIELD_NUMBER:
            raise DecodeError("Invalid field number")

        if wire_type == 0:

            value, offset = decode_varint(
                data, offset
            )

        elif wire_type in (1, 2, 5):

            if wire_type == 1:
                length = 8

            elif wire_type == 5:
                length = 4

            else:
                length, offset = decode_varint(
                    data, offset
                )

            end = offset + length

            if end > len(data):
                raise DecodeError("Truncated field")

            value = data[offset:end]
            offset = end

        else:
            raise DecodeError(
                f"Unsupported wire type: {wire_type}"
            )

        fields.append(
            Field(number, wire_type, value)
        )

    return fields


def get_field(data, number, wire_type):

    matches = [
        field for field in parse_fields(data)
        if field.number == number
    ]

    if len(matches) != 1:
        raise DecodeError(
            f"Expected exactly one field {number}"
        )

    if matches[0].wire_type != wire_type:
        raise DecodeError(
            f"Wrong wire type for field {number}"
        )

    return matches[0].value


def repeated_fields(data, number, wire_type):

    matches = [
        field for field in parse_fields(data)
        if field.number == number
    ]

    if any(
        field.wire_type != wire_type
        for field in matches
    ):
        raise DecodeError("Wrong repeated wire type")

    return [field.value for field in matches]
