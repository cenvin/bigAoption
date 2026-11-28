"""Walk-forward 实验框架。

把"样本内挑最优 → 样本外检验"从事后脚本升级为实验设计：

1. 按时间把样本切成若干 fold，每个 fold 有独立的训练窗与测试窗；
2. 只用训练窗的数据与指标挑策略，测试窗完全不参与选择；
3. 输出样本外权益、逐 fold 明细与自动生成的结论文案，

从而用工程手段约束"从 162 个策略里挑最优"带来的选择偏差。
"""
from __future__ import annotations

import csv
import json
import statistics
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable

from .engine import Backtest, Result, Settings
from .model import add_months
from . import stats as ST
from .charts import equity_svg


def shift_ym(ym: str, months: int) -> str:
    y, m = int(ym[:4]), int(ym[4:6])
    yy, mm = add_months(y, m, months)
    return f"{yy}{mm:02d}"


@dataclass(frozen=True)
class Fold:
    name: str
    train_start: str
    train_end: str
    test_start: str
    test_end: str


@dataclass
class FoldResult:
    fold: Fold
    selected: list[tuple[str, float]] = field(default_factory=list)
    is_metrics: dict[str, dict] = field(default_factory=dict)
    oos_metrics: dict[str, dict] = field(default_factory=dict)
    oos_equity: dict[str, list[tuple[date, float]]] = field(default_factory=dict)


@dataclass
class StudyResult:
    folds: list[FoldResult]
    params: dict
    stats: dict = field(default_factory=dict)


def build_folds(start_ym: str, end_ym: str, train_months: int = 12,
                test_months: int = 12, step_months: int | None = None,
                mode: str = "anchored", max_folds: int = 6) -> list[Fold]:
    """生成不重叠的训练/测试窗口。

    - ``anchored``：训练窗从样本起点扩展，测试窗向后滚动（更长的历史）；
    - ``rolling``：训练窗固定长度并随时间滚动。
    """
    if train_months < 3 or test_months < 3:
        raise ValueError("train_months / test_months 至少为 3")
    if mode not in ("anchored", "rolling"):
        raise ValueError(f"未知切分模式 {mode}")
    step = step_months or test_months
    if step < 1:
        raise ValueError("step_months 必须为正")
    folds: list[Fold] = []
    i = 0
    while len(folds) < max_folds:
        if mode == "anchored":
            tr_start = start_ym
            tr_end = shift_ym(start_ym, train_months + i * step - 1)
        else:
            tr_start = shift_ym(start_ym, i * step)
            tr_end = shift_ym(tr_start, train_months - 1)
        te_start = shift_ym(tr_end, 1)
        te_end = shift_ym(te_start, test_months - 1)
        if te_end > end_ym or tr_end >= end_ym:
            break
        folds.append(Fold(f"fold{i + 1}", tr_start, tr_end, te_start, te_end))
        i += 1
    if not folds:
        raise ValueError(
            f"无法在 {start_ym}~{end_ym} 内构造 walk-forward 窗口；"
            "请缩短 train_months/test_months 或扩大样本区间")
    return folds


def window_settings(settings: Settings, start_ym: str, end_ym: str) -> Settings:
    """派生某个窗口的 Settings（保持成本口径一致）。"""
    return Settings(**{
        **settings.__dict__,
        "start_year": int(start_ym[:4]),
        "end_year": int(end_ym[:4]),
        "start_ym": start_ym,
        "end_ym": end_ym,
        "strategies": [],
    })


def select_strategies(results: Iterable[Result], objective: str = "return_mdd_ratio",
                      top: int = 5, min_cycles: int = 6,
                      min_total: float | None = None,
                      max_stale: int | None = None,
                      max_low_liquidity: int | None = None,
                      max_skip_rate: float | None = None,
                      fdr_alpha: float | None = None) -> list[tuple[str, float]]:
    """只用训练窗指标选策略，返回 (策略名, 目标值) 降序列表。

    设置 ``fdr_alpha`` 时先对逐期盈亏做符号检验并应用 BH-FDR 校正，
    只保留有统计证据的策略，再按目标值排序。
    """
    candidates: list[tuple[Result, float]] = []
    for r in results:
        m = r.metrics
        if m.get("n_cycles", 0) < min_cycles:
            continue
        if min_total is not None and (m.get("total") or 0) < min_total:
            continue
        if max_stale is not None and (m.get("stale_fill_cycles") or 0) > max_stale:
            continue
        if (max_low_liquidity is not None
                and (m.get("low_liquidity_cycles") or 0) > max_low_liquidity):
            continue
        if max_skip_rate is not None and (m.get("skip_rate") or 0) > max_skip_rate:
            continue
        value = m.get(objective)
        if value is None:
            continue
        candidates.append((r, float(value)))
    if fdr_alpha is not None and candidates:
        pvals = [ST.sign_test_p(c.net for c in r.cycles) for r, _ in candidates]
        keep = ST.bh_fdr(pvals, fdr_alpha)
        candidates = [c for c, k in zip(candidates, keep) if k]
    candidates.sort(key=lambda x: (-x[1], x[0].name))
    return [(r.name, value) for r, value in candidates[:top]]


