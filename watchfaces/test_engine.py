import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from PIL import Image

from . import engine as e
from .designs import NAMES, design
from .inspect_template import inspect


class Engine(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "sample"
        self.p = design("JARVIS")

    def test_samples(self):
        seen = set()
        for name in NAMES:
            with self.subTest(name=name):
                im = e.render(design(name))
                self.assertEqual(im.size, (240, 284))
                with Image.open(
                    Path(__file__).parent / "samples" / (name + ".png")
                ) as sample:
                    self.assertEqual(im.tobytes(), sample.tobytes())
                seen.add(im.tobytes())
        self.assertEqual(len(seen), 8)

    def test_roundtrip(self):
        for name in NAMES:
            p = design(name)
            e.save(p, self.path)
            self.assertEqual(p, e.load(self.path))

    def test_rgb(self):
        im = Image.new("RGB", (5, 1))
        im.putdata([(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0)])
        self.assertEqual(e.rgb565(im, "big"), bytes.fromhex("f80007e0001fffff0000"))
        self.assertEqual(e.rgb565(im, "little"), bytes.fromhex("00f8e0071f00ffff0000"))
        self.assertEqual(len(e.rgb565(e.render(self.p), "little")), 136320)

    def test_clock(self):
        for name in NAMES:
            p = design(name)
            later = e.DEMO + timedelta(hours=13, minutes=50)
            self.assertNotEqual(e.render(p).tobytes(), e.render(p, later).tobytes())

    def test_bad_layers(self):
        for key, value in [
            ("size", True),
            ("size", 0),
            ("size", 161),
            ("x", -1),
            ("y", 284),
            ("font", "../font"),
            ("color", "white"),
            ("kind", "ble"),
            ("label", "\n"),
        ]:
            c = self.p["layers"][0].copy()
            c[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                e.validate(dict(self.p, layers=[c]))

    def test_bad_project(self):
        for p in [
            dict(self.p, format="other"),
            dict(self.p, layers=[]),
            dict(self.p, background="!!!!"),
            dict(self.p, layers=self.p["layers"] * 10),
        ]:
            with self.assertRaises(ValueError):
                e.validate(p)

    def test_all_components_clamp(self):
        for k in e.KINDS:
            c = e.layer(k, 120, 142, 30, label="Demo")
            for x, y in [(500, 500), (-1, -1)]:
                e.clamp(c, x, y)
                e.render(dict(self.p, layers=[c]))

    def test_background(self):
        for fmt in ("PNG", "JPEG"):
            Image.new("RGB", (400, 200), "red").save(self.path, fmt)
            p = dict(self.p, background=e.import_background(self.path))
            self.assertGreater(e.render(p).getpixel((0, 0))[0], 250)
        with self.assertRaises(ValueError):
            e.validate(dict(self.p, background=e.encode(Image.new("RGB", (1, 1)))))

    def test_inventory(self):
        inv = e.inventory(self.p)
        self.assertEqual(inv["preview.png"], e.digest(e.png(e.render(self.p))))
        self.assertEqual(inv["big.raw"]["bytes"], 136320)
        self.assertIn("SansMono.ttf", inv)
        self.assertEqual(e.digest(b"abc")["md5"], "900150983cd24fb0d6963f7d28e17f72")
        self.assertEqual(
            e.digest(b"abc")["sha256"],
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_inspect(self):
        class Adapter:
            def inspect(self, doc):
                return len(doc["widgets"])

        data = b'{"widgets":[{"file":"../private"}],"md5":"redacted"}'
        self.path.write_bytes(data)
        result = inspect(self.path, Adapter())
        self.assertEqual(result["adapter"], 1)
        self.assertEqual(result["field_counts"]["file"], 1)
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(self.path.read_bytes(), data)

    def test_limits(self):
        for data in [
            b"[] " * 100000,
            b'{"x":0,"x":1}',
            b"[" * 25 + b"]" * 25,
            b"[1e999]",
            b"[NaN]",
            b"null",
            b'["' + b"a" * 4097 + b'"]',
            b"[0" + b",0" * 8192 + b"]",
        ]:
            self.path.write_bytes(data)
            with self.assertRaises(ValueError):
                inspect(self.path)
