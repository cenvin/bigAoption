"""命令行入口。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import data as D
from .engine import Backtest, Settings
from .report import (write_basis, write_calibration, write_regimes,
                     write_result, write_summary)
from .study import Study, build_folds, write_study


def cmd_backtest(args: argparse.Namespace) -> None:
    raw = json.loads(Path(args.config).read_text(encoding="utf-8"))
    settings = Settings.from_dict(raw)
    if args.fee is not None:
        settings.fee_per_contract_per_side = args.fee
    if args.slippage is not None:
        settings.slippage_points_per_side = args.slippage
    if args.index_carry is not None:
        settings.index_carry_rate_annual = args.index_carry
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
        max_stale=args.max_stale, max_low_liquidity=args.max_low_liquidity)
    write_study(study, Path(args.output))
    print(f"已完成 {len(folds)} 个 walk-forward fold，输出目录: {args.output}")
    for fr in study.folds:
        names = ", ".join(name for name, _ in fr.selected) or "（无入选）"
        print(f" - {fr.fold.name}: {fr.fold.train_start}~{fr.fold.train_end} -> "
              f"{fr.fold.test_start}~{fr.fold.test_end} | {names}")


def cmd_audit(args: argparse.Namespace) -> None:
    index = D.load_index_daily(args.index)
    options = D.load_option_daily(args.options)
    result = D.audit(index, options)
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
    t.set_defaults(func=cmd_study)

    a = sub.add_parser("audit", help="数据质量审计")
    a.add_argument("--index", default="data/raw/index_daily.csv")
    a.add_argument("--options", default="data/raw/option_daily.csv")
    a.set_defaults(func=cmd_audit)
    return p


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)
