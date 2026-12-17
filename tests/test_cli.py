"""CLI 模型参数覆盖（--cost-param 等）的单元测试。"""
import unittest
from types import SimpleNamespace

from bigoption.cli import _apply_model_args
from bigoption.engine import Settings


def _settings() -> Settings:
    return Settings(
        index_symbols={"HO": "000016"}, start_year=2023, end_year=2026,
        initial_capital=1_000_000.0, option_multiplier=100.0,
        fee_per_contract_per_side=15.0, slippage_points_per_side=2.0,
        short_margin_rate=0.15, settle_price_mode="index_close",
        mark_price_field="close")


class TestApplyModelArgs(unittest.TestCase):
    def test_cost_param_numeric_forms(self):
        s = _settings()
        _apply_model_args(s, SimpleNamespace(
            cost_model="liquidity", margin_model=None, qty_scale=None,
            cost_param=["ref_volume=500", "multiplier=4.0",
                        "impact_coefficient=-0.5", "decay=1e-3", "note=abc"]))
        self.assertEqual(s.cost_model, "liquidity")
        self.assertEqual(s.cost_model_params["ref_volume"], 500.0)
        self.assertEqual(s.cost_model_params["multiplier"], 4.0)
        self.assertEqual(s.cost_model_params["impact_coefficient"], -0.5)
        self.assertEqual(s.cost_model_params["decay"], 1e-3)
        self.assertEqual(s.cost_model_params["note"], "abc")

    def test_cost_param_invalid_key(self):
        s = _settings()
        with self.assertRaises(ValueError):
            _apply_model_args(s, SimpleNamespace(
                cost_model=None, margin_model=None, qty_scale=None,
                cost_param=["=5"]))

    def test_qty_scale_and_margin_model(self):
        s = _settings()
        _apply_model_args(s, SimpleNamespace(
            cost_model=None, margin_model="max_loss", qty_scale=10.0,
            cost_param=None))
        self.assertEqual(s.margin_model, "max_loss")
        self.assertEqual(s.qty_scale, 10.0)


if __name__ == "__main__":
    unittest.main()
