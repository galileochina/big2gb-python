"""Big5 <-> GB2312 file converter.

A clean-room refactor of the conversion logic found in the historical
``big2gb`` project (which in turn derives from Firebird BBS ``io.c``).

The public API is deliberately small:

    >>> from big5gb import ConversionTables, bytes_to_gb, bytes_to_big5
    >>> tables = ConversionTables.load()
    >>> bytes_to_gb(bytes.fromhex("a4a4"), tables).hex()
    'd6d0'
"""

from .codec import BIG5_TO_GB, GB_TO_BIG5, bytes_to_big5, bytes_to_gb
from .tables import ConversionTables, TableError

__all__ = [
    "BIG5_TO_GB",
    "GB_TO_BIG5",
    "ConversionTables",
    "TableError",
    "bytes_to_gb",
    "bytes_to_big5",
]

__version__ = "1.0.0"
