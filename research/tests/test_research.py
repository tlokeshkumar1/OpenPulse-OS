import hashlib
import json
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
