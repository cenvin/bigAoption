#!/usr/bin/env python3
"""把 kind 式旧配置升级为显式 legs DSL（可逆：kind 保留作分组标签）。

用法：
    python3 scripts/migrate_config.py config/strategies.json -o config/strategies.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.dsl import DETERMINISTIC_KINDS, resolve_legs  # noqa: E402


def migrate(raw: dict) -> dict:
    for spec in raw.get("strategies", []):
        if spec.get("legs"):
            continue
        spec["legs"] = resolve_legs(spec)
        if spec.get("kind") in DETERMINISTIC_KINDS:
            spec["margin_policy"] = "deterministic"
    raw["description"] = (raw.get("description", "") +
                          "；策略腿由 legs 声明式定义，kind 仅作分组标签")
    return raw


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("-o", "--output")
    args = ap.parse_args()
    raw = json.loads(Path(args.config).read_text(encoding="utf-8"))
    out = json.dumps(migrate(raw), ensure_ascii=False, indent=2) + "\n"
    target = Path(args.output) if args.output else Path(args.config)
    target.write_text(out, encoding="utf-8")
    n = sum(1 for s in raw["strategies"] if s.get("legs"))
    print(f"已迁移 {n} 个策略到 legs DSL -> {target}")


if __name__ == "__main__":
    main()
