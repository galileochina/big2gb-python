"""Loading and validation of the Big5 <-> GB2312 mapping tables.

Two binary tables are shipped with the project:

``etc/b2g_table``
    27946 bytes = 13973 pairs, indexed by a Big5 double-byte code.
``etc/g2b_table``
    15228 bytes = 7614 pairs, indexed by a GB2312 double-byte code.

The byte order is little-endian in the sense that the two bytes of each
mapping are stored consecutively (first byte, then second byte).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Sequence

B2G_TABLE_NAME = "b2g_table"
G2B_TABLE_NAME = "g2b_table"

B2G_PAIRS = 13973
G2B_PAIRS = 7614
B2G_SIZE = B2G_PAIRS * 2  # 27946
G2B_SIZE = G2B_PAIRS * 2  # 15228


class TableError(RuntimeError):
    """Raised when a mapping table cannot be found or has an invalid size."""


def _candidate_dirs(explicit: str | os.PathLike[str] | None) -> Iterable[Path]:
    """Yield directories to search, in priority order."""
    if explicit is not None:
        yield Path(explicit).expanduser()
        return

    env = os.environ.get("BIG5GB_TABLE_DIR")
    if env:
        yield Path(env).expanduser()

    # Table directories bundled next to the package / launcher.
    here = Path(__file__).resolve()
    yield here.parent.parent / "etc"   # installed package layout
    yield here.parent / "etc"          # flattened layout
    yield Path.cwd() / "etc"           # legacy behaviour (CWD-relative)
    yield Path.cwd()


class ConversionTables:
    """Immutable pair of Big5->GB and GB->Big5 lookup tables."""

    __slots__ = ("b2g", "g2b", "source")

    def __init__(self, b2g: bytes, g2b: bytes, source: str = "memory") -> None:
        if len(b2g) != B2G_SIZE:
            raise TableError(
                f"{B2G_TABLE_NAME}: expected {B2G_SIZE} bytes, got {len(b2g)}"
            )
        if len(g2b) != G2B_SIZE:
            raise TableError(
                f"{G2B_TABLE_NAME}: expected {G2B_SIZE} bytes, got {len(g2b)}"
            )
        self.b2g = bytes(b2g)
        self.g2b = bytes(g2b)
        self.source = source

    @classmethod
    def load(
        cls,
        table_dir: str | os.PathLike[str] | None = None,
        *,
        search_paths: Sequence[str | os.PathLike[str]] | None = None,
    ) -> "ConversionTables":
        """Load tables from ``table_dir`` or auto-discover them.

        Search order when ``table_dir`` is omitted:

        1. ``$BIG5GB_TABLE_DIR``
        2. ``<package parent>/etc``  (bundled data)
        3. ``<package>/etc``
        4. ``./etc`` and ``.``       (legacy, CWD-relative)
        """
        if search_paths is not None:
            dirs: Iterable[Path] = [Path(p).expanduser() for p in search_paths]
            check_env = False
        else:
            dirs = _candidate_dirs(table_dir)
            check_env = table_dir is None

        tried: list[Path] = []
        for directory in dirs:
            tried.append(directory)
            b2g_path = directory / B2G_TABLE_NAME
            g2b_path = directory / G2B_TABLE_NAME
            if b2g_path.is_file() and g2b_path.is_file():
                try:
                    b2g = b2g_path.read_bytes()
                    g2b = g2b_path.read_bytes()
                except OSError as exc:  # pragma: no cover - unusual I/O error
                    raise TableError(f"cannot read tables in {directory}: {exc}") from exc
                return cls(b2g, g2b, source=str(directory))

        where = ", ".join(str(p) for p in tried) or "<none>"
        hint = ""
        if check_env:
            hint = " Set BIG5GB_TABLE_DIR or pass --table-dir to override."
        raise TableError(
            f"mapping tables {B2G_TABLE_NAME}/{G2B_TABLE_NAME} not found. "
            f"Looked in: {where}.{hint}"
        )

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"ConversionTables(source={self.source!r})"
