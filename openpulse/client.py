"""High-level asynchronous OpenPulse client."""

import asyncio

from openpulse.constants import Command, FitnessType

from openpulse.transport.apricot import ApricotTransport

from openpulse.protocol.commands import build_request

from openpulse.protocol.identifiers import (
    FitnessIdentifier,
    unique_identifiers
)

from openpulse.decoders import decode_response

from openpulse.exceptions import (
    ProtocolError,
    IdentifierMismatchError
)


class OpenPulseClient:

    def __init__(self, address=None, *, transport=None):

        self._transport = (
            transport if transport is not None
            else ApricotTransport(address=address)
        )

        self._lock = asyncio.Lock()
        self._identifiers = ()
        self._identifier_generation = None

    def _current_generation(self):
        return getattr(
            self._transport,
            "connection_generation",
            None
        )

    def _invalidate_identifiers(self):
        self._identifiers = ()
        self._identifier_generation = None

    @property
    def connected(self):
        return self._transport.connected

    async def __aenter__(self):

        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb):

        await self.disconnect()

    async def connect(self):

        async with self._lock:

            self._invalidate_identifiers()

            await self._transport.connect()

        return self

    async def disconnect(self):

        async with self._lock:

            self._invalidate_identifiers()

            await self._transport.disconnect()

    async def _execute(self, command, identifier=None):

        if not self.connected:
            self._invalidate_identifiers()
            raise ProtocolError("Watch is not connected")

        generation = self._current_generation()

        request = build_request(command, identifier)

        try:

            response = await self._transport.request(
                request
            )

            if (
                not self.connected
                or generation != self._current_generation()
            ):
                raise ProtocolError(
                    "Connection changed during transaction"
                )

            return decode_response(
                response,
                command,
                identifier
            )

        except BaseException:

            self._invalidate_identifiers()

            # Invalidate the connection after an
            # unsuccessful transaction.
            try:
                await self._transport.disconnect()
            except Exception:
                pass

            raise

    async def get_device_info(self):

        async with self._lock:

            return await self._execute(
                Command.DEVICE_INFO
            )

    async def get_battery(self):

        async with self._lock:

            return await self._execute(
                Command.BATTERY_INFO
            )

    async def _refresh_identifiers(self):

        records = await self._execute(
            Command.FITNESS_IDENTIFIERS
        )

        self._identifiers = tuple(
            unique_identifiers(records)
        )

        self._identifier_generation = (
            self._current_generation()
        )

        return self._identifiers

    async def get_fitness_identifiers(self):

        async with self._lock:

            return await self._refresh_identifiers()

    async def _read_record(self, identifier):

        if not isinstance(
            identifier, FitnessIdentifier
        ):
            raise TypeError("Invalid fitness identifier")

        if (
            not self.connected
            or self._identifier_generation
            != self._current_generation()
        ):
            self._invalidate_identifiers()

            raise IdentifierMismatchError(
                "Fitness identifiers belong to an expired session"
            )

        if identifier not in self._identifiers:

            raise IdentifierMismatchError(
                "Identifier was not discovered "
                "in the current session"
            )

        return await self._execute(
            Command.FITNESS_RECORD,
            identifier
        )

    async def get_fitness_record(self, identifier):

        async with self._lock:

            return await self._read_record(identifier)

    async def _latest_record(self, fitness_type):

        async with self._lock:

            records = await self._refresh_identifiers()

            matches = [
                item for item in records
                if item.fitness_type == fitness_type
            ]

            if not matches:
                return None

            latest = max(
                matches,
                key=lambda item: item.timestamp
            )

            return await self._read_record(latest)

    async def get_daily_activity(self):

        return await self._latest_record(
            FitnessType.DAILY_ACTIVITY
        )

    async def get_heart_rate(self):

        return await self._latest_record(
            FitnessType.CONTINUOUS_HEART_RATE
        )

    async def get_blood_oxygen(self):

        return await self._latest_record(
            FitnessType.OFFLINE_BLOOD_OXYGEN
        )

    async def get_stress(self):

        return await self._latest_record(
            FitnessType.OFFLINE_STRESS
        )

    async def get_effective_standing(self):

        return await self._latest_record(
            FitnessType.EFFECTIVE_STANDING
        )

    async def get_activity_duration(self):

        return await self._latest_record(
            FitnessType.ACTIVITY_DURATION
        )
