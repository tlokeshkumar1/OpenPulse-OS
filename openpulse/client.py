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
        self._identifiers_tuple = ()
        self._identifier_set = frozenset()
        self._latest_by_type = {}
        self._identifiers_loaded = False
        self._identifier_generation = None

    @property
    def _identifiers(self):
        return self._identifiers_tuple

    @_identifiers.setter
    def _identifiers(self, value):
        identifiers = tuple(value)
        self._identifiers_tuple = identifiers
        self._identifier_set = frozenset(identifiers)

        latest_by_type = {}
        for item in identifiers:
            current = latest_by_type.get(
                item.fitness_type
            )
            if (
                current is None
                or item.timestamp > current.timestamp
            ):
                latest_by_type[item.fitness_type] = item

        self._latest_by_type = latest_by_type
        self._identifiers_loaded = bool(identifiers)

    def _current_generation(self):
        return getattr(
            self._transport,
            "connection_generation",
            None
        )

    def _invalidate_identifiers(self):
        self._identifiers = ()
        self._identifiers_loaded = False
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

        self._identifiers_loaded = True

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

        if identifier not in self._identifier_set:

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

    async def _latest_record(
        self, fitness_type, *, refresh: bool = False
    ):

        async with self._lock:

            if (
                refresh
                or not self.connected
                or not self._identifiers_loaded
                or self._identifier_generation
                != self._current_generation()
            ):
                await self._refresh_identifiers()

            latest = self._latest_by_type.get(
                fitness_type
            )

            if latest is None:
                return None

            return await self._read_record(latest)

    async def get_daily_activity(
        self, *, refresh: bool = False
    ):

        return await self._latest_record(
            FitnessType.DAILY_ACTIVITY,
            refresh=refresh
        )

    async def get_heart_rate(
        self, *, refresh: bool = False
    ):

        return await self._latest_record(
            FitnessType.CONTINUOUS_HEART_RATE,
            refresh=refresh
        )

    async def get_blood_oxygen(
        self, *, refresh: bool = False
    ):

        return await self._latest_record(
            FitnessType.OFFLINE_BLOOD_OXYGEN,
            refresh=refresh
        )

    async def get_stress(
        self, *, refresh: bool = False
    ):

        return await self._latest_record(
            FitnessType.OFFLINE_STRESS,
            refresh=refresh
        )

    async def get_effective_standing(
        self, *, refresh: bool = False
    ):

        return await self._latest_record(
            FitnessType.EFFECTIVE_STANDING,
            refresh=refresh
        )

    async def get_activity_duration(
        self, *, refresh: bool = False
    ):

        return await self._latest_record(
            FitnessType.ACTIVITY_DURATION,
            refresh=refresh
        )