def stitch_equity(results: Iterable[Result]) -> list[tuple[date, float]]:
    """把多个窗口的权益曲线首尾相接（各窗口独立从 0 起算）。"""
    out: list[tuple[date, float]] = []
    offset = 0.0
    for r in results:
        if not r.equity:
            continue
        out.extend((d, v + offset) for d, v in r.equity)
        offset += r.equity[-1][1]
    return out


class Study:
    def __init__(self, settings: Settings, index: dict, options: dict,
                 futures: dict | None = None):
        self.settings = settings
        self.index = index
        self.options = options
        self.futures = futures or {}

    def _run_window(self, start_ym: str, end_ym: str,
                    specs: list[dict]) -> dict[str, Result]:
        engine = Backtest(window_settings(self.settings, start_ym, end_ym),
                          self.index, self.options, self.futures)
        return {spec["name"]: engine.run(spec) for spec in specs}

    def run(self, folds: list[Fold], specs: list[dict], *,
            objective: str = "return_mdd_ratio", top: int = 5,
            min_cycles: int = 6, min_total: float | None = None,
            max_stale: int | None = None,
            max_low_liquidity: int | None = None,
            max_skip_rate: float | None = None,
            fdr_alpha: float | None = None) -> StudyResult:
        by_name = {s["name"]: s for s in specs}
        fold_results: list[FoldResult] = []
        for fold in folds:
            train = self._run_window(fold.train_start, fold.train_end, specs)
            chosen = select_strategies(
                train.values(), objective=objective, top=top,
                min_cycles=min_cycles, min_total=min_total,
                max_stale=max_stale, max_low_liquidity=max_low_liquidity,
                max_skip_rate=max_skip_rate, fdr_alpha=fdr_alpha)
            test_specs = [by_name[name] for name, _ in chosen]
            test = self._run_window(fold.test_start, fold.test_end, test_specs)

            fr = FoldResult(fold=fold, selected=chosen)
            for name, value in chosen:
                fr.is_metrics[name] = {**train[name].metrics, "objective": value}
            for name, result in test.items():
                fr.oos_metrics[name] = result.metrics
                fr.oos_equity[name] = stitch_equity([result])
            fold_results.append(fr)
        return StudyResult(
            folds=fold_results,
            stats=_compute_stats(fold_results),
            params={
                "objective": objective, "top": top, "min_cycles": min_cycles,
                "min_total": min_total, "max_stale": max_stale,
                "max_low_liquidity": max_low_liquidity,
                "max_skip_rate": max_skip_rate,
                "fdr_alpha": fdr_alpha,
                "n_strategies": len(specs),
                "fee": self.settings.fee_per_contract_per_side,
                "slippage": self.settings.slippage_points_per_side,
            },
        )



def _compute_stats(folds: list[FoldResult]) -> dict:
    """汇总样本外表现并做显著性检验。"""
    oos: list[float] = []
    degradation: list[float] = []
    by_strategy: dict[str, list[float]] = {}
    for fr in folds:
        for name, value in fr.selected:
            m = fr.oos_metrics.get(name, {})
            total = m.get("total")
            if total is None:
                continue
            total = float(total)
            oos.append(total)
            by_strategy.setdefault(name, []).append(total)
            is_total = fr.is_metrics.get(name, {}).get("total")
            if is_total and is_total > 0:
                degradation.append(total / float(is_total))
    n = len(oos)
    positive = sum(1 for v in oos if v > 0)
    p = ST.binom_test(positive, n)
    per = {}
    for name, vals in by_strategy.items():
        per[name] = {
            "n": len(vals), "mean": statistics.mean(vals),
            "p": ST.sign_test_p(vals),
            "ci": ST.bootstrap_ci(vals),
        }
    rejects = ST.bh_fdr([d["p"] for d in per.values()]) if per else []
    for (name, _), rejected in zip(per.items(), rejects):
        per[name]["fdr_significant"] = rejected
    return {
        "n": n,
        "positive": positive,
        "binom_p": p,
        "label": ST.significance_label(p, n),
        "mean_ci": ST.bootstrap_ci(oos),
        "median_ci": ST.bootstrap_ci(oos, statistics.median),
        "degradation_ci": ST.bootstrap_ci(degradation, statistics.median),
        "per_strategy": per,
    }

