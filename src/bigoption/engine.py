"""逐日盯市回测引擎：日频、规则化选合约、双边成本、现金交割。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from . import data as D
from .model import (Leg, add_months, contract_code, contract_month, expiry_date,
                    intrinsic, next_trading_day, select_strike, ym_key)


@dataclass
class Settings:
    index_symbols: dict[str, str]
    start_year: int
    end_year: int
    initial_capital: float
    option_multiplier: float
    fee_per_contract_per_side: float
    slippage_points_per_side: float
    short_margin_rate: float
    settle_price_mode: str
    mark_price_field: str
    strategies: list[dict] = field(default_factory=list)
    option_multipliers: dict[str, float] | None = None

    @classmethod
    def from_dict(cls, raw: dict) -> "Settings":
        keys = set(cls.__dataclass_fields__) - {"strategies"}
        return cls(**{k: raw[k] for k in keys if k in raw},
                   strategies=raw.get("strategies", []))

    def multiplier_for(self, symbol: str) -> float:
        return (self.option_multipliers or {}).get(symbol, self.option_multiplier)

    def with_zero_cost(self) -> "Settings":
        return Settings(**{**self.__dict__,
                           "fee_per_contract_per_side": 0.0,
                           "slippage_points_per_side": 0.0,
                           "strategies": []})


@dataclass
class Cycle:
    strategy: str
    symbol: str
    ym: str
    open_date: date
    expiry: date
    spot: float
    legs: list[Leg]
    net: float
    entry_volume: Optional[int]
    stale_fill: bool


@dataclass
class Result:
    name: str
    spec: dict
    equity: list[tuple[date, float]]
    cycles: list[Cycle]
    metrics: dict


def _index_settle(index_bar: dict, mode: str) -> float:
    if mode == "index_settle" and index_bar.get("settle") is not None:
        return float(index_bar["settle"])
    return float(index_bar["close"])


def _build_legs(spec: dict, product: str, spot: float, ym: str,
                year: int, month: int, tdays: list[date]) -> tuple[list[Leg], date]:
    kind = spec["kind"]
    side = 1 if spec.get("position", "short") == "long" else -1
    expiry = expiry_date(year, month, tdays)

    def opt(cp: str, k: Optional[float], s: Optional[int] = None, qty: int = 1,
            target: Optional[tuple[int, int]] = None) -> Optional[Leg]:
        if k is None:
            return None
        yy, mm = target or (year, month)
        return Leg(contract_code(product, yy, mm, cp, k), cp, float(k),
                   expiry_date(yy, mm, tdays), side if s is None else s, qty)

    def pick(cp: str, moneyness: str, tier: int = 1) -> Optional[float]:
        return select_strike(product, spot, cp, moneyness, tier)

    def legs(*items: Optional[Leg]) -> list[Leg]:
        return [x for x in items if x is not None]

    if kind == "single":
        return legs(opt(spec["cp"], pick(spec["cp"], spec["moneyness"], int(spec["tier"])))), expiry

    if kind == "straddle":
        k = pick("C", "atm")
        return legs(opt("C", k), opt("P", k)), expiry

    if kind == "strangle":
        return legs(opt("C", pick("C", "otm", 1)), opt("P", pick("P", "otm", 1))), expiry

    if kind == "covered_call":
        idx = Leg(f"{product}-IDX", "IDX", 0.0, None, 1)
        return legs(idx, opt("C", pick("C", "otm", 1), s=-1)), expiry

    if kind == "calendar":
        far = add_months(year, month, 1)
        k = pick("C", "atm")
        return legs(opt("C", k, s=-1), opt("C", k, s=1, target=far)), expiry

    if kind == "bull_call_spread":
        return legs(opt("C", pick("C", "atm"), s=1), opt("C", pick("C", "otm", 1), s=-1)), expiry

    if kind == "bear_put_spread":
        return legs(opt("P", pick("P", "atm"), s=1), opt("P", pick("P", "otm", 1), s=-1)), expiry

    if kind == "bull_put_spread":
        return legs(opt("P", pick("P", "otm", 1), s=-1), opt("P", pick("P", "otm", 2), s=1)), expiry

    if kind == "bear_call_spread":
        return legs(opt("C", pick("C", "otm", 1), s=-1), opt("C", pick("C", "otm", 2), s=1)), expiry

    if kind == "long_call_butterfly":
        return legs(opt("C", pick("C", "itm", 1), s=1),
                    opt("C", pick("C", "atm"), s=-1, qty=2),
                    opt("C", pick("C", "otm", 1), s=1)), expiry

    if kind == "short_call_butterfly":
        return legs(opt("C", pick("C", "itm", 1), s=-1),
                    opt("C", pick("C", "atm"), s=1, qty=2),
                    opt("C", pick("C", "otm", 1), s=-1)), expiry

    if kind == "iron_condor":
        return legs(opt("P", pick("P", "otm", 1), s=-1),
                    opt("P", pick("P", "otm", 2), s=1),
                    opt("C", pick("C", "otm", 1), s=-1),
                    opt("C", pick("C", "otm", 2), s=1)), expiry

    if kind == "iron_butterfly":
        return legs(opt("P", pick("P", "atm"), s=-1),
                    opt("P", pick("P", "otm", 1), s=1),
                    opt("C", pick("C", "atm"), s=-1),
                    opt("C", pick("C", "otm", 1), s=1)), expiry

    if kind == "protective_put":
        idx = Leg(f"{product}-IDX", "IDX", 0.0, None, 1)
        return legs(idx, opt("P", pick("P", "otm", 1), s=1)), expiry

    if kind == "synthetic_long":
        return legs(opt("C", pick("C", "atm"), s=1), opt("P", pick("P", "atm"), s=-1)), expiry

    if kind == "ratio_spread":
        return legs(opt("P", pick("P", "otm", 1), s=-1, qty=2),
                    opt("P", pick("P", "otm", 3), s=1)), expiry

    if kind == "backspread":
        return legs(opt("C", pick("C", "atm"), s=-1),
                    opt("C", pick("C", "otm", 1), s=1, qty=2)), expiry

    if kind == "diagonal_spread":
        far = add_months(year, month, 1)
        return legs(opt("C", pick("C", "atm"), s=-1),
                    opt("C", pick("C", "otm", 1), s=1, target=far)), expiry

    raise ValueError(f"未知策略类型 {kind}")


class Backtest:
    def __init__(self, settings: Settings, index: dict, options: dict):
        self.s = settings
        self.index = index
        self.options = options
        self.warnings: list[str] = []

    def run(self, spec: dict) -> Result:
        s = self.s
        product = spec["symbol"]
        mult = s.multiplier_for(product)
        index_bars = self.index[product]
        tdays = sorted(d for d in index_bars if s.start_year - 1 <= d.year <= s.end_year)
        hold = int(spec.get("hold_months", 1))

        expiries = {}
        for y in range(s.start_year - 1, s.end_year + 2):
            for m in range(1, 13):
                expiries[ym_key(y, m)] = expiry_date(y, m, tdays)

        cycles: list[Cycle] = []
        equity: list[tuple[date, float]] = []
        realized = 0.0
        y, m = s.start_year, 11
        while True:
            prev_ym = ym_key(y, m)
            od = next_trading_day(expiries[prev_ym], tdays)
            ty, tm = add_months(y, m, hold)
            targ = ym_key(ty, tm)
            expiry = expiries[targ]
            if od is None or expiry > date(s.end_year, 11, 30):
                break

            spot = float(index_bars[od]["close"])
            legs, close_expiry = _build_legs(spec, product, spot, targ, ty, tm, tdays)
            if not legs:
                self.warnings.append(f"{spec['name']} {targ}: 无法选出合约")
                y, m = ty, tm
                continue

            entries: list[tuple[Leg, float]] = []
            volumes: list[int] = []
            stale = False
            ok = True
            for leg in legs:
                if leg.cp == "IDX":
                    entries.append((leg, spot))
                    continue
                series = self.options.get((product, leg.code))
                if not series:
                    self.warnings.append(f"{spec['name']} {targ}: 缺少 {leg.code} 行情，跳过该期")
                    ok = False
                    break
                price, used_prior = D.price_on(series, od, s.mark_price_field)
                if price is None:
                    self.warnings.append(f"{spec['name']} {targ}: {leg.code} 无有效价格，跳过该期")
                    ok = False
                    break
                stale = stale or used_prior
                slip = s.slippage_points_per_side
                adj = price + slip * leg.side
                entries.append((leg, adj))
                vol = series[od].get("volume") if od in series else None
                if vol is not None:
                    volumes.append(int(vol))
            if not ok:
                y, m = ty, tm
                continue

            # 开仓费用
            realized -= s.fee_per_contract_per_side * sum(leg.qty for leg in legs)

            # 逐日盯市
            mark_dates = [d for d in tdays if od <= d <= close_expiry]
            for d in mark_dates:
                fl = 0.0
                for leg, entry_price in entries:
                    if leg.cp == "IDX":
                        mark = float(index_bars[d]["close"])
                    else:
                        mark_series = self.options[(product, leg.code)]
                        mark, _ = D.price_on(mark_series, d, s.mark_price_field)
                        mark = mark if mark is not None else entry_price
                    fl += (mark - entry_price) * mult * leg.side * leg.qty
                eq = realized + fl
                if equity and equity[-1][0] == d:
                    equity[-1] = (d, eq)
                else:
                    equity.append((d, eq))

            # 结算 / 平仓
            final_bar = index_bars[close_expiry]
            settle_spot = _index_settle(final_bar, s.settle_price_mode)
            net_this = 0.0
            for leg, entry_price in entries:
                if leg.expiry is not None and leg.expiry <= close_expiry and leg.cp != "IDX":
                    exit_price = intrinsic(leg.cp, leg.strike, settle_spot)
                elif leg.cp == "IDX":
                    exit_price = float(final_bar["close"])
                else:
                    series = self.options[(product, leg.code)]
                    raw, _ = D.price_on(series, close_expiry, s.mark_price_field)
                    raw = raw if raw is not None else entry_price
                    slip = s.slippage_points_per_side
                    exit_price = raw - slip * leg.side
                pnl = (exit_price - entry_price) * mult * leg.side * leg.qty
                realized += pnl
                net_this += pnl
                exit_fee = s.fee_per_contract_per_side * leg.qty
                realized -= exit_fee
                net_this -= exit_fee

            if equity and equity[-1][0] == close_expiry:
                equity[-1] = (close_expiry, realized)
            else:
                equity.append((close_expiry, realized))

            cycles.append(Cycle(
                strategy=spec["name"], symbol=product, ym=targ, open_date=od,
                expiry=close_expiry, spot=spot, legs=legs, net=net_this,
                entry_volume=sorted(volumes)[len(volumes) // 2] if volumes else None,
                stale_fill=stale,
            ))
            y, m = ty, tm

        from .metrics import compute_metrics
        result = Result(name=spec["name"], spec=spec, equity=equity,
                        cycles=cycles, metrics={})
        result.metrics = compute_metrics(result, self.s.initial_capital, mult)
        return result
