"""绩效指标。"""
from __future__ import annotations

import math
import statistics
from datetime import date

from .engine import Result
from .model import intrinsic


def _var_cvar(nets: list[float], q: float = 0.05) -> tuple[float | None, float | None]:
    if not nets:
        return None, None
    vals = sorted(nets)
    idx = max(0, min(len(vals) - 1, math.ceil(q * len(vals)) - 1))
    var = vals[idx]
    tail = [v for v in vals if v <= var]
    return var, statistics.mean(tail)


def _theoretical_max_loss(result: "Result", mult: float) -> float | None:
    """忽略权利金，按 0~10 倍标的价格网格估算组合最大到期亏损（保守）。"""
    worst = 0.0
    for cycle in result.cycles:
        def pnl(st: float) -> float:
            total = 0.0
            for leg in cycle.legs:
                if leg.cp == "IDX":
                    total += (st - cycle.spot) * mult * leg.side * leg.qty
                elif leg.expiry is not None:
                    total += intrinsic(leg.cp, leg.strike, st) * mult * leg.side * leg.qty
            return total
        grid = [cycle.spot * i / 20.0 for i in range(201)]
        worst = max(worst, max(0.0, -min(pnl(st) for st in grid)))
    return worst if result.cycles else None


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
    values = [v for _, v in eq]
    rets = [b - a for a, b in zip(values, values[1:])]
    vol = statistics.stdev(rets) if len(rets) > 1 else 0.0
    nets = [c.net for c in result.cycles]
    wins = [n for n in nets if n > 0]
    losses = [n for n in nets if n <= 0]
    avg_win = statistics.mean(wins) if wins else 0.0
    avg_loss = statistics.mean(losses) if losses else 0.0
    notionals = [c.spot * multiplier for c in result.cycles]
    avg_notional = statistics.mean(notionals) if notionals else 0.0
    margins = [c.margin for c in result.cycles if c.margin]
    avg_margin = statistics.mean(margins) if margins else 0.0
    ivs = [c.atm_iv for c in result.cycles if c.atm_iv is not None]
    ranks = [c.iv_rank for c in result.cycles if c.iv_rank is not None]
    deltas = [c.net_delta for c in result.cycles if c.net_delta is not None]
    out = {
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
        "avg_margin": round(avg_margin, 0) if avg_margin else None,
        "return_on_margin": round(total / avg_margin, 2) if avg_margin else None,
        "annualized_on_margin": (round(total / avg_margin / years, 4)
                                 if avg_margin else None),
        "avg_atm_iv": round(statistics.mean(ivs), 4) if ivs else None,
        "avg_iv_rank": round(statistics.mean(ranks), 4) if ranks else None,
        "avg_net_delta": round(statistics.mean(deltas), 2) if deltas else None,
        "underlying_pnl": round(sum(c.underlying_pnl for c in result.cycles), 0),
        "hedge_cost": round(sum(c.hedge_cost for c in result.cycles), 0),
        "futures_used": any(c.futures_used for c in result.cycles),
        "avg_basis_annualized": (round(statistics.mean(
            [c.basis_annualized for c in result.cycles
             if c.basis_annualized is not None]), 4)
            if any(c.basis_annualized is not None for c in result.cycles)
            else None),
        "median_entry_volume": statistics.median(
            [c.entry_volume for c in result.cycles if c.entry_volume is not None]
        ) if any(c.entry_volume is not None for c in result.cycles) else None,
        "low_liquidity_cycles": sum(1 for c in result.cycles
                                     if c.entry_volume is not None and c.entry_volume < 100),
        "stale_fill_cycles": sum(1 for c in result.cycles if c.stale_fill),
    }
    out["early_exit_rate"] = round(
        sum(1 for c in result.cycles if c.early_exit) / len(nets), 4) if nets else 0.0
    holding = [c.holding_days if c.holding_days is not None
               else (c.expiry - c.open_date).days for c in result.cycles]
    out["avg_holding_days"] = round(statistics.mean(holding), 1) if holding else None
    out["skip_rate"] = round(
        result.skipped / (len(nets) + result.skipped), 4)
    var, cvar = _var_cvar(nets)
    out["var_95"] = round(var, 0) if var is not None else None
    out["cvar_95"] = round(cvar, 0) if cvar is not None else None
    out["tail_loss_share"] = (
        round(abs(sum(v for v in nets if v <= var)) / sum(wins), 2)
        if var is not None and wins and sum(wins) else None)
    tml = _theoretical_max_loss(result, multiplier)
    out["theoretical_max_loss"] = round(tml, 0) if tml is not None else None
    out["max_loss_to_mdd"] = (
        round(tml / mdd, 2) if tml is not None and mdd else None)
    return out