# ---------------------------------------------------------------- 输出

def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def write_study(study: StudyResult, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    p = study.params
    fold_rows = []
    oos_rows = []
    equity_rows = []
    for fr in study.folds:
        fold = fr.fold
        fold_rows.append([
            fold.name, fold.train_start, fold.train_end,
            fold.test_start, fold.test_end, len(fr.selected),
            "; ".join(name for name, _ in fr.selected),
        ])
        for name, is_value in fr.selected:
            m = fr.oos_metrics.get(name, {})
            fold_rows_is = fr.is_metrics.get(name, {})
            oos_rows.append([
                fold.name, name, round(is_value, 4),
                fold_rows_is.get("total"), fold_rows_is.get("mdd"),
                m.get("n_cycles"), m.get("total"), m.get("mdd"),
                m.get("return_mdd_ratio"), m.get("win_rate"),
                m.get("low_liquidity_cycles"), m.get("stale_fill_cycles"),
            ])
            for d, equity in fr.oos_equity.get(name, []):
                equity_rows.append([fold.name, name, d.isoformat(), round(equity, 2)])

    _write_csv(out_dir / "folds.csv",
               ["fold", "train_start", "train_end", "test_start", "test_end",
                "n_selected", "selected"], fold_rows)
    _write_csv(out_dir / "oos_summary.csv",
               ["fold", "strategy", "is_objective", "is_total", "is_mdd",
                "oos_cycles", "oos_total", "oos_mdd", "oos_return_mdd_ratio",
                "oos_win_rate", "oos_low_liquidity_cycles",
                "oos_stale_fill_cycles"], oos_rows)
    _write_csv(out_dir / "oos_equity.csv",
               ["fold", "strategy", "date", "equity"], equity_rows)

    payload = {
        "params": p,
        "stats": study.stats,
        "folds": [
            {
                "name": fr.fold.name,
                "train": [fr.fold.train_start, fr.fold.train_end],
                "test": [fr.fold.test_start, fr.fold.test_end],
                "selected": [{"name": n, "is_objective": v} for n, v in fr.selected],
                "oos": {n: m for n, m in fr.oos_metrics.items()},
            }
            for fr in study.folds
        ],
    }
    (out_dir / "study.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    series: dict[str, list[tuple[date, float]]] = {}
    for fr in study.folds:
        for name, eq in fr.oos_equity.items():
            offset = series[name][-1][1] if series.get(name) else 0.0
            series.setdefault(name, []).extend((d, v + offset) for d, v in eq)
    (out_dir / "oos_equity.svg").write_text(
        equity_svg(series, title="样本外权益曲线（各 fold 首尾相接）"),
        encoding="utf-8")
    text = _render_markdown(study).replace(
        "\n## 窗口", "\n![样本外权益曲线](oos_equity.svg)\n\n## 窗口", 1)
    (out_dir / "study.md").write_text(text, encoding="utf-8")


def _fmt(value, digits: int = 0) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:,.{digits}f}"
    return f"{value:,}" if isinstance(value, int) else str(value)


def _render_markdown(study: StudyResult) -> str:
    p = study.params
    lines: list[str] = [
        "# Walk-forward 样本外检验（自动生成）",
        "",
        f"候选策略 {p['n_strategies']} 个；成本口径：手续费 {p['fee']} 元/手/边、"
        f"滑点 {p['slippage']} 点/边；选择指标 `{p['objective']}`；"
        f"每期入选 {p['top']} 个，训练期最少 {p['min_cycles']} 期。",
        "",
        "训练/测试窗口严格不重叠；**策略只用训练窗选出，测试窗不参与选择**。",
        "",
        "## 窗口",
        "",
        "| Fold | 训练窗 | 测试窗 | 入选数 |",
        "| --- | --- | --- | --- |",
    ]
    for fr in study.folds:
        f = fr.fold
        lines.append(
            f"| {f.name} | {f.train_start}~{f.train_end} | "
            f"{f.test_start}~{f.test_end} | {len(fr.selected)} |")

    lines += ["", "## 样本内选择 → 样本外表现", "",
              "| Fold | 策略 | 样本内指标 | 样本内收益 | 样本外收益 | 样本外回撤 | 样本外收益/回撤 |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    degradations: list[float] = []
    oos_totals: list[float] = []
    for fr in study.folds:
        for name, is_value in fr.selected:
            im = fr.is_metrics.get(name, {})
            om = fr.oos_metrics.get(name, {})
            oos_total = om.get("total")
            if oos_total is not None:
                oos_totals.append(float(oos_total))
            is_total = im.get("total")
            if is_total and oos_total is not None and is_total > 0:
                degradations.append(float(oos_total) / float(is_total))
            lines.append(
                f"| {fr.fold.name} | {name} | {_fmt(is_value, 2)} | "
                f"{_fmt(is_total)} | {_fmt(oos_total)} | "
                f"{_fmt(om.get('mdd'))} | {_fmt(om.get('return_mdd_ratio'), 2)} |")

    # 跨 fold 聚合：一个策略多次入选时取均值
    by_strategy: dict[str, list[float]] = {}
    for fr in study.folds:
        for name, _ in fr.selected:
            v = fr.oos_metrics.get(name, {}).get("total")
            if v is not None:
                by_strategy.setdefault(name, []).append(float(v))
    lines += ["", "## 跨窗口入选策略汇总", "",
              "| 策略 | 入选次数 | 样本外收益均值 | 样本外为正次数 |",
              "| --- | --- | --- | --- |"]
    for name, vals in sorted(by_strategy.items(), key=lambda x: -statistics.mean(x[1])):
        lines.append(f"| {name} | {len(vals)} | {_fmt(statistics.mean(vals))} | "
                     f"{sum(1 for v in vals if v > 0)}/{len(vals)} |")

    st = study.stats
    positive = sum(1 for v in oos_totals if v > 0)
    lines += ["", "## 统计检验", ""]
    if st.get("n"):
        mci, dci, gci = st["mean_ci"], st["median_ci"], st["degradation_ci"]
        lines.append(
            f"- 样本外盈利 **{st['positive']}/{st['n']}** 次；精确二项检验"
            f"（H₀: 胜率 = 50%）p = **{st['binom_p']:.3f}** → **{st['label']}**。")
        lines.append(
            f"- 样本外收益均值 95% bootstrap CI：[{_fmt(mci[0])}, {_fmt(mci[1])}]；"
            f"中位数 CI：[{_fmt(dci[0])}, {_fmt(dci[1])}]。")
        if gci[0] is not None:
            lines.append(
                f"- 样本外/样本内收益比中位数 95% CI：[{gci[0]:.2f}, {gci[1]:.2f}]。")
        if p.get("fdr_alpha") is not None:
            lines.append(
                f"- 训练窗筛选已启用 BH-FDR 多重比较校正（α={p['fdr_alpha']}）。")
        lines += ["", "| 策略 | 样本外期数 | 均值 | 符号检验 p | FDR 显著 | 均值 95% CI |",
                  "| --- | ---: | ---: | ---: | :---: | --- |"]
        for name, d in sorted(st["per_strategy"].items(), key=lambda x: -x[1]["mean"]):
            ci = d["ci"]
            lines.append(
                f"| {name} | {d['n']} | {_fmt(d['mean'])} | {d['p']:.3f} | "
                f"{'是' if d.get('fdr_significant') else '否'} | "
                f"[{_fmt(ci[0])}, {_fmt(ci[1])}] |")
    else:
        lines.append("无可用样本外观测，无法做统计检验。")

    lines += ["", "## 自动结论（可贴入 README）", ""]
    if oos_totals:
        lines.append(
            f"> 在 {len(study.folds)} 个不重叠的测试窗中，样本内选出的策略共有 "
            f"{len(oos_totals)} 次样本外观测，其中 **{positive} 次（{positive / len(oos_totals):.0%}）** "
            f"仍为正收益，样本外收益中位数 **{_fmt(statistics.median(oos_totals))}** 元。")
        if st.get("n"):
            lines.append(
                f"> 二项检验 p = **{st['binom_p']:.3f}**（**{st['label']}**）："
                + ("样本外盈利比例与随机无异，不能据此认定选策略有效。"
                   if st["label"] != "显著" else
                   "样本外盈利比例显著高于随机水平。"))
        if degradations and st["degradation_ci"][0] is not None:
            g = st["degradation_ci"]
            lines.append(
                f"> 样本外/样本内收益比中位数 **{statistics.median(degradations):.2f}** "
                f"（95% CI [{g[0]:.2f}, {g[1]:.2f}]），"
                + ("样本外收益明显衰减。" if statistics.median(degradations) < 1
                   else "样本外未观察到系统性衰减。"))
    else:
        lines.append("> 没有可用的样本外观测，无法给出结论。")
    lines += [
        "> 注意：该检验只约束了「在训练窗内挑最优」这一偏差；测试窗仍是同一段历史行情，"
        "未涵盖流动性冲击、尾部风险与交易执行，不能外推为未来收益。",
        "",
        "原始数据与时间窗口见 `folds.csv`；逐策略明细见 `oos_summary.csv`；"
        "逐日样本外权益见 `oos_equity.csv`；结构化结果见 `study.json`。",
        "",
    ]
    return "\n".join(lines)
