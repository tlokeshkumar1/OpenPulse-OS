"""Offline host verification. Run at the root with the SDK installed."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FRAMES = {
    "clock": "ec97c5a09c1c3ff5154d52b69e5f1635400304f2dd5e5b868af35595915d7b53",
    "timer": "e052a2d9706ff7555a526dc57e636b9bb31b13e4fd3c41b71765b1885d38d381",
}


def run(*cmd):
    return subprocess.run(cmd, cwd=ROOT, check=True, stdout=sys.stderr)


def suite(path):
    tests = unittest.TestLoader().discover(str(ROOT / path))
    result = unittest.TextTestRunner().run(tests)
    if (
        not result.wasSuccessful()
        or not result.testsRun
        or result.skipped
        or result.expectedFailures
    ):
        raise SystemExit("Incomplete test suite")
    return result.testsRun


def main():
    run(sys.executable, "research/synthetic_sdk.py")
    run(sys.executable, "research/review.py")
    sdk = suite("tests")
    research = suite("research/tests")
    run("make", "-B", "-C", "firmware", "all", "test", "sanitize", "freestanding")
    with tempfile.TemporaryDirectory() as temp:
        for name, expected in FRAMES.items():
            path = Path(temp) / (name + ".ppm")
            run("firmware/build/op-sim", name, str(path))
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise SystemExit(f"Review {name} frame change")
    print(
        json.dumps(
            {
                "environment": "Linux host",
                "sdk_synthetic_passed": sdk,
                "research_passed": research,
                "c_optimized": "passed",
                "c_asan_ubsan": "passed",
                "frame_sha256": FRAMES,
                "hardware_tests_run": 0,
                "target_build": "not attempted",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
