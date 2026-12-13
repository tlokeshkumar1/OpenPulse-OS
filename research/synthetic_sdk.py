"""Regenerate only missing test inputs using constants from SDK assertions."""

import json
from datetime import date, timedelta
from pathlib import Path

from struct import pack
from openpulse.protocol.identifiers import decode_identifier
from openpulse.protocol.protobuf import message_field as field
from openpulse.protocol.protobuf import varint_field as number

FIELDS = {0: 4, 2: 6, 5: 9, 7: 11, 11: 14, 12: 15}
ADDRESS = "02:00:00:00:00:01"


def identity(percent):
    battery = number(1, percent) + number(2, 2)
    info = b"".join(
        field(i, s.encode())
        for i, s in enumerate(("1.3.3", "30006", ADDRESS, "10005"), 1)
    )
    return {
        32: number(1, 32) + field(4, field(1, info + field(5, battery))),
        33: number(1, 33) + field(4, field(2, battery)),
    }


def identifier(day, kind):
    parts = (day.year, day.month, day.day, 0, 0, 0)
    return field(1, b"".join(number(i, n) for i, n in enumerate(parts, 1))) + number(
        2, kind
    )


def listing(ids):
    return number(1, 112) + field(9, field(2, b"".join(field(1, i) for i in ids)))


def measurement(raw):
    kind = decode_identifier(raw).fitness_type
    body = field(1, raw)
    if kind == 0:
        for index, test in ((2, 11), (4, 8), (6, 0)):
            values = [0] * 24
            values[13] = test
            body += number(index, 60) + field(index + 1, pack(">24H", *values))
    elif kind in (5, 7):
        value = 97 if kind == 5 else 26
        body += field(2, field(1, number(1, 1797149485) + number(2, value)))
    else:
        count = 288 if kind == 2 else 24
        body += number(2, 5 if kind == 2 else 60) + field(3, bytes(count))
    return number(1, 113) + field(9, field(FIELDS[kind], body))


def generate():
    folder = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
    folder.mkdir(exist_ok=True)

    def save(name, **data):
        path = folder / (name + ".json")
        content = json.dumps({"synthetic": True, **data}, indent=2) + "\n"
        if path.exists():
            if path.read_text() != content:
                raise FileExistsError(f"Refusing to replace {path}")
        else:
            with path.open("x") as f:
                f.write(content)

    def capture(name, payload):
        save(name, response_complete=True, response_payload_hex=payload.hex())

    today = date(2026, 12, 13)
    ids = [
        identifier(today - timedelta(days=i), kind) for i in range(3) for kind in FIELDS
    ][:14]
    ids += ids[:4]
    capture("device_info_capture", identity(14)[32])
    capture("apricot_battery_report", identity(14)[33])
    capture("apricot_fitness_ids_report", listing(ids))
    save(
        "openpulse_fitness_ids",
        total_identifiers=len(ids),
        unique_identifiers=len(set(ids)),
    )
    for name, raw in zip(
        [
            "activity",
            "heart_rate",
            "blood_oxygen",
            "pressure",
            "standing",
            "activity_duration",
        ],
        ids[:6],
        strict=True,
    ):
        capture(f"apricot_{name}_report", measurement(raw))


if __name__ == "__main__":
    generate()
