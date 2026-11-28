"""绩效指标。"""
from __future__ import annotations

import statistics
from datetime import date

from .engine import Result


def compute_metrics(result: Result, initial_capital: float, multiplier: float = 100.0) -> dict:
    eq = result.equity
    if not eq:
        return {"total": 0.0, "n": 0}
    peak = float("-inf")
    mdd = 0.0
    peak_date = trough_date = eq[0][0]
    mdd_peak = mdd_trough = eq[0][0]
    for d, value in eq:
        if value > peak:
            peak, peak_date = value, d
        dd = peak - value
        if dd > mdd:
            mdd, mdd_peak, mdd_trough = dd, peak_date, d
    total = eq[-1][1]
    days = (eq[-1][0] - eq[0][0]).days
    years = max(days / 365.25, 1.0 / 365.25)
    rets = [x[1] - x[0] for x in zip([v for _, v in eq], [v for _, v in eq][1:])]
    vol = statistics.stdev(rets) if len(rets) > 1 else 0.0
    nets = [c.net for c in result.cycles]
    wins = [n for n in nets if n > 0]
    losses = [n for n in nets if n <= 0]
    avg_win = statistics.mean(wins) if wins else 0.0
    avg_loss = statistics.mean(losses) if losses else 0.0
    notionals = [c.spot * multiplier for c in result.cycles]
    avg_notional = statistics.mean(notionals) if notionals else 0.0
    return {
        "total": round(total, 0),
        "n_cycles": len(result.cycles),
        "years": round(years, 2),
        "annualized_on_capital": round(total / initial_capital / years, 4),
        "return_on_avg_notional": round(total / avg_notional, 4) if avg_notional else 0.0,
        "mdd": round(mdd, 0),
        "return_mdd_ratio": round(total / mdd, 2) if mdd else None,
        "mdd_peak": str(mdd_peak),
        "mdd_trough": str(mdd_trough),
        "win_rate": round(len(wins) / len(nets), 4) if nets else 0.0,
        "avg_win": round(avg_win, 0),
        "avg_loss": round(avg_loss, 0),
        "profit_factor": round(sum(wins) / abs(sum(losses)), 2) if losses and sum(losses) else None,
        "worst_cycle": round(min(nets), 0) if nets else 0.0,
        "best_cycle": round(max(nets), 0) if nets else 0.0,
        "daily_vol": round(vol, 0),
        "sharpe": round((total / years) / (vol * (252 ** 0.5)), 2) if vol else None,
        "median_entry_volume": statistics.median(
            [c.entry_volume for c in result.cycles if c.entry_volume is not None]
        ) if any(c.entry_volume is not None for c in result.cycles) else None,
        "low_liquidity_cycles": sum(1 for c in result.cycles
                                     if c.entry_volume is not None and c.entry_volume < 100),
        "stale_fill_cycles": sum(1 for c in result.cycles if c.stale_fill),
    }
