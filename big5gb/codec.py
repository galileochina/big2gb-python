"""Byte-level Big5 <-> GB2312 codec.

The algorithm is intentionally byte-oriented and mirrors the original C
implementation: it never decodes to Unicode, it maps raw double-byte codes
through a pair of lookup tables.  Bytes that are not part of a valid
double-byte sequence are passed through unchanged.

Refactor notes (behaviour-preserving except where noted)
--------------------------------------------------------
* The original Python ``convert_to_big5`` dropped the first byte of an
  invalid pair; this version preserves both bytes, matching the C version.
* Out-of-range table indexes are guarded instead of reading past the buffer.
* A ``data[i + 1]`` lookup on a trailing single byte is guarded.
"""

from __future__ import annotations

from .tables import ConversionTables

BIG5_TO_GB = "big5-to-gb"
GB_TO_BIG5 = "gb-to-big5"
DIRECTIONS = (BIG5_TO_GB, GB_TO_BIG5)

# Valid lead/trail byte ranges, kept identical to the historical code.
BIG5_LEAD = (0xA1, 0xF9)
BIG5_TRAIL = ((0x40, 0x7E), (0xA1, 0xFE))
GB_LEAD = ((0xA1, 0xA9), (0xB0, 0xF7))
GB_TRAIL = (0xA0, 0xFE)


def _in_ranges(value: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(low <= value <= high for low, high in ranges)


def is_lead(byte: int, direction: str) -> bool:
    """Return True when *byte* may start a double-byte code."""
    if direction == BIG5_TO_GB:
        return BIG5_LEAD[0] <= byte <= BIG5_LEAD[1]
    if direction == GB_TO_BIG5:
        return _in_ranges(byte, GB_LEAD)
    raise ValueError(f"unknown direction: {direction!r}")


def bytes_to_gb(data: bytes, tables: ConversionTables) -> bytes:
    """Convert a byte string from Big5 to GB2312."""
    out = bytearray()
    b2g = tables.b2g
    limit = len(b2g)
    i = 0
    size = len(data)

    while i < size:
        ch1 = data[i]
        if not (BIG5_LEAD[0] <= ch1 <= BIG5_LEAD[1]) or i + 1 >= size:
            out.append(ch1)
            i += 1
            continue

        ch2 = data[i + 1]
        if 0x40 <= ch2 <= 0x7E:
            locate = ((ch1 - 0xA1) * 157 + (ch2 - 0x40)) * 2
        elif BIG5_TRAIL[1][0] <= ch2 <= BIG5_TRAIL[1][1]:
            locate = ((ch1 - 0xA1) * 157 + (ch2 - 0xA1) + 63) * 2
        else:
            out.append(ch1)
            out.append(ch2)
            i += 2
            continue

        if 0 <= locate and locate + 1 < limit:
            out.append(b2g[locate])
            out.append(b2g[locate + 1])
        else:
            out.append(ch1)
            out.append(ch2)
        i += 2

    return bytes(out)


def bytes_to_big5(data: bytes, tables: ConversionTables) -> bytes:
    """Convert a byte string from GB2312 to Big5."""
    out = bytearray()
    g2b = tables.g2b
    limit = len(g2b)
    i = 0
    size = len(data)

    while i < size:
        ch1 = data[i]
        if not _in_ranges(ch1, GB_LEAD) or i + 1 >= size:
            out.append(ch1)
            i += 1
            continue

        ch2 = data[i + 1]
        if not (GB_TRAIL[0] <= ch2 <= GB_TRAIL[1]):
            # Preserve both bytes (the historical Python version dropped ch1).
            out.append(ch1)
            out.append(ch2)
            i += 2
            continue

        if 0xA1 <= ch1 <= 0xA9:  # 01-09 区: symbols / digits
            locate = ((ch1 - 0xA1) * 94 + (ch2 - 0xA1)) * 2
        else:                    # 16-87 区: Hanzi
            locate = ((ch1 - 0xB0 + 9) * 94 + (ch2 - 0xA1)) * 2

        if 0 <= locate and locate + 1 < limit:
            out.append(g2b[locate])
            out.append(g2b[locate + 1])
        else:
            out.append(ch1)
            out.append(ch2)
        i += 2

    return bytes(out)


def convert_bytes(data: bytes, direction: str, tables: ConversionTables) -> bytes:
    """Dispatch to the codec for *direction*."""
    if direction == BIG5_TO_GB:
        return bytes_to_gb(data, tables)
    if direction == GB_TO_BIG5:
        return bytes_to_big5(data, tables)
    raise ValueError(f"unknown direction: {direction!r}")
