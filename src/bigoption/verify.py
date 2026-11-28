"""第二数据源交叉校验（可选，需联网）。

指数用东方财富接口核对，期权用新浪接口核对；与 canonical 数据来自不同
服务端点，用于确认行情不是单点来源的错误。网络不可用时返回 skipped，
不会影响任何回测或测试。
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from typing import Iterable

SECID = {"HO": "000016", "IO": "000300", "MO": "000852"}
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


def _opener():
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy}) if proxy
        else urllib.request.ProxyHandler())


def _get(url: str, timeout: int = 20) -> str:
    last = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=UA)
            return _opener().open(req, timeout=timeout).read().decode("utf-8", "ignore")
        except Exception as exc:  # noqa: BLE001 - 网络错误统一降级为 skipped
            last = exc
            if attempt == 0:
                time.sleep(1)
    raise last


def fetch_index(secid: str, beg: str, end: str) -> dict[str, float]:
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?"
           + urllib.parse.urlencode({
               "secid": "1." + secid, "fields1": "f1,f2,f3",
               "fields2": "f51,f52,f53,f54,f55,f56",
               "klt": 101, "fqt": 0, "beg": beg, "end": end,
           }))
    data = json.loads(_get(url))
    out = {}
    for line in (data.get("data") or {}).get("klines", []):
        parts = line.split(",")
        if len(parts) >= 3:
            out[parts[0]] = float(parts[2])
    return out


def fetch_option(code: str) -> dict[str, tuple[float, int]]:
    stamp = datetime.now(timezone.utc).strftime("%Y_%m_%d")
    url = ("https://stock.finance.sina.com.cn/futures/api/jsonp.php/"
           f"var%20_{code}{stamp}=/FutureOptionAllService.getOptionDayline"
           f"?symbol={code}")
    text = _get(url)
    start, end = text.find("=("), text.rfind(")")
    if start < 0 or end < 0:
        raise ValueError(f"无法解析 {code} 的响应")
    payload = json.loads(text[start + 2:end])
    return {r["d"]: (float(r["o"]), int(float(r["v"]))) for r in payload
            if r.get("o") and r.get("d")}


def compare_points(pairs: Iterable[tuple[float, float]], tol: float) -> dict:
    """比较 (local, remote) 数值对，返回通过率与最大偏差。"""
    vals = list(pairs)
    if not vals:
        return {"n": 0, "matched": 0, "mismatched": 0, "max_abs_diff": None}
    diffs = [abs(a - b) for a, b in vals]
    return {
        "n": len(vals),
        "matched": sum(1 for d in diffs if d <= tol),
        "mismatched": sum(1 for d in diffs if d > tol),
        "max_abs_diff": max(diffs),
    }


def _even_sample(items: list, n: int) -> list:
    if len(items) <= n:
        return items
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def verify_index(index: dict, n: int = 72, tol: float = 0.01) -> dict:
    details = {}
    for product, secid in SECID.items():
        if product not in index:
            continue
        days = sorted(index[product])
        sample = _even_sample(days, max(1, n // len(SECID)))
        beg, end = days[0].strftime("%Y%m%d"), days[-1].strftime("%Y%m%d")
        try:
            remote = fetch_index(secid, beg, end)
        except Exception as exc:  # noqa: BLE001
            details[product] = {"status": "skipped", "reason": str(exc)[:120]}
            continue
        pairs = [(float(index[product][d]["close"]), remote[d.isoformat()])
                 for d in sample if d.isoformat() in remote]
        details[product] = {"status": "ok", **compare_points(pairs, tol)}
    statuses = [d["status"] for d in details.values()]
    status = "ok" if statuses and all(s == "ok" for s in statuses) else (
        "skipped" if all(s == "skipped" for s in statuses) else "partial")
    return {"status": status, "tolerance": tol, "details": details}


def verify_options(options: dict, n: int = 36, tol: float = 0.01) -> dict:
    codes = sorted({code for _, code in options})[:n]
    details = {}
    for code in codes:
        series = next(v for (p, c), v in options.items() if c == code)
        days = sorted(series)
        sample = _even_sample(days, min(5, len(days)))
        try:
            remote = fetch_option(code)
        except Exception as exc:  # noqa: BLE001
            details[code] = {"status": "skipped", "reason": str(exc)[:120]}
            continue
        pairs = [(float(series[d]["open"]), remote[d.isoformat()][0])
                 for d in sample if d.isoformat() in remote]
        prices = compare_points(pairs, tol)
        volumes = compare_points(
            [(int(series[d]["volume"]), remote[d.isoformat()][1])
             for d in sample if d.isoformat() in remote and series[d].get("volume")], 0)
        details[code] = {"status": "ok", "price": prices, "volume": volumes}
    statuses = [d["status"] for d in details.values()]
    status = "ok" if statuses and all(s == "ok" for s in statuses) else (
        "skipped" if all(s == "skipped" for s in statuses) else "partial")
    return {"status": status, "tolerance": tol, "details": details}


def verify_all(index: dict, options: dict, n_index: int = 72,
               n_option: int = 36) -> dict:
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "index": verify_index(index, n_index),
        "options": verify_options(options, n_option),
    }
