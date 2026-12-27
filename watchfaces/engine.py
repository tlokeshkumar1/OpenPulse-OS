"""Offline OpenPulse face projects and raster output."""

import base64
import hashlib
import io
import json
import math
import re
import struct
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

SIZE = (240, 284)
FORMAT = "openpulse.face/1"
FONTS = ("Sans-Bold", "SansMono", "Serif")
FIELDS = {
    "time": "%H:%M",
    "hour": "%H",
    "minute": "%M",
    "seconds": "%S",
    "date": "%d / %m",
}
VALUES = {
    "battery": "86%",
    "steps": "6,097",
    "pulse": "76",
    "oxygen": "98%",
    "distance": "4.2 KM",
    "calories": "328",
}
KINDS = (*FIELDS, *VALUES, "analog", "label")
DEMO = datetime(2026, 12, 13, 10, 9, 36)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path, limit):
    path = Path(path)
    check(
        not path.is_symlink() and path.is_file() and 0 < path.stat().st_size <= limit,
        "Invalid file or size",
    )
    with path.open("rb") as f:
        data = f.read(limit + 1)
    check(0 < len(data) <= limit, "Invalid length")
    return data


def pairs(items):
    d = dict(items)
    check(len(d) == len(items), "Duplicate key")
    return d


def parse(data):
    try:
        return json.loads(
            data.decode("utf8"),
            object_pairs_hook=pairs,
            parse_constant=lambda _: check(False, "Nonfinite number"),
        )
    except RecursionError as exc:
        raise ValueError("Too deeply nested") from exc


