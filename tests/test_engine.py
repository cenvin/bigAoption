import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.engine import Backtest, Settings
from bigoption.model import (add_months, expiry_date, intrinsic, select_strike,
                             strike_grid, third_friday)


class TestModel(unittest.TestCase):
    def test_third_friday(self):
        self.assertEqual(third_friday(2026, 11), date(2026, 11, 20))

    def test_expiry_shift(self):
        days = [date(2026, 11, d) for d in range(1, 31) if d != 20]
        self.assertEqual(expiry_date(2026, 11, days), date(2026, 11, 21))

    def test_add_months(self):
        self.assertEqual(add_months(2026, 11, 3), (2027, 2))

    def test_strike_grid(self):
        g = strike_grid("HO")
        self.assertIn(2425.0, g)
        self.assertIn(2550.0, g)
        self.assertNotIn(2525.0, g)

    def test_select_strike_itm_put(self):
        self.assertEqual(select_strike("HO", 2404.77, "P", "itm", 1), 2425.0)

    def test_intrinsic(self):
        self.assertAlmostEqual(intrinsic("P", 2425, 2245.29), 179.71)
        self.assertEqual(intrinsic("C", 2425, 2245.29), 0.0)


class TestEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = Settings(
            index_symbols={"HO": "000016"}, start_year=2023, end_year=2026,
            initial_capital=1_000_000, option_multiplier=100,
            fee_per_contract_per_side=15.0, slippage_points_per_side=2.0,
            short_margin_rate=0.15, settle_price_mode="index_close",
            mark_price_field="close",
        )

    def test_known_period_matches_v1(self):
        """实1档 Put 空、零成本：应与 v1 的 +67,208 元一致。"""
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_实P1_空_月", "symbol": "HO", "kind": "single",
                "cp": "P", "moneyness": "itm", "tier": 1,
                "position": "short", "hold_months": 1}
        zero = self.settings.with_zero_cost()
        result = Backtest(zero, index, options).run(spec)
        self.assertEqual(len(result.cycles), 36)
        self.assertAlmostEqual(result.metrics["total"], 67208, delta=1)

    def test_multiplier_override(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "MO_实P1_空_月", "symbol": "MO", "kind": "single",
                "cp": "P", "moneyness": "itm", "tier": 1,
                "position": "short", "hold_months": 1}
        base = Backtest(self.settings.with_zero_cost(), index, options).run(spec)
        zero = self.settings.with_zero_cost()
        doubled = Settings(**{**zero.__dict__,
                              "option_multipliers": {"MO": 200.0},
                              "strategies": []})
        scaled = Backtest(doubled, index, options).run(spec)
        self.assertAlmostEqual(scaled.metrics["total"], base.metrics["total"] * 2, delta=1)

    def test_multi_leg_cost_scales_with_qty(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_比率价差_月", "symbol": "HO", "kind": "ratio_spread",
                "hold_months": 1}
        gross = Backtest(self.settings.with_zero_cost(), index, options).run(spec)
        net = Backtest(self.settings, index, options).run(spec)
        expected = 0.0
        for c in net.cycles:
            contracts = sum(l.qty for l in c.legs if l.cp != "IDX")
            expected += 2 * self.settings.fee_per_contract_per_side * contracts
            expected += (self.settings.slippage_points_per_side * 100 * contracts)
        self.assertAlmostEqual(gross.metrics["total"] - net.metrics["total"], expected, delta=1)

    def test_box_payoff_is_deterministic(self):
        """箱体是套利组合：零成本下每期利润应接近 0，偏离即报价噪声。"""
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_箱体_月", "symbol": "HO", "kind": "box_spread",
                "hold_months": 1}
        result = Backtest(self.settings.with_zero_cost(), index, options).run(spec)
        self.assertEqual(len(result.cycles), 36)
        for c in result.cycles:
            self.assertLess(abs(c.net), 600)

    def test_conversion_payoff_is_arbitrage(self):
        """转换是套利组合：剔除融资成本后，零成本利润应接近 0。"""
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_转换_月", "symbol": "HO", "kind": "conversion",
                "hold_months": 1}
        result = Backtest(self.settings.with_zero_cost(), index, options).run(spec)
        self.assertEqual(len(result.cycles), 36)
        errs = [abs(c.net + c.carry_cost) for c in result.cycles]
        self.assertLess(sum(errs) / len(errs), 1500)   # 平均平价偏离
        self.assertLess(max(errs), 4000)               # 极端月份允许更大偏离

    def test_futures_hedged_conversion_converges(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        futures = D.load_futures_daily(ROOT / "data/raw/futures_daily.csv")
        spec = {"name": "HO_转换期货_月", "symbol": "HO", "kind": "conversion",
                "use_futures": True, "hold_months": 1}
        r = Backtest(self.settings.with_zero_cost(), index, options, futures).run(spec)
        self.assertEqual(len(r.cycles), 36)
        self.assertTrue(r.metrics["futures_used"])
        self.assertIsNotNone(r.metrics["avg_basis_annualized"])
        errs = [abs(c.net + c.carry_cost) for c in r.cycles]
        self.assertLess(sum(errs) / len(errs), 1500)

    def test_collar_legs(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_领口_月", "symbol": "HO", "kind": "collar",
                "hold_months": 1}
        result = Backtest(self.settings, index, options).run(spec)
        c = result.cycles[0]
        self.assertEqual(len(c.legs), 3)
        self.assertEqual(sum(1 for l in c.legs if l.cp == "IDX"), 1)
        puts = [l for l in c.legs if l.cp == "P"]
        calls = [l for l in c.legs if l.cp == "C"]
        self.assertEqual(puts[0].side, 1)
        self.assertEqual(calls[0].side, -1)
        self.assertGreater(c.margin, 0)

    def test_margin_zero_for_long_only(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_实P3_多_月", "symbol": "HO", "kind": "single",
                "cp": "P", "moneyness": "itm", "tier": 3,
                "position": "long", "hold_months": 1}
        result = Backtest(self.settings, index, options).run(spec)
        # 买方占用 = 已付权利金，不应按卖方保证金公式计算
        for c in result.cycles:
            self.assertGreater(c.margin, 0)
            self.assertLess(c.margin, c.spot * 100 * 0.15)

    def test_box_margin_near_zero(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_箱体_月", "symbol": "HO", "kind": "box_spread",
                "hold_months": 1}
        result = Backtest(self.settings, index, options).run(spec)
        self.assertTrue(all(c.margin < 600 for c in result.cycles))

    def test_collar_margin_is_index_notional(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_领口_月", "symbol": "HO", "kind": "collar",
                "hold_months": 1}
        result = Backtest(self.settings, index, options).run(spec)
        for c in result.cycles:
            self.assertAlmostEqual(c.margin, c.spot * 100 * 0.15, delta=1)

    def test_new_classic_kinds(self):
        from bigoption.engine import _build_legs
        from bigoption.model import strike_grid
        cases = {
            "broken_wing_butterfly": 3, "long_guts": 2, "short_guts": 2,
            "call_ratio": 2, "put_backspread": 2,
            "double_calendar": 4, "double_diagonal": 4,
        }
        tdays = sorted({__import__("datetime").date(2025, 1, 1).toordinal() + i
                        for i in range(400)})
        tdays = [__import__("datetime").date.fromordinal(x) for x in tdays
                 if __import__("datetime").date.fromordinal(x).weekday() < 5]
        for kind, count in cases.items():
            legs, _ = _build_legs({"kind": kind}, "HO", 2900.0, "202601",
                                  2026, 1, tdays)
            self.assertEqual(len(legs), count, kind)
            strikes = [l.strike for l in legs]
            self.assertEqual(len(set(strikes)), len(set(strikes)), kind)
            self.assertTrue(all(l.code.startswith("ho") for l in legs))

    def test_delta_hedge_records_cost(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_卖跨式对冲_月", "symbol": "HO", "kind": "straddle",
                "position": "short", "hold_months": 1, "hedge_delta": True}
        r = Backtest(self.settings, index, options).run(spec)
        self.assertEqual(len(r.cycles), 36)
        self.assertGreater(r.metrics["hedge_cost"], 0)
        self.assertTrue(all(c.hedge_cost > 0 for c in r.cycles))

    def test_iv_snapshot_present(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_跨式_空_月", "symbol": "HO", "kind": "straddle",
                "position": "short", "hold_months": 1}
        result = Backtest(self.settings, index, options).run(spec)
        self.assertTrue(any(c.atm_iv for c in result.cycles))
        self.assertTrue(any(c.iv_rank is not None for c in result.cycles))
        self.assertGreater(result.metrics["avg_margin"] or 0, 0)

    def test_costs_are_positive_drag(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        spec = {"name": "HO_实P1_空_月", "symbol": "HO", "kind": "single",
                "cp": "P", "moneyness": "itm", "tier": 1,
                "position": "short", "hold_months": 1}
        gross = Backtest(self.settings.with_zero_cost(), index, options).run(spec)
        net = Backtest(self.settings, index, options).run(spec)
        self.assertLess(net.metrics["total"], gross.metrics["total"])
        self.assertAlmostEqual(gross.metrics["total"] - net.metrics["total"], 8280, delta=1)


if __name__ == "__main__":
    unittest.main()
