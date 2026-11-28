#!/usr/bin/env python3
"""一键回测：默认读取 config/strategies.json 与 data/raw/。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    cmd = [sys.executable, "-m", "bigoption", "backtest", *sys.argv[1:]]
    env = dict(__import__("os").environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    raise SystemExit(subprocess.call(cmd, cwd=ROOT, env=env))


if __name__ == "__main__":
    main()
