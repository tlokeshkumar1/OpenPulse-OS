import unittest
import json
import struct

from datetime import datetime, timezone
from dataclasses import (
    FrozenInstanceError,
    dataclass,
    fields
)

from openpulse.decoders.common import decode_series
from openpulse.exceptions import DecodeError
from openpulse.models import (
    SemanticStatus,
    SampleSeries,
    TimedSample,
    DeviceInfo,
    BatteryInfo,
    DailyActivity,
    HeartRateData,
    BloodOxygenData,
    StressData,
    StandingData,
    ActivityDurationData
)

from openpulse.protocol.identifiers import (
    decode_identifier
)

from openpulse.protocol.protobuf import (
    message_field,
    varint_field
)


def identifier(fitness_type):

    time = bytes.fromhex(
        "08 ea 0f 10 0c 18 0d "
        "20 00 28 00 30 00"
    )

    raw = (
        message_field(1, time)
        + varint_field(2, fitness_type)
    )

    return decode_identifier(raw)


def series(values=(0, 11, 0)):

    return SampleSeries(
        values=values,
        frequency_raw=60,
        raw=bytes(values)
    )


def timed_sample(value=97):

    return TimedSample(
        timestamp=datetime(
            2026, 12, 13, 8, 11, 25,
            tzinfo=timezone.utc
        ),
        value_raw=value,
        raw=bytes([value])
    )


