"""输出回测结论：CSV + Markdown。"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .engine import Result


METRIC_COLUMNS = [
    "name", "total", "n_cycles", "years", "annualized_on_capital",
    "return_on_avg_notional", "mdd", "return_mdd_ratio", "win_rate",
    "profit_factor", "worst_cycle", "median_entry_volume",
    "low_liquidity_cycles", "stale_fill_cycles",
]


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def write_result(result: Result, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    m = result.metrics
    _write_csv(out_dir / "equity.csv", ["date", "equity"],
               [[d.isoformat(), round(v, 2)] for d, v in result.equity])
    _write_csv(out_dir / "cycles.csv",
               ["ym", "open_date", "expiry", "spot", "legs", "net", "entry_volume", "stale_fill"],
               [[c.ym, c.open_date.isoformat(), c.expiry.isoformat(), round(c.spot, 2),
                 " & ".join(f"{l.code}:{'L' if l.side > 0 else 'S'}x{l.qty}" for l in c.legs),
                 round(c.net, 2), c.entry_volume, c.stale_fill] for c in result.cycles])
    lines = [
        f"# {result.name}", "",
        f"- 品种：{result.spec.get('symbol')}；类型：{result.spec.get('kind')}；"
        f"档位：{result.spec.get('moneyness', '-')}{result.spec.get('tier', '')}；"
        f"持有：{result.spec.get('hold_months', 1)} 个月",
        f"- 净收益（含双边成本）：{m.get('total'):,.0f} 元，{m.get('n_cycles')} 期，"
        f"跨度 {m.get('years')} 年",
        f"- 最大回撤（逐日盯市）：{m.get('mdd'):,.0f} 元；"
        f"收益/回撤：{m.get('return_mdd_ratio')}",
        f"- 胜率：{m.get('win_rate'):.1%}；盈亏比：{m.get('profit_factor')}；"
        f"最差单期：{m.get('worst_cycle'):,.0f} 元",
        f"- 开仓日成交量中位数：{m.get('median_entry_volume')} 手；"
        f"不足 100 手的期数：{m.get('low_liquidity_cycles')}",
        f"- 使用前填价格的期数：{m.get('stale_fill_cycles')}", "",
        "## 逐期盈亏", "",
        "| 月份 | 开仓日 | 到期日 | 标的点位 | 净盈亏 | 成交量 |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for c in result.cycles:
        lines.append(f"| {c.ym} | {c.open_date} | {c.expiry} | {c.spot:.0f} | "
                     f"{c.net:,.0f} | {c.entry_volume or '-'} |")
    (out_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_summary(results: list[Result], gross: dict[str, Result], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in results:
        m = dict(r.metrics)
        g = gross.get(r.name)
        m["cost_drag"] = round(g.metrics["total"] - m["total"], 0) if g else None
        m["gross_total"] = round(g.metrics["total"], 0) if g else None
        m["name"] = r.name
        rows.append(m)
    cols = METRIC_COLUMNS + ["gross_total", "cost_drag"]
    _write_csv(out_dir / "summary.csv", cols,
               [[row.get(c, "") for c in cols] for row in rows])

    ranked = sorted(rows, key=lambda x: -(x["total"] or 0))
    lines = [
        "# bigAoption v2 回测总览（含双边成本）", "",
        "> 所有数字均为 1 张合约、逐日盯市、双边手续费 15 元/手 + 滑点 2 点/边。"
        "到期按指数收盘价近似行权结算价。不构成投资建议。", "",
        "## 按净收益排序", "",
        "| 策略 | 净收益 | 总收益(零成本) | 成本拖累 | 最大回撤 | 收益/回撤 | 胜率 | 期数 | 成交量中位数 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in ranked:
        lines.append(
            f"| {row['name']} | {row['total']:,.0f} | {row.get('gross_total', 0):,.0f} | "
            f"{row.get('cost_drag', 0):,.0f} | {row['mdd']:,.0f} | "
            f"{row.get('return_mdd_ratio') or '-'} | {row['win_rate']:.0%} | "
            f"{row['n_cycles']} | {row.get('median_entry_volume') or '-'} |"
        )
    (out_dir / "overview.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "summary.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    # 前后半样本稳定性：同名策略在两段的收益排名是否一致
    stability = []
    for r in results:
        nets = [c.net for c in r.cycles]
        half = len(nets) // 2
        stability.append((r.name, sum(nets[:half]), sum(nets[half:]), len(nets)))
    s_lines = [
        "# 前后半样本稳定性检查", "",
        "> 把全部周期按时间对半切分。排名稳定不等于收益稳定：若后半普遍远高于前半，"
        "说明全样本收益主要来自特定市场环境（样本区间约 2025 年年中以后）。", "",
        "| 策略 | 前半收益 | 后半收益 | 后半/前半 | 期数 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, first, second, n in sorted(stability, key=lambda x: -(x[1] + x[2])):
        ratio = f"{second / first:.2f}x" if first > 0 else "-"
        s_lines.append(f"| {name} | {first:,.0f} | {second:,.0f} | {ratio} | {n} |")
    pos = [x for x in stability if x[1] > 0]
    ratios = sorted(x[2] / x[1] for x in pos)
    median_ratio = ratios[len(ratios) // 2] if ratios else 0
    best_first = max(stability, key=lambda x: x[1])
    best_second = max(stability, key=lambda x: x[2])
    s_lines += ["", f"- 前半最优：**{best_first[0]}**（{best_first[1]:,.0f}）",
                f"- 后半最优：**{best_second[0]}**（{best_second[1]:,.0f}）",
                f"- 盈利策略的「后半/前半」收益中位数：**{median_ratio:.2f}x**，"
                "说明收益高度依赖样本区间，不宜按全样本年化直接外推。", ""]
    (out_dir / "stability.md").write_text("\n".join(s_lines), encoding="utf-8")
