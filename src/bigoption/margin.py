"""可插拔保证金/资金占用模型。

- ``research``：v2 原研究近似，交易所保证金公式 + 保护腿按行权价宽度封顶；
- ``max_loss``：到期情景下的最大亏损（更保守，覆盖更宽的价格区间）；
- ``notional``：全额名义价值（无杠杆口径），用于对照资金效率排名。

三种模型都不含交易所组合保证金细则。
"""
from __future__ import annotations

from datetime import date
from typing import Protocol

from .dsl import DETERMINISTIC_KINDS
from .model import Leg, intrinsic


class MarginModel(Protocol):
    name: str

    def margin(self, legs: list[Leg], fills: dict[str, float], spot: float,
               mult: float, close_expiry: date, policy: str,
               short_margin_rate: float) -> float:
        ...


def _max_loss(legs, fills, spot, mult, close_expiry, upper: float = 2.0) -> float:
    def pnl_at(st: float) -> float:
        total = 0.0
        for leg in legs:
            if leg.cp == "IDX":
                total += (st - fills.get(leg.code, spot)) * mult * leg.side * leg.qty
            elif leg.expiry is not None and leg.expiry <= close_expiry:
                total += ((intrinsic(leg.cp, leg.strike, st)
                           - fills.get(leg.code, 0.0)) * mult * leg.side * leg.qty)
        return total

    grid = [spot * i / 100.0 for i in range(0, int(upper * 100) + 1)]
    return max(0.0, -min(pnl_at(st) for st in grid))


class ResearchMarginModel:
    name = "research"

    def margin(self, legs, fills, spot, mult, close_expiry, policy,
               short_margin_rate):
        base = spot * mult * short_margin_rate
        max_loss = _max_loss(legs, fills, spot, mult, close_expiry)
        if policy == "deterministic":
            return max_loss

        holds_index = any(l.cp == "IDX" for l in legs)
        expiring = [l for l in legs
                    if l.cp in ("C", "P")
                    and l.expiry is not None and l.expiry <= close_expiry]

        if not holds_index:
            slope_low = -sum(l.side * l.qty for l in expiring if l.cp == "P")
            slope_high = sum(l.side * l.qty for l in expiring if l.cp == "C")
            if slope_low <= 0 and slope_high >= 0:
                return max_loss

        exchange = 0.0
        long_qty = {id(l): l.qty for l in legs if l.side > 0 and l.cp in ("C", "P")}
        for leg in legs:
            if leg.cp == "IDX":
                exchange += base * abs(leg.qty)
                continue
            if leg.side >= 0 or holds_index:
                continue
            otm = (max(leg.strike - spot, 0.0) if leg.cp == "C"
                   else max(spot - leg.strike, 0.0))
            per = (fills.get(leg.code, 0.0) * mult
                   + max(base - otm * mult, base * 0.5))
            need, capped = leg.qty, 0.0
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


class MaxLossMarginModel:
    name = "max_loss"

    def margin(self, legs, fills, spot, mult, close_expiry, policy,
               short_margin_rate):
        # 覆盖到 10 倍标的价格，避免裸卖 Call 的上行尾部被忽略。
        return _max_loss(legs, fills, spot, mult, close_expiry, upper=10.0)


class NotionalMarginModel:
    name = "notional"

    def margin(self, legs, fills, spot, mult, close_expiry, policy,
               short_margin_rate):
        return sum(abs(l.qty) for l in legs) * spot * mult


def build_margin_model(settings):
    name = getattr(settings, "margin_model", "research") or "research"
    models = {m.name: m for m in
              (ResearchMarginModel(), MaxLossMarginModel(), NotionalMarginModel())}
    if name not in models:
        raise ValueError(f"未知保证金模型 {name}：可选 {', '.join(models)}")
    return models[name]


def policy_of(spec: dict) -> str:
    kind = spec.get("kind", "")
    return spec.get("margin_policy") or (
        "deterministic" if kind in DETERMINISTIC_KINDS else "exchange")
