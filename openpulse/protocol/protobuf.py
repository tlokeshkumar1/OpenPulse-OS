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


class ParsedMessage:

    __slots__ = ("_by_number", "_count")

    def __init__(self, by_number, count: int):
        self._by_number = by_number
        self._count = count

    def __len__(self) -> int:
        return self._count

    def get(self, number: int, wire_type: int):

        try:
            entry = self._by_number[number]
        except KeyError:
            raise DecodeError(
                f"Expected exactly one field {number}"
            ) from None

        if type(entry) is not tuple:
            raise DecodeError(
                f"Expected exactly one field {number}"
            )

        if entry[0] != wire_type:
            raise DecodeError(
                f"Wrong wire type for field {number}"
            )

        return entry[1]

    def repeated(self, number: int, wire_type: int):

        if number not in self._by_number:
            return []

        entry = self._by_number[number]

        if type(entry) is tuple:
            if entry[0] != wire_type:
                raise DecodeError(
                    "Wrong repeated wire type"
                )
            return [entry[1]]

        values = []
        append = values.append

        for wt, val in entry:
            if wt != wire_type:
                raise DecodeError(
                    "Wrong repeated wire type"
                )
            append(val)

        return values


def parse_message(data: bytes) -> ParsedMessage:

    if type(data) is not bytes and not isinstance(
        data, bytes
    ):
        raise TypeError("Expected bytes")

    n = len(data)

    if n > MAX_MESSAGE_BYTES:
        raise DecodeError("Message exceeds limit")

    by_number = {}
    count = 0
    offset = 0
    max_fields = MAX_FIELDS
    max_field_number = MAX_FIELD_NUMBER

    while offset < n:

        if count >= max_fields:
            raise DecodeError("Too many fields")

        b = data[offset]
        if b < 128:
            key = b
            offset += 1
        else:
            key, offset = decode_varint(data, offset)

        number = key >> 3
        wire_type = key & 7

        if not 1 <= number <= max_field_number:
            raise DecodeError("Invalid field number")

        if wire_type == 0:

            if offset >= n:
                raise DecodeError("Invalid varint offset")

            b = data[offset]
            if b < 128:
                value = b
                offset += 1
            else:
                value = b & 127
                offset += 1
                shift = 7
                while True:
                    if offset >= n:
                        raise DecodeError(
                            "Truncated varint"
                        )
                    b = data[offset]
                    offset += 1
                    if shift == 63 and b > 1:
                        raise DecodeError(
                            "Varint overflow"
                        )
                    value |= (b & 127) << shift
                    if b < 128:
                        break
                    shift += 7
                    if shift > 63:
                        raise DecodeError(
                            "Varint exceeds ten bytes"
                        )

        elif wire_type == 2:

            if offset < n and data[offset] < 128:
                length = data[offset]
                offset += 1
            else:
                length, offset = decode_varint(
                    data, offset
                )

            end = offset + length

            if end > n:
                raise DecodeError("Truncated field")

            value = data[offset:end]
            offset = end

        elif wire_type == 1:

            end = offset + 8

            if end > n:
                raise DecodeError("Truncated field")

            value = data[offset:end]
            offset = end

        elif wire_type == 5:

            end = offset + 4

            if end > n:
                raise DecodeError("Truncated field")

            value = data[offset:end]
            offset = end

        else:
            raise DecodeError(
                f"Unsupported wire type: {wire_type}"
            )

        count += 1
        entry = (wire_type, value)
        if number not in by_number:
            by_number[number] = entry
        else:
            existing = by_number[number]
            if type(existing) is tuple:
                by_number[number] = [existing, entry]
            else:
                existing.append(entry)

    return ParsedMessage(by_number, count)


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

    if isinstance(data, ParsedMessage):
        return data.get(number, wire_type)

    return parse_message(data).get(number, wire_type)


def repeated_fields(data, number, wire_type):

    if isinstance(data, ParsedMessage):
        return data.repeated(number, wire_type)

    return parse_message(data).repeated(
        number, wire_type
    )
