#!/usr/bin/env python3
"""News-image entry for 6 December 2026.

Copies the bundled front-page image (entry.png) to the grader's output
directory as entry.png, then verifies the copy: the file's magic bytes
are JPEG or PNG, its size is at most 1 MiB, its dimensions are at most
1024 by 1024 pixels, and the copy is byte-identical
to the source. Exits non-zero on any mismatch.

Run locally:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""
import hashlib
import os
import shutil
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
OUT = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
MAX_BYTES = 1_048_576
MAX_SIDE = 1024

JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def image_size(data: bytes, kind: str) -> tuple[int, int]:
    """Width and height from the PNG IHDR chunk or a JPEG SOF marker."""
    if kind == "PNG":
        if len(data) < 24 or data[12:16] != b"IHDR":
            raise ValueError("not a PNG with an IHDR chunk")
        return (
            int.from_bytes(data[16:20], "big"),
            int.from_bytes(data[20:24], "big"),
        )
    # JPEG: walk the markers until a start-of-frame (SOF0/SOF1/SOF2) segment.
    pos = 2
    while pos + 9 <= len(data):
        if data[pos] != 0xFF:
            raise ValueError("corrupt JPEG marker stream")
        marker = data[pos + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            height = int.from_bytes(data[pos + 5 : pos + 7], "big")
            width = int.from_bytes(data[pos + 7 : pos + 9], "big")
            return width, height
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        seg_len = int.from_bytes(data[pos + 2 : pos + 4], "big")
        if seg_len < 2:
            raise ValueError("corrupt JPEG segment length")
        pos += 2 + seg_len
    raise ValueError("no JPEG SOF marker found")


def main() -> int:
    with open(SRC, "rb") as f:
        data = f.read()
    if data[:3] == JPEG_MAGIC:
        kind = "JPEG"
    elif data[:8] == PNG_MAGIC:
        kind = "PNG"
    else:
        print("entry.png: unknown magic bytes (not JPEG or PNG)", file=sys.stderr)
        return 1
    if len(data) > MAX_BYTES:
        print(f"entry.png: {len(data)} bytes exceeds {MAX_BYTES}", file=sys.stderr)
        return 1
    try:
        width, height = image_size(data, kind)
    except ValueError as exc:
        print(f"entry.png: {exc}", file=sys.stderr)
        return 1
    if width > MAX_SIDE or height > MAX_SIDE:
        print(f"entry.png: {width}x{height} exceeds {MAX_SIDE}x{MAX_SIDE}", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    shutil.copyfile(SRC, OUT)
    with open(OUT, "rb") as f:
        copied = f.read()
    if copied != data:
        print("entry.png: copy differs from source", file=sys.stderr)
        return 1
    print(
        f"copied entry.png ({kind}, {width}x{height}, {len(data)} bytes, "
        f"sha256 {hashlib.sha256(data).hexdigest()[:16]}...)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
