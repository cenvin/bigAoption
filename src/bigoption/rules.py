"""持有期内的事件化退出规则。

配置示例（写在策略 spec 里）：

    "exit_rules": [
      {"type": "stop_loss", "threshold": 15000},
      {"type": "iv_exit", "below": 0.3}
    ]

规则按列表顺序检查，第一条触发即按当日收盘价平掉全部腿，并记录退出原因。
未配置规则时行为与原版一致（持有到期）。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class ExitContext:
    day: date
    pnl: float                 # 本期浮动盈亏（元，已计入持仓成本与费用）
    hold_days: int             # 自开仓起的自然日数
    iv_rank: float | None      # 当日 ATM IV 分位
    atm_iv: float | None


class ExitRule(Protocol):
    name: str

    def check(self, ctx: ExitContext) -> bool:
        ...


@dataclass(frozen=True)
class StopLossRule:
    threshold: float
    name: str = "stop_loss"

    def check(self, ctx: ExitContext) -> bool:
        return ctx.pnl <= -self.threshold


@dataclass(frozen=True)
class TakeProfitRule:
    threshold: float
    name: str = "take_profit"

    def check(self, ctx: ExitContext) -> bool:
        return ctx.pnl >= self.threshold


@dataclass(frozen=True)
class TimeExitRule:
    days: int
    name: str = "time_exit"

    def check(self, ctx: ExitContext) -> bool:
        return ctx.hold_days >= self.days


@dataclass(frozen=True)
class IvRankExitRule:
    below: float | None = None
    above: float | None = None
    name: str = "iv_exit"

    def check(self, ctx: ExitContext) -> bool:
        if ctx.iv_rank is None:
            return False
        return ((self.below is not None and ctx.iv_rank <= self.below)
                or (self.above is not None and ctx.iv_rank >= self.above))


def build_rules(spec: dict) -> list[ExitRule]:
    rules: list[ExitRule] = []
    for raw in spec.get("exit_rules", []) or []:
        kind = raw.get("type")
        if kind == "stop_loss":
            rules.append(StopLossRule(float(raw["threshold"])))
        elif kind == "take_profit":
            rules.append(TakeProfitRule(float(raw["threshold"])))
        elif kind == "time_exit":
            rules.append(TimeExitRule(int(raw["days"])))
        elif kind == "iv_exit":
            rules.append(IvRankExitRule(raw.get("below"), raw.get("above")))
        else:
            raise ValueError(f"未知退出规则 {kind}")
    return rules
