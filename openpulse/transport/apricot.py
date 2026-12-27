"""Asynchronous Apricot BLE retrieval transport."""

import asyncio
import math

from bleak import BleakClient, BleakScanner

from openpulse.constants import (
    DEVICE_NAME,
    SERVICE_UUID,
    RX_UUID,
    TX_UUID,
    READY,
    COMPLETE,
    SCAN_TIMEOUT,
    CONNECT_TIMEOUT,
    RESPONSE_TIMEOUT
)

from openpulse.exceptions import (
    DeviceNotFoundError,
    ConnectionError,
    TransportError,
    ResponseTimeoutError,
    FragmentError
)

from openpulse.protocol.commands import (
    validate_request,
    validate_response
)

from openpulse.transport.fragmentation import (
    announcement,
    parse_announcement,
    fragment_payload,
    Reassembler
)


class ApricotTransport:

    def __init__(
        self,
        address=None,
        response_timeout=RESPONSE_TIMEOUT
    ):

        if (
            isinstance(response_timeout, bool)
            or not isinstance(response_timeout, (int, float))
            or not math.isfinite(response_timeout)
            or response_timeout <= 0
        ):
            raise ValueError("Invalid timeout")

        self.address = address
        self.response_timeout = response_timeout

        self._client = None
        self._generation = 0
        self._queue = asyncio.Queue(maxsize=256)
        self._lock = asyncio.Lock()

        self._subscriptions = []
        self._overflow = False
        self._active = False
        self._faulted = False
        self._disconnected = asyncio.Event()
        self._disconnect_callback_client = None

    @property
    def connection_generation(self):
        return self._generation

    @property
    def connected(self):

        return bool(
            self._client
            and self._client.is_connected
        )

    async def __aenter__(self):

        await self.connect()
        return self

    async def __aexit__(
        self, exc_type, exc, traceback
    ):

        await self.disconnect()

    async def discover(self):

        devices = await BleakScanner.discover(
            timeout=SCAN_TIMEOUT,
            return_adv=True
        )

        matches = []

        for device, adv in devices.values():

            name = adv.local_name or device.name or ""

            if self.address:

                if (
                    device.address.lower()
                    == self.address.lower()
                ):
                    matches.append(device)

            elif DEVICE_NAME.lower() in name.lower():

                matches.append(device)

        if not matches:
            raise DeviceNotFoundError(
                "Compatible smartwatch not found"
            )

        if len(matches) != 1:
            raise DeviceNotFoundError(
                "Multiple matches; specify address"
            )

        return matches[0]

    def _notification(self, sender, data):

        if not self._active:
            return

        try:

            self._queue.put_nowait(
                (str(sender.uuid).lower(), bytes(data))
            )

        except asyncio.QueueFull:

            self._overflow = True

    def _drain(self):

        while not self._queue.empty():
            self._queue.get_nowait()

        self._overflow = False

    async def connect(self):

        async with self._lock:

            if self.connected and not self._faulted:
                return

            await self._disconnect_unlocked()

            device = await self.discover()

            self._generation += 1
            generation = self._generation
            disconnected = asyncio.Event()
            self._disconnected = disconnected

            def notification(sender, data):
                if generation != self._generation:
                    return

                self._notification(sender, data)

            def on_disconnect(_client):
                if generation != self._generation:
                    return

                disconnected.set()

            self._client = BleakClient(
                device,
                timeout=CONNECT_TIMEOUT,
                disconnected_callback=on_disconnect
            )
            self._disconnect_callback_client = self._client

            try:

                await self._client.connect()

                if not self.connected:
                    raise ConnectionError(
                        "Connection not established"
                    )

                for uuid in (RX_UUID, TX_UUID):

                    characteristic = (
                        self._client.services
                        .get_characteristic(uuid)
                    )

                    if characteristic is None:
                        raise ConnectionError(
                            f"Missing characteristic {uuid}"
                        )

                    if (
                        str(characteristic.service_uuid).lower()
                        != SERVICE_UUID.lower()
                    ):
                        raise ConnectionError(
                            "Characteristic belongs to unexpected service"
                        )

                    properties = set(
                        characteristic.properties
                    )

                    if not {
                        "notify",
                        "write-without-response"
                    }.issubset(properties):

                        raise ConnectionError(
                            f"Unsupported properties {uuid}"
                        )

                    await self._client.start_notify(
                        characteristic,
                        notification
                    )

                    self._subscriptions.append(uuid)

                await asyncio.sleep(3)

                self._drain()
                self._faulted = False

            except BaseException:

                await self._disconnect_unlocked()
                raise

    async def _disconnect_unlocked(self):

        self._generation += 1
        self._active = False
        self._faulted = True
        self._disconnected.set()
        self._disconnect_callback_client = None
        self._drain()

        client = self._client

        if client is None:
            self._subscriptions.clear()
            return

        async def cleanup():

            try:

                if client.is_connected:

                    for uuid in tuple(self._subscriptions):

                        try:
                            await asyncio.wait_for(
                                client.stop_notify(uuid),
                                timeout=5
                            )
                        except Exception:
                            pass

                    await asyncio.wait_for(
                        client.disconnect(),
                        timeout=10
                    )

                if client.is_connected:
                    raise ConnectionError(
                        "Bluetooth connection remains active"
                    )

            finally:

                # Retain the reference if disconnect failed.
                # Never silently abandon an active connection.

                if not client.is_connected:
                    self._client = None
                    self._subscriptions.clear()

                self._drain()

        task = asyncio.create_task(cleanup())

        cancelled = False

        while not task.done():

            try:
                await asyncio.shield(task)

            except asyncio.CancelledError:
                cancelled = True

            except Exception:
                break

        if cancelled:

            # Retrieve any cleanup exception while preserving
            # cancellation of the original caller.

            if not task.cancelled():
                task.exception()

            raise asyncio.CancelledError

        task.result()


    async def disconnect(self):

        async with self._lock:
            await self._disconnect_unlocked()

    async def _write(self, uuid, packet):

        if not self.connected:
            raise ConnectionError(
                "Smartwatch disconnected"
            )

        await self._client.write_gatt_char(
            uuid,
            packet,
            response=False
        )

    async def _receive(self, deadline):

        loop = asyncio.get_running_loop()

        while True:

            if self._overflow:
                raise TransportError(
                    "Notification queue overflow"
                )

            use_disconnect_event = (
                self._client is not None
                and self._disconnect_callback_client is self._client
            )

            if not self.connected or (
                use_disconnect_event and self._disconnected.is_set()
            ):
                raise ConnectionError(
                    "Smartwatch disconnected"
                )

            remaining = deadline - loop.time()

            if remaining <= 0:
                raise ResponseTimeoutError(
                    "Apricot response timeout"
                )

            if not self._queue.empty():
                return self._queue.get_nowait()

            if use_disconnect_event:

                queue_task = asyncio.create_task(
                    self._queue.get()
                )
                disconnect_task = asyncio.create_task(
                    self._disconnected.wait()
                )

                try:

                    done, _pending = await asyncio.wait(
                        (queue_task, disconnect_task),
                        timeout=remaining,
                        return_when=asyncio.FIRST_COMPLETED
                    )

                finally:

                    for task in (queue_task, disconnect_task):
                        if not task.done():
                            task.cancel()

                    await asyncio.gather(
                        queue_task,
                        disconnect_task,
                        return_exceptions=True
                    )

                if self._overflow:
                    raise TransportError(
                        "Notification queue overflow"
                    )

                if (
                    disconnect_task in done
                    or self._disconnected.is_set()
                    or not self.connected
                ):
                    raise ConnectionError(
                        "Smartwatch disconnected"
                    )

                if queue_task in done:
                    return queue_task.result()

                raise ResponseTimeoutError(
                    "Apricot response timeout"
                )

            try:

                event = await asyncio.wait_for(
                    self._queue.get(),
                    timeout=min(remaining, 0.5)
                )

            except asyncio.TimeoutError:
                continue

            if self._overflow:
                raise TransportError(
                    "Notification queue overflow"
                )

            return event

    async def request(self, payload: bytes):

        # Reject unverified commands before BLE writes.
        command = validate_request(payload)

        async with self._lock:

            if not self.connected:
                raise ConnectionError(
                    "Connect before requesting"
                )

            if self._faulted:
                raise TransportError(
                    "Reconnect required after failed transaction"
                )

            # Outbound multi-fragment transmission is
            # intentionally disabled until hardware tested.
            characteristic = (
                self._client.services
                .get_characteristic(TX_UUID)
            )

            rx_characteristic = (
                self._client.services
                .get_characteristic(RX_UUID)
            )

            if characteristic is None or rx_characteristic is None:
                raise TransportError(
                    "Required characteristic unavailable"
                )

            tx_capacity = (
                characteristic.max_write_without_response_size
            )

            rx_capacity = (
                rx_characteristic.max_write_without_response_size
            )

            for capacity in (tx_capacity, rx_capacity):

                if type(capacity) is not int or capacity < 6:
                    raise FragmentError(
                        "Invalid negotiated write capacity"
                    )

            packet_size = min(512, tx_capacity)

            fragments = fragment_payload(
                payload, packet_size
            )

            if len(fragments) != 1:
                raise FragmentError(
                    "Outbound multi-fragment requests "
                    "are not yet supported"
                )

            self._drain()
            self._active = True

            try:

                return await asyncio.wait_for(
                    self._exchange(
                        command, fragments[0]
                    ),
                    timeout=self.response_timeout
                )

            except asyncio.TimeoutError as exc:

                self._faulted = True

                raise ResponseTimeoutError(
                    "Transaction deadline exceeded"
                ) from exc

            except BaseException:

                self._faulted = True
                raise

            finally:

                self._active = False
                self._drain()

    async def _exchange(self, command, fragment):

        loop = asyncio.get_running_loop()

        deadline = (
            loop.time() + self.response_timeout
        )

        await self._write(
            TX_UUID, announcement(1)
        )

        # Wait for watch to accept the announcement.
        while True:

            uuid, packet = await self._receive(
                deadline
            )

            if uuid == TX_UUID:

                if packet == READY:
                    break

                if packet == bytes.fromhex(
                    "00 00 01 02 00 00"
                ):
                    raise TransportError(
                        "Watch reported busy before READY"
                    )

                if (
                    len(packet) == 6
                    and packet[:4] == bytes.fromhex(
                        "00 00 01 05"
                    )
                ):
                    raise TransportError(
                        "Unexpected retransmission request"
                    )

        await self._write(TX_UUID, fragment)

        acknowledged = False
        reassembler = None

        while True:

            uuid, packet = await self._receive(
                deadline
            )

            if uuid == TX_UUID:

                if packet == COMPLETE:
                    acknowledged = True

                elif packet == bytes.fromhex(
                    "00 00 01 02 00 00"
                ):
                    raise TransportError(
                        "Watch reported busy"
                    )

                elif (
                    len(packet) == 6
                    and packet[:4]
                    == bytes.fromhex("00 00 01 05")
                ):
                    raise TransportError(
                        "Retransmission requested; "
                        "reconnect required"
                    )

            elif uuid == RX_UUID:

                if packet[:4] == b"\x00" * 4:

                    count = parse_announcement(packet)

                    if reassembler is not None:
                        raise FragmentError(
                            "Unexpected second announcement"
                        )

                    reassembler = Reassembler(count)

                    await self._write(
                        RX_UUID, READY
                    )

                else:

                    if reassembler is None:
                        raise FragmentError(
                            "Fragment before announcement"
                        )

                    reassembler.add(packet)

            if (
                acknowledged
                and reassembler is not None
                and reassembler.complete
            ):

                if self._overflow:
                    raise TransportError(
                        "Notification queue overflow"
                    )

                response = reassembler.assemble()

                validate_response(
                    response, command
                )

                await self._write(
                    RX_UUID, COMPLETE
                )

                if self._overflow:
                    raise TransportError(
                        "Notification queue overflow"
                    )

                if not self.connected:
                    raise TransportError(
                        "Disconnected during completion"
                    )

                return response
