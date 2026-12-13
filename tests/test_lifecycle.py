import asyncio
import unittest

from openpulse.transport.apricot import ApricotTransport
from openpulse.exceptions import ConnectionError


class LifecycleWatch:

    def __init__(self):

        self.is_connected = True
        self.fail_disconnect = False
        self.remain_connected = False
        self.disconnect_calls = 0

        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.release.set()

    async def stop_notify(self, uuid):
        pass

    async def disconnect(self):

        self.disconnect_calls += 1
        self.started.set()

        await self.release.wait()

        if self.fail_disconnect:
            raise RuntimeError("Simulated disconnect failure")

        if not self.remain_connected:
            self.is_connected = False


class LifecycleTests(unittest.IsolatedAsyncioTestCase):

    def setup_transport(self):

        transport = ApricotTransport()
        watch = LifecycleWatch()
        transport._client = watch

        return transport, watch

    async def test_generation_invalidation(self):

        transport, watch = self.setup_transport()

        generation = transport.connection_generation

        await transport.disconnect()

        self.assertGreater(
            transport.connection_generation,
            generation
        )

    async def test_successful_cleanup(self):

        transport, watch = self.setup_transport()

        await transport.disconnect()

        self.assertFalse(transport.connected)
        self.assertIsNone(transport._client)
        self.assertFalse(transport._active)

    async def test_failed_disconnect_retains_client(self):

        transport, watch = self.setup_transport()

        watch.fail_disconnect = True

        with self.assertRaises(RuntimeError):
            await transport.disconnect()

        self.assertIs(transport._client, watch)
        self.assertTrue(transport._faulted)
        self.assertFalse(transport._active)

    async def test_disconnect_retry(self):

        transport, watch = self.setup_transport()

        watch.fail_disconnect = True

        with self.assertRaises(RuntimeError):
            await transport.disconnect()

        watch.fail_disconnect = False

        await transport.disconnect()

        self.assertIsNone(transport._client)
        self.assertEqual(watch.disconnect_calls, 2)

    async def test_false_disconnect_success(self):

        transport, watch = self.setup_transport()

        watch.remain_connected = True

        with self.assertRaises(ConnectionError):
            await transport.disconnect()

        self.assertIs(transport._client, watch)
        self.assertTrue(transport._faulted)

    async def test_cancelled_disconnect_finishes_cleanup(self):

        transport, watch = self.setup_transport()

        watch.release.clear()

        task = asyncio.create_task(
            transport.disconnect()
        )

        await asyncio.wait_for(
            watch.started.wait(),
            timeout=1
        )

        task.cancel()

        await asyncio.sleep(0)

        watch.release.set()

        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertFalse(watch.is_connected)
        self.assertIsNone(transport._client)

    async def test_repeated_disconnect(self):

        transport, watch = self.setup_transport()

        await transport.disconnect()
        await transport.disconnect()

        self.assertEqual(watch.disconnect_calls, 1)
        self.assertIsNone(transport._client)

    async def test_cleanup_drains_notifications(self):

        transport, watch = self.setup_transport()

        transport._queue.put_nowait(
            ("test", b"stale")
        )

        transport._overflow = True

        await transport.disconnect()

        self.assertTrue(transport._queue.empty())
        self.assertFalse(transport._overflow)


if __name__ == "__main__":
    unittest.main()
