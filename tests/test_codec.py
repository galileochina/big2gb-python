"""Tests for the byte-level codec."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from big5gb.codec import (  # noqa: E402
    BIG5_TO_GB,
    GB_TO_BIG5,
    bytes_to_big5,
    bytes_to_gb,
    convert_bytes,
)
from big5gb.tables import ConversionTables, TableError  # noqa: E402


@pytest.fixture(scope="module")
def tables():
    return ConversionTables.load()


def test_tables_discovered_from_bundled_etc(tables):
    assert Path(tables.source).name == "etc"
    assert len(tables.b2g) == 27946
    assert len(tables.g2b) == 15228


def test_table_wrong_size_rejected():
    with pytest.raises(TableError):
        ConversionTables(b"\x00" * 10, b"\x00" * 10)


def test_known_big5_to_gb(tables):
    assert bytes_to_gb(bytes.fromhex("a4a4"), tables) == bytes.fromhex("d6d0")
    assert bytes_to_gb(bytes.fromhex("a4a4a4e5"), tables) == bytes.fromhex("d6d0cec4")


def test_known_gb_to_big5(tables):
    assert bytes_to_big5(bytes.fromhex("d6d0"), tables) == bytes.fromhex("a4a4")
    assert bytes_to_big5(bytes.fromhex("d6d0cec4"), tables) == bytes.fromhex("a4a4a4e5")


def test_ascii_passthrough(tables):
    assert bytes_to_gb(b"hello\n", tables) == b"hello\n"
    assert bytes_to_big5(b"hello\n", tables) == b"hello\n"


def test_eof_lead_byte_not_dropped(tables):
    assert bytes_to_gb(bytes.fromhex("a4"), tables) == bytes.fromhex("a4")
    assert bytes_to_big5(bytes.fromhex("d6"), tables) == bytes.fromhex("d6")


def test_invalid_pair_preserves_both_bytes(tables):
    # GB lead 0xD6 with invalid trail 0x20 must not drop the lead byte.
    assert bytes_to_big5(bytes.fromhex("d620"), tables) == bytes.fromhex("d620")
    # Big5 lead 0xA4 with invalid trail 0x20 must not drop the lead byte.
    assert bytes_to_gb(bytes.fromhex("a420"), tables) == bytes.fromhex("a420")


def test_convert_bytes_dispatch(tables):
    assert convert_bytes(bytes.fromhex("a4a4"), BIG5_TO_GB, tables) == bytes.fromhex("d6d0")
    assert convert_bytes(bytes.fromhex("d6d0"), GB_TO_BIG5, tables) == bytes.fromhex("a4a4")
    with pytest.raises(ValueError):
        convert_bytes(b"", "nope", tables)


def test_matches_original_reference_on_random_data(tables):
    """The refactor must reproduce the historical Big5->GB logic byte for byte."""
    import random

    def reference(data: bytes) -> bytes:
        table = tables.b2g
        out = bytearray()
        skip = 0
        for i in range(len(data)):
            ch1 = data[i]
            if skip > 0:
                skip -= 1
                continue
            if not (0xA1 <= ch1 <= 0xF9):
                out.append(ch1)
                continue
            if i + 1 >= len(data):
                out.append(ch1)
                continue
            ch2 = data[i + 1]
            if not (0x40 <= ch2 <= 0x7E or 0xA1 <= ch2 <= 0xFE):
                out.append(ch1)
                out.append(ch2)
                skip = 1
                continue
            locate = (
                ((ch1 - 0xA1) * 157 + (ch2 - 0x40)) * 2
                if 0x40 <= ch2 <= 0x7E
                else ((ch1 - 0xA1) * 157 + (ch2 - 0xA1) + 63) * 2
            )
            out.append(table[locate])
            out.append(table[locate + 1])
            skip = 1
        return bytes(out)

    rng = random.Random(2026)
    for _ in range(300):
        data = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 400)))
        assert bytes_to_gb(data, tables) == reference(data)


def test_chunk_boundary_carries_lead_byte(tables):
    """A double-byte code split across a read boundary is still converted."""
    from io import BytesIO

    from big5gb.fsops import convert_stream

    data = b"abc" + bytes.fromhex("a4a4") + b"xyz"
    src = BytesIO(data)
    dst = BytesIO()
    convert_stream(src, dst, lambda d: bytes_to_gb(d, tables), BIG5_TO_GB, buffer_size=4)
    assert dst.getvalue() == b"abc" + bytes.fromhex("d6d0") + b"xyz"
