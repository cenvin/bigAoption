"""可插拔交易成本模型。

默认 ``flat`` 与 v2 原口径完全一致（固定手续费 + 固定滑点），
新增 ``liquidity`` 模型把滑点拆成"流动性折价 + 冲击成本"，用于定量回答
"成交量只有几十手时策略还能不能放大"。

滑点方向约定：建仓价 = 市价 + slip×side，平仓价 = 市价 − slip×side。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class CostModel(Protocol):
    name: str

    def fee(self, qty: int) -> float:
        """单边手续费（按张数）。"""
        ...

    def entry_slip(self, *, side: int, qty: int, volume: int | None,
                   price: float) -> float:
        """建仓滑点（指数点，已含方向符号）。"""
        ...

    def exit_slip(self, *, side: int, qty: int, volume: int | None,
                  price: float) -> float:
        """平仓滑点（指数点，已含方向符号）。"""
        ...


@dataclass(frozen=True)
class FlatCostModel:
    fee_per_side: float = 15.0
    slippage_points: float = 2.0
    name: str = "flat"

    def fee(self, qty: int) -> float:
        return self.fee_per_side * qty

    def entry_slip(self, *, side: int, qty: int, volume: int | None,
                   price: float) -> float:
        return self.slippage_points * side

    def exit_slip(self, *, side: int, qty: int, volume: int | None,
                  price: float) -> float:
        return -self.slippage_points * side


@dataclass(frozen=True)
class LiquidityCostModel:
    """滑点随成交量与下单量放大。

    - 流动性折价：成交量低于 ``ref_volume`` 时滑点线性放大，最高 ``multiplier`` 倍；
    - 冲击成本：``impact_coefficient × qty² / max(volume, 1)``（指数点），
      因此同样策略放大 N 倍时成本超线性增长；
    - 平仓用开仓日成交量作为该期流动性代理（数据不含逐日滑点）。
    """

    fee_per_side: float = 15.0
    slippage_points: float = 2.0
    ref_volume: int = 1000
    multiplier: float = 4.0
    impact_coefficient: float = 10.0
    name: str = "liquidity"

    def _points(self, qty: int, volume: int | None) -> float:
        if volume is None or volume <= 0:
            factor = self.multiplier
            vol = 1
        else:
            shortage = max(0.0, min(1.0, (self.ref_volume - volume) / self.ref_volume))
            factor = 1.0 + (self.multiplier - 1.0) * shortage
            vol = volume
        impact = self.impact_coefficient * qty * qty / vol
        return self.slippage_points * factor + impact

    def fee(self, qty: int) -> float:
        return self.fee_per_side * qty

    def entry_slip(self, *, side: int, qty: int, volume: int | None,
                   price: float) -> float:
        return self._points(qty, volume) * side

    def exit_slip(self, *, side: int, qty: int, volume: int | None,
                  price: float) -> float:
        return -self._points(qty, volume) * side


def build_cost_model(settings):
    """按配置构造成本模型（手续费/基础滑点始终取 Settings 以兼容 CLI 覆盖）。"""
    name = getattr(settings, "cost_model", "flat") or "flat"
    params = dict(getattr(settings, "cost_model_params", None) or {})
    common = {
        "fee_per_side": settings.fee_per_contract_per_side,
        "slippage_points": settings.slippage_points_per_side,
    }
    if name == "flat":
        return FlatCostModel(**common)
    if name == "liquidity":
        return LiquidityCostModel(**{**common, **params})
    raise ValueError(f"未知成本模型 {name}：可选 flat / liquidity")
