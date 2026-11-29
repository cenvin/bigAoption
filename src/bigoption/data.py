"""标准 CSV 数据加载。"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional
from bisect import bisect_right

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


_PRICE_INDEX: dict[int, tuple[dict, dict[str, list[date]]]] = {}


def _series_index(series: dict[date, dict]) -> dict[str, list[date]]:
    """构建有序有效日期索引（缓存并持有强引用，避免 id 复用）。"""
    key = id(series)
    cached = _PRICE_INDEX.get(key)
    if cached is not None and cached[0] is series:
        return cached[1]
    dates = sorted(series)
    fields = {}
    names = set()
    for bar in series.values():
        names.update(bar)
    for name in names:
        fields[name] = [d for d in dates if series[d].get(name) is not None]
    _PRICE_INDEX[key] = (series, fields)
    return fields


def price_on(series: dict[date, dict], day: date, field: str = "close") -> tuple[Optional[float], bool]:
    """返回 (价格, 是否使用了前填)；缺失时向前填充。

    用二分查找替代逐日线性扫描；语义与原实现完全一致。
    """
    valid = _series_index(series).get(field, [])
    if not valid:
        return None, True
    i = bisect_right(valid, day) - 1
    if i < 0:
        return None, True
    d = valid[i]
    return float(series[d][field]), d != day


def audit(index: dict, options: dict) -> dict:
    """数据质量审计。"""
    total = len(options)
    stale = 0
    missing_days = 0
    volumes: list[int] = []
    trading_days = {d for bars in index.values() for d in bars}
    for series in options.values():
        days = sorted(series)
        for bar in series.values():
            if bar.get("close") is None:
                stale += 1
            if bar.get("volume") is not None:
                volumes.append(bar["volume"])
        if days:
            lo, hi = days[0], days[-1]
            missing_days += sum(1 for d in trading_days
                                if lo < d < hi and d not in series)
    return {
        "index_symbols": sorted(index),
        "option_contracts": total,
        "option_bars": sum(len(s) for s in options.values()),
        "median_daily_volume": sorted(volumes)[len(volumes) // 2] if volumes else None,
        "zero_volume_bars": sum(1 for v in volumes if v == 0),
        "stale_fill_count": stale,
        "missing_day_count": missing_days,
    }


def manifest(paths: dict[str, Path]) -> dict:
    """生成数据血缘清单：哈希、行数、列、日期范围、品种。"""
    files: dict[str, dict] = {}
    for name, path in paths.items():
        rows = _rows(path)
        dates = sorted(r["date"] for r in rows if r.get("date"))
        symbols = sorted({r["symbol"] for r in rows if r.get("symbol")})
        files[name] = {
            "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            "rows": len(rows),
            "columns": list(rows[0].keys()) if rows else [],
            "date_range": [dates[0], dates[-1]] if dates else [],
            "symbols": symbols,
        }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "scripts/fetch_raw_data.py（新浪财经 / 东方财富）",
        "files": files,
    }


def write_manifest(out_dir: str | Path,
                   paths: dict[str, Path] | None = None) -> Path:
    out_dir = Path(out_dir)
    paths = paths or {name: out_dir / name for name in
                      ("index_daily.csv", "option_daily.csv", "futures_daily.csv")}
    target = out_dir / "MANIFEST.json"
    target.write_text(json.dumps(manifest(paths), ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    return target


def check_manifest(out_dir: str | Path) -> dict[str, str]:
    """返回每个文件 ok / MISSING / MISMATCH。"""
    out_dir = Path(out_dir)
    path = out_dir / "MANIFEST.json"
    if not path.exists():
        return {"MANIFEST.json": "MISSING"}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for name, meta in raw.get("files", {}).items():
        target = out_dir / name
        if not target.exists():
            out[name] = "MISSING"
        else:
            out[name] = ("ok" if hashlib.sha256(target.read_bytes()).hexdigest()
                         == meta.get("sha256") else "MISMATCH")
    return out
