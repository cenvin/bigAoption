"""逐日盯市回测引擎：日频、规则化选合约、双边成本、现金交割。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional
import math

from . import data as D
from . import vol
from .model import (Leg, add_months, contract_code, contract_month, expiry_date,
                    intrinsic, next_trading_day, select_strike, strike_grid,
                    ym_key)

# 需要为指数腿计融资成本的无风险套利类策略（其余含指数腿的策略视为已有持仓）
ARBITRAGE_KINDS = {"conversion", "reversal"}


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
    risk_free_rate: float = 0.02
    index_carry_rate_annual: float = 0.03
    hedge_cost_points_per_unit: float = 0.7
    hedge_threshold_units: float = 0.2
    futures_symbols: dict[str, str] | None = None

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
                           "hedge_cost_points_per_unit": 0.0,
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
    margin: float = 0.0
    atm_iv: Optional[float] = None
    iv_rank: Optional[float] = None
    net_delta: Optional[float] = None
    underlying_pnl: float = 0.0
    carry_cost: float = 0.0
    hedge_cost: float = 0.0
    futures_used: bool = False
    entry_futures: Optional[float] = None
    basis_annualized: Optional[float] = None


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

    # 组合内的档位一律相对 ATM，避免"ATM 恰好是最接近的虚值档"时出现零宽度
    grid = strike_grid(product)
    atm_strike = select_strike(product, spot, "C", "atm")
    ai = grid.index(atm_strike) if atm_strike in grid else None

    def K(step: int) -> Optional[float]:
        if ai is None:
            return None
        j = ai + step
        return grid[j] if 0 <= j < len(grid) else None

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
        return legs(opt("C", K(0), s=1), opt("C", K(1), s=-1)), expiry

    if kind == "bear_put_spread":
        return legs(opt("P", K(0), s=1), opt("P", K(-1), s=-1)), expiry

    if kind == "bull_put_spread":
        return legs(opt("P", K(-1), s=-1), opt("P", K(-2), s=1)), expiry

    if kind == "bear_call_spread":
        return legs(opt("C", K(1), s=-1), opt("C", K(2), s=1)), expiry

    if kind == "long_call_butterfly":
        return legs(opt("C", K(-1), s=1),
                    opt("C", K(0), s=-1, qty=2),
                    opt("C", K(1), s=1)), expiry

    if kind == "short_call_butterfly":
        return legs(opt("C", K(-1), s=-1),
                    opt("C", K(0), s=1, qty=2),
                    opt("C", K(1), s=-1)), expiry

    if kind == "iron_condor":
        return legs(opt("P", K(-1), s=-1),
                    opt("P", K(-2), s=1),
                    opt("C", K(1), s=-1),
                    opt("C", K(2), s=1)), expiry

    if kind == "iron_butterfly":
        return legs(opt("P", K(0), s=-1),
                    opt("P", K(-1), s=1),
                    opt("C", K(0), s=-1),
                    opt("C", K(1), s=1)), expiry

    if kind == "protective_put":
        idx = Leg(f"{product}-IDX", "IDX", 0.0, None, 1)
        return legs(idx, opt("P", K(-1), s=1)), expiry

    if kind == "synthetic_long":
        return legs(opt("C", K(0), s=1), opt("P", K(0), s=-1)), expiry

    if kind == "ratio_spread":
        return legs(opt("P", K(-1), s=-1, qty=2),
                    opt("P", K(-3), s=1)), expiry

    if kind == "backspread":
        return legs(opt("C", K(0), s=-1),
                    opt("C", K(1), s=1, qty=2)), expiry

    if kind == "diagonal_spread":
        far = add_months(year, month, 1)
        return legs(opt("C", K(0), s=-1),
                    opt("C", K(1), s=1, target=far)), expiry

    if kind == "collar":
        # 领口：多头指数 + 买虚1 Put 保护 + 卖虚1 Call 融资
        idx = Leg(f"{product}-IDX", "IDX", 0.0, None, 1)
        return legs(idx,
                    opt("P", K(-1), s=1),
                    opt("C", K(1), s=-1)), expiry

    if kind == "box_spread":
        # 箱体：牛市认购价差 + 熊市认沽价差，到期支付恒为 (K2-K1)
        k1, k2 = K(0), K(1)
        if k1 is None or k2 is None or k2 <= k1:
            return [], expiry
        return legs(opt("C", k1, s=1), opt("C", k2, s=-1),
                    opt("P", k2, s=1), opt("P", k1, s=-1)), expiry

    if kind == "conversion":
        # 转换：多指数 + 买 Put + 卖 Call（同一行权价），理论利润 0
        k = K(0)
        idx = Leg(f"{product}-IDX", "IDX", 0.0, None, 1)
        return legs(idx, opt("P", k, s=1), opt("C", k, s=-1)), expiry

    if kind == "reversal":
        # 反转换：空指数 + 卖 Put + 买 Call（同一行权价），理论利润 0
        k = K(0)
        idx = Leg(f"{product}-IDX", "IDX", 0.0, None, -1)
        return legs(idx, opt("P", k, s=-1), opt("C", k, s=1)), expiry

    if kind == "jelly_roll":
        # Jelly Roll：同价近月/次月 合成多空对调，衡量展期成本
        far = add_months(year, month, 1)
        k = K(0)
        return legs(opt("C", k, s=-1),
                    opt("P", k, s=1),
                    opt("C", k, s=1, target=far),
                    opt("P", k, s=-1, target=far)), expiry

    if kind == "broken_wing_butterfly":
        # 破翼蝶式：买 实2 Call + 卖 2×ATM Call + 买 虚1 Call
        return legs(opt("C", K(-2), s=1),
                    opt("C", K(0), s=-1, qty=2),
                    opt("C", K(1), s=1)), expiry

    if kind == "long_guts":
        # 买入 Guts：买 实1 Put + 买 实1 Call（均实值）
        return legs(opt("P", K(1), s=1), opt("C", K(-1), s=1)), expiry

    if kind == "short_guts":
        return legs(opt("P", K(1), s=-1), opt("C", K(-1), s=-1)), expiry

    if kind == "call_ratio":
        return legs(opt("C", K(1), s=-1, qty=2),
                    opt("C", K(3), s=1)), expiry

    if kind == "put_backspread":
        return legs(opt("P", K(0), s=-1),
                    opt("P", K(-1), s=1, qty=2)), expiry

    if kind == "double_calendar":
        far = add_months(year, month, 1)
        return legs(opt("C", K(0), s=-1), opt("P", K(0), s=-1),
                    opt("C", K(0), s=1, target=far),
                    opt("P", K(0), s=1, target=far)), expiry

    if kind == "double_diagonal":
        far = add_months(year, month, 1)
        return legs(opt("C", K(0), s=-1), opt("P", K(0), s=-1),
                    opt("C", K(1), s=1, target=far),
                    opt("P", K(-1), s=1, target=far)), expiry

    raise ValueError(f"未知策略类型 {kind}")


class Backtest:
    def __init__(self, settings: Settings, index: dict, options: dict,
                 futures: dict | None = None):
        self.s = settings
        self.index = index
        self.options = options
        self.futures = futures or {}
        self.warnings: list[str] = []
        self._iv_cache: dict[str, dict[date, float]] = {}
        self._delta_cache: dict[tuple, float] = {}

    def _atm_ivs(self, product: str) -> dict[date, float]:
        if product not in self._iv_cache:
            self._iv_cache[product] = vol.atm_iv_series(
                self.index[product], self.options, product, self.s.risk_free_rate)
        return self._iv_cache[product]

    def _futures_code(self, product: str, y: int, m: int) -> str:
        mapping = self.s.futures_symbols or {"HO": "IH", "IO": "IF", "MO": "IM"}
        return f"{mapping.get(product, product)}{y % 100:02d}{m:02d}"

    def _net_delta(self, product: str, entries: list[tuple[Leg, float, float]],
                   day: date, spot: float, atm_iv: float | None) -> float:
        """当日组合 Delta（指数点单位），逐合约缓存。"""
        total = 0.0
        for leg, _, _ in entries:
            if leg.cp == "IDX":
                total += leg.side * leg.qty
                continue
            key = (product, leg.code, day)
            if key not in self._delta_cache:
                d = 0.0
                if leg.expiry is not None:
                    T = (leg.expiry - day).days / 365.0
                    if T > 0:
                        series = self.options.get((product, leg.code))
                        px, _ = D.price_on(series, day, self.s.mark_price_field) if series else (None, False)
                        if px:
                            F = spot * math.exp(self.s.risk_free_rate * T)
                            iv = vol.implied_vol(leg.cp, px, F, leg.strike, T,
                                                 self.s.risk_free_rate)
                            if iv is None:
                                iv = atm_iv
                            if iv is not None:
                                d = vol.delta(leg.cp, F, leg.strike, T, iv,
                                              self.s.risk_free_rate)
                self._delta_cache[key] = d
            total += self._delta_cache[key] * leg.side * leg.qty
        return total

    def _margin(self, legs: list[Leg], fills: dict[str, float], spot: float,
                mult: float, close_expiry: date, kind: str) -> float:
        """保证金占用（研究口径，非交易所精确值）。

        - 套利类（箱体/转换/反转换）：占用取到期最大亏损，确定支付组合接近 0。
        - 其余：交易所卖方保证金近似，同到期同方向被保护的空腿按行权价宽度封顶；
          指数多头/空头按 15% 名义价值计占用，被指数覆盖的卖出期权不再重复计。
        """
        s = self.s
        base = spot * mult * s.short_margin_rate

        def pnl_at(st: float) -> float:
            total = 0.0
            for leg in legs:
                if leg.cp == "IDX":
                    total += (st - fills.get(leg.code, spot)) * mult * leg.side * leg.qty
                elif leg.expiry is not None and leg.expiry <= close_expiry:
                    total += ((intrinsic(leg.cp, leg.strike, st)
                               - fills.get(leg.code, 0.0))
                              * mult * leg.side * leg.qty)
            return total

        grid = [spot * i / 100.0 for i in range(0, 201)]
        max_loss = max(0.0, -min(pnl_at(st) for st in grid))
        if kind in ARBITRAGE_KINDS or kind == "box_spread":
            return max_loss

        holds_index = any(l.cp == "IDX" for l in legs)
        expiring = [l for l in legs
                    if l.cp in ("C", "P")
                    and l.expiry is not None and l.expiry <= close_expiry]

        if not holds_index:
            # 无指数腿：风险有界（两翼都不亏）用到期最大亏损，否则用交易所保证金。
            # 空头 put 的到期斜率 +1（S→0 亏损扩大），空头 call 的斜率 -1（S→∞ 亏损扩大）。
            slope_low = -sum(l.side * l.qty for l in expiring if l.cp == "P")
            slope_high = sum(l.side * l.qty for l in expiring if l.cp == "C")
            if slope_low <= 0 and slope_high >= 0:
                return max_loss

        exchange = 0.0
        long_qty = {id(l): l.qty for l in legs
                    if l.side > 0 and l.cp in ("C", "P")}
        for leg in legs:
            if leg.cp == "IDX":
                exchange += base * abs(leg.qty)
                continue
            if leg.side >= 0:
                continue
            if holds_index:
                continue  # 已被指数腿覆盖
            otm = (max(leg.strike - spot, 0.0) if leg.cp == "C"
                   else max(spot - leg.strike, 0.0))
            per = (fills.get(leg.code, 0.0) * mult
                   + max(base - otm * mult, base * 0.5))
            need = leg.qty
            capped = 0.0
            for lng in legs:
                if need <= 0:
                    break
                if lng.side <= 0 or lng.cp != leg.cp or lng.expiry != leg.expiry:
                    continue
                protective = ((leg.cp == "C" and lng.strike > leg.strike)
                              or (leg.cp == "P" and lng.strike < leg.strike))
                avail = long_qty.get(id(lng), 0)
                if not protective or avail <= 0:
                    continue
                use = min(need, avail)
                capped += abs(leg.strike - lng.strike) * mult * use
                long_qty[id(lng)] = avail - use
                need -= use
            exchange += capped + per * need
        return exchange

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

            use_fut = bool(spec.get("use_futures")) and bool(self.futures)
            fut_code = self._futures_code(product, ty, tm)
            fut_series = self.futures.get((product, fut_code)) if use_fut else None
            futures_used = bool(fut_series)
            entry_futures = None
            basis_annualized = None
            if spec.get("use_futures") and not fut_series:
                self.warnings.append(
                    f"{spec['name']} {targ}: 缺少期货 {fut_code}，指数腿回退到现货")

            entries: list[tuple[Leg, float, float]] = []  # (腿, 成交价, 市场价)
            volumes: list[int] = []
            stale = False
            ok = True
            for leg in legs:
                if leg.cp == "IDX":
                    px = spot
                    if fut_series:
                        fp, _ = D.price_on(fut_series, od, "close")
                        if fp:
                            px = fp
                            entry_futures = fp
                            days = max((close_expiry - od).days, 1)
                            basis_annualized = (fp / spot - 1.0) * 365.0 / days
                    entries.append((leg, px, px))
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
                entries.append((leg, adj, price))
                vol_today = series[od].get("volume") if od in series else None
                if vol_today is not None:
                    volumes.append(int(vol_today))
            if not ok:
                y, m = ty, tm
                continue

            fills = {leg.code: px for leg, _, px in entries}
            margin = self._margin(legs, fills, spot, mult, close_expiry,
                                  spec["kind"])

            # 开仓时的波动率/Delta 快照（用于 IV 分位与风险敞口分析）
            atm_iv = self._atm_ivs(product).get(od)
            iv_rank = (vol.iv_rank(self._atm_ivs(product), od, atm_iv)
                       if atm_iv is not None else None)
            net_delta = self._net_delta(product, entries, od, spot, atm_iv)

            # 套利类策略为指数腿计融资成本（其余指数腿视为已有持仓）
            carry_cost = 0.0
            if (spec["kind"] in ARBITRAGE_KINDS
                    and not spec.get("use_futures")
                    and any(l.cp == "IDX" for l in legs)):
                days = (close_expiry - od).days
                carry_cost = spot * mult * s.index_carry_rate_annual * days / 365.0

            # 开仓费用
            realized -= s.fee_per_contract_per_side * sum(leg.qty for leg in legs)

            # 逐日盯市
            hedge_delta = bool(spec.get("hedge_delta"))
            hedge_units = 0.0
            hedge_total = 0.0
            hedge_cost_total = 0.0
            prev_spot = None
            mark_dates = [d for d in tdays if od <= d <= close_expiry]
            for d in mark_dates:
                fl = 0.0
                for leg, entry_price, _ in entries:
                    if leg.cp == "IDX":
                        mark = float(index_bars[d]["close"])
                        if fut_series:
                            fp, _ = D.price_on(fut_series, d, "close")
                            if fp:
                                mark = fp
                    else:
                        mark_series = self.options[(product, leg.code)]
                        mark, _ = D.price_on(mark_series, d, s.mark_price_field)
                        mark = mark if mark is not None else entry_price
                    fl += (mark - entry_price) * mult * leg.side * leg.qty
                if carry_cost:
                    elapsed = (d - od).days
                    fl -= carry_cost * min(elapsed / max((close_expiry - od).days, 1), 1.0)
                if hedge_delta:
                    mark_spot = float(index_bars[d]["close"])
                    if prev_spot is not None:
                        pnl_h = hedge_units * (mark_spot - prev_spot) * mult
                        fl += pnl_h
                        hedge_total += pnl_h
                    prev_spot = mark_spot
                    target = -self._net_delta(product, entries, d, mark_spot, atm_iv)
                    if abs(target - hedge_units) >= s.hedge_threshold_units:
                        cost = abs(target - hedge_units) * s.hedge_cost_points_per_unit * mult
                        fl -= cost
                        hedge_total -= cost
                        hedge_cost_total += cost
                        hedge_units = target
                eq = realized + fl
                if equity and equity[-1][0] == d:
                    equity[-1] = (d, eq)
                else:
                    equity.append((d, eq))

            # 结算 / 平仓
            final_bar = index_bars[close_expiry]
            settle_spot = _index_settle(final_bar, s.settle_price_mode)
            net_this = 0.0
            underlying_pnl = 0.0
            for leg, entry_price, _ in entries:
                if leg.expiry is not None and leg.expiry <= close_expiry and leg.cp != "IDX":
                    exit_price = intrinsic(leg.cp, leg.strike, settle_spot)
                elif leg.cp == "IDX":
                    exit_price = float(final_bar["close"])
                    if fut_series:
                        fp, _ = D.price_on(fut_series, close_expiry, "close")
                        if fp:
                            exit_price = fp
                else:
                    series = self.options[(product, leg.code)]
                    raw, _ = D.price_on(series, close_expiry, s.mark_price_field)
                    raw = raw if raw is not None else entry_price
                    slip = s.slippage_points_per_side
                    exit_price = raw - slip * leg.side
                pnl = (exit_price - entry_price) * mult * leg.side * leg.qty
                if leg.cp == "IDX":
                    underlying_pnl += pnl
                realized += pnl
                net_this += pnl
                exit_fee = s.fee_per_contract_per_side * leg.qty
                realized -= exit_fee
                net_this -= exit_fee

            if carry_cost:
                realized -= carry_cost
                net_this -= carry_cost
            if hedge_delta:
                realized += hedge_total
                net_this += hedge_total

            if equity and equity[-1][0] == close_expiry:
                equity[-1] = (close_expiry, realized)
            else:
                equity.append((close_expiry, realized))

            cycles.append(Cycle(
                strategy=spec["name"], symbol=product, ym=targ, open_date=od,
                expiry=close_expiry, spot=spot, legs=legs, net=net_this,
                entry_volume=sorted(volumes)[len(volumes) // 2] if volumes else None,
                stale_fill=stale, margin=margin, atm_iv=atm_iv, iv_rank=iv_rank,
                net_delta=net_delta, underlying_pnl=underlying_pnl,
                carry_cost=carry_cost, hedge_cost=hedge_cost_total,
                futures_used=futures_used, entry_futures=entry_futures,
                basis_annualized=basis_annualized,
            ))
            y, m = ty, tm

        from .metrics import compute_metrics
        result = Result(name=spec["name"], spec=spec, equity=equity,
                        cycles=cycles, metrics={})
        result.metrics = compute_metrics(result, self.s.initial_capital, mult)
        return result
