"""Offline screening of authorized artifacts and normalized notebook observations."""
import argparse
import hashlib
import io
import json
import re
import struct
import zipfile
from pathlib import Path

TARGET = dict(product="Noise ColorFit Pulse 2 Max", model="NSW-63",
              equipment_id="30006", ble_model="lark", firmware="1.3.3", protocol="Apricot")
MACHINES = {3: "x86", 8: "MIPS", 40: "Arm", 62: "x86-64", 83: "AVR",
            94: "Xtensa", 183: "AArch64", 243: "RISC-V"}
LIMIT = 128 << 20


def require(condition):
    if not condition:
        raise ValueError("invalid or unsupported input")


def load(path, limit):
    require(not path.is_symlink() and path.is_file())
    size = path.stat().st_size
    require(0 < size <= limit)
    with path.open("rb") as stream:
        data = stream.read(size + 1)
    require(len(data) == size)
    return data


def elf(data):
    require(len(data) >= 16 and data[4] in (1, 2) and data[5] in (1, 2) and data[6] == 1)
    wide = data[4] == 2
    order = "<" if data[5] == 1 else ">"
    header = struct.Struct(order + ("HHIQQQIHHHHHH" if wide else "HHIIIIIHHHHHH"))
    program = struct.Struct(order + ("IIQQQQQQ" if wide else "IIIIIIII"))
    kind, machine, version, entry, offset, _, flags, size, stride, count, *_ = header.unpack_from(data, 16)
    require(version == 1 and size == header.size + 16 and count <= 256)
    require(not count or (stride == program.size and size <= offset and
                          offset + count * stride <= len(data)))
    segments = []
    bits = 64 if wide else 32
    for i in range(count):
        fields = program.unpack_from(data, offset + stride * i)
        if fields[0] != 1:
            continue
        if wide:
            _, mode, pos, va, pa, disk, mem, align = fields
        else:
            _, pos, va, pa, disk, mem, mode, align = fields
        require(disk <= mem and pos + disk <= len(data) and va + mem <= 1 << bits)
        require(align <= 1 or (align & (align - 1) == 0 and (va - pos) % align == 0))
        segments.append(dict(file_offset=pos, virtual=va, physical_field=pa,
                             file_bytes=disk, memory_bytes=mem, flags=mode))
    return dict(format="ELF", bits=bits, endian="little" if order == "<" else "big",
                machine=machine, isa_hint=MACHINES.get(machine, "unknown"), type=kind,
                flags=flags, entry_field=entry, load_segments=segments)


def archive(data):
    # Bound the central directory before constructing ZipInfo objects.
    end = data.rfind(b"PK\x05\x06", max(0, len(data) - 65557))
    require(end >= 0)
    disk, start, here, total, size, pos, comment = struct.unpack_from("<4H2IH", data, end + 4)
    require(disk == start == 0 and here == total <= 512 and size <= 262144
            and pos + size == end and end + 22 + comment == len(data))
    require(data[max(0, end-20):end-16] != b"PK\x06\x07")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(len(z.infolist()) == total)
        entries = []
        for item in z.infolist():
            suffix = Path(item.filename).suffix.lower()
            entries.append(dict(kind=suffix if suffix in
                                {".xml", ".json", ".bin", ".hex", ".elf", ".sig", ".img", ".dat"}
                                else "other", encrypted=bool(item.flag_bits & 1),
                                method=item.compress_type, declared_bytes=item.file_size,
                                compressed_bytes=item.compress_size))
    return dict(format="ZIP directory", members=entries)


def inspect(data):
    result = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if data.startswith(b"\x7fELF"):
        result.update(elf(data))
    elif data.startswith((b"PK\x03\x04", b"PK\x05\x06")):
        result.update(archive(data))
    else:
        hints = {b"\x1f\x8b\x08": "gzip", b"\xfd7zXZ\0": "XZ", b"\x28\xb5\x2f\xfd": "Zstandard",
                 b"\x04\x22\x4d\x18": "LZ4", b"\xd0\x0d\xfe\xed": "flattened device tree"}
        result["prefix_hint"] = next((v for k, v in hints.items() if data.startswith(k)), None)
    return result


def unique(pairs):
    require(len(pairs) == len(dict(pairs)))
    return dict(pairs)