class ModelTests(unittest.TestCase):

    def test_battery_model(self):

        battery = BatteryInfo(
            14, 2, "Not charging"
        )

        self.assertEqual(battery.percentage, 14)
        self.assertEqual(battery.charge_state_raw, 2)

        self.assertFalse(
            battery.charge_state_verified
        )

    def test_invalid_battery(self):

        for value in (-1, 101, True):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):
                    BatteryInfo(value, 2)

    def test_invalid_charge_state(self):

        with self.assertRaises(ValueError):
            BatteryInfo(14, -1)

    def test_device_model(self):

        device = DeviceInfo(
            firmware_version="1.3.3",
            equipment_id="30006",
            mac_address="00:00:00:00:00:00",
            serial_number="10005",
            battery=BatteryInfo(14, 2)
        )

        self.assertEqual(
            device.firmware_version, "1.3.3"
        )

        self.assertEqual(device.protocol, "Apricot")

    def test_immutable_model(self):

        battery = BatteryInfo(14, 2)

        with self.assertRaises(FrozenInstanceError):
            battery.percentage = 50

    def test_sample_count(self):

        self.assertEqual(series().sample_count, 3)

    def test_nonzero_count(self):

        self.assertEqual(
            series().nonzero_sample_count, 1
        )

    def test_zero_count(self):

        self.assertEqual(
            series().zero_sample_count, 2
        )

    def test_raw_total(self):

        self.assertEqual(series().raw_total, 11)

    def test_nonzero_statistics(self):

        samples = series((0, 60, 80, 100))

        self.assertEqual(samples.nonzero_minimum, 60)
        self.assertEqual(samples.nonzero_maximum, 100)
        self.assertEqual(samples.nonzero_average, 80)

    def test_zero_samples_no_statistics(self):

        samples = series((0,) * 24)

        self.assertIsNone(samples.nonzero_minimum)
        self.assertIsNone(samples.nonzero_maximum)
        self.assertIsNone(samples.nonzero_average)

    def test_negative_sample_rejected(self):

        with self.assertRaises(ValueError):

            SampleSeries(
                (-1,), 60, b""
            )

    def test_invalid_frequency(self):

        with self.assertRaises(ValueError):

            SampleSeries(
                (0,), 0, b"\x00"
            )

    def test_mutable_samples_rejected(self):

        with self.assertRaises(TypeError):

            SampleSeries(
                [1, 2], 60, b"\x01\x02"
            )

    def test_unknown_unit_preserved(self):

        self.assertIsNone(series().unit)

        self.assertEqual(
            series().semantic_status,
            SemanticStatus.RAW
        )

    def test_daily_activity(self):

        record = DailyActivity(
            identifier=identifier(0),
            raw_payload=b"",
            steps=series((0, 11)),
            distance=series((0, 8)),
            calories=series((0, 0))
        )

        self.assertEqual(record.total_steps, 11)
        self.assertEqual(record.distance_raw, 8)
        self.assertEqual(record.calories_raw, 0)

        self.assertIsNone(record.distance.unit)

    def test_wrong_fitness_category(self):

        with self.assertRaises(ValueError):

            HeartRateData(
                identifier=identifier(0),
                raw_payload=b"",
                series=series()
            )

    def test_heart_rate_empty(self):

        record = HeartRateData(
            identifier=identifier(2),
            raw_payload=b"",
            series=series((0,) * 288)
        )

        self.assertFalse(record.has_nonzero_samples)

        self.assertEqual(
            record.series.sample_count, 288
        )

        self.assertIsNone(
            record.series.nonzero_average
        )

    def test_heart_rate_nonzero(self):

        record = HeartRateData(
            identifier=identifier(2),
            raw_payload=b"",
            series=series((0, 72, 75))
        )

        self.assertTrue(record.has_nonzero_samples)

    def test_blood_oxygen(self):

        record = BloodOxygenData(
            identifier=identifier(5),
            raw_payload=b"",
            samples=(timed_sample(97),)
        )

        self.assertEqual(record.sample_count, 1)

        self.assertEqual(
            record.samples[0].value_raw, 97
        )

    def test_stress(self):

        record = StressData(
            identifier=identifier(7),
            raw_payload=b"",
            samples=(timed_sample(26),)
        )

        self.assertEqual(
            record.samples[0].value_raw, 26
        )

    def test_standing(self):

        record = StandingData(
            identifier=identifier(11),
            raw_payload=b"",
            series=series((0,) * 24)
        )

        self.assertEqual(
            record.series.sample_count, 24
        )

    def test_activity_duration(self):

        record = ActivityDurationData(
            identifier=identifier(12),
            raw_payload=b"",
            series=series((0,) * 24)
        )

        self.assertEqual(
            record.series.raw_total, 0
        )

        self.assertIsNone(record.series.unit)

    def test_timestamp_timezone_required(self):

        with self.assertRaises(ValueError):

            TimedSample(
                datetime(2026, 12, 13),
                97,
                b"\x61"
            )

    def test_timed_sample_json(self):

        data = timed_sample().to_dict()

        self.assertEqual(
            data["timestamp"],
            "2026-12-13T08:11:25+00:00"
        )

        self.assertEqual(data["raw"], "61")
        self.assertEqual(data["semantic_status"], "raw")

        json.dumps(data)

    def test_nested_model_json(self):

        record = BloodOxygenData(
            identifier=identifier(5),
            raw_payload=b"\x08\x71",
            samples=(timed_sample(),)
        )

        data = record.to_dict()

        self.assertEqual(
            data["identifier"]["fitness_type"], 5
        )

        self.assertEqual(
            data["samples"][0]["value_raw"], 97
        )

        self.assertEqual(
            data["raw_payload"], "08 71"
        )

        json.dumps(data)

    def test_invalid_timed_sample(self):

        with self.assertRaises(ValueError):

            timed_sample(-1)

    def test_invalid_sample_interval(self):

        with self.assertRaises(ValueError):

            SampleSeries(
                values=(0,),
                frequency_raw=60,
                raw=b"\x00",
                sample_interval_minutes_candidate=0
            )

    def test_empty_sample_series_statistics(self):

        samples = SampleSeries(
            values=(),
            frequency_raw=60,
            raw=b""
        )

        self.assertEqual(samples.sample_count, 0)
        self.assertEqual(samples.nonzero_sample_count, 0)
        self.assertEqual(samples.zero_sample_count, 0)
        self.assertEqual(samples.raw_total, 0)
        self.assertEqual(samples.nonzero_values, ())
        self.assertIsNone(samples.nonzero_minimum)
        self.assertIsNone(samples.nonzero_maximum)
        self.assertIsNone(samples.nonzero_average)

    def test_all_zero_sample_series_statistics(self):

        samples = series((0, 0, 0, 0))

        self.assertEqual(samples.sample_count, 4)
        self.assertEqual(samples.nonzero_sample_count, 0)
        self.assertEqual(samples.zero_sample_count, 4)
        self.assertEqual(samples.raw_total, 0)
        self.assertEqual(samples.nonzero_values, ())
        self.assertIs(
            samples.nonzero_values,
            samples.nonzero_values
        )
        self.assertIsNone(samples.nonzero_minimum)
        self.assertIsNone(samples.nonzero_maximum)
        self.assertIsNone(samples.nonzero_average)

    def test_nonzero_values_cached_identity(self):

        mixed = series((0, 60, 0, 80, 100))

        first = mixed.nonzero_values
        second = mixed.nonzero_values

        self.assertEqual(first, (60, 80, 100))
        self.assertIs(first, second)

        all_nonzero = series((10, 20, 30))

        self.assertEqual(
            all_nonzero.nonzero_values, (10, 20, 30)
        )
        self.assertIs(
            all_nonzero.nonzero_values,
            all_nonzero.nonzero_values
        )

    def test_sample_series_immutability_and_fields(self):

        samples = series((0, 11, 22))
        same = series((0, 11, 22))

        self.assertEqual(
            tuple(field.name for field in fields(samples)),
            (
                "values",
                "frequency_raw",
                "raw",
                "unit",
                "sample_interval_minutes_candidate",
                "semantic_status",
            )
        )
        self.assertEqual(samples, same)
        self.assertEqual(hash(samples), hash(same))

        with self.assertRaises(FrozenInstanceError):
            samples.values = (1,)

        for attr in (
            "sample_count",
            "nonzero_sample_count",
            "zero_sample_count",
            "raw_total",
            "nonzero_values",
            "nonzero_minimum",
            "nonzero_maximum",
            "nonzero_average",
        ):
            with self.subTest(attr=attr):
                with self.assertRaises(
                    (FrozenInstanceError, AttributeError)
                ):
                    setattr(samples, attr, 0)

    def test_daily_activity_to_dict_equivalence(self):

        steps = SampleSeries(
            values=(0, 11, 25),
            frequency_raw=60,
            raw=struct.pack(">3H", 0, 11, 25),
            unit="steps",
            sample_interval_minutes_candidate=60,
            semantic_status=SemanticStatus.SOURCE_VERIFIED
        )
        distance = SampleSeries(
            values=(0, 8, 16),
            frequency_raw=60,
            raw=struct.pack(">3H", 0, 8, 16),
            sample_interval_minutes_candidate=60
        )
        calories = SampleSeries(
            values=(0, 0, 0),
            frequency_raw=60,
            raw=struct.pack(">3H", 0, 0, 0),
            sample_interval_minutes_candidate=60
        )

        record = DailyActivity(
            identifier=identifier(0),
            raw_payload=b"\x08\x71",
            steps=steps,
            distance=distance,
            calories=calories
        )

        data = record.to_dict()

        self.assertEqual(
            data["steps"],
            {
                "values": [0, 11, 25],
                "frequency_raw": 60,
                "raw": "00 00 00 0b 00 19",
                "unit": "steps",
                "sample_interval_minutes_candidate": 60,
                "semantic_status": "source_verified",
            }
        )
        self.assertEqual(
            data["distance"]["values"], [0, 8, 16]
        )
        self.assertIsNone(data["distance"]["unit"])
        self.assertEqual(
            data["distance"]["semantic_status"], "raw"
        )
        self.assertEqual(
            data["calories"]["values"], [0, 0, 0]
        )
        self.assertEqual(data["raw_payload"], "08 71")
        self.assertEqual(
            data["identifier"]["fitness_type"], 0
        )

        # Mutating returned list does not affect the model
        data["steps"]["values"].append(999)
        self.assertEqual(record.steps.values, (0, 11, 25))
        self.assertEqual(
            record.to_dict()["steps"]["values"],
            [0, 11, 25]
        )

        json.dumps(data)

    def test_sample_series_subclass_to_dict(self):

        @dataclass(frozen=True)
        class ExtendedSeries(SampleSeries):
            source: str = "custom"

        sub = ExtendedSeries(
            values=(1, 2),
            frequency_raw=60,
            raw=b"\x01\x02",
            source="ble"
        )

        data = sub.to_dict()

        self.assertEqual(data["values"], [1, 2])
        self.assertEqual(data["source"], "ble")
        self.assertEqual(data["semantic_status"], "raw")

    def test_decode_series_uint16_unpacking(self):

        expected = (0, 1, 256, 65535, 11)
        raw = struct.pack(f">{len(expected)}H", *expected)
        message = (
            varint_field(2, 60)
            + message_field(3, raw)
        )

        decoded = decode_series(
            message,
            2,
            3,
            width=2,
            unit="steps",
            semantic_status=SemanticStatus.SOURCE_VERIFIED
        )

        self.assertEqual(decoded.values, expected)
        self.assertEqual(decoded.raw, raw)
        self.assertEqual(decoded.sample_count, 5)
        self.assertEqual(decoded.nonzero_sample_count, 4)
        self.assertEqual(decoded.nonzero_minimum, 1)
        self.assertEqual(decoded.nonzero_maximum, 65535)
        self.assertEqual(decoded.raw_total, sum(expected))

    def test_decode_series_uint16_empty_and_odd(self):

        empty_msg = (
            varint_field(2, 60)
            + message_field(3, b"")
        )
        decoded = decode_series(
            empty_msg, 2, 3, width=2
        )

        self.assertEqual(decoded.values, ())
        self.assertEqual(decoded.sample_count, 0)
        self.assertIsNone(decoded.nonzero_average)

        odd_msg = (
            varint_field(2, 60)
            + message_field(3, b"\x00\x01\x02")
        )
        with self.assertRaises(DecodeError):
            decode_series(odd_msg, 2, 3, width=2)


if __name__ == "__main__":
    unittest.main()
