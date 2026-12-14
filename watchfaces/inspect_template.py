"""Structural survey only. No resource lookup, extraction or execution."""

import json
import math
from typing import Protocol

from .engine import check, digest, parse, read


class TemplateAdapter(Protocol):
    def inspect(self, document: dict | list) -> dict: ...


class Structure:
    def inspect(self, document):
        stack = [(document, 1)]
        nodes = depth = 0
        fields = {}
        known = {
            "background",
            "numbers",
            "pointers",
            "widgets",
            "preview",
            "font",
            "position",
            "color",
            "md5",
            "size",
            "file",
        }
        while stack:
            item, level = stack.pop()
            nodes += 1
            depth = max(level, depth)
            check(nodes <= 8192 and depth <= 24, "Template complexity limit")
            if type(item) is dict:
                for key, value in item.items():
                    check(len(key) <= 128, "Key too long")
                    if key.lower() in known:
                        fields[key.lower()] = fields.get(key.lower(), 0) + 1
                    stack.append((value, level + 1))
            elif type(item) is list:
                stack.extend((v, level + 1) for v in item)
            elif type(item) is str:
                check(len(item) <= 4096, "String too long")
            elif type(item) is float:
                check(math.isfinite(item), "Invalid number")
        return {"nodes": nodes, "depth": depth, "field_counts": fields}


def inspect(path, adapter: TemplateAdapter | None = None):
    data = read(path, 256 << 10)
    doc = parse(data)
    check(isinstance(doc, (dict, list)), "Expected object or array")
    result = Structure().inspect(doc)
    if adapter is not None:
        result["adapter"] = adapter.inspect(doc)
    return dict(**digest(data), **result, compatibility="unverified")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    try:
        print(json.dumps(inspect(parser.parse_args().path), indent=2))
    except (ValueError, OSError) as e:
        parser.error(str(e))
