#!/usr/bin/env python3
"""为现有 data/raw/ 补写 MANIFEST.json（哈希 / 行数 / 日期范围 / 品种）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.data import write_manifest  # noqa: E402


if __name__ == "__main__":
    target = write_manifest(ROOT / "data" / "raw")
    print(target)
