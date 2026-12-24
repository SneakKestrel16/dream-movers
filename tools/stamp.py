"""Prints a fingerprint of everything one room's bake depends on: stamp.py <room> [options ...]."""

import ast
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    room, *options = sys.argv[1:]
    digest = hashlib.sha256(" ".join(sorted(options)).encode())
    for name in ("blender/shapes.py", "blender/kit.py", "blender/furniture.py", "encode.py"):
        digest.update((HERE / name).read_bytes())
    source = (HERE / "blender" / "rooms.py").read_text(encoding="utf-8")
    for node in ast.parse(source).body:
        # Another room's function does not matter; shared constants and heights do.
        if not isinstance(node, ast.FunctionDef) or node.name in (room, "main"):
            digest.update((ast.get_source_segment(source, node) or "").encode())
    print(digest.hexdigest())


if __name__ == "__main__":
    main()
