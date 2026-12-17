"""命令行入口。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import data as D
from .engine import Backtest, Settings
from .experiment import Experiment
from .report import (write_basis, write_calibration, write_regimes,
                     write_result, write_summary, write_tail_risk)
from .study import Study, build_folds, write_study


def _apply_model_args(settings, args) -> None:
    """把成本/保证金/规模参数从 CLI 覆盖到 Settings。"""
    if getattr(args, "cost_model", None):
        settings.cost_model = args.cost_model
    if getattr(args, "margin_model", None):
        settings.margin_model = args.margin_model
    if getattr(args, "qty_scale", None) is not None:
        settings.qty_scale = args.qty_scale
    for item in getattr(args, "cost_param", None) or []:
        key, _, value = item.partition("=")
        if not key:
            raise ValueError(f"无效的 --cost-param: {item}")
        try:
            settings.cost_model_params[key] = float(value)
        except ValueError:
            settings.cost_model_params[key] = value


def cmd_backtest(args: argparse.Namespace) -> None:
    raw = json.loads(Path(args.config).read_text(encoding="utf-8"))
    settings = Settings.from_dict(raw)
    if args.fee is not None:
        settings.fee_per_contract_per_side = args.fee
    if args.slippage is not None:
        settings.slippage_points_per_side = args.slippage
    if args.index_carry is not None:
        settings.index_carry_rate_annual = args.index_carry
    _apply_model_args(settings, args)
    index = D.load_index_daily(args.index)
    options = D.load_option_daily(args.options)
    futures = D.load_futures_daily(args.futures)
    engine = Backtest(settings, index, options, futures)
    gross_engine = Backtest(settings.with_zero_cost(), index, options, futures)

    out = Path(args.output)
    results, gross = [], {}
    for spec in settings.strategies:
        result = engine.run(spec)
        results.append(result)
        gross[result.name] = gross_engine.run(spec)
        write_result(result, out / result.name)
    write_summary(results, gross, out)
    write_regimes(results, out)
    write_calibration(results, gross, out, settings.option_multipliers or {})
    write_basis(results, out)
    write_tail_risk(results, out)
    print(f"已完成 {len(results)} 个策略，输出目录: {out}")
    if engine.warnings:
        print(f"警告 {len(engine.warnings)} 条，前 5 条：")
        for w in engine.warnings[:5]:
            print(" -", w)


def cmd_study(args: argparse.Namespace) -> None:
    """Walk-forward：训练窗选策略，测试窗做样本外检验。"""
    raw = json.loads(Path(args.config).read_text(encoding="utf-8"))
    settings = Settings.from_dict(raw)
    if args.fee is not None:
        settings.fee_per_contract_per_side = args.fee
    if args.slippage is not None:
        settings.slippage_points_per_side = args.slippage
    _apply_model_args(settings, args)
    index = D.load_index_daily(args.index)
    options = D.load_option_daily(args.options)
    futures = D.load_futures_daily(args.futures) if args.futures else {}

    start_ym = args.start_ym or settings.start_ym or f"{settings.start_year}11"
    end_ym = args.end_ym or settings.end_ym or f"{settings.end_year}11"
    folds = build_folds(
        start_ym, end_ym, train_months=args.train_months,
        test_months=args.test_months, step_months=args.step_months,
        mode=args.mode, max_folds=args.max_folds)

    study = Study(settings, index, options, futures).run(
        folds, settings.strategies, objective=args.objective, top=args.top,
        min_cycles=args.min_cycles, min_total=args.min_total,
        max_stale=args.max_stale, max_low_liquidity=args.max_low_liquidity,
        max_skip_rate=args.max_skip_rate, fdr_alpha=args.fdr_alpha)
    write_study(study, Path(args.output))
    print(f"已完成 {len(folds)} 个 walk-forward fold，输出目录: {args.output}")
    for fr in study.folds:
        names = ", ".join(name for name, _ in fr.selected) or "（无入选）"
        print(f" - {fr.fold.name}: {fr.fold.train_start}~{fr.fold.train_end} -> "
              f"{fr.fold.test_start}~{fr.fold.test_end} | {names}")


def cmd_experiment(args: argparse.Namespace) -> None:
    """按统一实验配置一键跑完回测与样本外检验。"""
    experiment = Experiment.from_file(args.file)
    summary = experiment.run(only=args.only, output_root=args.output_root)
    print("实验完成：", json.dumps(summary, ensure_ascii=False))


def cmd_audit(args: argparse.Namespace) -> None:
    index = D.load_index_daily(args.index)
    options = D.load_option_daily(args.options)
    result = D.audit(index, options)
    result["manifest"] = D.check_manifest(Path(args.data_dir))
    if args.verify_remote:
        from .verify import verify_all
        result["remote"] = verify_all(
            index, options, args.verify_index_samples, args.verify_option_samples)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bigoption")
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("backtest", help="运行全部策略")
    b.add_argument("--config", default="config/strategies.json")
    b.add_argument("--index", default="data/raw/index_daily.csv")
    b.add_argument("--options", default="data/raw/option_daily.csv")
    b.add_argument("--futures", default="data/raw/futures_daily.csv")
    b.add_argument("--output", default="reports_v2")
    b.add_argument("--fee", type=float, default=None, help="覆盖每手每边手续费")
    b.add_argument("--slippage", type=float, default=None, help="覆盖每边滑点（点）")
    b.add_argument("--index-carry", type=float, default=None,
                   help="覆盖指数腿年化融资成本（仅套利类策略，默认 0.03）")
    b.add_argument("--cost-model", choices=["flat", "liquidity"], default=None)
    b.add_argument("--margin-model",
                   choices=["research", "max_loss", "notional"], default=None)
    b.add_argument("--qty-scale", type=float, default=None,
                   help="规模放大倍数（>1 时流动性成本模型会计入冲击成本）")
    b.add_argument("--cost-param", action="append", default=None,
                   help="成本模型参数，如 --cost-param ref_volume=500（可重复）")
    b.set_defaults(func=cmd_backtest)


    t = sub.add_parser("study", help="Walk-forward 样本外检验")
    t.add_argument("--config", default="config/strategies.json")
    t.add_argument("--index", default="data/raw/index_daily.csv")
    t.add_argument("--options", default="data/raw/option_daily.csv")
    t.add_argument("--futures", default="data/raw/futures_daily.csv")
    t.add_argument("--output", default="reports_v2_study")
    t.add_argument("--start-ym", default=None, help="样本起点 YYYYMM")
    t.add_argument("--end-ym", default=None, help="样本终点 YYYYMM")
    t.add_argument("--train-months", type=int, default=12)
    t.add_argument("--test-months", type=int, default=12)
    t.add_argument("--step-months", type=int, default=None)
    t.add_argument("--mode", choices=["anchored", "rolling"], default="anchored")
    t.add_argument("--max-folds", type=int, default=6)
    t.add_argument("--objective", default="return_mdd_ratio")
    t.add_argument("--top", type=int, default=5)
    t.add_argument("--min-cycles", type=int, default=6)
    t.add_argument("--min-total", type=float, default=None)
    t.add_argument("--max-stale", type=int, default=None)
    t.add_argument("--max-low-liquidity", type=int, default=None)
    t.add_argument("--fee", type=float, default=None)
    t.add_argument("--slippage", type=float, default=None)
    t.add_argument("--cost-model", choices=["flat", "liquidity"], default=None)
    t.add_argument("--margin-model",
                   choices=["research", "max_loss", "notional"], default=None)
    t.add_argument("--qty-scale", type=float, default=None)
    t.add_argument("--cost-param", action="append", default=None)
    t.add_argument("--max-skip-rate", type=float, default=None,
                   help="训练窗跳过期占比上限（缺数据期不参与选择的硬约束）")
    t.add_argument("--fdr-alpha", type=float, default=None,
                   help="训练窗筛选的 BH-FDR 显著性水平（如 0.05），默认不启用")
    t.set_defaults(func=cmd_study)

    e = sub.add_parser("experiment", help="按实验配置一键回测 + 样本外检验")
    e.add_argument("--file", default="experiments/default.json")
    e.add_argument("--only", choices=["all", "backtest", "study"], default="all")
    e.add_argument("--output-root", default=None,
                   help="输出根目录（覆盖配置中的相对路径）")
    e.set_defaults(func=cmd_experiment)
    a = sub.add_parser("audit", help="数据质量审计")
    a.add_argument("--index", default="data/raw/index_daily.csv")
    a.add_argument("--options", default="data/raw/option_daily.csv")
    a.add_argument("--data-dir", default="data/raw",
                   help="数据目录（用于校验 MANIFEST.json）")
    a.add_argument("--verify-remote", action="store_true",
                   help="联网做第二数据源交叉校验（失败自动标记 skipped）")
    a.add_argument("--verify-index-samples", type=int, default=72)
    a.add_argument("--verify-option-samples", type=int, default=36)
    a.set_defaults(func=cmd_audit)
    return p


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)