def compare(identity):
    require(isinstance(identity, dict) and identity.keys() <= TARGET.keys())
    mismatch = []
    for key, value in identity.items():
        require(type(value) is str)
        if key == "firmware":
            value = value.removeprefix("V")
        if value != TARGET[key]:
            mismatch.append(key)
    return dict(missing=sorted(TARGET.keys() - identity.keys()), conflicts=sorted(mismatch))


def report(data, artifact=None):
    root = json.loads(data.decode("utf8"), object_pairs_hook=unique)
    require(isinstance(root, dict) and root.keys() == {"schema", "observations"}
            and root["schema"] == "openpulse/1")
    rows = root["observations"]
    require(isinstance(rows, list) and 1 <= len(rows) <= 1000)
    output = []
    for index, row in enumerate(rows):
        require(isinstance(row, dict) and row.keys() <= {
            "source", "locator", "identity", "revision", "kind", "value", "package", "region", "route"})
        source, kind = row["source"], row["kind"]
        require(source in ("sdk", "app", "vendor", "board", "artifact"))
        require(kind in ("soc", "route", "boot", "memory", "driver", "backup", "recovery",
                         "toolchain", "rtos", "isa"))
        for key in ("locator", "value", "revision"):
            if key != "revision" or key in row:
                require(isinstance(row[key], str) and 0 < len(row[key].strip()) <= 512)
        match = compare(row["identity"])
        scope = "identifier match only"
        if match["conflicts"]:
            scope = "conflicting"
        elif source == "sdk":
            scope = "generic SDK"
        elif match["missing"]:
            scope = "partial or unscoped"
        obs = dict(index=index, source=source, kind=kind, scope=scope,
                   revision_supplied="revision" in row, **match)
        if "region" in row:
            region = row["region"]
            require(kind == "memory" and isinstance(region, dict)
                    and region.keys() == {"start", "bytes", "space"})
            start, length = region["start"], region["bytes"]
            require(type(start) is type(length) is int and start >= 0 and length > 0
                    and start + length <= 1 << 64)
            require(region["space"] in ("virtual", "physical"))
            if artifact and "load_segments" in artifact:
                field = "virtual" if region["space"] == "virtual" else "physical_field"
                obs["contained_segment_indices"] = [
                    i for i, seg in enumerate(artifact["load_segments"])
                    if seg["memory_bytes"] and start <= seg[field]
                    and seg[field] + seg["memory_bytes"] <= start + length]
        if "route" in row:
            route = row["route"]
            require(kind == "route" and isinstance(route, dict)
                    and route.keys() == {"selectors", "app_version", "market"})
            for key in ("app_version", "market"):
                require(isinstance(route[key], str) and route[key].strip())
            obs["route_selectors"] = compare(route["selectors"])
            obs["route_fields"] = sorted(route["selectors"])
        if "package" in row:
            pkg = row["package"]
            require(isinstance(pkg, dict) and pkg.keys() <= {
                "sha256", "bytes", "component", "release", "type", "base"})
            require(pkg["type"] in ("full", "delta", "unknown"))
            require(type(pkg["bytes"]) is int and pkg["bytes"] > 0)
            require(re.fullmatch("[a-fA-F0-9]{64}", pkg["sha256"]))
            for key in ("component", "release"):
                require(isinstance(pkg[key], str) and pkg[key].strip())
            if "base" in pkg:
                require(isinstance(pkg["base"], str) and pkg["base"].strip())
            obs.update(package_type=pkg["type"], base_missing=pkg["type"] == "delta"
                       and "base" not in pkg, byte_match=None, digest_match=None)
            if "base" in pkg:
                obs["base_matches_target_version"] = pkg["base"].removeprefix("V") == TARGET["firmware"]
            if artifact:
                obs.update(byte_match=pkg["bytes"] == artifact["bytes"],
                           digest_match=pkg["sha256"].lower() == artifact["sha256"])
        output.append(obs)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if not (args.artifact or args.report):
        parser.error("supply --artifact and/or --report")
    result = dict(authenticity="unchecked", hardware="unconfirmed")
    try:
        if args.artifact:
            result["artifact"] = inspect(load(args.artifact, LIMIT))
        if args.report:
            data = load(args.report, 2 << 20)
            result["report_sha256"] = hashlib.sha256(data).hexdigest()
            result["observations"] = report(data, result.get("artifact"))
    except (ValueError, OSError, TypeError, KeyError, RecursionError, struct.error,
            zipfile.BadZipFile, NotImplementedError, IndexError, OverflowError):
        parser.error("invalid, oversized or unsupported input, see research/PHYSICAL.md")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
