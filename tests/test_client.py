import asyncio
import json
import unittest

from pathlib import Path

from openpulse.client import OpenPulseClient

from openpulse.exceptions import (
    ProtocolError,
    IdentifierMismatchError
)

from openpulse.protocol.protobuf import (
    get_field,
    message_field,
    varint_field
)

from openpulse.protocol.identifiers import (
    decode_identifier
)

from openpulse.protocol.commands import (
    validate_request
)


FIXTURES = Path(__file__).parent / "fixtures"


def capture(name):

    report = json.loads(
        (FIXTURES / name)
        .read_text(encoding="utf-8-sig")
    )

    assert report["response_complete"]

    return bytes.fromhex(
        report["response_payload_hex"]
    )


RECORDS = {
    0: "apricot_activity_report.json",
    2: "apricot_heart_rate_report.json",
    5: "apricot_blood_oxygen_report.json",
    7: "apricot_pressure_report.json",
    11: "apricot_standing_report.json",
    12: "apricot_activity_duration_report.json"
}


class FixtureTransport:

    def __init__(self):

        self.connected = False
        self.requests = []
        self.empty_identifiers = False
        self.fail_request = False
        self.active_requests = 0
        self.maximum_concurrency = 0

    async def connect(self):

        self.connected = True

    async def disconnect(self):

        self.connected = False

    async def request(self, payload):

        validate_request(payload)

        if not self.connected:
            raise RuntimeError("Disconnected")

        command = get_field(payload, 1, 0)

        self.requests.append(command)

        self.active_requests += 1

        self.maximum_concurrency = max(
            self.maximum_concurrency,
            self.active_requests
        )

        try:

            await asyncio.sleep(0)

            if self.fail_request:
                raise RuntimeError("Simulated failure")

            if command == 32:

                return capture(
                    "device_info_capture.json"
                )

            if command == 33:

                return capture(
                    "apricot_battery_report.json"
                )

            if command == 112:

                if self.empty_identifiers:

                    return (
                        varint_field(1, 112)
                        + message_field(
                            9, message_field(2, b"")
                        )
                    )

                return capture(
                    "apricot_fitness_ids_report.json"
                )

            if command == 113:

                fitness = get_field(payload, 9, 2)

                identifier = decode_identifier(
                    get_field(fitness, 1, 2)
                )

                return capture(
                    RECORDS[identifier.fitness_type]
                )

            raise AssertionError("Unexpected command")

        finally:

            self.active_requests -= 1


