import asyncio
import unittest

from types import SimpleNamespace

from tests.test_transport import MockWatch

from openpulse.constants import TX_UUID, RX_UUID

from openpulse.exceptions import (
    TransportError,
    FragmentError
)

from openpulse.protocol.commands import build_request
from openpulse.transport.apricot import ApricotTransport
from openpulse.transport.fragmentation import announcement


class AdversarialTransportTests(
    unittest.IsolatedAsyncioTestCase
):

    def setup_transport(self):

        transport = ApricotTransport(
            response_timeout=0.5
        )

        watch = MockWatch(
            transport, b"", silent=True
        )

        transport._client = watch

        return transport, watch

    async def reject_control_packet(self, packet):

        transport, watch = self.setup_transport()

        async def write(uuid, data, response=False):

            watch.writes.append((uuid, data))

            watch.notify(TX_UUID, packet)

        watch.write_gatt_char = write

        with self.assertRaises(TransportError):

            await transport.request(
                build_request(32)
            )

        self.assertTrue(transport._faulted)

        self.assertEqual(
            watch.writes,
            [(TX_UUID, announcement(1))]
        )

    async def test_busy_before_ready(self):

        await self.reject_control_packet(
            bytes.fromhex("000001020000")
        )

    async def test_retransmission_before_ready(self):

        await self.reject_control_packet(
            bytes.fromhex("000001050100")
        )

    async def test_queue_overflow(self):

        transport, watch = self.setup_transport()

        async def write(uuid, data, response=False):

            watch.writes.append((uuid, data))

            for _ in range(257):

                watch.notify(
                    TX_UUID,
                    bytes.fromhex("000001010000")
                )

        watch.write_gatt_char = write

        with self.assertRaisesRegex(
            TransportError, "overflow"
        ):

            await transport.request(
                build_request(32)
            )

        self.assertTrue(transport._faulted)
        self.assertFalse(transport._active)
        self.assertTrue(transport._queue.empty())

    async def reject_capacity(self, uuid, capacity):

        transport, watch = self.setup_transport()

        watch.services.get_characteristic = (
            lambda target: SimpleNamespace(
                max_write_without_response_size=(
                    capacity if target == uuid else 244
                )
            )
        )

        with self.assertRaises(FragmentError):

            await transport.request(
                build_request(32)
            )

        self.assertEqual(watch.writes, [])

    async def test_invalid_rx_capacity(self):

        await self.reject_capacity(RX_UUID, 5)

    async def test_invalid_tx_capacity(self):

        await self.reject_capacity(TX_UUID, 5)

    async def test_boolean_capacity(self):

        await self.reject_capacity(TX_UUID, True)

    async def test_string_capacity(self):

        await self.reject_capacity(RX_UUID, "244")

    async def test_missing_characteristic(self):

        transport, watch = self.setup_transport()

        watch.services.get_characteristic = (
            lambda uuid: None
        )

        with self.assertRaises(TransportError):

            await transport.request(
                build_request(32)
            )

        self.assertEqual(watch.writes, [])

    async def test_inactive_notification_ignored(self):

        transport, watch = self.setup_transport()

        watch.notify(TX_UUID, b"ignored")

        self.assertTrue(transport._queue.empty())

    async def test_request_cancellation(self):

        transport, watch = self.setup_transport()

        started = asyncio.Event()

        async def write(uuid, data, response=False):

            watch.writes.append((uuid, data))
            started.set()

        watch.write_gatt_char = write

        task = asyncio.create_task(
            transport.request(build_request(32))
        )

        await asyncio.wait_for(
            started.wait(), timeout=1
        )

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):

            await task

        self.assertTrue(transport._faulted)
        self.assertFalse(transport._active)
        self.assertTrue(transport._queue.empty())

        count = len(watch.writes)

        with self.assertRaises(TransportError):

            await transport.request(
                build_request(32)
            )

        self.assertEqual(len(watch.writes), count)


if __name__ == "__main__":
    unittest.main()
