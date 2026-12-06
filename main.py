#!/usr/bin/env python3
"""Front-page image entry, 6 December 2026.

Takes the bundled newspaper front page (entry.png) and publishes it to
the directory the grader reads, as entry.png. Before publishing, the
script sanity-checks the image: it must be a JPEG or a PNG, it must fit
inside 1 MiB, and neither side may exceed 1024 pixels. After copying,
the output is read back and compared byte for byte with the source so
a truncated or corrupted copy can never slip through. Any failure
aborts with a message on stderr and a non-zero exit status.

Local check:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""
import hashlib
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "entry.png"
TARGET = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")) / "entry.png"

BYTE_LIMIT = 1_048_576
SIDE_LIMIT = 1024

JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
SOF_MARKERS = frozenset({0xC0, 0xC1, 0xC2})
STANDALONE_MARKERS = frozenset({0xD8, 0xD9}) | frozenset(range(0xD0, 0xD8))


class EntryError(Exception):
    """Anything that makes this entry unpublishable."""


def sniff_format(blob: bytes) -> str:
    """Return "JPEG" or "PNG" from the leading magic bytes."""
    if blob[:3] == JPEG_MAGIC:
        return "JPEG"
    if blob[:8] == PNG_MAGIC:
        return "PNG"
    raise EntryError("unrecognised magic bytes (neither JPEG nor PNG)")


def png_size(blob: bytes) -> tuple[int, int]:
    """Width, height from the PNG IHDR chunk."""
    if len(blob) < 24 or blob[12:16] != b"IHDR":
        raise EntryError("PNG without an IHDR chunk")
    cols = int.from_bytes(blob[16:20], "big")
    rows = int.from_bytes(blob[20:24], "big")
    return cols, rows


def jpeg_size(blob: bytes) -> tuple[int, int]:
    """Width, height by scanning JPEG markers for a start-of-frame."""
    cursor = 2  # skip the SOI marker
    while cursor + 9 <= len(blob):
        if blob[cursor] != 0xFF:
            raise EntryError("broken JPEG marker stream")
        code = blob[cursor + 1]
        if code in SOF_MARKERS:
            rows = int.from_bytes(blob[cursor + 5 : cursor + 7], "big")
            cols = int.from_bytes(blob[cursor + 7 : cursor + 9], "big")
            return cols, rows
        if code in STANDALONE_MARKERS:
            cursor += 2
            continue
        length = int.from_bytes(blob[cursor + 2 : cursor + 4], "big")
        if length < 2:
            raise EntryError("broken JPEG segment length")
        cursor += 2 + length
    raise EntryError("no JPEG start-of-frame segment found")


def measure(blob: bytes, fmt: str) -> tuple[int, int]:
    """Pixel dimensions for a blob of the given format."""
    if fmt == "PNG":
        return png_size(blob)
    return jpeg_size(blob)


def validate(blob: bytes) -> tuple[str, int, int]:
    """Check format, byte size and pixel size; return (format, w, h)."""
    fmt = sniff_format(blob)
    if len(blob) > BYTE_LIMIT:
        raise EntryError(f"{len(blob)} bytes is over the {BYTE_LIMIT}-byte limit")
    width, height = measure(blob, fmt)
    if width > SIDE_LIMIT or height > SIDE_LIMIT:
        raise EntryError(
            f"{width}x{height} is over the {SIDE_LIMIT}x{SIDE_LIMIT} limit"
        )
    return fmt, width, height


def deliver(
    source: Path, target: Path, blob: bytes, expect: tuple[int, int]
) -> None:
    """Copy the image out, then re-check the copy from disk.

    The copy must be byte-identical to the source, and the dimensions
    parsed back out of the copied file must match the dimensions the
    source was validated at.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    copied = target.read_bytes()
    if copied != blob:
        raise EntryError("output copy does not match the source")
    fmt = sniff_format(copied)
    if measure(copied, fmt) != expect:
        raise EntryError("output copy decodes to different dimensions")


def run() -> None:
    """Read, validate, publish and summarise the entry image."""
    blob = SOURCE.read_bytes()
    fmt, width, height = validate(blob)
    deliver(SOURCE, TARGET, blob, (width, height))
    digest = hashlib.sha256(blob).hexdigest()[:16]
    print(
        f"wrote entry.png: {fmt} {width}x{height}, "
        f"{len(blob)} bytes, sha256 {digest}..."
    )


def main() -> int:
    try:
        run()
    except EntryError as exc:
        print(f"entry.png: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"entry.png: I/O error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
