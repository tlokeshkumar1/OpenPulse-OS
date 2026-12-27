"""Single-pass Protobuf parsing and regression tests."""

import sys
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from openpulse.constants import Command
from openpulse.decoders import (
    FITNESS_DECODERS,
    decode_activity_duration,
    decode_battery,
    decode_blood_oxygen,
    decode_daily_activity,
    decode_device_info,
    decode_fitness_record,
    decode_heart_rate,
    decode_response,
    decode_standing,
    decode_stress,
)
from openpulse.decoders.battery import decode_battery_message
from openpulse.decoders.common import (
    decode_series,
    decode_timed_samples,
    fitness_message,
)
from openpulse.decoders.device import decode_text
from openpulse.exceptions import (
    DecodeError,
    IdentifierMismatchError,
    ProtocolError,
    UnsupportedCommandError,
    UnsupportedFitnessTypeError,
)
from openpulse.models import SemanticStatus
from openpulse.protocol import protobuf as pb
from openpulse.protocol.commands import (
    build_request,
    validate_request,
    validate_response,
)
from openpulse.protocol.identifiers import (
    FitnessIdentifier,
    decode_identifier,
    decode_identifier_list,
)
from openpulse.protocol.protobuf import (
    MAX_FIELDS,
    MAX_MESSAGE_BYTES,
    MAX_UINT64,
    ParsedMessage,
    encode_key,
    encode_varint,
    get_field,
    message_field,
    parse_fields,
    parse_message,
    repeated_fields,
    varint_field,
)


def make_identifier_raw(fitness_type: int, ts: datetime) -> bytes:
    time_msg = (
        varint_field(1, ts.year)
        + varint_field(2, ts.month)
        + varint_field(3, ts.day)
        + varint_field(4, ts.hour)
        + varint_field(5, ts.minute)
        + varint_field(6, ts.second)
    )
    return message_field(1, time_msg) + varint_field(2, fitness_type)


def make_identifier_list_payload(count: int) -> bytes:
    base = datetime(2026, 12, 1, 0, 0, 0)
    entries = b"".join(
        message_field(
            1,
            make_identifier_raw(i % 6, base + timedelta(hours=i)),
        )
        for i in range(count)
    )
    return varint_field(1, 112) + message_field(9, message_field(2, entries))


def make_daily_activity_payload():
    raw_id = make_identifier_raw(0, datetime(2026, 12, 13, 0, 0, 0))
    ident = decode_identifier(raw_id)
    samples = b"\x00\x05" * 24
    msg = (
        message_field(1, raw_id)
        + varint_field(2, 60)
        + message_field(3, samples)
        + varint_field(4, 60)
        + message_field(5, samples)
        + varint_field(6, 60)
        + message_field(7, samples)
    )
    payload = varint_field(1, 113) + message_field(9, message_field(4, msg))
    return payload, ident, msg


def make_series_record_payload(fitness_type: int, field_number: int):
    raw_id = make_identifier_raw(fitness_type, datetime(2026, 12, 13, 0, 0, 0))
    ident = decode_identifier(raw_id)
    msg = (
        message_field(1, raw_id)
        + varint_field(2, 5)
        + message_field(3, bytes([70, 72, 75, 0]))
    )
    payload = varint_field(1, 113) + message_field(
        9, message_field(field_number, msg)
    )
    return payload, ident, msg


def make_timed_record_payload(
    fitness_type: int, field_number: int, sample_count: int
):
    raw_id = make_identifier_raw(fitness_type, datetime(2026, 12, 13, 0, 0, 0))
    ident = decode_identifier(raw_id)
    base_ts = 1797149485
    items = b"".join(
        message_field(
            1,
            varint_field(1, base_ts + i * 60) + varint_field(2, 95 + (i % 5)),
        )
        for i in range(sample_count)
    )
    msg = message_field(1, raw_id) + message_field(2, items)
    payload = varint_field(1, 113) + message_field(
        9, message_field(field_number, msg)
    )
    return payload, ident, msg


def make_device_info_payload() -> bytes:
    battery_msg = varint_field(1, 88) + varint_field(2, 2)
    info_msg = (
        message_field(1, b"1.3.3")
        + message_field(2, b"30006")
        + message_field(3, b"aa:bb:cc:dd:ee:ff")
        + message_field(4, b"10005")
        + message_field(5, battery_msg)
    )
    return varint_field(1, 32) + message_field(4, message_field(1, info_msg))


