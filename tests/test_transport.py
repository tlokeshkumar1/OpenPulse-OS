import unittest
import json
import asyncio

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from openpulse.constants import (
    SERVICE_UUID, RX_UUID, TX_UUID, READY, COMPLETE
)

from openpulse.exceptions import (
    ConnectionError,
    FragmentError,
    TransportError,
    ResponseTimeoutError,
    UnsupportedCommandError,
    DecodeError
)

from openpulse.protocol.commands import build_request

from openpulse.transport.fragmentation import (
    announcement,
    parse_announcement,
    fragment_payload,
    Reassembler
)

from openpulse.transport.apricot import (
    ApricotTransport
)


FIXTURES = Path(__file__).parent / "fixtures"


def capture(name):

    report = json.loads(
        (FIXTURES / name).read_text(
            encoding="utf-8-sig"
        )
    )

    assert report["response_complete"]

    return bytes.fromhex(
        report["response_payload_hex"]
    )


class FragmentationTests(unittest.TestCase):

    def test_announcement(self):

        self.assertEqual(
            announcement(1).hex(),
            "000000000100"
        )

    def test_parse_announcement(self):

        self.assertEqual(
            parse_announcement(announcement(2)),
            2
        )

    def test_zero_count(self):

        with self.assertRaises(FragmentError):
            announcement(0)

    def test_excessive_count(self):

        with self.assertRaises(FragmentError):
            announcement(65)

    def test_invalid_announcement(self):

        with self.assertRaises(FragmentError):
            parse_announcement(b"\x00")

    def test_device_fragment(self):

        self.assertEqual(
            fragment_payload(
                build_request(32), 244
            ),
            [bytes.fromhex("01000820")]
        )

    def test_multi_fragment_roundtrip(self):

        payload = bytes(range(256)) * 2

        fragments = fragment_payload(
            payload, 244
        )

        receiver = Reassembler(len(fragments))

        for fragment in fragments:
            receiver.add(fragment)

        self.assertEqual(
            receiver.assemble(), payload
        )

    def test_out_of_order(self):

        receiver = Reassembler(2)

        receiver.add(b"\x02\x00B")
        receiver.add(b"\x01\x00A")

        self.assertEqual(
            receiver.assemble(), b"AB"
        )

    def test_identical_duplicate(self):

        receiver = Reassembler(1)

        receiver.add(b"\x01\x00A")
        receiver.add(b"\x01\x00A")

        self.assertEqual(
            receiver.total_bytes, 1
        )

    def test_conflicting_duplicate(self):

        receiver = Reassembler(1)

        receiver.add(b"\x01\x00A")

        with self.assertRaises(FragmentError):
            receiver.add(b"\x01\x00B")

    def test_invalid_index(self):

        receiver = Reassembler(1)

        with self.assertRaises(FragmentError):
            receiver.add(b"\x02\x00A")

    def test_short_fragment(self):

        receiver = Reassembler(1)

        with self.assertRaises(FragmentError):
            receiver.add(b"\x01")

    def test_incomplete_response(self):

        receiver = Reassembler(2)

        receiver.add(b"\x01\x00A")

        with self.assertRaises(FragmentError):
            receiver.assemble()

    def test_response_size_limit(self):

        receiver = Reassembler(1)

        with self.assertRaises(FragmentError):

            receiver.add(
                b"\x01\x00" + b"A" * 65537
            )


class MockWatch:

    def __init__(
        self, transport, payload, silent=False
    ):

        self.transport = transport
        self.payload = payload
        self.silent = silent

        self.is_connected = True
        self.writes = []

        self.services = SimpleNamespace(
            get_characteristic=lambda uuid:
                SimpleNamespace(
                    max_write_without_response_size=244
                )
        )

    def notify(self, uuid, data):

        self.transport._notification(
            SimpleNamespace(uuid=uuid), data
        )

    async def write_gatt_char(
        self, uuid, packet, response=False
    ):

        self.writes.append((uuid, packet))

        if self.silent:
            return

        if uuid == TX_UUID:

            if packet == announcement(1):

                self.notify(TX_UUID, READY)

            else:

                self.notify(TX_UUID, COMPLETE)

                fragments = fragment_payload(
                    self.payload, 244
                )

                self.notify(
                    RX_UUID,
                    announcement(len(fragments))
                )

        elif uuid == RX_UUID and packet == READY:

            for fragment in fragment_payload(
                self.payload, 244
            ):

                self.notify(RX_UUID, fragment)

    async def disconnect(self):

        self.is_connected = False