def digest(data):
    return {
        "bytes": len(data),
        "md5": hashlib.md5(data, usedforsecurity=False).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


@lru_cache(maxsize=128)
def font(name, size):
    check(name in FONTS, "Unknown font")
    return ImageFont.truetype(
        io.BytesIO(font_bytes(name)), size, layout_engine=ImageFont.Layout.BASIC
    )


def font_bytes(name):
    check(name in FONTS, "Unknown font")
    return (Path(__file__).parent / "fonts" / (name + ".ttf")).read_bytes()


def png(image):
    image = image.copy()
    image.info.clear()
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def encode(image):
    return base64.b64encode(png(image.convert("RGB"))).decode("ascii")


def import_background(path):
    data = read(path, 16 << 20)
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as im:
        check(im.width * im.height <= 20_000_000, "Image exceeds 20 MP")
        return encode(
            ImageOps.fit(
                ImageOps.exif_transpose(im).convert("RGB"),
                SIZE,
                Image.Resampling.LANCZOS,
            )
        )


@lru_cache(maxsize=8)
def background(encoded):
    check(type(encoded) is str and len(encoded) <= 400000, "Invalid background")
    raw = base64.b64decode(encoded, validate=True)
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as im:
        check(
            im.size == SIZE and im.mode == "RGB" and not im.is_animated,
            "Expected 240 x 284 RGB PNG",
        )
        im.verify()
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as im:
        return im.copy()


def layer(kind, x, y, size, color="#FFFFFF", face="Sans-Bold", label=""):
    return {
        "kind": kind,
        "x": x,
        "y": y,
        "size": size,
        "color": color,
        "font": face,
        "label": label,
    }


def content(c, when):
    k = c["kind"]
    return when.strftime(FIELDS[k]) if k in FIELDS else VALUES.get(k, c["label"])


def bounds(c, when=DEMO):
    x, y = c["x"], c["y"]
    if c["kind"] == "analog":
        w = h = c["size"]
    else:
        a, b, r, d = font(c["font"], c["size"]).getbbox(content(c, when))
        w, h = r - a, d - b
    return x - w // 2, y - h // 2, x - w // 2 + w, y - h // 2 + h


def clamp(c, x, y, when=DEMO):
    l, t, r, b = bounds(c, when)
    c["x"] = max(c["x"] - l, min(x, 240 + c["x"] - r))
    c["y"] = max(c["y"] - t, min(y, 284 + c["y"] - b))


def validate(p, when=DEMO):
    check(
        type(p) is dict
        and p.keys() == {"format", "name", "background", "layers"}
        and p["format"] == FORMAT,
        "Expected OpenPulse face v1",
    )
    check(
        type(p["name"]) is str and 0 < len(p["name"]) <= 64 and p["name"].isprintable(),
        "Invalid name",
    )
    check(
        type(p["layers"]) is list and 1 <= len(p["layers"]) <= 48, "Use 1 to 48 layers"
    )
    background(p["background"])
    for i, c in enumerate(p["layers"], 1):
        check(
            type(c) is dict
            and c.keys() == {"kind", "font", "size", "color", "x", "y", "label"}
            and c["kind"] in KINDS
            and c["font"] in FONTS,
            f"Invalid layer {i}",
        )
        check(
            all(type(c[k]) is int for k in ("x", "y", "size"))
            and (
                24 <= c["size"] <= 240
                if c["kind"] == "analog"
                else 6 <= c["size"] <= 160
            ),
            "Invalid size or coordinates",
        )
        check(
            type(c["color"]) is str and re.fullmatch("#[a-fA-F0-9]{6}", c["color"]),
            "Use #RRGGBB",
        )
        check(
            type(c["label"]) is str
            and re.fullmatch("[ -~]{0,48}", c["label"])
            and (c["kind"] != "label" or c["label"].strip()),
            "Use printable ASCII labels",
        )
        l, t, r, b = bounds(c, when)
        check(0 <= l < r <= 240 and 0 <= t < b <= 284, f"Layer {i} exceeds canvas")
    return p


def load(path):
    return validate(parse(read(path, 512 << 10)))


def save(p, path):
    Path(path).write_text(json.dumps(validate(p), indent=2), encoding="utf8")


def dial(im, c, when):
    n = c["size"]
    m = n * 2
    face = Image.new("RGBA", (2 * m, 2 * m))
    d = ImageDraw.Draw(face)

    def point(i, length):
        a = i * math.pi / 30
        return m + math.sin(a) * m * length, m - math.cos(a) * m * length

    for i in range(60):
        d.line(
            [point(i, 0.85 if i % 5 == 0 else 0.93), point(i, 0.98)],
            c["color"],
            max(2, m // 48) if i % 5 == 0 else 2,
        )
    minute = when.minute + when.second / 60
    for i, length, width, col in [
        ((when.hour % 12) * 5 + minute / 12, 0.49, 13, "white"),
        (minute, 0.76, 20, "white"),
        (when.second, 0.88, 54, c["color"]),
    ]:
        d.line([point(i, -0.13), point(i, length)], col, max(2, m // width))
    radius = m // 19
    d.ellipse((m - radius, m - radius, m + radius, m + radius), c["color"])
    face = face.resize((n, n), Image.Resampling.LANCZOS)
    im.paste(face, bounds(c)[:2], face)


def render(p, when=DEMO):
    validate(p, when)
    im = background(p["background"]).copy()
    d = ImageDraw.Draw(im)
    for c in p["layers"]:
        if c["kind"] == "analog":
            dial(im, c, when)
        else:
            text = content(c, when)
            f = font(c["font"], c["size"])
            a, b, *_ = f.getbbox(text)
            x, y, *_ = bounds(c, when)
            d.text((x - a, y - b), text, c["color"], font=f)
    return im


def rgb565(im, order):
    check(order in ("little", "big"), "Invalid endian")
    pack = struct.Struct("<H" if order == "little" else ">H").pack
    return b"".join(
        pack((r >> 3) << 11 | (g >> 2) << 5 | b >> 3)
        for r, g, b in im.convert("RGB").get_flattened_data()
    )


def inventory(p, when=DEMO):
    im = render(p, when)
    files = {
        "background.png": base64.b64decode(p["background"]),
        "preview.png": png(im),
        "little.raw": rgb565(im, "little"),
        "big.raw": rgb565(im, "big"),
        "layout.json": json.dumps(
            p["layers"], sort_keys=True, separators=(",", ":")
        ).encode(),
    }
    for c in p["layers"]:
        if c["kind"] != "analog":
            files[c["font"] + ".ttf"] = font_bytes(c["font"])
    return {name: digest(data) for name, data in files.items()}