def make_battery_payload() -> bytes:
    battery_msg = varint_field(1, 42) + varint_field(2, 2)
    return varint_field(1, 33) + message_field(4, message_field(2, battery_msg))


@contextmanager
def count_wire_parses():
    """Count every parse_fields() and parse_message() call across openpulse."""
    orig_parse_fields = pb.parse_fields
    orig_parse_message = pb.parse_message
    counts = {"parse_fields": 0, "parse_message": 0}

    def wrapped_parse_fields(data):
        counts["parse_fields"] += 1
        return orig_parse_fields(data)

    def wrapped_parse_message(data):
        counts["parse_message"] += 1
        return orig_parse_message(data)

    pb.parse_fields = wrapped_parse_fields
    pb.parse_message = wrapped_parse_message

    patched = []
    for name, mod in list(sys.modules.items()):
        if not name.startswith("openpulse.") or mod is pb or mod is None:
            continue
        if getattr(mod, "parse_fields", None) is orig_parse_fields:
            setattr(mod, "parse_fields", wrapped_parse_fields)
            patched.append((mod, "parse_fields", orig_parse_fields))
        if getattr(mod, "parse_message", None) is orig_parse_message:
            setattr(mod, "parse_message", wrapped_parse_message)
            patched.append((mod, "parse_message", orig_parse_message))

    try:
        yield counts
    finally:
        pb.parse_fields = orig_parse_fields
        pb.parse_message = orig_parse_message
        for mod, attr, orig in patched:
            setattr(mod, attr, orig)


class ParseMessageContractTests(unittest.TestCase):

    def test_valid_wire_types_and_repeated_order(self):
        raw = (
            varint_field(1, MAX_UINT64)
            + encode_key(2, 1) + b"\x01\x02\x03\x04\x05\x06\x07\x08"
            + message_field(3, b"hello")
            + encode_key(4, 5) + b"\x0a\x0b\x0c\x0d"
            + varint_field(5, 10)
            + varint_field(5, 20)
            + varint_field(5, 30)
        )
        parsed = parse_message(raw)
        self.assertIsInstance(parsed, ParsedMessage)
        self.assertEqual(len(parsed), 7)
        self.assertEqual(parsed.get(1, 0), MAX_UINT64)
        self.assertEqual(parsed.get(2, 1), b"\x01\x02\x03\x04\x05\x06\x07\x08")
        self.assertEqual(parsed.get(3, 2), b"hello")
        self.assertEqual(parsed.get(4, 5), b"\x0a\x0b\x0c\x0d")
        self.assertEqual(parsed.repeated(5, 0), [10, 20, 30])
        self.assertEqual(parsed.repeated(99, 0), [])

    def test_empty_message(self):
        parsed = parse_message(b"")
        self.assertEqual(len(parsed), 0)
        self.assertEqual(parsed.repeated(1, 0), [])
        with self.assertRaises(DecodeError):
            parsed.get(1, 0)

    def test_invalid_inputs_match_parse_fields(self):
        for bad in (None, "abc", bytearray(b"\x08\x01"), 123):
            with self.subTest(bad=bad):
                with self.assertRaises(TypeError):
                    parse_message(bad)

        invalid_buffers = [
            b"\x00",  # field number 0
            b"\x0f",  # unsupported wire type 7
            b"\x0b",  # unsupported wire type 3
            b"\x0c",  # unsupported wire type 4
            b"\x0e",  # unsupported wire type 6
            b"\x08",  # varint missing value
            b"\x08\x80",  # truncated varint
            b"\x08" + b"\xff" * 10,  # varint overflow
            b"\x0a\x05\x01",  # truncated length-delimited
            b"\x0d\x01",  # truncated fixed32
            b"\x09\x01",  # truncated fixed64
            b"\x00" * (MAX_MESSAGE_BYTES + 1),  # message size limit
            varint_field(1, 1) * (MAX_FIELDS + 1),  # field count limit
        ]
        for buf in invalid_buffers:
            with self.subTest(buf_len=len(buf), prefix=buf[:12]):
                with self.assertRaises(DecodeError):
                    parse_message(buf)

    def test_duplicate_and_wire_type_errors(self):
        parsed_dup = parse_message(b"\x08\x20\x08\x21")
        with self.assertRaises(DecodeError):
            parsed_dup.get(1, 0)
        self.assertEqual(parsed_dup.repeated(1, 0), [32, 33])

        parsed_wrong = parse_message(b"\x0a\x00")
        with self.assertRaises(DecodeError):
            parsed_wrong.get(1, 0)
        with self.assertRaises(DecodeError):
            parsed_wrong.repeated(1, 0)

        parsed_mixed = parse_message(b"\x08\x01\x0a\x00")
        with self.assertRaises(DecodeError):
            parsed_mixed.repeated(1, 0)

    def test_public_helpers_backward_compatible(self):
        raw = message_field(9, varint_field(1, 113))
        self.assertEqual(len(parse_fields(raw)), 1)
        self.assertEqual(get_field(get_field(raw, 9, 2), 1, 0), 113)
        self.assertEqual(repeated_fields(b"\x08\x01\x08\x02", 1, 0), [1, 2])


