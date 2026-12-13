import asyncio
import unittest

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from tests.test_identity import SimulatedBLE
from tests.test_client import FixtureTransport

from openpulse.client import OpenPulseClient
from openpulse.transport.apricot import ApricotTransport

from openpulse.transport.fragmentation import (
    announcement,
    fragment_payload
)

from openpulse.constants import (
    RX_UUID, TX_UUID, READY, COMPLETE
)

from openpulse.exceptions import DeviceNotFoundError
from openpulse.protocol.commands import validate_request


ADDRESS = "AA:BB:CC:00:00:01"
NAME = "ColorFit Pulse 2 Max_785B"


def device(address, name):

    return (
        SimpleNamespace(address=address, name=name),
        SimpleNamespace(local_name=name)
    )


class FullStackWatch(SimulatedBLE):

    def __init__(self):

        super().__init__()

        self.fixture = FixtureTransport()
        self.fixture.connected = True

        self.state = "idle"
        self.fragments = []
        self.commands = []

    def notify(self, uuid, data):

        self.callbacks[uuid](
            self.characteristics[uuid],
            bytearray(data)
        )

    async def write_gatt_char(
        self, uuid, data, response=False
    ):

        uuid = self.normalize_uuid(uuid)
        data = bytes(data)

        self.writes.append((uuid, data))

        if self.state == "idle":

            assert uuid == TX_UUID
            assert data == announcement(1)

            self.state = "request"
            self.notify(TX_UUID, READY)

        elif self.state == "request":

            assert uuid == TX_UUID
            assert data[:2] == b"\x01\x00"

            payload = data[2:]

            command = validate_request(payload)

            assert int(command) in (32, 33, 112, 113)

            self.commands.append(int(command))

            result = await self.fixture.request(payload)

            self.fragments = fragment_payload(
                result, 128
            )

            self.state = "response"

            self.notify(TX_UUID, COMPLETE)

            self.notify(
                RX_UUID,
                announcement(len(self.fragments))
            )

        elif self.state == "response":

            assert uuid == RX_UUID
            assert data == READY

            self.state = "completion"

            for fragment in self.fragments:
                self.notify(RX_UUID, fragment)

        elif self.state == "completion":

            assert uuid == RX_UUID
            assert data == COMPLETE

            self.state = "idle"

        else:

            raise AssertionError("Unexpected BLE state")


class ReleaseGateTests(unittest.IsolatedAsyncioTestCase):

    async def discover(self, transport, devices):

        with patch(
            "openpulse.transport.apricot.BleakScanner.discover",
            new_callable=AsyncMock
        ) as scanner:

            scanner.return_value = devices

            return await transport.discover()

    async def test_exact_address_selection(self):

        transport = ApricotTransport(address=ADDRESS)

        result = await self.discover(
            transport,
            {
                "target": device(ADDRESS, NAME),
                "other": device("AA:BB:CC:DD:EE:FF", NAME)
            }
        )

        self.assertEqual(result.address, ADDRESS)

    async def test_case_insensitive_address(self):

        transport = ApricotTransport(
            address=ADDRESS.lower()
        )

        result = await self.discover(
            transport,
            {"target": device(ADDRESS, NAME)}
        )

        self.assertEqual(result.address, ADDRESS)

    async def test_missing_address(self):

        transport = ApricotTransport(address=ADDRESS)

        with self.assertRaises(DeviceNotFoundError):

            await self.discover(
                transport,
                {
                    "other": device(
                        "AA:BB:CC:DD:EE:FF", NAME
                    )
                }
            )

    async def test_ambiguous_names(self):

        with self.assertRaises(DeviceNotFoundError):

            await self.discover(
                ApricotTransport(),
                {
                    "target": device(ADDRESS, NAME),
                    "other": device(
                        "AA:BB:CC:DD:EE:FF", NAME
                    )
                }
            )

    async def test_unique_name(self):

        result = await self.discover(
            ApricotTransport(),
            {
                "target": device(ADDRESS, NAME),
                "other": device(
                    "AA:BB:CC:DD:EE:FF", "Other watch"
                )
            }
        )

        self.assertEqual(result.address, ADDRESS)

    async def test_full_stack_all_categories(self):

        watch = FullStackWatch()

        transport = ApricotTransport(
            address=ADDRESS,
            response_timeout=2
        )

        with patch(
            "openpulse.transport.apricot.BleakScanner.discover",
            new_callable=AsyncMock
        ) as scanner, patch(
            "openpulse.transport.apricot.BleakClient",
            return_value=watch
        ), patch(
            "openpulse.transport.apricot.asyncio.sleep",
            new_callable=AsyncMock
        ):

            scanner.return_value = {
                "target": device(ADDRESS, NAME)
            }

            async with OpenPulseClient(
                transport=transport
            ) as client:

                info = await client.get_device_info()
                self.assertEqual(
                    info.firmware_version, "1.3.3"
                )

                battery = await client.get_battery()
                self.assertEqual(battery.percentage, 14)

                activity = await client.get_daily_activity()
                self.assertEqual(activity.total_steps, 11)

                heart = await client.get_heart_rate()
                self.assertEqual(
                    heart.series.sample_count, 288
                )

                oxygen = await client.get_blood_oxygen()
                self.assertEqual(
                    oxygen.samples[0].value_raw, 97
                )

                stress = await client.get_stress()
                self.assertEqual(
                    stress.samples[0].value_raw, 26
                )

                standing = await client.get_effective_standing()
                self.assertEqual(
                    standing.series.sample_count, 24
                )

                duration = await client.get_activity_duration()
                self.assertEqual(
                    duration.series.sample_count, 24
                )

            self.assertFalse(watch.is_connected)
            self.assertEqual(watch.state, "idle")
            self.assertEqual(watch.commands.count(113), 6)
            self.assertNotIn(115, watch.commands)

    async def test_disconnect_timeout_retains_client(self):

        transport = ApricotTransport()
        watch = SimulatedBLE()
        watch.is_connected = True

        transport._client = watch

        async def stalled_disconnect():
            await asyncio.Event().wait()

        watch.disconnect = stalled_disconnect

        original_wait_for = asyncio.wait_for

        async def accelerated_wait_for(awaitable, timeout):

            return await original_wait_for(
                awaitable, min(timeout, 0.05)
            )

        with patch(
            "openpulse.transport.apricot.asyncio.wait_for",
            side_effect=accelerated_wait_for
        ):

            with self.assertRaises(asyncio.TimeoutError):
                await transport.disconnect()

        self.assertIs(transport._client, watch)
        self.assertTrue(transport._faulted)

        watch.disconnect = AsyncMock()

        async def finish():
            watch.is_connected = False

        watch.disconnect.side_effect = finish

        await transport.disconnect()

        self.assertIsNone(transport._client)


if __name__ == "__main__":
    unittest.main()
