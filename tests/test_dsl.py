import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.dsl import LEG_TEMPLATES, resolve_legs
from bigoption.engine import _build_legs


class TestDsl(unittest.TestCase):
    def test_single_uses_spot_relative_strike(self):
        legs = resolve_legs({"kind": "single", "cp": "P", "moneyness": "itm",
                             "tier": 2, "position": "short"})
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["ref"], "spot")
        self.assertEqual(legs[0]["tier"], 2)
        self.assertEqual(legs[0]["side"], -1)

    def test_position_long_flips_single_and_straddle(self):
        for kind, extra in [("single", {"cp": "C", "moneyness": "otm", "tier": 1}),
                            ("straddle", {})]:
            legs = resolve_legs({"kind": kind, "position": "long", **extra})
            self.assertTrue(all(leg["side"] == 1 for leg in legs), kind)

    def test_explicit_legs_take_precedence(self):
        spec = {"kind": "straddle",
                "legs": [{"cp": "C", "offset": 0, "side": -1}]}
        self.assertEqual(len(resolve_legs(spec)), 1)

    def test_unknown_kind_requires_legs(self):
        with self.assertRaises(ValueError):
            resolve_legs({"kind": "not_a_strategy"})
        self.assertEqual(len(resolve_legs({"legs": [{"cp": "P", "offset": 1}]})), 1)

    def test_templates_missing_position_default_to_short(self):
        self.assertEqual(set(LEG_TEMPLATES), set(LEG_TEMPLATES))  # 模板为纯数据
        legs = resolve_legs({"kind": "iron_condor"})
        self.assertEqual(len(legs), 4)
        self.assertEqual([l["side"] for l in legs], [-1, 1, -1, 1])

    def test_all_migrated_configs_match_legacy_templates(self):
        """162 个显式 legs 配置必须与旧 kind 模板生成完全相同的合约腿。"""
        raw = json.loads((ROOT / "config/strategies.json").read_text(encoding="utf-8"))
        tdays = [date(2025, 1, 1) + timedelta(days=i) for i in range(400)]
        checked = 0
        for spec in raw["strategies"]:
            legacy = {k: v for k, v in spec.items() if k != "legs"}
            a, exp_a = _build_legs(spec, spec["symbol"], 2900.0, "202601",
                                    2026, 1, tdays)
            b, exp_b = _build_legs(legacy, spec["symbol"], 2900.0, "202601",
                                    2026, 1, tdays)
            self.assertEqual(a, b, spec["name"])
            self.assertEqual(exp_a, exp_b, spec["name"])
            checked += 1
        self.assertEqual(checked, 162)


if __name__ == "__main__":
    unittest.main()
