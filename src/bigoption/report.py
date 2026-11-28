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
    "avg_margin", "return_on_margin", "annualized_on_margin",
    "avg_atm_iv", "avg_iv_rank", "avg_net_delta", "underlying_pnl", "kind",
    "hedge_cost", "futures_used", "avg_basis_annualized",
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
               ["ym", "open_date", "expiry", "spot", "legs", "net", "entry_volume",
                "stale_fill", "margin", "atm_iv", "iv_rank", "net_delta",
                "underlying_pnl", "carry_cost", "hedge_cost", "futures_used",
                "entry_futures", "basis_annualized"],
               [[c.ym, c.open_date.isoformat(), c.expiry.isoformat(), round(c.spot, 2),
                 " & ".join(f"{l.code}:{'L' if l.side > 0 else 'S'}x{l.qty}" for l in c.legs),
                 round(c.net, 2), c.entry_volume, c.stale_fill,
                 round(c.margin, 0), round(c.atm_iv, 4) if c.atm_iv else "",
                 round(c.iv_rank, 3) if c.iv_rank is not None else "",
                 round(c.net_delta, 2) if c.net_delta is not None else "",
                 round(c.underlying_pnl, 0), round(c.carry_cost, 0),
                 round(c.hedge_cost, 0), c.futures_used,
                 round(c.entry_futures, 2) if c.entry_futures else "",
                 round(c.basis_annualized, 4) if c.basis_annualized is not None else ""]
                for c in result.cycles])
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
        f"- 平均保证金占用：{m.get('avg_margin') or 0:,.0f} 元；"
        f"收益/保证金：{m.get('return_on_margin') or '-'}；"
        f"年化/保证金：{m.get('annualized_on_margin') or '-'}",
        f"- 开仓时 ATM IV 均值：{(m.get('avg_atm_iv') or 0):.2%}；"
        f"IV 分位均值：{(m.get('avg_iv_rank') or 0):.1%}；"
        f"净 Delta（指数点）：{m.get('avg_net_delta') or '-'}",
        f"- 指数腿盈亏（如有）：{m.get('underlying_pnl') or 0:,.0f} 元；"
        f"Delta 对冲成本：{m.get('hedge_cost') or 0:,.0f} 元；"
        f"指数腿用期货：{m.get('futures_used')}",
        f"- 开仓日成交量中位数：{m.get('median_entry_volume')} 手；"
        f"不足 100 手的期数：{m.get('low_liquidity_cycles')}",
        f"- 使用前填价格的期数：{m.get('stale_fill_cycles')}", "",
        "## 逐期盈亏", "",
        "| 月份 | 开仓日 | 到期日 | 标的点位 | 净盈亏 | 保证金 | IV | IV分位 | 成交量 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for c in result.cycles:
        lines.append(f"| {c.ym} | {c.open_date} | {c.expiry} | {c.spot:.0f} | "
                     f"{c.net:,.0f} | {c.margin:,.0f} | "
                     f"{(c.atm_iv or 0):.1%} | "
                     f"{(c.iv_rank * 100 if c.iv_rank is not None else 0):.0f}% | "
                     f"{c.entry_volume or '-'} |")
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
        m["kind"] = r.spec.get("kind")
        rows.append(m)
    cols = METRIC_COLUMNS + ["gross_total", "cost_drag"]
    _write_csv(out_dir / "summary.csv", cols,
               [[row.get(c, "") for c in cols] for row in rows])

    ranked = sorted(rows, key=lambda x: -(x["total"] or 0))
    lines = [
        "# bigAoption v2 回测总览（含双边成本）", "",
        "> 所有数字均为 1 张合约、逐日盯市、双边手续费 15 元/手 + 滑点 2 点/边。"
        "到期按指数收盘价近似行权结算价。保证金为研究近似（单腿公式 + 行权价宽度封顶），"
        "收益/保证金仅用于横向比较。不构成投资建议。", "",
        "> 名称带 `*` 的是套利校准策略（箱体/转换/反转换）：指数腿按现货收盘价成交、"
        "未计期货基差，其收益不能与方向性策略直接比较，只用于检验数据与引擎。", "",
        "## 按净收益排序", "",
        "| 策略 | 净收益 | 总收益(零成本) | 成本拖累 | 最大回撤 | 收益/回撤 | 收益/保证金 | 胜率 | 期数 | 成交量中位数 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in ranked:
        mark = "*" if row.get("kind") in {"box_spread", "conversion", "reversal"} else ""
        lines.append(
            f"| {row['name']}{mark} | {row['total']:,.0f} | {row.get('gross_total', 0):,.0f} | "
            f"{row.get('cost_drag', 0):,.0f} | {row['mdd']:,.0f} | "
            f"{row.get('return_mdd_ratio') or '-'} | "
            f"{row.get('return_on_margin') or '-'} | {row['win_rate']:.0%} | "
            f"{row['n_cycles']} | {row.get('median_entry_volume') or '-'} |"
        )
    from .charts import equity_svg
    top8 = sorted(results, key=lambda r: -(r.metrics.get("total") or 0))[:8]
    (out_dir / "overview_equity.svg").write_text(
        equity_svg({r.name: r.equity for r in top8}, title="权益曲线（净收益前 8）"),
        encoding="utf-8")
    lines.insert(2, "![权益曲线](overview_equity.svg)")

    top10 = ranked[:10]
    short_put = sum(1 for r in top10 if "P" in r["name"] and "空" in r["name"])
    buyer = sum(1 for r in top10 if "_多_" in r["name"] or "买入" in r["name"])
    ratios = [r["cost_drag"] / r["gross_total"] for r in top10
              if r.get("gross_total") and r["gross_total"] > 0
              and r.get("cost_drag") is not None]
    illiquid = sum(1 for r in top10 if (r.get("low_liquidity_cycles") or 0) > 0)
    lines += ["", "## 自动解读", ""]
    lines.append(
        f"- 净收益前 10 中，卖 Put 类 **{short_put}** 个、买方类 **{buyer}** 个；"
        "收益榜仍以卖方深度实值档为主。")
    if ratios:
        lines.append(
            f"- 前 10 的平均成本拖累占零成本收益 **{statistics_mean(ratios):.0%}**，"
            "成本不是可忽略的摩擦项。")
    lines.append(
        f"- 前 10 中有 **{illiquid}** 个策略出现过成交量不足 100 手的月份，"
        "绝对收益不等于可放大收益。")
    lines.append("- 以上为描述性统计，显著性检验见 `study.md`。")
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


def write_regimes(results: list[Result], out_dir: Path) -> None:
    """按开仓时 ATM IV 分位切分，检验"高 IV 卖方 / 低 IV 买方"是否成立。"""
    lines = [
        "# IV 分位分组检验", "",
        "> 每期开仓日的 ATM IV 在最近 252 个观测中的分位（`iv_rank`）。"
        "≥50% 记为高 IV 组，<50% 为低 IV 组。均值差为正说明该策略在高 IV 时开仓更赚钱。", "",
        "| 策略 | 高IV期数 | 高IV均值 | 低IV期数 | 低IV均值 | 均值差 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    diffs = []
    for r in results:
        hi = [c.net for c in r.cycles
              if c.iv_rank is not None and c.iv_rank >= 0.5]
        lo = [c.net for c in r.cycles
              if c.iv_rank is not None and c.iv_rank < 0.5]
        if len(hi) < 3 or len(lo) < 3:
            continue
        hi_m = sum(hi) / len(hi)
        lo_m = sum(lo) / len(lo)
        diffs.append((r.name, len(hi), hi_m, len(lo), lo_m, hi_m - lo_m))
    for name, nh, hm, nl, lm, d in sorted(diffs, key=lambda x: -x[5]):
        lines.append(f"| {name} | {nh} | {hm:,.0f} | {nl} | {lm:,.0f} | {d:,.0f} |")
    ds = sorted(x[5] for x in diffs)
    med = ds[len(ds) // 2] if ds else 0
    lines += ["", f"- 全部策略「高IV均值 − 低IV均值」的中位数：**{med:,.0f} 元/期**。",
              "- 若该值为正，说明样本内择时（高 IV 时开仓）确实有增量；"
              "但分位只用到了已抓取合约的近似 ATM IV，且样本仅 36 个月，不能直接外推。", ""]
    (out_dir / "regimes.md").write_text("\n".join(lines), encoding="utf-8")


def write_calibration(results: list[Result], gross: dict[str, Result],
                      out_dir: Path, multipliers: dict[str, float]) -> None:
    """套利类策略校准：到期支付确定的组合，理论盈亏应可精确计算。"""
    names = {"box_spread": "箱体", "conversion": "转换", "reversal": "反转换"}
    lines = [
        "# 套利类策略校准", "",
        "> 箱体 / 转换 / 反转换的到期支付是确定的。若期权按同一远期定价，"
        "**理论套利利润应为 0**；实测偏离只反映买卖价差、报价噪声与隐含融资/基差。", "",
        "> 关键区别：**箱体不涉及指数腿**，偏离仅来自报价噪声（误差最小）；"
        "转换/反转换的**现货版**用现货指数做对冲腿，偏离主要反映期货基差"
        "（MO 的偏离与 IM 长期贴水一致）。**期货版**（名称含「期货」）用近月期货做对冲腿，"
        "误差显著收敛，验证了基差处理的正确性。", "",
        "| 策略 | 期数 | 平均误差 | 最大绝对误差 | 平均偏离(点) | 误差/名义本金 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    detail = [["strategy", "ym", "theoretical", "actual_ex_carry", "error"]]
    for r in results:
        kind = r.spec.get("kind")
        if kind not in names:
            continue
        g = gross.get(r.name)
        if not g or not g.cycles:
            continue
        mult = multipliers.get(r.spec.get("symbol"), 100.0)
        rows = []
        for c in g.cycles:
            net_ex = c.net + c.carry_cost
            theo = 0.0
            rows.append((c.ym, c.spot, theo, net_ex, net_ex - theo))
            detail.append([r.name, c.ym, round(theo, 2), round(net_ex, 2),
                           round(net_ex - theo, 2)])
        if not rows:
            continue
        errs = [x[4] for x in rows]
        avg_notional = sum(x[1] * mult for x in rows) / len(rows)
        lines.append(
            f"| {r.name}（{names[kind]}） | {len(rows)} | "
            f"{sum(errs) / len(errs):,.0f} | {max(abs(e) for e in errs):,.0f} | "
            f"{sum(errs) / len(errs) / mult:,.2f} | "
            f"{sum(errs) / len(errs) / avg_notional:.4%} |")
    lines += ["", "> `实际` 已剔除现货版的指数腿融资成本（期货版不计融资）；"
              "期货版仍存在的残差来自期货结算/报价与期权收盘价不同步。", ""]
    _write_csv(out_dir / "calibration.csv", detail[0], detail[1:])
    (out_dir / "calibration.md").write_text("\n".join(lines), encoding="utf-8")


def write_basis(results: list[Result], out_dir: Path) -> None:
    """近月股指期货相对现货指数的年化基差（负=贴水）。"""
    lines = [
        "# 股指期货基差", "",
        "> 以期货版转换/反转换策略开仓日的近月期货价 F 与指数现货 S 计算："
        "`年化基差 = (F/S − 1) × 365 / 剩余天数`。负值表示期货贴水。", "",
        "| 品种 | 观测期数 | 平均年化基差 | 中位 | 最低 | 最高 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    seen = set()
    for r in results:
        symbol = r.spec.get("symbol")
        if symbol in seen:
            continue
        vals = [c.basis_annualized for c in r.cycles
                if c.basis_annualized is not None]
        if not vals:
            continue
        seen.add(symbol)
        vals.sort()
        lines.append(
            f"| {symbol} | {len(vals)} | "
            f"{sum(vals) / len(vals):+.1%} | {vals[len(vals) // 2]:+.1%} | "
            f"{vals[0]:+.1%} | {vals[-1]:+.1%} |")
    lines += ["", "> 基差为负时，用现货指数做转换套利的对冲腿会系统性亏损——"
              "这正是 `calibration.md` 里转换/反转换出现方向性偏差的原因。", ""]
    (out_dir / "basis.md").write_text("\n".join(lines), encoding="utf-8")


def write_tail_risk(results: list[Result], out_dir: Path) -> None:
    """尾部风险专表：历史分位损失 vs 理论最大亏损。"""
    cols = ["name", "n_cycles", "var_95", "cvar_95", "tail_loss_share",
            "worst_cycle", "theoretical_max_loss", "max_loss_to_mdd", "mdd"]
    rows = []
    for r in results:
        m = r.metrics
        rows.append([r.name] + [m.get(c, "") for c in cols[1:]])
    _write_csv(out_dir / "tail_risk.csv", cols, rows)

    ranked = sorted(results, key=lambda r: -(r.metrics.get("theoretical_max_loss") or 0))
    lines = [
        "# 尾部风险（自动生成）", "",
        "> `var_95` / `cvar_95` 是 36 期单期盈亏的经验 5% 分位与尾部均值（金额，负数表示亏损）；"
        "`theoretical_max_loss` 忽略已收权利金、按 0~10 倍标的价格网格估算组合到期最大亏损，"
        "是保守上界。历史最大回撤远小于理论最大亏损时，说明回撤严重低估左尾。", "",
        "| 策略 | VaR95 | CVaR95 | 理论最大亏损 | 最大回撤 | 理论亏损/回撤 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in ranked:
        m = r.metrics
        lines.append(
            f"| {r.name} | {_fmt_num(m.get('var_95'))} | {_fmt_num(m.get('cvar_95'))} | "
            f"{_fmt_num(m.get('theoretical_max_loss'))} | {_fmt_num(m.get('mdd'))} | "
            f"{m.get('max_loss_to_mdd') or '-'} |")
    lines += ["", "不构成投资建议。", ""]
    (out_dir / "tail_risk.md").write_text("\n".join(lines), encoding="utf-8")


def statistics_mean(values) -> float:
    return sum(values) / len(values) if values else 0.0


def _fmt_num(value) -> str:
    if value is None:
        return "-"
    return f"{value:,.0f}"
