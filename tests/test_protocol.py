import json
import unittest

from pathlib import Path

from openpulse.constants import Command

from openpulse.exceptions import (
    DecodeError,
    ProtocolError,
    UnsupportedCommandError,
    IdentifierMismatchError
)

from openpulse.protocol.protobuf import (
    encode_varint,
    decode_varint,
    varint_field,
    message_field,
    parse_fields,
    get_field
)

from openpulse.protocol.identifiers import (
    decode_identifier,
    decode_identifier_list,
    unique_identifiers,
    FitnessIdentifier
)

from openpulse.decoders import decode_response

from openpulse.protocol.commands import (
    build_request,
    validate_request,
    validate_response
)

FIXTURES = Path(__file__).parent / "fixtures"

IDENTIFIER = bytes.fromhex(
    "0a 0d 08 ea 0f 10 0c 18 0d "
    "20 00 28 00 30 00 10 00"
)


def load_report(name):

    return json.loads(
        (FIXTURES / name).read_text(
            encoding="utf-8-sig"
        )
    )


def load_payload(name):

    report = load_report(name)

    if not report["response_complete"]:
        raise AssertionError(
            f"Incomplete fixture: {name}"
        )

    return bytes.fromhex(
        report["response_payload_hex"]
    )


class ProtocolTests(unittest.TestCase):

    def test_varint_roundtrip(self):

        for value in [
            0, 1, 32, 113, 127, 128,
            255, 16384, 1797149485,
            (1 << 64) - 1
        ]:

            with self.subTest(value=value):

                encoded = encode_varint(value)

                self.assertEqual(
                    decode_varint(encoded),
                    (value, len(encoded))
                )

    def test_negative_varint(self):

        with self.assertRaises(ValueError):
            encode_varint(-1)

    def test_truncated_varint(self):

        with self.assertRaises(DecodeError):
            decode_varint(b"\x80")

    def test_overflow_varint(self):

        with self.assertRaises(DecodeError):
            decode_varint(b"\xff" * 10)

    def test_invalid_field_zero(self):

        with self.assertRaises(DecodeError):
            parse_fields(b"\x00")

    def test_invalid_wire_type(self):

        with self.assertRaises(DecodeError):
            parse_fields(b"\x0f")

    def test_truncated_message(self):

        with self.assertRaises(DecodeError):
            parse_fields(b"\x0a\x05\x01")

    def test_truncated_fixed32(self):

        with self.assertRaises(DecodeError):
            parse_fields(b"\x0d\x01")

    def test_truncated_fixed64(self):

        with self.assertRaises(DecodeError):
            parse_fields(b"\x09\x01")

    def test_message_limit(self):

        with self.assertRaises(DecodeError):
            parse_fields(b"\x00" * 65537)

    def test_duplicate_field(self):

        with self.assertRaises(DecodeError):
            get_field(b"\x08\x20\x08\x21", 1, 0)

    def test_wrong_wire_type(self):

        with self.assertRaises(DecodeError):
            get_field(b"\x0a\x00", 1, 0)

    def test_nested_message(self):

        raw = message_field(
            9, varint_field(1, 113)
        )

        self.assertEqual(
            get_field(get_field(raw, 9, 2), 1, 0),
            113
        )

    def test_device_request(self):

        self.assertEqual(
            build_request(Command.DEVICE_INFO).hex(),
            "0820"
        )

    def test_battery_request(self):

        self.assertEqual(
            build_request(Command.BATTERY_INFO).hex(),
            "0821"
        )

    def test_identifier_request(self):

        self.assertEqual(
            build_request(
                Command.FITNESS_IDENTIFIERS
            ).hex(),
            "0870"
        )

    def test_confirmation_rejected(self):

        with self.assertRaises(
            UnsupportedCommandError
        ):
            build_request(115)

    def test_unknown_command_rejected(self):

        with self.assertRaises(
            UnsupportedCommandError
        ):
            build_request(999)

    def test_fitness_identifier_required(self):

        with self.assertRaises(ProtocolError):
            build_request(113)

    def test_unexpected_identifier(self):

        with self.assertRaises(ProtocolError):
            build_request(
                32, decode_identifier(IDENTIFIER)
            )

    def test_identifier_decoding(self):

        record = decode_identifier(IDENTIFIER)

        self.assertEqual(record.fitness_type, 0)

        self.assertEqual(
            record.timestamp.isoformat(),
            "2026-12-13T00:00:00"
        )

        self.assertEqual(record.raw, IDENTIFIER)

    def test_identifier_timestamp_overflow_raises_decode_error(self):

        base = [2026, 12, 13, 0, 0, 0]

        for overflow_value in (1 << 31, (1 << 64) - 1):
            for index in range(len(base)):
                fields = list(base)
                fields[index] = overflow_value

                time_msg = b"".join(
                    varint_field(field_number, value)
                    for field_number, value in enumerate(fields, start=1)
                )
                raw_id = (
                    message_field(1, time_msg)
                    + varint_field(2, 0)
                )

                with self.subTest(
                    field=index + 1,
                    value=overflow_value
                ):
                    with self.assertRaises(DecodeError):
                        decode_identifier(raw_id)

    def test_identifier_overflow_in_list_response_and_request(self):

        time_msg = (
            varint_field(1, 1 << 31)
            + varint_field(2, 1)
            + varint_field(3, 1)
            + varint_field(4, 0)
            + varint_field(5, 0)
            + varint_field(6, 0)
        )
        raw_id = (
            message_field(1, time_msg)
            + varint_field(2, 0)
        )

        response_112 = (
            varint_field(1, 112)
            + message_field(
                9,
                message_field(
                    2,
                    message_field(1, raw_id)
                )
            )
        )

        with self.assertRaises(DecodeError):
            decode_identifier_list(response_112)

        with self.assertRaises(DecodeError):
            decode_response(response_112, 112)

        request_113 = (
            varint_field(1, 113)
            + message_field(
                9,
                message_field(1, raw_id)
            )
        )

        with self.assertRaises(DecodeError):
            validate_request(request_113)

    def test_identifier_metadata_mismatch(self):

        record = decode_identifier(IDENTIFIER)

        altered = FitnessIdentifier(
            7, record.timestamp, record.raw
        )

        with self.assertRaises(
            IdentifierMismatchError
        ):
            build_request(113, altered)

    def test_activity_request_exact_bytes(self):

        request = build_request(
            113, decode_identifier(IDENTIFIER)
        )

        expected = bytes.fromhex(
            "08 71 4a 13 0a 11 "
            "0a 0d 08 ea 0f 10 0c 18 0d "
            "20 00 28 00 30 00 10 00"
        )

        self.assertEqual(request, expected)

    def test_request_validation(self):

        for command in [32, 33, 112]:

            self.assertEqual(
                validate_request(
                    build_request(command)
                ),
                command
            )

    def test_fitness_request_validation(self):

        request = build_request(
            113, decode_identifier(IDENTIFIER)
        )

        self.assertEqual(
            validate_request(request), 113
        )

    def test_extra_request_fields_rejected(self):

        request = build_request(32)

        with self.assertRaises(ProtocolError):
            validate_request(
                request + varint_field(2, 1)
            )

    def test_extra_identifier_field_rejected(self):

        base = decode_identifier(IDENTIFIER)
        smuggled_id = IDENTIFIER + message_field(
            99, b"SMUGGLED_MARKER"
        )
        altered = FitnessIdentifier(
            base.fitness_type,
            base.timestamp,
            smuggled_id
        )
        payload = (
            varint_field(1, 113)
            + message_field(
                9, message_field(1, smuggled_id)
            )
        )

        with self.assertRaises(DecodeError):
            decode_identifier(smuggled_id)

        with self.assertRaises(DecodeError):
            build_request(113, altered)

        with self.assertRaises(ProtocolError):
            validate_request(payload)

    def test_extra_time_message_field_rejected(self):

        base = decode_identifier(IDENTIFIER)
        time_message = get_field(IDENTIFIER, 1, 2)
        smuggled_time = time_message + varint_field(7, 1)
        smuggled_id = (
            message_field(1, smuggled_time)
            + varint_field(2, base.fitness_type)
        )
        altered = FitnessIdentifier(
            base.fitness_type,
            base.timestamp,
            smuggled_id
        )
        payload = (
            varint_field(1, 113)
            + message_field(
                9, message_field(1, smuggled_id)
            )
        )

        with self.assertRaises(DecodeError):
            decode_identifier(smuggled_id)

        with self.assertRaises(DecodeError):
            build_request(113, altered)

        with self.assertRaises(ProtocolError):
            validate_request(payload)

    def test_non_canonical_identifier_ordering_rejected(self):

        base = decode_identifier(IDENTIFIER)
        time_message = get_field(IDENTIFIER, 1, 2)
        reordered_id = (
            varint_field(2, base.fitness_type)
            + message_field(1, time_message)
        )
        altered = FitnessIdentifier(
            base.fitness_type,
            base.timestamp,
            reordered_id
        )
        payload = (
            varint_field(1, 113)
            + message_field(
                9, message_field(1, reordered_id)
            )
        )

        with self.assertRaises(DecodeError):
            decode_identifier(reordered_id)

        with self.assertRaises(DecodeError):
            build_request(113, altered)

        with self.assertRaises(ProtocolError):
            validate_request(payload)

    def test_non_canonical_time_field_ordering_rejected(self):

        base = decode_identifier(IDENTIFIER)
        reordered_time = (
            varint_field(2, base.timestamp.month)
            + varint_field(1, base.timestamp.year)
            + varint_field(3, base.timestamp.day)
            + varint_field(4, base.timestamp.hour)
            + varint_field(5, base.timestamp.minute)
            + varint_field(6, base.timestamp.second)
        )
        reordered_id = (
            message_field(1, reordered_time)
            + varint_field(2, base.fitness_type)
        )
        payload = (
            varint_field(1, 113)
            + message_field(
                9, message_field(1, reordered_id)
            )
        )

        with self.assertRaises(DecodeError):
            decode_identifier(reordered_id)

        with self.assertRaises(ProtocolError):
            validate_request(payload)

    def test_non_canonical_varint_in_identifier_rejected(self):

        base = decode_identifier(IDENTIFIER)
        time_message = get_field(IDENTIFIER, 1, 2)
        # Overlong varint for fitness_type=0 (0x80 0x00 instead of 0x00)
        non_canonical_id = (
            message_field(1, time_message)
            + b"\x10\x80\x00"
        )
        altered = FitnessIdentifier(
            base.fitness_type,
            base.timestamp,
            non_canonical_id
        )
        payload = (
            varint_field(1, 113)
            + message_field(
                9, message_field(1, non_canonical_id)
            )
        )

        with self.assertRaises(DecodeError):
            decode_identifier(non_canonical_id)

        with self.assertRaises(DecodeError):
            build_request(113, altered)

        with self.assertRaises(ProtocolError):
            validate_request(payload)

    def test_response_command_mismatch(self):

        with self.assertRaises(DecodeError):
            validate_response(
                bytes.fromhex("0821"), 32
            )

    def test_device_capture(self):

        payload = load_payload(
            "device_info_capture.json"
        )

        self.assertEqual(
            validate_response(payload, 32), 32
        )

    def test_battery_capture(self):

        payload = load_payload(
            "apricot_battery_report.json"
        )

        self.assertEqual(
            validate_response(payload, 33), 33
        )

    def test_fitness_identifier_capture(self):

        payload = load_payload(
            "apricot_fitness_ids_report.json"
        )

        records = decode_identifier_list(payload)

        self.assertGreater(len(records), 0)

        expected = load_report(
            "openpulse_fitness_ids.json"
        )

        self.assertEqual(
            len(records),
            expected["total_identifiers"]
        )

        self.assertEqual(
            len(unique_identifiers(records)),
            expected["unique_identifiers"]
        )

        for record in records:

            self.assertEqual(
                decode_identifier(record.raw),
                record
            )

    def test_all_fitness_captures(self):

        cases = [
            ("activity", 0, 4),
            ("heart_rate", 2, 6),
            ("blood_oxygen", 5, 9),
            ("pressure", 7, 11),
            ("standing", 11, 14),
            ("activity_duration", 12, 15)
        ]

        for name, fitness_type, field in cases:

            with self.subTest(category=name):

                payload = load_payload(
                    f"apricot_{name}_report.json"
                )

                validate_response(payload, 113)

                fitness = get_field(
                    payload, 9, 2
                )

                measurement = get_field(
                    fitness, field, 2
                )

                raw = get_field(
                    measurement, 1, 2
                )

                record = decode_identifier(raw)

                self.assertEqual(
                    record.fitness_type,
                    fitness_type
                )

                request = build_request(
                    113, record
                )

                self.assertEqual(
                    validate_request(request),
                    113
                )


if __name__ == "__main__":
    unittest.main()
