#!/usr/bin/env python3
"""从新浪/Eastmoney 拉取 canonical 原始数据到 data/raw/。

用法：
  HTTPS_PROXY=http://127.0.0.1:7890 python3 scripts/fetch_raw_data.py
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.engine import Settings, _build_legs  # noqa: E402
from bigoption.model import add_months, expiry_date, next_trading_day, ym_key  # noqa: E402

PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}) if PROXY else urllib.request.ProxyHandler()
)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


def _get(url: str, timeout: int = 25) -> str:
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            return OPENER.open(req, timeout=timeout).read().decode("utf-8", "ignore")
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)


def fetch_index(secid: str, beg: str, end: str) -> list[dict]:
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?"
           + urllib.parse.urlencode({
               "secid": secid, "fields1": "f1,f2,f3",
               "fields2": "f51,f52,f53,f54,f55,f56",
               "klt": 101, "fqt": 0, "beg": beg, "end": end,
           }))
    data = json.loads(_get(url))
    rows = []
    for line in data["data"]["klines"]:
        d, o, c, h, l, v = line.split(",")[:6]
        rows.append({"date": d, "open": o, "high": h, "low": l, "close": c,
                     "settle": "", "volume": v})
    return rows


FUTURES_OF = {"HO": "IH", "IO": "IF", "MO": "IM"}


def fetch_futures(code: str) -> list[dict]:
    """新浪中金所股指期货日线（连续合约用主力代码，具体月用 IF2401 形式）。"""
    url = ("https://stock2.finance.sina.com.cn/futures/api/jsonp.php/"
           f"var%20_{code}=/InnerFuturesNewService.getDailyKLine?"
           + urllib.parse.urlencode({"symbol": code, "type": "2026_11_28"}))
    text = _get(url)
    start, end = text.find("=("), text.rfind(")")
    if start < 0 or end < 0:
        raise ValueError(f"无法解析 {code} 的期货响应")
    payload = json.loads(text[start + 2:end])
    rows = []
    for r in payload:
        rows.append({"date": r["d"], "open": r["o"], "high": r["h"],
                     "low": r["l"], "close": r["c"], "settle": r["s"],
                     "volume": r["v"], "hold": r["p"]})
    return rows


def fetch_option(code: str) -> list[dict]:
    url = ("https://stock.finance.sina.com.cn/futures/api/jsonp.php/"
           f"var%20_{code}2026_11_28=/FutureOptionAllService.getOptionDayline"
           f"?symbol={code}")
    text = _get(url)
    start, end = text.find("=("), text.rfind(")")
    if start < 0 or end < 0:
        raise ValueError(f"无法解析 {code} 的响应")
    payload = json.loads(text[start + 2:end])
    rows = []
    for r in payload:
        rows.append({"date": r["d"], "open": r["o"], "high": r["h"],
                     "low": r["l"], "close": r["c"], "volume": r["v"]})
    return rows


def main() -> None:
    raw = json.loads((ROOT / "config" / "strategies.json").read_text(encoding="utf-8"))
    settings = Settings.from_dict(raw)
    outdir = ROOT / "data" / "raw"
    outdir.mkdir(parents=True, exist_ok=True)

    beg = f"{settings.start_year - 1}0101"
    end = f"{settings.end_year}1231"
    index_rows: list[dict] = []
    calendars: dict[str, list[date]] = {}
    for product, secid in settings.index_symbols.items():
        rows = fetch_index("1." + secid, beg, end)
        index_rows.extend({"date": r["date"], "symbol": product, **r} for r in rows)
        calendars[product] = sorted(date.fromisoformat(r["date"]) for r in rows)
        print(f"指数 {product}: {len(rows)} 条", flush=True)

    needed: dict[str, tuple[str, str, date, float]] = {}
    futures_needed: dict[str, tuple[str, date]] = {}
    for spec in settings.strategies:
        product = spec["symbol"]
        tdays = calendars[product]
        expiries = {}
        for y in range(settings.start_year - 1, settings.end_year + 2):
            for m in range(1, 13):
                expiries[ym_key(y, m)] = expiry_date(y, m, tdays)
        y, m = settings.start_year, 11
        while True:
            od = next_trading_day(expiries[ym_key(y, m)], tdays)
            ty, tm = add_months(y, m, int(spec.get("hold_months", 1)))
            targ = ym_key(ty, tm)
            expiry = expiries[targ]
            if od is None or expiry > date(settings.end_year, 11, 30):
                break
            fcode = f"{FUTURES_OF[product]}{ty % 100:02d}{tm:02d}"
            futures_needed[fcode] = (product, expiry)
            spot = None
            for row in index_rows:
                if row["symbol"] == product and row["date"] == od.isoformat():
                    spot = float(row["close"])
                    break
            if spot:
                legs, _ = _build_legs(spec, product, spot, targ, ty, tm, tdays)
                for leg in legs:
                    if leg.cp == "IDX":
                        continue
                    needed[leg.code] = (product, leg.cp, leg.expiry, leg.strike)
            y, m = ty, tm

    print(f"需要抓取 {len(needed)} 个期权合约", flush=True)
    option_rows: list[dict] = []
    for i, (code, (product, cp, expiry, strike)) in enumerate(sorted(needed.items()), 1):
        try:
            bars = fetch_option(code)
        except Exception as exc:
            print(f"  抓取失败 {code}: {exc}", flush=True)
            continue
        option_rows.extend({
            "date": b["date"], "symbol": product, "code": code,
            "expiry": expiry.isoformat() if expiry else "", "strike": strike,
            "cp": cp, "open": b["open"], "high": b["high"], "low": b["low"],
            "close": b["close"], "volume": b["volume"],
        } for b in bars)
        if i % 50 == 0:
            print(f"  已抓取 {i}/{len(needed)}", flush=True)
        time.sleep(0.03)

    print(f"需要抓取 {len(futures_needed)} 个月份期货合约 + 3 个连续合约", flush=True)
    futures_rows: list[dict] = []
    all_futures = dict(futures_needed)
    for product, fut in FUTURES_OF.items():
        all_futures[f"{fut}0"] = (product, None)
    for code, (product, fut_expiry) in sorted(all_futures.items()):
        try:
            bars = fetch_futures(code)
        except Exception as exc:
            print(f"  抓取失败期货 {code}: {exc}", flush=True)
            continue
        futures_rows.extend({
            "date": b["date"], "symbol": product, "code": code,
            "expiry": fut_expiry.isoformat() if fut_expiry else "",
            "open": b["open"], "high": b["high"], "low": b["low"],
            "close": b["close"], "settle": b["settle"],
            "volume": b["volume"], "hold": b["hold"],
        } for b in bars)
        time.sleep(0.03)

    def write(path: Path, cols: list[str], rows: list[dict]) -> None:
        import csv
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows({c: row.get(c, "") for c in cols} for row in rows)

    write(outdir / "index_daily.csv",
          ["date", "symbol", "open", "high", "low", "close", "settle"], index_rows)
    write(outdir / "option_daily.csv",
          ["date", "symbol", "code", "expiry", "strike", "cp", "open", "high", "low", "close", "volume"],
          option_rows)
    write(outdir / "futures_daily.csv",
          ["date", "symbol", "code", "expiry", "open", "high", "low", "close", "settle", "volume", "hold"],
          futures_rows)
    print(f"写入 {len(index_rows)} 条指数、{len(option_rows)} 条期权、"
          f"{len(futures_rows)} 条期货行情", flush=True)
    from bigoption.data import write_manifest
    mf = write_manifest(outdir)
    print(f"写入数据清单 {mf}", flush=True)


if __name__ == "__main__":
    main()