class ClientTests(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):

        self.transport = FixtureTransport()

        self.client = OpenPulseClient(
            transport=self.transport
        )

        await self.client.connect()

    async def asyncTearDown(self):

        await self.client.disconnect()

    async def test_connection(self):

        self.assertTrue(self.client.connected)

    async def test_disconnect(self):

        await self.client.disconnect()

        self.assertFalse(self.client.connected)

    async def test_context_manager(self):

        async with OpenPulseClient(
            transport=FixtureTransport()
        ) as client:

            self.assertTrue(client.connected)

        self.assertFalse(client.connected)

    async def test_device_info(self):

        result = await self.client.get_device_info()

        self.assertEqual(
            result.firmware_version, "1.3.3"
        )

    async def test_battery(self):

        result = await self.client.get_battery()

        self.assertEqual(result.percentage, 14)

    async def test_identifiers(self):

        records = (
            await self.client.get_fitness_identifiers()
        )

        self.assertEqual(len(records), 14)

    async def test_daily_activity(self):

        result = await self.client.get_daily_activity()

        self.assertEqual(result.total_steps, 11)

    async def test_heart_rate(self):

        result = await self.client.get_heart_rate()

        self.assertEqual(
            result.series.sample_count, 288
        )

        self.assertFalse(result.has_nonzero_samples)

    async def test_blood_oxygen(self):

        result = await self.client.get_blood_oxygen()

        self.assertEqual(
            result.samples[0].value_raw, 97
        )

    async def test_stress(self):

        result = await self.client.get_stress()

        self.assertEqual(
            result.samples[0].value_raw, 26
        )

    async def test_standing(self):

        result = (
            await self.client.get_effective_standing()
        )

        self.assertEqual(
            result.series.sample_count, 24
        )

    async def test_activity_duration(self):

        result = (
            await self.client.get_activity_duration()
        )

        self.assertEqual(
            result.series.sample_count, 24
        )

    async def test_specific_record(self):

        records = (
            await self.client.get_fitness_identifiers()
        )

        identifier = max(
            (
                item for item in records
                if item.fitness_type == 0
            ),
            key=lambda item: item.timestamp
        )

        result = await self.client.get_fitness_record(
            identifier
        )

        self.assertEqual(
            result.identifier, identifier
        )

    async def test_identifier_not_discovered(self):

        other = OpenPulseClient(
            transport=FixtureTransport()
        )

        async with other:

            records = (
                await other.get_fitness_identifiers()
            )

        with self.assertRaises(IdentifierMismatchError):

            await self.client.get_fitness_record(
                records[0]
            )

        self.assertEqual(self.transport.requests, [])

    async def test_identifier_cleared_on_disconnect(self):

        records = (
            await self.client.get_fitness_identifiers()
        )

        await self.client.disconnect()
        await self.client.connect()

        with self.assertRaises(IdentifierMismatchError):

            await self.client.get_fitness_record(
                records[0]
            )

    async def test_no_available_records(self):

        self.transport.empty_identifiers = True

        result = await self.client.get_daily_activity()

        self.assertIsNone(result)

        self.assertEqual(
            self.transport.requests, [112]
        )

    async def test_disconnected_request(self):

        await self.client.disconnect()

        with self.assertRaises(ProtocolError):

            await self.client.get_battery()

    async def test_concurrent_requests(self):

        battery, device = await asyncio.gather(
            self.client.get_battery(),
            self.client.get_device_info()
        )

        self.assertEqual(battery.percentage, 14)

        self.assertEqual(
            device.firmware_version, "1.3.3"
        )

        self.assertEqual(
            self.transport.maximum_concurrency, 1
        )

    async def test_failed_request_disconnects(self):

        self.transport.fail_request = True

        with self.assertRaises(RuntimeError):

            await self.client.get_battery()

        self.assertFalse(self.client.connected)

    async def test_confirmation_never_sent(self):

        await self.client.get_device_info()
        await self.client.get_battery()
        await self.client.get_daily_activity()
        await self.client.get_heart_rate()
        await self.client.get_blood_oxygen()
        await self.client.get_stress()
        await self.client.get_effective_standing()
        await self.client.get_activity_duration()

        self.assertNotIn(
            115, self.transport.requests
        )

        self.assertTrue(
            set(self.transport.requests)
            <= {32, 33, 112, 113}
        )

    async def test_six_category_sync_reuses_identifier_cache(
        self
    ):

        await self.client.get_daily_activity()
        await self.client.get_heart_rate()
        await self.client.get_blood_oxygen()
        await self.client.get_stress()
        await self.client.get_effective_standing()
        await self.client.get_activity_duration()

        self.assertEqual(
            self.transport.requests,
            [112, 113, 113, 113, 113, 113, 113]
        )

    async def test_explicit_identifiers_then_getters_reuse_cache(
        self
    ):

        records = (
            await self.client.get_fitness_identifiers()
        )
        self.assertEqual(len(records), 14)

        await self.client.get_daily_activity()
        await self.client.get_heart_rate()
        await self.client.get_blood_oxygen()
        await self.client.get_stress()
        await self.client.get_effective_standing()
        await self.client.get_activity_duration()

        self.assertEqual(
            self.transport.requests,
            [112, 113, 113, 113, 113, 113, 113]
        )

    async def test_getter_refresh_forces_command_112(self):

        await self.client.get_daily_activity()
        await self.client.get_heart_rate(refresh=True)
        await self.client.get_blood_oxygen()

        self.assertEqual(
            self.transport.requests,
            [112, 113, 112, 113, 113]
        )

    async def test_empty_identifiers_cached_until_refresh(
        self
    ):

        self.transport.empty_identifiers = True

        self.assertIsNone(
            await self.client.get_daily_activity()
        )
        self.assertIsNone(
            await self.client.get_heart_rate()
        )
        self.assertEqual(
            self.transport.requests, [112]
        )

        self.transport.empty_identifiers = False

        activity = await self.client.get_daily_activity(
            refresh=True
        )
        self.assertEqual(activity.total_steps, 11)
        self.assertEqual(
            self.transport.requests, [112, 112, 113]
        )

    async def test_reconnect_invalidates_identifier_cache(
        self
    ):

        await self.client.get_daily_activity()
        await self.client.disconnect()
        await self.client.connect()
        await self.client.get_heart_rate()

        self.assertEqual(
            self.transport.requests,
            [112, 113, 112, 113]
        )


if __name__ == "__main__":
    unittest.main()
