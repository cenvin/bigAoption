"""交易日历、合约规则、行权价选择。"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional


@dataclass(frozen=True)
class Leg:
    code: str
    cp: str           # C / P / IDX
    strike: float
    expiry: Optional[date]
    side: int         # +1=买方(long)，-1=卖方(short)
    qty: int = 1      # 张数


def third_friday(year: int, month: int) -> date:
    days = [d for d in range(1, calendar.monthrange(year, month)[1] + 1)
            if date(year, month, d).weekday() == 4]
    return date(year, month, days[2])


def add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + month - 1 + delta
    return total // 12, total % 12 + 1


def ym_key(year: int, month: int) -> str:
    return f"{year}{month:02d}"


def expiry_date(year: int, month: int, trading_days: list[date]) -> date:
    """到期日 = 第三个周五；非交易日则顺延到下一交易日。"""
    d = third_friday(year, month)
    limit = d + timedelta(days=12)
    tdays = set(trading_days)
    while d not in tdays and d <= limit:
        d += timedelta(days=1)
    return d


def next_trading_day(day: date, trading_days: list[date], n: int = 1) -> Optional[date]:
    later = [d for d in trading_days if d > day]
    return later[n - 1] if len(later) >= n else None


def strike_grid(product: str, lo: float = 800, hi: float = 8000) -> list[float]:
    """中金所行权价间距规则。"""
    out: list[float] = []
    if product in ("HO", "IO"):
        k = int(lo)
        while k <= 2500:
            if k >= lo:
                out.append(float(k))
            k += 25
        k = 2550
        while k <= hi:
            out.append(float(k))
            k += 50
    elif product == "MO":
        # 官方近月合约：≤2500→25，2500~5000→50，5000~10000→100，>10000→200
        k = int(lo)
        while k <= 2500:
            if k >= lo:
                out.append(float(k))
            k += 25
        k = max(2550, k)
        while k <= 5000:
            out.append(float(k))
            k += 50
        k = max(5100, k)
        while k <= 10000:
            out.append(float(k))
            k += 100
        k = max(10200, k)
        while k <= hi:
            out.append(float(k))
            k += 200
    else:
        raise ValueError(f"未知品种 {product}")
    return sorted(set(out))


def select_strike(product: str, spot: float, cp: str,
                  moneyness: str, tier: int = 1) -> Optional[float]:
    grid = strike_grid(product)
    if moneyness == "atm":
        return min(grid, key=lambda k: abs(k - spot))
    if cp == "P":
        arr = ([k for k in grid if k > spot] if moneyness == "itm"
               else [k for k in grid if k < spot][::-1])
    else:
        arr = ([k for k in grid if k < spot][::-1] if moneyness == "itm"
               else [k for k in grid if k > spot])
    return arr[tier - 1] if len(arr) >= tier else None


def contract_code(product: str, year: int, month: int, cp: str, strike: float) -> str:
    return f"{product.lower()}{year % 100:02d}{month:02d}{cp}{int(strike)}"


def contract_month(code: str) -> tuple[int, int]:
    digits = code[2:6]
    yy, mm = int(digits[:2]), int(digits[2:])
    return 2000 + yy, mm


def intrinsic(cp: str, strike: float, settlement: float) -> float:
    if cp == "P":
        return max(strike - settlement, 0.0)
    if cp == "C":
        return max(settlement - strike, 0.0)
    return 0.0
