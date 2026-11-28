"""统一实验配置：一个文件定义数据、成本口径、回测与 walk-forward。

目的是让完整研究可以一条命令复现，而不是记住一串 CLI 参数。
配置文件为 JSON（纯标准库，无第三方依赖），示例见 ``experiments/default.json``。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import data as D
from .engine import Backtest, Settings
from .report import (write_basis, write_calibration, write_regimes,
                     write_result, write_summary, write_tail_risk)
from .study import Study, build_folds, write_study

ROOT = Path(__file__).resolve().parent.parent.parent


@dataclass
class Experiment:
    name: str
    paths: dict
    settings_overrides: dict
    backtest: dict
    study: dict

    @classmethod
    def from_file(cls, path: str | Path) -> "Experiment":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            name=raw.get("name", Path(path).stem),
            paths=raw.get("data", {}),
            settings_overrides=raw.get("settings", {}),
            backtest=raw.get("backtest", {}),
            study=raw.get("study", {}),
        )

    def _path(self, key: str, default: str) -> Path:
        return Path(self.paths.get(key) or default)

    def _settings(self) -> Settings:
        raw = json.loads(self._path("config", "config/strategies.json").read_text(
            encoding="utf-8"))
        settings = Settings.from_dict(raw)
        ov = self.settings_overrides
        if ov.get("fee") is not None:
            settings.fee_per_contract_per_side = float(ov["fee"])
        if ov.get("slippage") is not None:
            settings.slippage_points_per_side = float(ov["slippage"])
        if ov.get("index_carry") is not None:
            settings.index_carry_rate_annual = float(ov["index_carry"])
        for key in ("cost_model", "margin_model", "qty_scale",
                    "cost_model_params"):
            if ov.get(key) is not None:
                setattr(settings, key, ov[key])
        return settings

    def run(self, only: str = "all", output_root: str | Path | None = None) -> dict:
        settings = self._settings()
        index = D.load_index_daily(self._path("index", "data/raw/index_daily.csv"))
        options = D.load_option_daily(self._path("options", "data/raw/option_daily.csv"))
        futures_path = self._path("futures", "data/raw/futures_daily.csv")
        futures = D.load_futures_daily(futures_path) if futures_path.exists() else {}
        out_root = Path(output_root) if output_root else ROOT
        summary = {"name": self.name}

        if only in ("all", "backtest"):
            out = out_root / self.backtest.get("output", "reports_v2")
            engine = Backtest(settings, index, options, futures)
            gross_engine = Backtest(settings.with_zero_cost(), index, options, futures)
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
            summary["backtest_output"] = str(out)
            summary["n_results"] = len(results)
            print(f"回测完成：{len(results)} 个策略 -> {out}")

        if only in ("all", "study"):
            cfg = self.study
            out = out_root / cfg.get("output", "reports_v2_study")
            start_ym = cfg.get("start_ym") or settings.start_ym or f"{settings.start_year}11"
            end_ym = cfg.get("end_ym") or settings.end_ym or f"{settings.end_year}11"
            folds = build_folds(
                start_ym, end_ym,
                train_months=int(cfg.get("train_months", 12)),
                test_months=int(cfg.get("test_months", 12)),
                step_months=cfg.get("step_months"),
                mode=cfg.get("mode", "anchored"),
                max_folds=int(cfg.get("max_folds", 6)))
            study = Study(settings, index, options, futures).run(
                folds, settings.strategies,
                objective=cfg.get("objective", "return_mdd_ratio"),
                top=int(cfg.get("top", 5)),
                min_cycles=int(cfg.get("min_cycles", 6)),
                min_total=cfg.get("min_total"),
                max_stale=cfg.get("max_stale"),
                max_low_liquidity=cfg.get("max_low_liquidity"),
                max_skip_rate=cfg.get("max_skip_rate"),
                fdr_alpha=cfg.get("fdr_alpha"))
            write_study(study, out)
            summary["study_output"] = str(out)
            summary["n_folds"] = len(folds)
            summary["significance"] = study.stats.get("label")
            print(f"样本外检验完成：{len(folds)} 个 fold -> {out}")
        return summary
