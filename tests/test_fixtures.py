"""Integration tests using the bundled Firebird BBS site snapshots.

The two fixtures are the same BBS site archived once in Big5 and once in
GB2312. Converting a file from the Big5 archive must reproduce the matching
file in the GB archive byte for byte.
"""

import shutil
import sys
import tarfile
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from big5gb.cli import run  # noqa: E402
from big5gb.codec import bytes_to_gb  # noqa: E402
from big5gb.tables import ConversionTables  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
BIG5_ARCHIVE = FIXTURES / "FB30LiteBIG5.tar.gz"
GB_ARCHIVE = FIXTURES / "FB30LiteGB.tar.gz"

# Same relative file in each archive, differing only by encoding.
SAMPLE = "0Announce/bbslist/today"


@pytest.fixture
def tmp_path():
    """A workspace-local temp directory (avoids pytest/system-temp conflicts)."""
    base = ROOT / "tests" / ".tmp"
    base.mkdir(parents=True, exist_ok=True)
    path = base / uuid.uuid4().hex
    path.mkdir()
    yield path
    shutil.rmtree(path, ignore_errors=True)


def _extract(archive, member, dest):
    """Extract one member, normalizing the archive's root directory."""
    with tarfile.open(archive, "r:gz") as tf:
        matches = [m for m in tf.getmembers() if m.isfile() and m.name.endswith("/" + member)]
        assert matches, f"{member} not found in {archive.name}"
        data = tf.extractfile(matches[0]).read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def test_fixture_archives_exist():
    assert BIG5_ARCHIVE.is_file()
    assert GB_ARCHIVE.is_file()


def test_big5_fixture_converts_to_gb_fixture(tmp_path):
    big5 = tmp_path / "big5.txt"
    gb = tmp_path / "gb.txt"
    _extract(BIG5_ARCHIVE, SAMPLE, big5)
    _extract(GB_ARCHIVE, SAMPLE, gb)

    tables = ConversionTables.load()
    assert bytes_to_gb(big5.read_bytes(), tables) == gb.read_bytes()


def test_fixture_conversion_through_cli(tmp_path):
    big5 = tmp_path / "big5.txt"
    gb = tmp_path / "gb.txt"
    out = tmp_path / "out.txt"
    _extract(BIG5_ARCHIVE, SAMPLE, big5)
    _extract(GB_ARCHIVE, SAMPLE, gb)

    assert run(["-d", "big5-to-gb", "-l", str(tmp_path / "c.log"), "-q", str(big5), str(out)]) == 0
    assert out.read_bytes() == gb.read_bytes()
