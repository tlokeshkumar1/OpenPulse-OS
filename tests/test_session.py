import unittest

from unittest.mock import AsyncMock

from openpulse.client import OpenPulseClient

from openpulse.exceptions import (
    IdentifierMismatchError,
    ProtocolError
)

from openpulse.protocol.identifiers import (
    decode_identifier
)


class SessionTransport:

    def __init__(self):
        self.connected = True
        self.connection_generation = 1
        self.request = AsyncMock()

    async def connect(self):
        self.connected = True
        self.connection_generation += 1

    async def disconnect(self):
        self.connected = False
        self.connection_generation += 1


class SessionTests(unittest.IsolatedAsyncioTestCase):

    def setup_client(self):

        transport = SessionTransport()

        client = OpenPulseClient(
            transport=transport
        )

        identifier = decode_identifier(
            bytes.fromhex(
                "0a0d08ea0f100c180d2000280030001000"
            )
        )

        client._identifiers = (identifier,)

        client._identifier_generation = (
            transport.connection_generation
        )

        return client, transport, identifier

    async def test_expired_generation(self):

        client, transport, identifier = (
            self.setup_client()
        )

        transport.connection_generation += 1

        with self.assertRaises(
            IdentifierMismatchError
        ):
            await client.get_fitness_record(identifier)

        self.assertEqual(client._identifiers, ())
        self.assertIsNone(client._identifier_generation)
        transport.request.assert_not_awaited()

    async def test_disconnected_identifier(self):

        client, transport, identifier = (
            self.setup_client()
        )

        transport.connected = False

        with self.assertRaises(
            IdentifierMismatchError
        ):
            await client.get_fitness_record(identifier)

        self.assertEqual(client._identifiers, ())
        transport.request.assert_not_awaited()

    async def test_explicit_disconnect_clears_session(self):

        client, transport, identifier = (
            self.setup_client()
        )

        await client.disconnect()

        self.assertEqual(client._identifiers, ())
        self.assertIsNone(client._identifier_generation)

    async def test_connect_clears_previous_session(self):

        client, transport, identifier = (
            self.setup_client()
        )

        await client.connect()

        self.assertEqual(client._identifiers, ())
        self.assertIsNone(client._identifier_generation)

    async def test_generation_changes_during_request(self):

        client, transport, identifier = (
            self.setup_client()
        )

        async def changed(request):

            transport.connection_generation += 1

            return b"\x08\x20"

        transport.request.side_effect = changed

        with self.assertRaisesRegex(
            ProtocolError, "Connection changed"
        ):
            await client.get_device_info()

        self.assertFalse(transport.connected)
        self.assertEqual(client._identifiers, ())
        self.assertIsNone(client._identifier_generation)

    async def test_disconnected_request_clears_cache(self):

        client, transport, identifier = (
            self.setup_client()
        )

        transport.connected = False

        with self.assertRaises(ProtocolError):
            await client.get_battery()

        self.assertEqual(client._identifiers, ())
        self.assertIsNone(client._identifier_generation)
        transport.request.assert_not_awaited()

    async def test_direct_identifiers_assignment_syncs_index(
        self
    ):

        from tests.test_client import capture

        client, transport, identifier = (
            self.setup_client()
        )

        transport.request.return_value = capture(
            "apricot_activity_report.json"
        )

        result = await client.get_fitness_record(
            identifier
        )
        self.assertEqual(result.identifier, identifier)
        self.assertEqual(transport.request.await_count, 1)

        other = decode_identifier(
            bytes.fromhex(
                "0a0d08ea0f100c180d2000280030011000"
            )
        )

        with self.assertRaises(IdentifierMismatchError):
            await client.get_fitness_record(other)

        client._identifiers = ()

        with self.assertRaises(IdentifierMismatchError):
            await client.get_fitness_record(identifier)

    async def test_generation_increment_refreshes_getter_cache(
        self
    ):

        from tests.test_client import FixtureTransport

        class GenerationFixtureTransport(FixtureTransport):

            def __init__(self):
                super().__init__()
                self.connection_generation = 1

            async def connect(self):
                await super().connect()
                self.connection_generation += 1

            async def disconnect(self):
                await super().disconnect()
                self.connection_generation += 1

        transport = GenerationFixtureTransport()
        client = OpenPulseClient(transport=transport)
        await client.connect()

        await client.get_daily_activity()
        await client.get_heart_rate()
        self.assertEqual(
            transport.requests, [112, 113, 113]
        )

        transport.connection_generation += 1

        await client.get_blood_oxygen()
        self.assertEqual(
            transport.requests, [112, 113, 113, 112, 113]
        )

        await client.disconnect()


if __name__ == "__main__":
    unittest.main()
