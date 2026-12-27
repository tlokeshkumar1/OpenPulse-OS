import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from research import review
from openpulse.constants import ALLOWED_COMMANDS, BLOCKED_COMMANDS

ROOT = Path(__file__).resolve().parents[2]


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "research/evidence.json").read_text())
        self.summary = json.loads((ROOT / "verification_summary.json").read_text())
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "sample"

    def test_scope(self):
        result = review.review(self.data, self.summary)
        self.assertFalse(result["device_writes"])
        self.assertIn("soc", result["unresolved"])
        self.assertIn("recovery", result["unresolved"])

    def test_sdk_contract(self):
        claims = {
            c["field"]: c["value"]
            for c in self.data["observations"]
            if c["source"] == "sdk"
        }
        self.assertEqual(set(claims["ALLOWED_COMMANDS"]), ALLOWED_COMMANDS)
        self.assertEqual(set(claims["BLOCKED_COMMANDS"]), BLOCKED_COMMANDS)
        self.assertNotIn(115, ALLOWED_COMMANDS)

    def test_drift(self):
        self.summary["protocol"] = "unknown"
        with self.assertRaises(ValueError):
            review.review(self.data, self.summary)

    def test_unsupported_claim(self):
        self.data["verified_answers"]["isa"] = {
            "sources": ["product", "sdk"],
            "reviewer": "example",
            "value": "guess",
            "revision": "unknown",
        }
        with self.assertRaises(ValueError):
            review.review(self.data, self.summary)

    def test_prefix_only(self):
        content = b"PK\x03\x04" + bytes(70000)
        self.path.write_bytes(content)
        result = review.fingerprint(self.path)
        self.assertEqual(result["prefix_hint"], "ZIP")
        self.assertEqual(result["target_compatibility"], "unknown")
        self.assertEqual(result["sha256"], hashlib.sha256(content).hexdigest())
        self.assertEqual(self.path.read_bytes(), content)

    def test_unknown(self):
        self.path.write_bytes(b"synthetic")
        self.assertIsNone(review.fingerprint(self.path)["prefix_hint"])

    def test_invalid_file(self):
        self.path.touch()
        for path in [self.path, self.path.parent]:
            with self.assertRaises(ValueError):
                review.fingerprint(path)
        self.path.write_bytes(b"size")
        with patch.object(review, "LIMIT", 3), self.assertRaises(ValueError):
            review.fingerprint(self.path)


class PaletteContrast(unittest.TestCase):
    @staticmethod
    def _parse_palette():
        src = (ROOT / "firmware/src/display.c").read_text()
        block = re.search(r"enum\s*\{([^}]+)\};", src)
        if not block:
            raise AssertionError("Palette enum not found in firmware/src/display.c")
        return {
            name: int(value, 16)
            for name, value in re.findall(r"\b([A-Z]+)\s*=\s*(0x[0-9a-fA-F]+)", block.group(1))
        }

    @staticmethod
    def _rgb565_scaled(pixel):
        return (
            (pixel >> 11) * 255 // 31,
            ((pixel >> 5) & 63) * 255 // 63,
            (pixel & 31) * 255 // 31,
        )

    @staticmethod
    def _rgb565_bit_replicated(pixel):
        r5 = pixel >> 11
        g6 = (pixel >> 5) & 63
        b5 = pixel & 31
        return (
            (r5 << 3) | (r5 >> 2),
            (g6 << 2) | (g6 >> 4),
            (b5 << 3) | (b5 >> 2),
        )

    @staticmethod
    def _contrast_ratio(rgb_a, rgb_b):
        def luminance(rgb):
            channels = []
            for c in rgb:
                s = c / 255.0
                channels.append(s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4)
            return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

        la, lb = luminance(rgb_a), luminance(rgb_b)
        hi, lo = max(la, lb), min(la, lb)
        return (hi + 0.05) / (lo + 0.05)

    def test_dim_meets_wcag_1_4_11_contrast(self):
        palette = self._parse_palette()
        for name in ("INK", "DIM", "MINT", "AMBER"):
            self.assertIn(name, palette)
        for converter_name, convert in (
            ("sim_scaled", self._rgb565_scaled),
            ("bit_replicated", self._rgb565_bit_replicated),
        ):
            dim_rgb = convert(palette["DIM"])
            for target in ("INK", "MINT", "AMBER"):
                ratio = self._contrast_ratio(dim_rgb, convert(palette[target]))
                with self.subTest(converter=converter_name, pair=f"DIM_vs_{target}"):
                    self.assertGreaterEqual(
                        ratio,
                        3.0,
                        f"DIM vs {target} ({converter_name}) contrast {ratio:.2f}:1 < 3.0:1",
                    )

