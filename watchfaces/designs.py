"""Original layouts inspired by firmware/watchfaces/faces.c."""

import math
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw

from .engine import FORMAT, SIZE, encode, font, layer, render

NAMES = ("JARVIS", "Ultra", "Classic", "Minimal", "Fitness", "Matrix", "Retro", "Photo")
white = "#F2F6FF"
ice = "#58E9FF"
mono = "SansMono"


def design(name):
    if name not in NAMES:
        raise ValueError("Unknown design")
    im = Image.new("RGB", SIZE, "#070C16")
    d = ImageDraw.Draw(im)
    layers = []
    rng = Random(30006)

    def put(kind, x, y, size, color=white, face="Sans-Bold"):
        layers.append(layer(kind, x, y, size, color, face))

    def text(s, x, y, size=11, color=white, face=mono):
        layers.append(layer("label", x, y, size, color, face, s))

    if name == "JARVIS":
        for r, width, col in [
            (110, 1, "#104359"),
            (98, 5, ice),
            (89, 1, "#1B879F"),
            (76, 2, "#20516B"),
        ]:
            for angle in range(0, 360, 90):
                d.arc(
                    (120 - r, 142 - r, 120 + r, 142 + r),
                    angle + 7,
                    angle + 82,
                    col,
                    width,
                )
        for i in range(120):
            a = math.pi * i / 60

            def pt(r, a=a):
                return (120 + math.sin(a) * r, 142 + math.cos(a) * r)

            d.line(
                [pt(108), pt(100 if i % 5 == 0 else 105)],
                ice if i % 5 == 0 else "#317185",
            )
        text("J A R V I S", 120, 96, 12, ice)
        put("time", 120, 140, 49)
        put("date", 120, 185, 15, ice, mono)
        text("PWR", 30, 18, 10, ice)
        put("battery", 68, 18, 12)
        text("SYS   /   01", 183, 18, 10, ice)
        text("STEPS", 91, 267, 11, ice)
        put("steps", 147, 267, 13)
    elif name == "Ultra":
        text("U L T R A", 53, 23, 12, "#FF743F")
        put("battery", 202, 23, 14)
        put("time", 120, 77, 68)
        for i, (kind, label, col) in enumerate(
            [
                ("pulse", "BPM", "#FF746D"),
                ("oxygen", "OXYGEN", "#4CDBFF"),
                ("steps", "STEPS", "#ADFF62"),
                ("calories", "KCAL", "#FFB654"),
            ]
        ):
            x, y = 64 + i % 2 * 112, 156 + i // 2 * 76
            d.rounded_rectangle((x - 52, y - 34, x + 52, y + 34), 15, "#182230")
            text(label, x, y - 15, 11, col)
            put(kind, x, y + 10, 24)
    elif name == "Classic":
        gold = "#DFB77F"
        d.ellipse((6, 28, 234, 256), outline="#665638", width=2)
        put("analog", 120, 142, 218, gold)
        text("OpenPulse", 120, 97, 14, gold, "Serif")
        put("date", 132, 184, 14, gold, mono)
        text("AUTOMATIC", 120, 267, 10, gold)
    elif name == "Minimal":
        im.paste("#EDEBE3", (0, 0, *SIZE))
        ink = "#171C20"
        put("hour", 98, 77, 124, ink)
        put("minute", 140, 207, 124, ink)
        d.ellipse((191, 29, 214, 52), "#FA542B")
        put("date", 205, 108, 10, ink, mono)
        text("OP", 27, 251, 14, ink)
    elif name == "Fitness":
        for i, (col, progress, kind, label) in enumerate(
            [
                ("#FA536F", 0.83, "calories", "KCAL"),
                ("#C3FA44", 0.69, "steps", "STEPS"),
                ("#51DFFF", 0.54, "pulse", "BPM"),
            ]
        ):
            r = 81 - i * 17
            box = (94 - r, 140 - r, 94 + r, 140 + r)
            d.ellipse(box, outline="#202A37", width=13)
            d.arc(box, -90, progress * 360 - 90, col, 13)
            a = progress * math.tau - math.pi / 2
            x, y = 94 + (r - 6) * math.cos(a), 140 + (r - 6) * math.sin(a)
            d.ellipse((x - 6, y - 6, x + 6, y + 6), col)
            text(label, 205, 81 + i * 47, 10, col)
            put(kind, 205, 99 + i * 47, 15)
        put("time", 94, 140, 21)
        text("ACTIVITY", 59, 26, 14)
        put("date", 193, 26, 14, white, mono)
        put("distance", 120, 252, 20)
    elif name == "Matrix":
        im.paste("#03150F", (0, 0, *SIZE))
        for x in range(3, 240, 12):
            for y in range(-4, 284, 15):
                d.text(
                    (x, y),
                    rng.choice("01"),
                    rng.choice(["#075339", "#062F26", "#148556", "#04402B"]),
                    font=font(mono, 12),
                )
        d.rectangle((0, 78, 239, 206), "#03150F")
        green = "#6DFF9D"
        text("P U L S E   /   0 1", 120, 95, 11, green)
        put("time", 120, 141, 67, green, mono)
        put("date", 95, 189, 13, green, mono)
        put("seconds", 179, 189, 13, white, mono)
    elif name == "Retro":
        ink = "#243023"
        d.rounded_rectangle((10, 15, 229, 268), 26, "#BCCA80")
        d.rounded_rectangle((18, 23, 221, 260), 20, outline=ink, width=2)
        d.line((30, 79, 210, 79), ink, 2)
        d.line((30, 197, 210, 197), ink, 2)
        text("PULSE DIGITAL", 120, 52, 17, ink)
        put("time", 120, 127, 57, ink, mono)
        put("date", 85, 174, 17, ink, mono)
        put("seconds", 183, 174, 17, ink, mono)
        text("BAT", 59, 229, 14, ink)
        put("battery", 110, 229, 17, ink, mono)
        for i in range(4):
            d.rectangle((158 + 10 * i, 235 - i * 4, 165 + 10 * i, 238), ink)
    else:
        for y in range(284):
            u = min(y / 190, 1)
            d.line(
                (0, y, 239, y),
                tuple(
                    int(a + (b - a) * u) for a, b in zip((29, 24, 81), (255, 137, 99))
                ),
            )
        for _ in range(56):
            d.point((rng.randrange(240), rng.randrange(128)), "#DFB9FF")
        d.ellipse((131, 123, 193, 185), "#FFECA9")
        for i, col in enumerate(["#995379", "#623F78", "#372855", "#161632"]):
            ridge = [
                (x, 166 + i * 25 + 18 * math.sin(x / 33 + i * 2) + rng.random() * 5)
                for x in range(241)
            ]
            d.polygon([(0, 284), *ridge, (240, 284)], col)
        put("time", 120, 55, 56)
        put("date", 120, 99, 15, white, mono)
        text("E V E N I N G", 120, 259, 11)
    return {"format": FORMAT, "name": name, "background": encode(im), "layers": layers}


if __name__ == "__main__":
    path = Path(__file__).parent / "samples"
    path.mkdir(exist_ok=True)
    sheet = Image.new("RGB", (1000, 592), "#303643")
    for i, name in enumerate(NAMES):
        im = render(design(name))
        im.save(path / (name + ".png"))
        sheet.paste(im, (5 + i % 4 * 250, 6 + i // 4 * 296))
    sheet.save(path / "gallery.png")
