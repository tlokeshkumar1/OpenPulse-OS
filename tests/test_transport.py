import unittest
import json
import asyncio

from pathlib import Path
from types import SimpleNamespace

from openpulse.constants import (
    RX_UUID, TX_UUID, READY, COMPLETE
)

from openpulse.exceptions import (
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


if __name__ == "__main__":
    unittest.main()
