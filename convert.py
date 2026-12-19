#!/usr/bin/env python3
"""Launcher for the Big5 <-> GB2312 converter.

Run ``python3 convert.py --help`` for usage.  This thin wrapper keeps the
historical entry-point name while the implementation lives in ``big5gb/``.
"""

import sys
from pathlib import Path

# Make the bundled package importable when running straight from a checkout.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from big5gb.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
