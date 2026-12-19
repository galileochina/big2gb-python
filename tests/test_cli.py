"""End-to-end CLI tests."""

import shutil
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from big5gb.cli import run  # noqa: E402


@pytest.fixture
def tmp_path():
    """A workspace-local temp directory (avoids pytest/system-temp conflicts)."""
    base = ROOT / "tests" / ".tmp"
    base.mkdir(parents=True, exist_ok=True)
    path = base / uuid.uuid4().hex
    path.mkdir()
    yield path
    shutil.rmtree(path, ignore_errors=True)


def test_single_file_roundtrip(tmp_path):
    src = tmp_path / "in.txt"
    src.write_bytes(b"hello " + bytes.fromhex("a4a4") + b"\n")
    out = tmp_path / "out.txt"
    log = tmp_path / "convert.log"

    assert run(["-d", "big5-to-gb", "-l", str(log), "-q", str(src), str(out)]) == 0
    assert out.read_bytes() == b"hello " + bytes.fromhex("d6d0") + b"\n"

    back = tmp_path / "back.txt"
    assert run(["-d", "gb-to-big5", "-l", str(log), "-q", str(out), str(back)]) == 0
    assert back.read_bytes() == src.read_bytes()
    assert log.exists() and b"Starting conversion" in log.read_bytes()


def test_directory_recursion(tmp_path):
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    (src / "a.txt").write_bytes(bytes.fromhex("a4a4"))
    (src / "sub" / "b.txt").write_bytes(bytes.fromhex("a4e5"))
    out = tmp_path / "out"

    assert run(["-l", str(tmp_path / "c.log"), "-q", str(src), str(out)]) == 0
    assert (out / "a.txt").read_bytes() == bytes.fromhex("d6d0")
    assert (out / "sub" / "b.txt").read_bytes() == bytes.fromhex("cec4")


def test_binary_file_copied_unchanged(tmp_path):
    src = tmp_path / "blob.bin"
    src.write_bytes(b"\x00\x01\x02" + bytes.fromhex("a4a4"))
    out = tmp_path / "out.bin"

    assert run(["-l", str(tmp_path / "c.log"), "-q", str(src), str(out)]) == 0
    assert out.read_bytes() == src.read_bytes()


def test_refuses_overwrite_without_force(tmp_path):
    src = tmp_path / "in.txt"
    src.write_bytes(b"x")
    out = tmp_path / "out.txt"
    out.write_bytes(b"old")
    assert run(["-l", str(tmp_path / "c.log"), "-q", str(src), str(out)]) != 0
    assert out.read_bytes() == b"old"
    assert run(["-f", "-l", str(tmp_path / "c.log"), "-q", str(src), str(out)]) == 0
    assert out.read_bytes() == b"x"


def test_version_and_help(capsys):
    with pytest.raises(SystemExit) as exc:
        run(["--version"])
    assert exc.value.code == 0
    assert "1.0.0" in capsys.readouterr().out
