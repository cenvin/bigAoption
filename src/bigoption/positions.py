"""头寸与持仓账簿：让「持仓」成为一等公民。

引擎不再用 ``(Leg, 成交价)`` 元组散落记录状态，而是用可变 ``Position`` 对象
封装剩余张数、已实现盈亏与平仓动作；``PositionBook`` 管理一个周期内的全部
头寸，支持全平、部分平仓与加仓。

引擎的现金流约定保持不变：买方 side=+1、卖方 side=-1；建仓价含滑点，
平仓价按退出逻辑传入，手续费与滑点由成本模型提供。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Callable, Optional

from .costs import CostModel
from .model import Leg


@dataclass
class Position:
    leg: Leg
    open_price: float            # 含滑点的成交价
    market_price: float          # 建仓时市价（保证金口径使用）
    qty: int                     # 剩余张数
    entry_volume: Optional[int]
    open_date: date
    mult: float

    @property
    def closed(self) -> bool:
        return self.qty <= 0

    def mark_pnl(self, mark: float, qty: int | None = None) -> float:
        n = self.qty if qty is None else min(qty, self.qty)
        return (mark - self.open_price) * self.mult * self.leg.side * n

    def close_at(self, exit_price: float, cost: CostModel,
                 qty: int | None = None) -> float:
        """按给定退出价平掉 qty 张（默认全部），返回含手续费的净盈亏。"""
        n = self.qty if qty is None else min(qty, self.qty)
        if n <= 0:
            return 0.0
        pnl = (exit_price - self.open_price) * self.mult * self.leg.side * n
        pnl -= cost.fee(n)
        self.qty -= n
        return pnl

    def add(self, qty: int, price: float, cost: CostModel) -> float:
        """加仓：返回新建仓的手续费（负现金流）。"""
        if qty <= 0:
            return 0.0
        total = self.qty + qty
        # 加权平均成交价，保持后续盯市口径一致
        self.open_price = (self.open_price * self.qty + price * qty) / total
        self.qty = total
        return -cost.fee(qty)


class PositionBook:
    """一个周期内的全部头寸；realized 从开仓手续费开始累计，平仓净盈亏随之累加。"""

    def __init__(self, mult: float, cost: CostModel):
        self.mult = mult
        self.cost = cost
        self.positions: list[Position] = []
        self.realized = 0.0

    def open(self, entries: list[tuple[Leg, float, float]],
             volumes: dict[str, int], day: date) -> None:
        for leg, fill, market in entries:
            self.positions.append(Position(
                leg=leg, open_price=fill, market_price=market, qty=leg.qty,
                entry_volume=volumes.get(leg.code), open_date=day, mult=self.mult))
        self.realized -= self.cost.fee(sum(leg.qty for leg, _, _ in entries))

    @property
    def fills(self) -> dict[str, float]:
        return {p.leg.code: p.market_price for p in self.positions}

    @property
    def open_qty(self) -> int:
        return sum(p.qty for p in self.positions if not p.closed)

    def mark(self, price_of: Callable[[Position], float],
             carry_accrual: float = 0.0) -> float:
        total = 0.0
        for p in self.positions:
            if p.closed:
                continue
            total += p.mark_pnl(price_of(p))
        return total - carry_accrual

    def close_partial(self, code: str, qty: int,
                      exit_price_of: Callable[[Position], float]) -> float:
        """部分平仓：按 code 找第一个未平头寸，返回净盈亏并计入 realized。"""
        for p in self.positions:
            if p.leg.code == code and not p.closed:
                pnl = p.close_at(exit_price_of(p), self.cost, qty)
                self.realized += pnl
                return pnl
        return 0.0

    def add_position(self, code: str, qty: int, price: float) -> float:
        """加仓：按 code 找第一个未平头寸。"""
        for p in self.positions:
            if p.leg.code == code and not p.closed:
                return p.add(qty, price, self.cost)
        return 0.0

    def close_all(self, exit_price_of: Callable[[Position], float]) -> float:
        """全平：返回本期净盈亏（不含 carry / 对冲，由引擎叠加）并计入 realized。"""
        total = 0.0
        for p in self.positions:
            if not p.closed:
                total += p.close_at(exit_price_of(p), self.cost)
        self.realized += total
        return total
