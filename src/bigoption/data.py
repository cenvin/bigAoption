"""标准 CSV 数据加载。"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Optional

INDEX_COLUMNS = ["date", "symbol", "open", "high", "low", "close", "settle"]
OPTION_COLUMNS = ["date", "symbol", "code", "expiry", "strike", "cp",
                  "open", "high", "low", "close", "volume"]
FUTURES_COLUMNS = ["date", "symbol", "code", "expiry", "open", "high",
                   "low", "close", "settle", "volume", "hold"]


def _rows(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if "index" in str(path):
            required = INDEX_COLUMNS
        elif "futures" in str(path):
            required = FUTURES_COLUMNS
        else:
            required = OPTION_COLUMNS
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} 缺少列: {missing}")
        return list(reader)


def load_index_daily(path: str | Path) -> dict[str, dict[date, dict]]:
    out: dict[str, dict[date, dict]] = defaultdict(dict)
    for row in _rows(path):
        d = date.fromisoformat(row["date"])
        out[row["symbol"]][d] = {
            "open": float(row["open"]), "high": float(row["high"]),
            "low": float(row["low"]), "close": float(row["close"]),
            "settle": float(row["settle"]) if row["settle"] else None,
        }
    return dict(out)


def load_option_daily(path: str | Path) -> dict[tuple[str, str], dict[date, dict]]:
    out: dict[tuple[str, str], dict[date, dict]] = defaultdict(dict)
    for row in _rows(path):
        key = (row["symbol"], row["code"])
        out[key][date.fromisoformat(row["date"])] = {
            "expiry": date.fromisoformat(row["expiry"]),
            "strike": float(row["strike"]), "cp": row["cp"],
            "open": float(row["open"]) if row["open"] else None,
            "high": float(row["high"]) if row["high"] else None,
            "low": float(row["low"]) if row["low"] else None,
            "close": float(row["close"]) if row["close"] else None,
            "volume": int(float(row["volume"])) if row["volume"] else None,
        }
    return dict(out)


def load_futures_daily(path: str | Path) -> dict[tuple[str, str], dict[date, dict]]:
    out: dict[tuple[str, str], dict[date, dict]] = defaultdict(dict)
    for row in _rows(path):
        out[(row["symbol"], row["code"])][date.fromisoformat(row["date"])] = {
            "expiry": date.fromisoformat(row["expiry"]) if row["expiry"] else None,
            "open": float(row["open"]) if row["open"] else None,
            "high": float(row["high"]) if row["high"] else None,
            "low": float(row["low"]) if row["low"] else None,
            "close": float(row["close"]) if row["close"] else None,
            "settle": float(row["settle"]) if row["settle"] else None,
            "volume": int(float(row["volume"])) if row["volume"] else None,
        }
    return dict(out)


def price_on(series: dict[date, dict], day: date, field: str = "close") -> tuple[Optional[float], bool]:
    """返回 (价格, 是否使用了前填)；缺失时向前填充。"""
    bar = series.get(day)
    if bar is not None and bar.get(field) is not None:
        return float(bar[field]), False
    prior = [d for d in series if d <= day and series[d].get(field) is not None]
    if prior:
        return float(series[max(prior)][field]), True
    return None, True


def audit(index: dict, options: dict) -> dict:
    """数据质量审计。"""
    total = len(options)
    stale = 0
    missing_days = 0
    volumes: list[int] = []
    for series in options.values():
        for bar in series.values():
            if bar.get("volume") is not None:
                volumes.append(bar["volume"])
    return {
        "index_symbols": sorted(index),
        "option_contracts": total,
        "option_bars": sum(len(s) for s in options.values()),
        "median_daily_volume": sorted(volumes)[len(volumes) // 2] if volumes else None,
        "zero_volume_bars": sum(1 for v in volumes if v == 0),
        "stale_fill_count": stale,
        "missing_day_count": missing_days,
    }
