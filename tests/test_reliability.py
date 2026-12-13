import asyncio
import unittest

from tests.test_lifecycle import LifecycleWatch
from tests.test_transport import MockWatch

from openpulse.constants import RX_UUID, TX_UUID, COMPLETE
from openpulse.exceptions import TransportError
from openpulse.protocol.commands import build_request
from openpulse.transport.apricot import ApricotTransport


class ReliabilityTests(unittest.IsolatedAsyncioTestCase):

    async def test_repeated_cancellation(self):

        transport = ApricotTransport()
        watch = LifecycleWatch()

        transport._client = watch
        watch.release.clear()

        task = asyncio.create_task(
            transport.disconnect()
        )

        await asyncio.wait_for(
            watch.started.wait(), timeout=1
        )

        try:

            for _ in range(3):
                task.cancel()
                await asyncio.sleep(0)

                self.assertFalse(task.done())
                self.assertIs(transport._client, watch)

        finally:
            watch.release.set()

        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertFalse(watch.is_connected)
        self.assertIsNone(transport._client)

    async def test_overflow_during_completion(self):

        transport = ApricotTransport(
            response_timeout=1
        )

        payload = bytes.fromhex("0820")

        watch = MockWatch(transport, payload)
        transport._client = watch

        original_write = watch.write_gatt_char

        async def write(uuid, data, response=False):

            await original_write(
                uuid, data, response=response
            )

            if uuid == RX_UUID and data == COMPLETE:

                for _ in range(257):
                    watch.notify(TX_UUID, b"overflow")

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

    async def test_disconnect_during_completion(self):

        transport = ApricotTransport(
            response_timeout=1
        )

        watch = MockWatch(
            transport, bytes.fromhex("0820")
        )

        transport._client = watch

        original_write = watch.write_gatt_char

        async def write(uuid, data, response=False):

            await original_write(
                uuid, data, response=response
            )

            if uuid == RX_UUID and data == COMPLETE:
                watch.is_connected = False

        watch.write_gatt_char = write

        with self.assertRaises(TransportError):

            await transport.request(
                build_request(32)
            )

        self.assertTrue(transport._faulted)
        self.assertFalse(transport._active)


if __name__ == "__main__":
    unittest.main()