class TransportTests(
    unittest.IsolatedAsyncioTestCase
):

    def make_transport(
        self, payload, silent=False
    ):

        transport = ApricotTransport(
            response_timeout=0.1
        )

        watch = MockWatch(
            transport, payload, silent
        )

        transport._client = watch

        return transport, watch

    async def test_device_exchange(self):

        payload = capture(
            "device_info_capture.json"
        )

        transport, watch = self.make_transport(
            payload
        )

        result = await transport.request(
            build_request(32)
        )

        self.assertEqual(result, payload)

        self.assertEqual(
            watch.writes,
            [
                (TX_UUID, announcement(1)),
                (TX_UUID, bytes.fromhex("01000820")),
                (RX_UUID, READY),
                (RX_UUID, COMPLETE)
            ]
        )

    async def test_battery_exchange(self):

        payload = capture(
            "apricot_battery_report.json"
        )

        transport, watch = self.make_transport(
            payload
        )

        self.assertEqual(
            await transport.request(
                build_request(33)
            ),
            payload
        )

    async def test_multifragment_exchange(self):

        payload = capture(
            "apricot_fitness_ids_report.json"
        )

        self.assertGreater(len(payload), 242)

        transport, watch = self.make_transport(
            payload
        )

        self.assertEqual(
            await transport.request(
                build_request(112)
            ),
            payload
        )

    async def test_blocked_command_no_writes(self):

        transport, watch = self.make_transport(
            b""
        )

        with self.assertRaises(
            UnsupportedCommandError
        ):

            await transport.request(
                bytes.fromhex("0873")
            )

        self.assertEqual(watch.writes, [])

    async def test_timeout(self):

        transport, watch = self.make_transport(
            b"", silent=True
        )

        with self.assertRaises(
            ResponseTimeoutError
        ):

            await transport.request(
                build_request(32)
            )

        self.assertTrue(transport._faulted)

    async def test_failed_transaction_requires_reconnect(self):

        transport, watch = self.make_transport(
            b"", silent=True
        )

        with self.assertRaises(
            ResponseTimeoutError
        ):

            await transport.request(
                build_request(32)
            )

        count = len(watch.writes)

        with self.assertRaises(TransportError):

            await transport.request(
                build_request(32)
            )

        self.assertEqual(
            len(watch.writes), count
        )

    async def test_wrong_response_command(self):

        transport, watch = self.make_transport(
            bytes.fromhex("0821")
        )

        with self.assertRaises(DecodeError):

            await transport.request(
                build_request(32)
            )

        self.assertNotIn(
            (RX_UUID, COMPLETE),
            watch.writes
        )

    async def test_concurrent_requests_serialized(self):

        payload = capture(
            "device_info_capture.json"
        )

        transport, watch = self.make_transport(
            payload
        )

        results = await asyncio.gather(
            transport.request(build_request(32)),
            transport.request(build_request(32))
        )

        self.assertEqual(
            results, [payload, payload]
        )

        self.assertEqual(
            len(watch.writes), 8
        )

        self.assertEqual(
            watch.writes[:4],
            watch.writes[4:]
        )

    async def test_disconnect(self):

        transport, watch = self.make_transport(
            b""
        )

        await transport.disconnect()

        self.assertFalse(transport.connected)
        self.assertFalse(watch.is_connected)

    async def _connect_callback_transport(
        self, response_timeout=1.0
    ):

        transport = ApricotTransport(
            address="AA:BB:CC:00:00:01",
            response_timeout=response_timeout
        )

        device = SimpleNamespace(
            address="AA:BB:CC:00:00:01",
            name="ColorFit Pulse 2 Max_785B"
        )

        transport.discover = AsyncMock(
            return_value=device
        )

        captured = {}

        characteristics = {
            uuid: SimpleNamespace(
                uuid=uuid,
                service_uuid=SERVICE_UUID,
                properties=[
                    "notify",
                    "write-without-response"
                ],
                max_write_without_response_size=244
            )
            for uuid in (RX_UUID, TX_UUID)
        }

        class CallbackWatch:

            def __init__(self, disconnected_callback=None):
                self.is_connected = False
                self.disconnected_callback = disconnected_callback
                self.writes = []
                self.services = SimpleNamespace(
                    get_characteristic=characteristics.get
                )

            async def connect(self):
                self.is_connected = True

            async def disconnect(self):
                self.is_connected = False

            async def start_notify(self, characteristic, callback):
                pass

            async def stop_notify(self, uuid):
                pass

            async def write_gatt_char(
                self, uuid, packet, response=False
            ):
                self.writes.append((uuid, packet))

            def drop_connection(self):
                self.is_connected = False
                if self.disconnected_callback is not None:
                    self.disconnected_callback(self)

        def make_client(_device, *, timeout=None, disconnected_callback=None):
            watch = CallbackWatch(
                disconnected_callback=disconnected_callback
            )
            captured["watch"] = watch
            return watch

        with patch(
            "openpulse.transport.apricot.BleakClient",
            side_effect=make_client
        ), patch(
            "openpulse.transport.apricot.asyncio.sleep",
            new_callable=AsyncMock
        ):
            await transport.connect()

        return transport, captured["watch"]

    async def test_disconnected_callback_wakes_receive_immediately(self):

        transport, watch = await self._connect_callback_transport(
            response_timeout=2.0
        )

        loop = asyncio.get_running_loop()
        disconnect_time = None

        async def trigger_disconnect():
            nonlocal disconnect_time
            await asyncio.sleep(0.02)
            disconnect_time = loop.time()
            watch.drop_connection()

        trigger = asyncio.create_task(trigger_disconnect())

        try:
            with self.assertRaises(ConnectionError):
                await transport.request(build_request(32))

            elapsed = loop.time() - disconnect_time
        finally:
            await trigger

        self.assertLess(elapsed, 0.1)
        self.assertTrue(transport._faulted)

    async def test_silent_wait_does_not_poll_wait_for(self):

        transport, _watch = await self._connect_callback_transport(
            response_timeout=2.0
        )

        loop = asyncio.get_running_loop()
        deadline = loop.time() + 0.65

        with patch(
            "openpulse.transport.apricot.asyncio.wait_for",
            wraps=asyncio.wait_for
        ) as wait_for_spy:
            with self.assertRaises(ResponseTimeoutError):
                await transport._receive(deadline)

        self.assertEqual(wait_for_spy.call_count, 0)

    async def test_receive_timeout_cleans_up_waiter_tasks(self):

        transport, _watch = await self._connect_callback_transport(
            response_timeout=2.0
        )

        loop = asyncio.get_running_loop()
        before_tasks = set(asyncio.all_tasks())

        with self.assertRaises(ResponseTimeoutError):
            await transport._receive(loop.time() + 0.03)

        await asyncio.sleep(0)
        after_tasks = set(asyncio.all_tasks())
        self.assertEqual(after_tasks - before_tasks, set())

        # Verify no orphaned queue getter steals a subsequent notification.
        expected = (RX_UUID, b"fresh")
        transport._queue.put_nowait(expected)
        received = await transport._receive(loop.time() + 1.0)
        self.assertEqual(received, expected)

    async def test_buffered_queue_fast_path_skips_wait_tasks(self):

        transport, _watch = await self._connect_callback_transport(
            response_timeout=2.0
        )

        expected = (RX_UUID, b"buffered")
        transport._queue.put_nowait(expected)

        loop = asyncio.get_running_loop()

        with patch(
            "openpulse.transport.apricot.asyncio.wait",
            wraps=asyncio.wait
        ) as wait_spy:
            received = await transport._receive(loop.time() + 1.0)

        self.assertEqual(received, expected)
        self.assertEqual(wait_spy.call_count, 0)

    async def test_injected_mock_client_fallback_detects_disconnect(self):

        transport, watch = self.make_transport(
            b"", silent=True
        )
        transport.response_timeout = 2.0

        async def drop_connection():
            await asyncio.sleep(0.05)
            watch.is_connected = False

        trigger = asyncio.create_task(drop_connection())

        try:
            with self.assertRaises(ConnectionError):
                await transport.request(build_request(32))
        finally:
            await trigger

        self.assertTrue(transport._faulted)


if __name__ == "__main__":
    unittest.main()
