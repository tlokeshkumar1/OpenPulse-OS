"""Check the evidence ledger offline or fingerprint an explicitly supplied local file."""

import argparse
import hashlib
import json
from pathlib import Path

FIELDS = {
    "board_revision",
    "soc",
    "isa",
    "package",
    "boot",
    "memory",
    "recovery",
    "backup",
    "toolchain",
    "rtos",
    "panel",
}
SIGNATURES = (
    (b"PK\x03\x04", "ZIP"),
    (b"\x1f\x8b", "gzip"),
    (b"\x7fELF", "ELF"),
    (b"\xfd7zXZ\x00", "XZ"),
)
LIMIT = 128 * 1024 * 1024


def fingerprint(path):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= LIMIT:
        raise ValueError("Expected a regular nonempty file at most 128 MiB")
    digest = hashlib.sha256()
    length = 0
    magic = None
    with path.open("rb") as stream:
        while block := stream.read(65536):
            if length == 0:
                magic = next(
                    (name for prefix, name in SIGNATURES if block.startswith(prefix)),
                    None,
                )
            length += len(block)
            if length > LIMIT:
                raise ValueError("Size limit exceeded")
            digest.update(block)
    if length != path.stat().st_size or not length:
        raise ValueError("File changed during intake")
    return {
        "bytes": length,
        "sha256": digest.hexdigest(),
        "prefix_hint": magic,
        "authenticity": "unchecked",
        "target_compatibility": "unknown",
    }


def review(data, summary):
    if set(data["questions"]) != FIELDS:
        raise ValueError("Unexpected research scope")
    for claim in data["observations"]:
        if claim["source"] not in data["sources"]:
            raise ValueError("Missing provenance")
        if claim["source"] == "summary" and summary[claim["field"]] != claim["value"]:
            raise ValueError("Summary drift")
    for key, answer in data["verified_answers"].items():
        sources = set(answer["sources"])
        if (
            key not in FIELDS
            or not answer["value"]
            or not answer["revision"]
            or not answer["reviewer"]
        ):
            raise ValueError("Incomplete answer")
        if len(sources) < 2 or not sources.issubset(data["sources"]):
            raise ValueError("Independent citations required")
        if any(
            data["sources"][k]["kind"]
            not in {
                "board observation",
                "vendor technical document",
                "authorized artifact analysis",
            }
            for k in sources
        ):
            raise ValueError(
                "Product marketing, synthetic inputs and host SDK cannot establish hardware details"
            )
    return {
        "scope": data["scope"],
        "unresolved": sorted(FIELDS - data["verified_answers"].keys()),
        "execution": "host simulation only",
        "device_writes": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--inspect",
        type=Path,
        help="Fingerprint a local regular file without unpacking it",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if args.inspect:
        report = fingerprint(args.inspect)
    else:
        report = review(
            json.loads((root / "evidence.json").read_text()),
            json.loads((root.parent / "verification_summary.json").read_text()),
        )
    print(json.dumps(report, indent=2))
