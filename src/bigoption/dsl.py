"""声明式策略腿定义。

策略形态不再写死在回测引擎里，而是由数据描述：

- 新配置直接写 ``legs``（推荐），引擎只做解释执行；
- 旧配置只写 ``kind`` 时，用 ``LEG_TEMPLATES`` 渲染出等价的 ``legs``，
  保证历史配置与单元测试继续可用。

一条腿的字段：

===================  ============================================
字段                 含义
===================  ============================================
cp                   ``C`` / ``P`` / ``IDX``
ref                  ``spot``（按标的价格选实虚档）/ ``atm``（相对 ATM 网格）
moneyness/tier       ``ref=spot`` 时的实虚与第几档
offset               ``ref=atm`` 时相对 ATM 的行权价档数
side                 +1 买方 / -1 卖方
qty                  张数
month                ``near``（当期）/ ``far``（次月）
===================  ============================================
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

# 纯数据模板：{cp}/{moneyness}/{tier}/{side} 为占位符，其余为固定结构。
LEG_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "single": [
        {"cp": "{cp}", "ref": "spot", "moneyness": "{moneyness}",
         "tier": "{tier}", "side": "{side}"},
    ],
    "straddle": [
        {"cp": "C", "ref": "atm", "offset": 0, "side": "{side}"},
        {"cp": "P", "ref": "atm", "offset": 0, "side": "{side}"},
    ],
    "strangle": [
        {"cp": "C", "ref": "spot", "moneyness": "otm", "tier": 1, "side": "{side}"},
        {"cp": "P", "ref": "spot", "moneyness": "otm", "tier": 1, "side": "{side}"},
    ],
    "covered_call": [
        {"cp": "IDX", "side": 1},
        {"cp": "C", "ref": "spot", "moneyness": "otm", "tier": 1, "side": -1},
    ],
    "calendar": [
        {"cp": "C", "ref": "atm", "offset": 0, "side": -1},
        {"cp": "C", "ref": "atm", "offset": 0, "month": "far", "side": 1},
    ],
    "bull_call_spread": [
        {"cp": "C", "offset": 0, "side": 1},
        {"cp": "C", "offset": 1, "side": -1},
    ],
    "bear_put_spread": [
        {"cp": "P", "offset": 0, "side": 1},
        {"cp": "P", "offset": -1, "side": -1},
    ],
    "bull_put_spread": [
        {"cp": "P", "offset": -1, "side": -1},
        {"cp": "P", "offset": -2, "side": 1},
    ],
    "bear_call_spread": [
        {"cp": "C", "offset": 1, "side": -1},
        {"cp": "C", "offset": 2, "side": 1},
    ],
    "long_call_butterfly": [
        {"cp": "C", "offset": -1, "side": 1},
        {"cp": "C", "offset": 0, "side": -1, "qty": 2},
        {"cp": "C", "offset": 1, "side": 1},
    ],
    "short_call_butterfly": [
        {"cp": "C", "offset": -1, "side": -1},
        {"cp": "C", "offset": 0, "side": 1, "qty": 2},
        {"cp": "C", "offset": 1, "side": -1},
    ],
    "iron_condor": [
        {"cp": "P", "offset": -1, "side": -1},
        {"cp": "P", "offset": -2, "side": 1},
        {"cp": "C", "offset": 1, "side": -1},
        {"cp": "C", "offset": 2, "side": 1},
    ],
    "iron_butterfly": [
        {"cp": "P", "offset": 0, "side": -1},
        {"cp": "P", "offset": -1, "side": 1},
        {"cp": "C", "offset": 0, "side": -1},
        {"cp": "C", "offset": 1, "side": 1},
    ],
    "protective_put": [
        {"cp": "IDX", "side": 1},
        {"cp": "P", "offset": -1, "side": 1},
    ],
    "synthetic_long": [
        {"cp": "C", "offset": 0, "side": 1},
        {"cp": "P", "offset": 0, "side": -1},
    ],
    "ratio_spread": [
        {"cp": "P", "offset": -1, "side": -1, "qty": 2},
        {"cp": "P", "offset": -3, "side": 1},
    ],
    "backspread": [
        {"cp": "C", "offset": 0, "side": -1},
        {"cp": "C", "offset": 1, "side": 1, "qty": 2},
    ],
    "diagonal_spread": [
        {"cp": "C", "offset": 0, "side": -1},
        {"cp": "C", "offset": 1, "month": "far", "side": 1},
    ],
    "collar": [
        {"cp": "IDX", "side": 1},
        {"cp": "P", "offset": -1, "side": 1},
        {"cp": "C", "offset": 1, "side": -1},
    ],
    "box_spread": [
        {"cp": "C", "offset": 0, "side": 1},
        {"cp": "C", "offset": 1, "side": -1},
        {"cp": "P", "offset": 1, "side": 1},
        {"cp": "P", "offset": 0, "side": -1},
    ],
    "conversion": [
        {"cp": "IDX", "side": 1},
        {"cp": "P", "offset": 0, "side": 1},
        {"cp": "C", "offset": 0, "side": -1},
    ],
    "reversal": [
        {"cp": "IDX", "side": -1},
        {"cp": "P", "offset": 0, "side": -1},
        {"cp": "C", "offset": 0, "side": 1},
    ],
    "jelly_roll": [
        {"cp": "C", "offset": 0, "side": -1},
        {"cp": "P", "offset": 0, "side": 1},
        {"cp": "C", "offset": 0, "month": "far", "side": 1},
        {"cp": "P", "offset": 0, "month": "far", "side": -1},
    ],
    "broken_wing_butterfly": [
        {"cp": "C", "offset": -2, "side": 1},
        {"cp": "C", "offset": 0, "side": -1, "qty": 2},
        {"cp": "C", "offset": 1, "side": 1},
    ],
    "long_guts": [
        {"cp": "P", "offset": 1, "side": 1},
        {"cp": "C", "offset": -1, "side": 1},
    ],
    "short_guts": [
        {"cp": "P", "offset": 1, "side": -1},
        {"cp": "C", "offset": -1, "side": -1},
    ],
    "call_ratio": [
        {"cp": "C", "offset": 1, "side": -1, "qty": 2},
        {"cp": "C", "offset": 3, "side": 1},
    ],
    "put_backspread": [
        {"cp": "P", "offset": 0, "side": -1},
        {"cp": "P", "offset": -1, "side": 1, "qty": 2},
    ],
    "double_calendar": [
        {"cp": "C", "offset": 0, "side": -1},
        {"cp": "P", "offset": 0, "side": -1},
        {"cp": "C", "offset": 0, "month": "far", "side": 1},
        {"cp": "P", "offset": 0, "month": "far", "side": 1},
    ],
    "double_diagonal": [
        {"cp": "C", "offset": 0, "side": -1},
        {"cp": "P", "offset": 0, "side": -1},
        {"cp": "C", "offset": 1, "month": "far", "side": 1},
        {"cp": "P", "offset": -1, "month": "far", "side": 1},
    ],
}

# 到期支付确定、适合用作引擎校准的组合。
DETERMINISTIC_KINDS = {"box_spread", "conversion", "reversal"}


def resolve_legs(spec: dict) -> list[dict[str, Any]]:
    """返回归一化后的腿描述。显式 ``legs`` 优先，否则按 ``kind`` 渲染模板。"""
    if isinstance(spec.get("legs"), list) and spec["legs"]:
        out = []
        for raw in spec["legs"]:
            leg = deepcopy(raw)
            leg.setdefault("ref", "spot" if leg.get("moneyness") else "atm")
            leg.setdefault("offset", 0)
            leg.setdefault("moneyness", "atm")
            leg.setdefault("tier", 1)
            leg.setdefault("qty", 1)
            leg.setdefault("month", "near")
            leg.setdefault("side", -1)
            out.append(leg)
        return out

    kind = spec.get("kind")
    template = LEG_TEMPLATES.get(kind)
    if template is None:
        raise ValueError(f"未知策略类型 {kind}：请提供 legs 或使用已知 kind")
    side = 1 if spec.get("position", "short") == "long" else -1
    values = {
        "cp": spec.get("cp"),
        "moneyness": spec.get("moneyness", "atm"),
        "tier": spec.get("tier", 1),
        "side": side,
    }
    out = []
    for raw in template:
        leg: dict[str, Any] = {}
        for key, value in raw.items():
            if isinstance(value, str) and value.startswith("{") and value.endswith("}"):
                value = values[value[1:-1]]
            leg[key] = value
        leg.setdefault("ref", "spot" if leg.get("moneyness") else "atm")
        leg.setdefault("offset", 0)
        leg.setdefault("moneyness", "atm")
        leg.setdefault("tier", 1)
        leg.setdefault("qty", 1)
        leg.setdefault("month", "near")
        out.append(leg)
    return out
