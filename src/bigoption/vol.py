"""Black-76 定价、隐含波动率、Delta 与 ATM IV 序列。

股指期权为欧式、现金交割，用 Black-76（以远期价为标的）最自然。
默认无风险利率由配置提供；分红率按 0 处理（股指期权标的为价格指数）。
"""
from __future__ import annotations

import math
from datetime import date
from typing import Optional

SQRT2 = math.sqrt(2.0)


def norm_cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / SQRT2)


def norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def black76(cp: str, F: float, K: float, T: float, sigma: float,
            r: float = 0.0) -> float:
    """Black-76 期权价格（单位与 F/K 一致）。"""
    if T <= 0 or sigma <= 0:
        return max(F - K, 0.0) if cp == "C" else max(K - F, 0.0)
    df = math.exp(-r * T)
    sT = sigma * math.sqrt(T)
    d1 = (math.log(F / K) + 0.5 * sigma * sigma * T) / sT
    d2 = d1 - sT
    if cp == "C":
        return df * (F * norm_cdf(d1) - K * norm_cdf(d2))
    return df * (K * norm_cdf(-d2) - F * norm_cdf(-d1))


def implied_vol(cp: str, price: float, F: float, K: float, T: float,
                r: float = 0.0) -> Optional[float]:
    """由市场价格反解隐含波动率；价格低于内在价值或无解返回 None。"""
    if price is None or price <= 0 or T <= 0 or K <= 0 or F <= 0:
        return None
    df = math.exp(-r * T)
    intrinsic = df * (max(F - K, 0.0) if cp == "C" else max(K - F, 0.0))
    if price < intrinsic - 1e-6:
        return None
    lo, hi = 1e-4, 5.0
    if black76(cp, F, K, T, hi, r) < price:
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if black76(cp, F, K, T, mid, r) < price:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def delta(cp: str, F: float, K: float, T: float, sigma: float,
          r: float = 0.0) -> float:
    """Black-76 对标的现价的 Delta（q=0 时 call=Δ, put=Δ-1）。"""
    if T <= 0 or sigma <= 0:
        if cp == "C":
            return 1.0 if F > K else 0.0
        return -1.0 if F < K else 0.0
    sT = sigma * math.sqrt(T)
    d1 = (math.log(F / K) + 0.5 * sigma * sigma * T) / sT
    return norm_cdf(d1) if cp == "C" else norm_cdf(d1) - 1.0


def atm_iv_series(index_bars: dict[date, dict],
                  options: dict[tuple[str, str], dict[date, dict]],
                  product: str, r: float = 0.0) -> dict[date, float]:
    """逐日 ATM 隐含波动率近似序列。

    口径：取当日之后最近的、且有行情的到期月；在该月已抓取的行权价中选最接近
    远期价的一档，优先用虚值侧（call 取 K>=F、put 取 K<F）以避开深度实值价格
    噪声。数据只覆盖策略实际用到的合约，因此这是"可观测 ATM IV"而非全市场 IV。
    """
    by_expiry: dict[date, list[tuple[float, str, dict[date, dict]]]] = {}
    for (p, code), series in options.items():
        if p != product or not series:
            continue
        sample = next(iter(series.values()))
        by_expiry.setdefault(sample["expiry"], []).append(
            (sample["strike"], sample["cp"], series))
    expiries = sorted(by_expiry)

    out: dict[date, float] = {}
    for day, bar in index_bars.items():
        spot = float(bar["close"])
        for expiry in expiries:
            if expiry <= day:
                continue
            T = (expiry - day).days / 365.0
            if T <= 7 / 365.0:
                continue
            F = spot * math.exp(r * T)
            best: Optional[tuple[float, float, str, float]] = None
            for K, cp, series in by_expiry[expiry]:
                obar = series.get(day)
                if not obar:
                    continue
                px = obar.get("close")
                if not px or px <= 0:
                    continue
                score = abs(K - F)
                if (cp == "C" and K >= F) or (cp == "P" and K < F):
                    if best is None or score < best[0]:
                        best = (score, K, cp, float(px))
            chosen = best
            if chosen is None:
                continue
            _, K, cp, px = chosen
            iv = implied_vol(cp, px, F, K, T, r)
            if iv is not None and 0.03 <= iv <= 1.5:
                out[day] = iv
                break
    return out


def iv_rank(series: dict[date, float], day: date, value: float,
            window: int = 252, min_obs: int = 30) -> Optional[float]:
    """当日 IV 在最近 window 个观测中的分位（0~1）。"""
    hist = [v for d, v in series.items() if d <= day][-window:]
    if len(hist) < min_obs:
        return None
    return sum(1 for v in hist if v <= value) / len(hist)
