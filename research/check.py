"""Offline host verification. Run at the root with the SDK installed."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FRAMES = {
    "clock": "20ed9c489fe3da7bfad9efff1792a93ed4d28284afdea529962156611f2bfbfc",
    "timer": "3d90aad3a1b3f190667c02befc8a67bac0c468c8f86dd2191d3cbf02527c73c3",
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
    run(
        "make",
        "-B",
        "-C",
        "firmware",
        "all",
        "test",
        "sanitize",
        "freestanding",
        "jarvis-test",
        "jarvis-sanitize",
        "smoke",
    )
    with tempfile.TemporaryDirectory() as temp:
        for name, expected in FRAMES.items():
            path = Path(temp) / (name + ".ppm")
            run("firmware/build/op-sim", name, str(path))
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise SystemExit(f"Review {name} frame change")
        env = {**os.environ, "SDL_VIDEODRIVER": "dummy"}
        subprocess.run(
            ["firmware/build/jarvis", "--frames", temp],
            cwd=ROOT,
            env=env,
            check=True,
            stdout=sys.stderr,
        )
        frames = list(Path(temp).glob("*.bmp"))
        if len(frames) != 45:
            raise SystemExit("Incomplete display traversal")
        subprocess.run(
            ["firmware/build/jarvis", "--photo", str(Path(temp) / "00.bmp"), "--smoke"],
            cwd=ROOT,
            env=env,
            check=True,
            stdout=sys.stderr,
        )
    print(
        json.dumps(
            {
                "environment": "Linux host",
                "sdk_synthetic_passed": sdk,
                "research_passed": research,
                "c_optimized": "passed",
                "jarvis_optimized": "passed",
                "jarvis_asan_ubsan": "passed",
                "sdl_dummy_frames": len(frames),
                "sdl_synthetic_photo": "passed",
                "sdl_settings_recovery": "passed",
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
