"""Filesystem operations: text detection, streaming conversion, recursion.

Design choices
--------------
* Files are converted in fixed-size chunks so arbitrarily large files work.
* A trailing byte that could start a double-byte code is carried to the next
  chunk, so a pair split across a chunk boundary is still converted.
* ``--convert-binary`` opts into converting binary files; by default binary
  files are copied byte-for-byte.
* Symlinks are not followed when walking a tree (avoids loops and escapes).
"""

from __future__ import annotations

import datetime as _dt
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, Callable

from .codec import BIG5_TO_GB, convert_bytes, is_lead
from .tables import ConversionTables

BUFFER_SIZE = 40960
TEXT_SAMPLE_SIZE = 16000
BINARY_CONTROL_RATIO = 0.30

Converter = Callable[[bytes], bytes]

# Bytes that are allowed even in a "text" file.
_ALLOWED_CONTROL = frozenset((8, 9, 10, 12, 13))  # backspace, tab, LF, FF, CR


def is_text_file(path: str | os.PathLike[str], sample_size: int = TEXT_SAMPLE_SIZE) -> bool:
    """Heuristically detect whether *path* contains text.

    Unlike the historical ``is_text_file`` (whose threshold was effectively
    always true), this rejects files containing NUL bytes or with a high
    proportion of control characters.  High bytes (0x80-0xFF) are considered
    printable because Big5/GB2312 text is entirely made of them.
    """
    with open(path, "rb") as fh:
        sample = fh.read(sample_size)
    if not sample:
        return True
    if 0 in sample:
        return False
    controls = sum(1 for b in sample if b < 32 and b not in _ALLOWED_CONTROL or b == 127)
    return controls / len(sample) <= BINARY_CONTROL_RATIO


def convert_stream(
    src: BinaryIO,
    dst: BinaryIO,
    converter: Converter,
    direction: str,
    buffer_size: int = BUFFER_SIZE,
) -> int:
    """Convert ``src`` into ``dst``; return the number of bytes written."""
    written = 0
    carry = b""
    while True:
        chunk = src.read(buffer_size)
        if not chunk:
            break
        data = carry + chunk
        carry = b""
        # A short read means this is the final chunk: never strip its tail.
        if len(chunk) == buffer_size and data and is_lead(data[-1], direction):
            carry = data[-1:]
            data = data[:-1]
        if data:
            out = converter(data)
            dst.write(out)
            written += len(out)
    if carry:
        out = converter(carry)
        dst.write(out)
        written += len(out)
    return written


@dataclass
class Logger:
    """Timestamped, append-mode logger shared by CLI and filesystem layer."""

    path: str | os.PathLike[str]
    quiet: bool = False
    _fh: BinaryIO | None = field(default=None, init=False, repr=False)

    def __enter__(self) -> "Logger":
        self.open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def open(self) -> None:
        if self._fh is None:
            self._fh = open(self.path, "ab", buffering=0)

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    def log(self, message: str) -> None:
        stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{stamp}] {message}\n".encode("utf-8", errors="replace")
        self.open()
        assert self._fh is not None
        self._fh.write(line)
        if not self.quiet:
            print(message)


@dataclass
class ConvertStats:
    files_converted: int = 0
    files_copied: int = 0
    files_skipped: int = 0
    dirs_created: int = 0
    errors: int = 0


def convert_file(
    source: str | os.PathLike[str],
    destination: str | os.PathLike[str],
    tables: ConversionTables,
    direction: str,
    logger: Logger,
    stats: ConvertStats,
    *,
    convert_binary: bool = False,
) -> None:
    """Convert or copy a single file."""
    source = Path(source)
    destination = Path(destination)

    if source.is_symlink():
        logger.log(f"[SKIP SYMLINK] {source}")
        stats.files_skipped += 1
        return

    text = is_text_file(source)
    should_convert = text or convert_binary
    action = "CONVERT" if should_convert else "COPY BINARY"

    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with open(source, "rb") as src, open(destination, "wb") as dst:
            if should_convert:
                convert_stream(
                    src,
                    dst,
                    lambda data: convert_bytes(data, direction, tables),
                    direction,
                )
            else:
                shutil.copyfileobj(src, dst, BUFFER_SIZE)
    except OSError as exc:
        logger.log(f"[ERROR] {action} {source}: {exc}")
        stats.errors += 1
        return

    logger.log(f"[{action}] {source} -> {destination}")
    if should_convert:
        stats.files_converted += 1
    else:
        stats.files_copied += 1


def convert_tree(
    source: str | os.PathLike[str],
    destination: str | os.PathLike[str],
    tables: ConversionTables,
    direction: str,
    logger: Logger,
    stats: ConvertStats,
    *,
    convert_binary: bool = False,
    overwrite: bool = False,
) -> None:
    """Recursively convert a directory tree, or convert a single file."""
    source = Path(source)
    destination = Path(destination)

    if not source.exists():
        raise FileNotFoundError(f"source does not exist: {source}")

    if source.is_symlink():
        logger.log(f"[SKIP SYMLINK] {source}")
        stats.files_skipped += 1
        return

    if source.is_file():
        if destination.exists() and not overwrite:
            raise FileExistsError(f"destination already exists: {destination}")
        convert_file(
            source, destination, tables, direction, logger, stats,
            convert_binary=convert_binary,
        )
        return

    if not source.is_dir():
        raise ValueError(f"source is neither file nor directory: {source}")

    try:
        destination.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.log(f"[ERROR] create directory {destination}: {exc}")
        stats.errors += 1
        return
    stats.dirs_created += 1
    logger.log(f"[MKDIR] {destination}")

    for child in sorted(source.iterdir()):
        convert_tree(
            child,
            destination / child.name,
            tables,
            direction,
            logger,
            stats,
            convert_binary=convert_binary,
            overwrite=overwrite,
        )
