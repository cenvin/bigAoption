import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption import data as D
from bigoption.costs import (FlatCostModel, LiquidityCostModel,
                             build_cost_model)
from bigoption.engine import Backtest, Settings
from bigoption.margin import (MaxLossMarginModel, NotionalMarginModel,
                              ResearchMarginModel, build_margin_model)
from bigoption.rules import (ExitContext, IvRankExitRule, StopLossRule,
                             TimeExitRule, build_rules)
from bigoption.study import select_strategies
from datetime import date

RAW = json.loads((ROOT / "config/strategies.json").read_text(encoding="utf-8"))
SETTINGS = Settings.from_dict(RAW)


class TestCostModels(unittest.TestCase):
    def test_flat_is_fixed_points(self):
        m = FlatCostModel(15.0, 2.0)
        self.assertEqual(m.fee(3), 45.0)
        self.assertEqual(m.entry_slip(side=-1, qty=1, volume=10, price=100), -2.0)
        self.assertEqual(m.exit_slip(side=-1, qty=1, volume=10, price=100), 2.0)

    def test_liquidity_penalizes_low_volume_and_size(self):
        m = LiquidityCostModel(15.0, 2.0, ref_volume=1000, multiplier=4.0)
        small = m.entry_slip(side=1, qty=1, volume=1000, price=100)
        thin = m.entry_slip(side=1, qty=1, volume=50, price=100)
        big = m.entry_slip(side=1, qty=10, volume=1000, price=100)
        self.assertGreater(thin, small)
        self.assertGreater(big, small)

    def test_build_from_settings(self):
        s = Settings(**{**SETTINGS.__dict__, "cost_model": "liquidity",
                        "cost_model_params": {"ref_volume": 100}})
        self.assertIsInstance(build_cost_model(s), LiquidityCostModel)
        self.assertEqual(build_cost_model(Settings(**{
            **SETTINGS.__dict__, "cost_model": "flat"})).fee(2), 30.0)


class TestMarginModels(unittest.TestCase):
    def test_build_and_differ(self):
        for name, cls in [("research", ResearchMarginModel),
                          ("max_loss", MaxLossMarginModel),
                          ("notional", NotionalMarginModel)]:
            s = Settings(**{**SETTINGS.__dict__, "margin_model": name})
            self.assertIsInstance(build_margin_model(s), cls)

    def test_notional_larger_than_research(self):
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = RAW["strategies"][2]
        base = Backtest(SETTINGS, index, options).run(spec)
        s = Settings(**{**SETTINGS.__dict__, "margin_model": "notional"})
        full = Backtest(s, index, options).run(spec)
        self.assertGreater(full.metrics["avg_margin"], base.metrics["avg_margin"])


class TestTailRisk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        cls.options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")

    def test_tail_metrics_present_and_bounded(self):
        r = Backtest(SETTINGS, self.index, self.options).run(RAW["strategies"][2])
        m = r.metrics
        self.assertIsNotNone(m["var_95"])
        self.assertLessEqual(m["cvar_95"], m["var_95"])
        self.assertGreater(m["theoretical_max_loss"], m["mdd"])
        self.assertGreater(m["max_loss_to_mdd"], 1)

    def test_skip_rate_records_missing_cycles(self):
        spec = next(s for s in RAW["strategies"] if s["name"] == "IO_实P5_空_月")
        r = Backtest(SETTINGS, self.index, self.options).run(spec)
        self.assertGreater(r.metrics["skip_rate"], 0)
        self.assertEqual(r.metrics["n_cycles"] + r.skipped, 36)


class TestExitRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        cls.options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")

    def test_rule_predicates(self):
        ctx = ExitContext(date(2025, 1, 1), -2000.0, 15, 0.2, 0.2)
        self.assertTrue(StopLossRule(1500).check(ctx))
        self.assertFalse(StopLossRule(3000).check(ctx))
        self.assertTrue(TimeExitRule(10).check(ctx))
        self.assertTrue(IvRankExitRule(below=0.3).check(ctx))
        self.assertFalse(IvRankExitRule(below=0.1).check(ctx))

    def test_build_rules_from_config(self):
        rules = build_rules({"exit_rules": [
            {"type": "stop_loss", "threshold": 1000},
            {"type": "time_exit", "days": 10},
            {"type": "iv_exit", "below": 0.3},
        ]})
        self.assertEqual([r.name for r in rules],
                         ["stop_loss", "time_exit", "iv_exit"])

    def test_stop_loss_exits_early(self):
        base = RAW["strategies"][2]
        spec = {**base, "name": "HO_实P3_止损",
                "exit_rules": [{"type": "stop_loss", "threshold": 1000}]}
        r = Backtest(SETTINGS, self.index, self.options).run(spec)
        self.assertGreater(r.metrics["early_exit_rate"], 0)
        self.assertLess(r.metrics["avg_holding_days"], 28)
        self.assertTrue(any(c.exit_reason == "stop_loss" for c in r.cycles))

    def test_no_rules_keeps_original_behavior(self):
        r = Backtest(SETTINGS, self.index, self.options).run(RAW["strategies"][2])
        self.assertEqual(r.metrics["early_exit_rate"], 0)
        self.assertAlmostEqual(r.metrics["total"], 70303, delta=1)


class TestSkipRateConstraint(unittest.TestCase):
    def test_select_filters_high_skip_rate(self):
        from bigoption.engine import Result
        def result(name, skip):
            return Result(name=name, spec={}, equity=[], cycles=[],
                          metrics={"total": 1000, "return_mdd_ratio": 2.0,
                                   "n_cycles": 20, "skip_rate": skip},
                          skipped=0)
        chosen = select_strategies(
            [result("clean", 0.0), result("dirty", 0.3)],
            max_skip_rate=0.1)
        self.assertEqual([n for n, _ in chosen], ["clean"])


if __name__ == "__main__":
    unittest.main()
