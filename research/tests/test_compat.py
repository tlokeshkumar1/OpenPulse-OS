import io
import json
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from research import compat as c


def sample(wide=False, order="<", machine=40):
    ident = b"\x7fELF" + bytes([2 if wide else 1, 1 if order == "<" else 2, 1]) + bytes(9)
    size, stride = (64, 56) if wide else (52, 32)
    header = struct.pack(order + ("HHIQQQIHHHHHH" if wide else "HHIIIIIHHHHHH"),
                         2, machine, 1, 0, size, 0, 0, size, stride, 1, 0, 0, 0)
    ph = (struct.pack(order + "IIQQQQQQ", 1, 5, 0, 0, 0, 4, 8, 1) if wide else
          struct.pack(order + "IIIIIIII", 1, 0, 0, 0, 4, 8, 5, 1))
    return ident + header + ph


def encode(*rows):
    return json.dumps(dict(schema="openpulse/1", observations=rows)).encode()


class Compatibility(unittest.TestCase):
    def setUp(self):
        self.row = dict(source="app", kind="route", identity=dict(c.TARGET, firmware="V1.3.3"),
                        locator="private locator", value="private claim")

    def test_identity(self):
        rows = c.report(encode(self.row, dict(self.row, source="sdk"),
                               dict(self.row, identity={"model": "other"}),
                               dict(self.row, identity={})))
        self.assertEqual([r["scope"] for r in rows], [
            "identifier match only", "generic SDK", "conflicting", "partial or unscoped"])
        self.assertNotIn("private", json.dumps(rows))

    def test_route_separate_from_unit(self):
        self.row["route"] = dict(selectors={"equipment_id": "different"},
                                 market="unknown", app_version="unknown")
        self.assertEqual(c.report(encode(self.row))[0]["route_selectors"]["conflicts"],
                         ["equipment_id"])

    def test_delta(self):
        a = c.inspect(b"abc")
        pkg = dict(sha256=a["sha256"], bytes=3, component="test", release="unknown", type="delta")
        self.row["package"] = pkg
        obs = c.report(encode(self.row), a)[0]
        self.assertTrue(obs["base_missing"] and obs["byte_match"] and obs["digest_match"])
        pkg.update(base="other", bytes=4, sha256="0"*64)
        obs = c.report(encode(self.row), a)[0]
        self.assertFalse(obs["base_matches_target_version"] or obs["byte_match"] or obs["digest_match"])

    def test_strict(self):
        for raw in (b'{"a":1,"a":2}', encode(), encode(dict(self.row, verified=True)),
                    encode(dict(self.row, identity={"equipment_id": 30006}))):
            with self.assertRaises(ValueError):
                c.report(raw)

    def test_elf(self):
        for wide in (False, True):
            for order in ("<", ">"):
                a = c.inspect(sample(wide, order, 243))
                self.assertEqual(a["isa_hint"], "RISC-V")
                self.assertEqual(a["load_segments"][0]["memory_bytes"], 8)
        self.assertEqual(c.inspect(sample(machine=65535))["isa_hint"], "unknown")

    def test_regions(self):
        region = dict(space="virtual", start=0, bytes=8)
        row = dict(self.row, kind="memory", region=region)
        for length, expected in [(8, [0]), (7, [])]:
            region["bytes"] = length
            self.assertEqual(c.report(encode(row), c.inspect(sample()))[0]["contained_segment_indices"], expected)
        region["bytes"] = 1 << 65
        with self.assertRaises(ValueError):
            c.report(encode(row))

    def test_invalid_headers(self):
        for data in [sample()[:-1], b"PK\x03\x04", b"\x7fELF", sample()[:68]+bytes([9])+sample()[69:]]:
            with self.assertRaises(ValueError):
                c.inspect(data)

    def test_directory_only(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("../private.bin", bytes(50000))
        a = c.inspect(buf.getvalue())
        self.assertNotIn("private", json.dumps(a))
        self.assertEqual(a["members"][0]["declared_bytes"], 50000)

    def test_unknown(self):
        self.assertIsNone(c.inspect(b"lark Arm SDK")["prefix_hint"])
        self.assertEqual(c.inspect(b"\x1f\x8b\x08")["prefix_hint"], "gzip")

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sample"
            p.write_bytes(b"123")
            link = p.with_suffix(".link")
            link.symlink_to(p)
            for path, limit in [(link, 3), (p, 2), (Path(d), 3)]:
                with self.assertRaises(ValueError):
                    c.load(path, limit)
            self.assertEqual(c.load(p, 3), b"123")
