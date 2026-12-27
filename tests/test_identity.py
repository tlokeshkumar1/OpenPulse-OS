import asyncio
import unittest

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from openpulse.constants import (
    SERVICE_UUID,
    RX_UUID,
    TX_UUID
)

from openpulse.exceptions import ConnectionError

from openpulse.transport.apricot import ApricotTransport


class SimulatedBLE:

    def __init__(self, wrong_service=False):

        self.is_connected = False
        self.callbacks = {}
        self.writes = []

        service = (
            "00001800-0000-1000-8000-00805f9b34fb"
            if wrong_service else SERVICE_UUID
        )

        self.characteristics = {
            uuid: SimpleNamespace(
                uuid=uuid,
                service_uuid=service,
                properties=[
                    "notify",
                    "write-without-response"
                ],
                max_write_without_response_size=244
            )
            for uuid in (RX_UUID, TX_UUID)
        }

        self.services = SimpleNamespace(
            get_characteristic=self.characteristics.get
        )

    async def connect(self):
        self.is_connected = True

    async def disconnect(self):
        self.is_connected = False

    @staticmethod
    def normalize_uuid(characteristic):

        return str(
            getattr(
                characteristic,
                "uuid",
                characteristic
            )
        ).lower()

    async def start_notify(self, uuid, callback):

        key = self.normalize_uuid(uuid)

        self.callbacks[key] = callback

    async def stop_notify(self, uuid):

        key = self.normalize_uuid(uuid)

        self.callbacks.pop(key, None)

    async def write_gatt_char(
        self, uuid, data, response=False
    ):
        key = self.normalize_uuid(uuid)

        self.writes.append((key, bytes(data)))


class IdentityTests(unittest.IsolatedAsyncioTestCase):

    def setup_transport(self):

        address = "AA:BB:CC:00:00:01"

        transport = ApricotTransport(
            address=address
        )

        device = SimpleNamespace(
            address=address,
            name="ColorFit Pulse 2 Max_785B"
        )

        transport.discover = AsyncMock(
            return_value=device
        )

        return transport

    async def test_valid_service_connection(self):

        transport = self.setup_transport()
        watch = SimulatedBLE()

        with patch(
            "openpulse.transport.apricot.BleakClient",
            return_value=watch
        ), patch(
            "openpulse.transport.apricot.asyncio.sleep",
            new_callable=AsyncMock
        ):

            await transport.connect()

            self.assertTrue(transport.connected)

            self.assertEqual(
                set(watch.callbacks),
                {RX_UUID, TX_UUID}
            )

            self.assertEqual(watch.writes, [])

            await transport.disconnect()

        self.assertFalse(transport.connected)

    async def test_wrong_service_rejected(self):

        transport = self.setup_transport()

        watch = SimulatedBLE(
            wrong_service=True
        )

        with patch(
            "openpulse.transport.apricot.BleakClient",
            return_value=watch
        ):

            with self.assertRaises(ConnectionError):
                await transport.connect()

        self.assertFalse(watch.is_connected)
        self.assertEqual(watch.writes, [])

    async def test_missing_characteristic_rejected(self):

        transport = self.setup_transport()
        watch = SimulatedBLE()

        del watch.characteristics[RX_UUID]

        with patch(
            "openpulse.transport.apricot.BleakClient",
            return_value=watch
        ):

            with self.assertRaises(ConnectionError):
                await transport.connect()

        self.assertFalse(watch.is_connected)
        self.assertEqual(watch.writes, [])

    async def test_invalid_properties_rejected(self):

        transport = self.setup_transport()
        watch = SimulatedBLE()

        watch.characteristics[RX_UUID].properties = [
            "read"
        ]

        with patch(
            "openpulse.transport.apricot.BleakClient",
            return_value=watch
        ):

            with self.assertRaises(ConnectionError):
                await transport.connect()

        self.assertFalse(watch.is_connected)
        self.assertEqual(watch.writes, [])

    async def test_previous_connection_callback(self):

        transport = self.setup_transport()

        first = SimulatedBLE()
        second = SimulatedBLE()

        with patch(
            "openpulse.transport.apricot.BleakClient",
            side_effect=[first, second]
        ), patch(
            "openpulse.transport.apricot.asyncio.sleep",
            new_callable=AsyncMock
        ):

            await transport.connect()

            old_callback = first.callbacks[RX_UUID]

            generation = transport.connection_generation

            await transport.disconnect()
            await transport.connect()

            self.assertGreater(
                transport.connection_generation,
                generation
            )

            transport._active = True

            sender = SimpleNamespace(uuid=RX_UUID)

            old_callback(sender, bytearray(b"stale"))

            self.assertTrue(
                transport._queue.empty()
            )

            second.callbacks[RX_UUID](
                sender, bytearray(b"current")
            )

            self.assertEqual(
                transport._queue.get_nowait(),
                (RX_UUID, b"current")
            )

            transport._active = False

            await transport.disconnect()

    async def test_stale_disconnect_callback_ignored(self):

        transport = self.setup_transport()

        first = SimulatedBLE()
        second = SimulatedBLE()
        disconnect_callbacks = []

        def make_client(_device, *, timeout=None, disconnected_callback=None):
            disconnect_callbacks.append(disconnected_callback)
            return first if len(disconnect_callbacks) == 1 else second

        with patch(
            "openpulse.transport.apricot.BleakClient",
            side_effect=make_client
        ), patch(
            "openpulse.transport.apricot.asyncio.sleep",
            new_callable=AsyncMock
        ):

            await transport.connect()
            await transport.disconnect()
            await transport.connect()

            self.assertEqual(len(disconnect_callbacks), 2)
            self.assertIsNotNone(disconnect_callbacks[0])
            self.assertIsNotNone(disconnect_callbacks[1])

            # Invoke stale disconnect callback from the first generation.
            disconnect_callbacks[0](first)

            self.assertFalse(transport._disconnected.is_set())

            transport._queue.put_nowait((RX_UUID, b"ok"))
            loop = asyncio.get_running_loop()
            self.assertEqual(
                await transport._receive(loop.time() + 1.0),
                (RX_UUID, b"ok")
            )

            # Current generation disconnect callback must signal disconnect.
            disconnect_callbacks[1](second)
            self.assertTrue(transport._disconnected.is_set())

            with self.assertRaises(ConnectionError):
                await transport._receive(loop.time() + 1.0)

            await transport.disconnect()


if __name__ == "__main__":
    unittest.main()
