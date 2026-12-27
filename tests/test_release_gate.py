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
    SERVICE_UUID, RX_UUID, TX_UUID, READY, COMPLETE
)

from openpulse.exceptions import (
    ConnectionError,
    DeviceNotFoundError
)
from openpulse.protocol.commands import validate_request
from openpulse.protocol.protobuf import (
    message_field,
    varint_field
)


ADDRESS = "AA:BB:CC:00:00:01"
NAME = "ColorFit Pulse 2 Max_785B"


def device(address, name, service_uuids=None):

    adv_fields = {"local_name": name}

    if service_uuids is not None:
        adv_fields["service_uuids"] = list(service_uuids)

    return (
        SimpleNamespace(address=address, name=name),
        SimpleNamespace(**adv_fields)
    )


def device_info_payload(
    firmware_version="1.3.3",
    equipment_id="30006",
    mac_address="02:00:00:00:00:01",
    serial_number="10005"
):

    battery = varint_field(1, 14) + varint_field(2, 2)
    info = (
        message_field(1, firmware_version.encode("utf-8"))
        + message_field(2, equipment_id.encode("utf-8"))
        + message_field(3, mac_address.encode("utf-8"))
        + message_field(4, serial_number.encode("utf-8"))
        + message_field(5, battery)
    )

    return (
        varint_field(1, 32)
        + message_field(4, message_field(1, info))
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

    async def test_unpinned_discovery_rejected_by_default(
        self
    ):

        with patch(
            "openpulse.transport.apricot.BleakScanner.discover",
            new_callable=AsyncMock
        ) as scanner:

            with self.assertRaises(ValueError):
                await ApricotTransport().discover()

            scanner.assert_not_awaited()

    async def test_ambiguous_names(self):

        with self.assertRaises(DeviceNotFoundError):

            await self.discover(
                ApricotTransport(
                    allow_unpinned_discovery=True
                ),
                {
                    "target": device(ADDRESS, NAME),
                    "other": device(
                        "AA:BB:CC:DD:EE:FF", NAME
                    )
                }
            )

    async def test_unique_name(self):

        result = await self.discover(
            ApricotTransport(
                allow_unpinned_discovery=True
            ),
            {
                "target": device(ADDRESS, NAME),
                "other": device(
                    "AA:BB:CC:DD:EE:FF", "Other watch"
                )
            }
        )

        self.assertEqual(result.address, ADDRESS)

    async def test_substring_spoof_rejected_when_unpinned(
        self
    ):

        transport = ApricotTransport(
            allow_unpinned_discovery=True
        )

        with self.assertRaises(DeviceNotFoundError):
            await self.discover(
                transport,
                {
                    "spoof": device(
                        "DE:AD:BE:EF:00:01",
                        "spoof-ColorFit Pulse 2 Max-test",
                        service_uuids=[]
                    )
                }
            )

        result = await self.discover(
            transport,
            {
                "spoof": device(
                    "DE:AD:BE:EF:00:01",
                    "spoof-ColorFit Pulse 2 Max-test",
                    service_uuids=[]
                ),
                "real": device(
                    ADDRESS,
                    NAME,
                    service_uuids=[SERVICE_UUID]
                )
            }
        )

        self.assertEqual(result.address, ADDRESS)

    async def test_unpinned_discovery_checks_service_uuid(
        self
    ):

        transport = ApricotTransport(
            allow_unpinned_discovery=True
        )

        with self.assertRaises(DeviceNotFoundError):
            await self.discover(
                transport,
                {
                    "wrong_uuid": device(
                        "DE:AD:BE:EF:00:01",
                        NAME,
                        service_uuids=[
                            "00001800-0000-1000-8000-00805f9b34fb"
                        ]
                    )
                }
            )

        result = await self.discover(
            transport,
            {
                "wrong_uuid": device(
                    "DE:AD:BE:EF:00:01",
                    NAME,
                    service_uuids=[
                        "00001800-0000-1000-8000-00805f9b34fb"
                    ]
                ),
                "valid": device(
                    ADDRESS,
                    NAME,
                    service_uuids=[SERVICE_UUID.upper()]
                )
            }
        )

        self.assertEqual(result.address, ADDRESS)

    async def test_spoofed_peripheral_rejected_end_to_end(
        self
    ):

        spoof_address = "DE:AD:BE:EF:00:01"
        spoof_devices = {
            "spoof": device(
                spoof_address,
                "spoof-ColorFit Pulse 2 Max-test",
                service_uuids=[]
            )
        }

        unpaired_spoof = FullStackWatch()
        unpaired_spoof.pair = None

        with patch(
            "openpulse.transport.apricot.BleakScanner.discover",
            new_callable=AsyncMock,
            return_value=spoof_devices
        ), patch(
            "openpulse.transport.apricot.BleakClient",
            return_value=unpaired_spoof
        ), patch(
            "openpulse.transport.apricot.asyncio.sleep",
            new_callable=AsyncMock
        ):

            with self.assertRaises(ValueError):
                async with OpenPulseClient() as client:
                    await client.get_device_info()

            with self.assertRaises(DeviceNotFoundError):
                async with OpenPulseClient(
                    allow_unpinned_discovery=True
                ) as client:
                    await client.get_device_info()

            with self.assertRaises(ConnectionError):
                async with OpenPulseClient(
                    address=spoof_address
                ) as client:
                    await client.get_device_info()

        self.assertFalse(unpaired_spoof.is_connected)
        self.assertEqual(unpaired_spoof.writes, [])

    async def test_identity_pinning_matches_and_rejects(
        self
    ):

        class IdentityTransport:

            def __init__(self, payload):
                self.connected = False
                self.connection_generation = 0
                self.payload = payload

            async def connect(self):
                self.connected = True
                self.connection_generation += 1

            async def disconnect(self):
                self.connected = False
                self.connection_generation += 1

            async def request(self, payload):
                return self.payload

        payload = device_info_payload(
            mac_address="02:00:00:00:00:01",
            serial_number="SN-10005"
        )

        matching = IdentityTransport(payload)

        async with OpenPulseClient(
            transport=matching,
            expected_serial_number="SN-10005",
            expected_mac_address="02:00:00:00:00:01".lower()
        ) as client:
            self.assertTrue(client.connected)

        self.assertFalse(matching.connected)

        wrong_serial = IdentityTransport(payload)

        with self.assertRaisesRegex(
            ConnectionError, "serial number"
        ):
            async with OpenPulseClient(
                transport=wrong_serial,
                expected_serial_number="SN-EXPECTED"
            ):
                pass

        self.assertFalse(wrong_serial.connected)

        wrong_mac = IdentityTransport(payload)

        with self.assertRaisesRegex(
            ConnectionError, "MAC address"
        ):
            async with OpenPulseClient(
                transport=wrong_mac,
                expected_mac_address="AA:BB:CC:DD:EE:FF"
            ):
                pass

        self.assertFalse(wrong_mac.connected)

        with self.assertRaises(ValueError):
            OpenPulseClient(
                transport=matching,
                expected_serial_number=""
            )

        with self.assertRaises(ValueError):
            OpenPulseClient(
                transport=matching,
                expected_mac_address="   "
            )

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
