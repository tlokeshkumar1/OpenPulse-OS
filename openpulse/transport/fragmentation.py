"""Apricot packet framing and bounded reassembly."""

from openpulse.constants import (
    MAX_FRAGMENTS,
    MAX_RESPONSE_BYTES
)

from openpulse.exceptions import FragmentError


def announcement(count: int) -> bytes:

    if type(count) is not int:
        raise FragmentError("Invalid fragment count")

    if not 1 <= count <= MAX_FRAGMENTS:
        raise FragmentError("Fragment count outside limits")

    return b"\x00" * 4 + count.to_bytes(2, "little")


def parse_announcement(packet: bytes) -> int:

    if len(packet) != 6 or packet[:4] != b"\x00" * 4:
        raise FragmentError("Invalid announcement")

    count = int.from_bytes(packet[4:], "little")

    if not 1 <= count <= MAX_FRAGMENTS:
        raise FragmentError("Invalid announced count")

    return count


def fragment_payload(payload: bytes, packet_size: int):

    if not isinstance(payload, bytes) or not payload:
        raise FragmentError("Invalid payload")

    if len(payload) > MAX_RESPONSE_BYTES:
        raise FragmentError("Payload exceeds limit")

    if not 3 <= packet_size <= 512:
        raise FragmentError("Invalid packet size")

    capacity = packet_size - 2

    count = (
        len(payload) + capacity - 1
    ) // capacity

    if count > MAX_FRAGMENTS:
        raise FragmentError("Too many fragments")

    return [
        index.to_bytes(2, "little")
        + payload[offset:offset + capacity]

        for index, offset in enumerate(
            range(0, len(payload), capacity),
            start=1
        )
    ]


class Reassembler:

    def __init__(self, count: int):

        announcement(count)

        self.count = count
        self.fragments = {}
        self.total_bytes = 0

    @property
    def complete(self):

        return len(self.fragments) == self.count

    def add(self, packet: bytes):

        if len(packet) < 3:
            raise FragmentError("Fragment too short")

        index = int.from_bytes(
            packet[:2], "little"
        )

        if not 1 <= index <= self.count:
            raise FragmentError("Invalid fragment index")

        payload = packet[2:]

        if index in self.fragments:

            if self.fragments[index] != payload:
                raise FragmentError(
                    "Conflicting duplicate fragment"
                )

            return

        if (
            self.total_bytes + len(payload)
            > MAX_RESPONSE_BYTES
        ):
            raise FragmentError(
                "Response exceeds size limit"
            )

        self.fragments[index] = payload
        self.total_bytes += len(payload)

    def assemble(self):

        if not self.complete:
            raise FragmentError(
                "Response is incomplete"
            )

        return b"".join(
            self.fragments[index]
            for index in range(1, self.count + 1)
        )