class SinglePassRegressionTests(unittest.TestCase):

    def test_decode_identifier_list_single_pass(self):
        payload = make_identifier_list_payload(180)
        with count_wire_parses() as counts:
            records = decode_identifier_list(payload)

        self.assertEqual(len(records), 180)
        self.assertEqual(counts["parse_fields"], 0)
        # 1 (outer) + 1 (fitness) + 1 (list) + 180 * (1 ident + 1 time) = 363
        self.assertEqual(counts["parse_message"], 363)

        with count_wire_parses() as counts_resp:
            records_resp = decode_response(payload, 112)

        self.assertEqual(records_resp, records)
        self.assertEqual(counts_resp["parse_fields"], 0)
        self.assertEqual(counts_resp["parse_message"], 363)

    def test_decode_daily_activity_single_pass(self):
        payload, ident, msg = make_daily_activity_payload()
        with count_wire_parses() as counts:
            result = decode_response(payload, 113, ident)

        self.assertEqual(result.identifier, ident)
        self.assertEqual(result.total_steps, 120)
        self.assertEqual(counts["parse_fields"], 0)
        # 1 (outer) + 1 (fitness) + 1 (activity) + 1 (ident) + 1 (time) = 5
        self.assertEqual(counts["parse_message"], 5)

        # Direct entry points remain compatible with raw bytes
        direct = decode_daily_activity(payload, ident)
        self.assertEqual(direct, result)
        fm_ident, fm_bytes = fitness_message(payload, 4, 0, ident)
        self.assertEqual(fm_ident, ident)
        self.assertEqual(fm_bytes, msg)
        self.assertEqual(decode_series(msg, 2, 3, width=2).values, result.steps.values)

    def test_decode_blood_oxygen_and_stress_single_pass(self):
        for fitness_type, field_number, direct_fn in (
            (5, 9, decode_blood_oxygen),
            (7, 11, decode_stress),
        ):
            with self.subTest(fitness_type=fitness_type):
                payload, ident, msg = make_timed_record_payload(
                    fitness_type, field_number, 500
                )
                with count_wire_parses() as counts:
                    result = decode_response(payload, 113, ident)

                self.assertEqual(result.sample_count, 500)
                self.assertEqual(result.samples[0].value_raw, 95)
                self.assertEqual(
                    result.samples[0].timestamp,
                    datetime.fromtimestamp(1797149485, tz=timezone.utc),
                )
                self.assertEqual(counts["parse_fields"], 0)
                # 1 outer + 1 fitness + 1 msg + 1 ident + 1 time + 1 list + 500 samples = 506
                self.assertEqual(counts["parse_message"], 506)

                self.assertEqual(direct_fn(payload, ident), result)
                direct_samples = decode_timed_samples(
                    msg,
                    unit="percent" if fitness_type == 5 else None,
                    semantic_status=SemanticStatus.CANDIDATE,
                )
                self.assertEqual(direct_samples, result.samples)

    def test_decode_other_fitness_categories_single_pass(self):
        cases = [
            (2, 6, decode_heart_rate),
            (11, 14, decode_standing),
            (12, 15, decode_activity_duration),
        ]
        for fitness_type, field_number, direct_fn in cases:
            with self.subTest(fitness_type=fitness_type):
                payload, ident, _ = make_series_record_payload(
                    fitness_type, field_number
                )
                with count_wire_parses() as counts:
                    result = decode_response(payload, 113, ident)

                self.assertEqual(result.identifier, ident)
                self.assertEqual(counts["parse_fields"], 0)
                self.assertEqual(counts["parse_message"], 5)
                self.assertEqual(direct_fn(payload, ident), result)

    def test_decode_device_and_battery_single_pass(self):
        dev_payload = make_device_info_payload()
        with count_wire_parses() as counts:
            dev = decode_response(dev_payload, 32)
        self.assertEqual(dev.firmware_version, "1.3.3")
        self.assertEqual(dev.mac_address, "AA:BB:CC:DD:EE:FF")
        self.assertEqual(dev.battery.percentage, 88)
        self.assertEqual(counts["parse_fields"], 0)
        # 1 outer + 1 device + 1 info + 1 battery = 4
        self.assertEqual(counts["parse_message"], 4)
        self.assertEqual(decode_device_info(dev_payload), dev)

        bat_payload = make_battery_payload()
        with count_wire_parses() as counts_bat:
            bat = decode_response(bat_payload, 33)
        self.assertEqual(bat.percentage, 42)
        self.assertEqual(counts_bat["parse_fields"], 0)
        # 1 outer + 1 device + 1 battery = 3
        self.assertEqual(counts_bat["parse_message"], 3)
        self.assertEqual(decode_battery(bat_payload), bat)

        # Raw bytes compatibility for decode_text and decode_battery_message
        self.assertEqual(decode_text(message_field(1, b"ok"), 1), "ok")
        self.assertEqual(
            decode_battery_message(varint_field(1, 50) + varint_field(2, 2)).percentage,
            50,
        )

    def test_validate_request_single_pass(self):
        _, ident, _ = make_daily_activity_payload()
        req = build_request(113, ident)
        self.assertEqual(len(req), 23)

        with count_wire_parses() as counts:
            cmd = validate_request(req)

        self.assertEqual(cmd, Command.FITNESS_RECORD)
        self.assertEqual(counts["parse_fields"], 0)
        # 1 payload + 1 fitness + 1 identifier + 1 time = 4
        self.assertEqual(counts["parse_message"], 4)

        for simple_cmd in (32, 33, 112):
            simple_req = build_request(simple_cmd)
            with count_wire_parses() as simple_counts:
                self.assertEqual(validate_request(simple_req), simple_cmd)
            self.assertEqual(simple_counts["parse_fields"], 0)
            self.assertEqual(simple_counts["parse_message"], 1)

    def test_error_contracts_preserved(self):
        payload, ident, _ = make_daily_activity_payload()
        other_ident = decode_identifier(
            make_identifier_raw(2, datetime(2026, 12, 13, 0, 0, 0))
        )
        unsupported_ident = decode_identifier(
            make_identifier_raw(99, datetime(2026, 12, 13, 0, 0, 0))
        )

        with self.assertRaises(UnsupportedCommandError):
            validate_response(varint_field(1, 115), 115)

        with self.assertRaises(DecodeError):
            validate_response(varint_field(1, 33), 32)

        with self.assertRaises(ProtocolError):
            decode_fitness_record(payload, None)

        with self.assertRaises(UnsupportedFitnessTypeError):
            decode_fitness_record(payload, unsupported_ident)

        with self.assertRaises(IdentifierMismatchError):
            decode_daily_activity(payload, other_ident)

        with self.assertRaises(TypeError):
            decode_daily_activity(payload, "not-an-identifier")

        with self.assertRaises(ProtocolError):
            validate_request(build_request(113, ident) + varint_field(2, 1))

        with self.assertRaises(UnsupportedFitnessTypeError):
            bad_req = varint_field(1, 113) + message_field(
                9, message_field(1, unsupported_ident.raw)
            )
            validate_request(bad_req)

        with self.assertRaises(TypeError):
            FITNESS_DECODERS[99] = decode_battery


if __name__ == "__main__":
    unittest.main()
