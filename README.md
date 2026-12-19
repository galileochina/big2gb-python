# big5gb-converter (Python)

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)

Convert Chinese text files between **Big5** and **GB2312** encodings using the
classic Firebird BBS mapping tables.

A C implementation with the same CLI and behaviour lives in the sibling
[`big2gb-c`](https://github.com/galileochina/big2gb-c) project.

## Features

- Bidirectional conversion: Big5 → GB2312 and GB2312 → Big5.
- Recursive directory conversion; file and directory inputs both supported.
- Streaming conversion of large files (40 KiB chunks) with correct handling
  of double-byte codes split across a chunk boundary.
- Binary-file detection: binary files are copied byte-for-byte by default
  (`--convert-binary` overrides this).
- Timestamped log file (`convert.log` by default).
- No third-party runtime dependencies (standard library only).
- Mapping tables are auto-discovered next to the package; override with
  `--table-dir` or `BIG5GB_TABLE_DIR`.

## Installation

```bash
# From a checkout, no install needed:
python3 convert.py --help

# Or install the package:
python3 -m pip install .
big5gb-convert --help
```

## Usage

```
convert.py [-h] [-d {big5-to-gb,gb-to-big5}] [-t DIR] [-l FILE]
           [--convert-binary] [-f] [-q] [-V]
           source destination
```

| Option | Meaning |
|---|---|
| `-d`, `--direction` | `big5-to-gb` (default) or `gb-to-big5` |
| `-t`, `--table-dir` | Directory containing `b2g_table` and `g2b_table` |
| `-l`, `--log` | Log file path (default `convert.log`) |
| `--convert-binary` | Convert files detected as binary too |
| `-f`, `--force` | Overwrite destination files |
| `-q`, `--quiet` | Don't echo log lines to the console |
| `-V`, `--version` | Print version and exit |

Examples:

```bash
# Convert a whole Big5 tree into GB2312
python3 convert.py -d big5-to-gb ./big5_site ./gb_site

# Convert a single file back to Big5, with explicit tables
python3 convert.py -d gb-to-big5 -t ./etc in.txt out.txt

# Use an environment variable instead of --table-dir
BIG5GB_TABLE_DIR=/usr/share/big5gb-converter/etc big5gb-convert src dst
```

As a library:

```python
from big5gb import ConversionTables, bytes_to_gb

tables = ConversionTables.load()
print(bytes_to_gb(bytes.fromhex("a4a4"), tables).hex())  # d6d0
```

## Project layout

```
big2gb-python/
├── convert.py            # launcher (python3 convert.py ...)
├── big5gb/
│   ├── __init__.py       # public API
│   ├── __main__.py       # python3 -m big5gb
│   ├── cli.py            # argparse CLI
│   ├── codec.py          # byte-level Big5 <-> GB2312 conversion
│   ├── fsops.py          # streaming, text detection, recursion, logging
│   └── tables.py         # table loading and discovery
├── etc/
│   ├── b2g_table         # Big5 -> GB2312 pairs  (27946 bytes)
│   └── g2b_table         # GB2312 -> Big5 pairs  (15228 bytes)
├── tests/
│   ├── fixtures/
│   │   ├── FB30LiteBIG5.tar.gz   # BBS site snapshot in Big5
│   │   └── FB30LiteGB.tar.gz     # same site in GB2312
│   ├── test_codec.py
│   ├── test_cli.py
│   └── test_fixtures.py          # archive-based integration tests
└── pyproject.toml
```

## How the conversion works

Both encodings are double-byte. The code keeps the original table-driven
algorithm: for each byte pair, compute an index into a lookup table and write
the two mapped bytes. Bytes that are not a valid pair are copied unchanged.
The tables are not a complete 1:1 mapping — some source codes share a target —
so a round-trip is not guaranteed for every possible byte pair.

## Tests

```bash
python3 -m pip install -e '.[test]'
python3 -m pytest -q
```

The `tests/fixtures/` archives are a real Firebird BBS site archived twice,
once in Big5 and once in GB2312. The integration tests convert a file from the
Big5 archive and assert it matches the corresponding file in the GB archive
byte for byte.

## License

GPL-2.0-or-later. See [LICENSE](LICENSE) for the full notice and the
attribution to the original Firebird/Pirate/Eagles BBS code.
