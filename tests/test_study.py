import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.engine import Result
from bigoption.study import (build_folds, select_strategies, shift_ym,
                             stitch_equity)


def _result(name, total, ratio, cycles=12):
    return Result(
        name=name, spec={},
        equity=[(date(2025, 1, 1), 0.0), (date(2025, 1, 31), float(total))],
        cycles=[],
        metrics={"total": float(total), "return_mdd_ratio": float(ratio),
                 "n_cycles": cycles, "stale_fill_cycles": 0,
                 "low_liquidity_cycles": 0},
    )


class TestWalkForward(unittest.TestCase):
    def test_shift_ym(self):
        self.assertEqual(shift_ym("202311", 3), "202402")
        self.assertEqual(shift_ym("202611", -1), "202610")

    def test_folds_are_non_overlapping_and_in_bounds(self):
        folds = build_folds("202311", "202611", train_months=12,
                            test_months=12)
        self.assertEqual(len(folds), 2)
        for i, f in enumerate(folds):
            self.assertLess(f.train_start, f.train_end)
            self.assertLess(f.train_end, f.test_start)
            self.assertLessEqual(f.test_start, f.test_end)
            self.assertLessEqual(f.test_end, "202611")
            if i:
                self.assertLess(folds[i - 1].test_end, f.test_start)

    def test_anchored_expands_train_window(self):
        folds = build_folds("202311", "202611", 12, 12, mode="anchored")
        self.assertEqual(folds[0].train_start, folds[1].train_start)
        self.assertLess(folds[0].train_end, folds[1].train_end)

    def test_rolling_keeps_train_length(self):
        folds = build_folds("202311", "202611", 12, 12, mode="rolling")
        self.assertEqual(len(folds), 2)
        self.assertEqual(folds[0].train_start, "202311")
        self.assertEqual(folds[1].train_start, "202411")

    def test_too_short_sample_raises(self):
        with self.assertRaises(ValueError):
            build_folds("202311", "202411", 12, 12)

    def test_selection_uses_only_objective_and_constraints(self):
        results = [_result("best_ratio", 1000, 3.0),
                   _result("big_total", 5000, 1.2),
                   _result("too_short", 9000, 9.0, cycles=2)]
        chosen = select_strategies(results, top=2, min_cycles=6)
        self.assertEqual([name for name, _ in chosen],
                         ["best_ratio", "big_total"])
        self.assertEqual(select_strategies(results, min_total=2000)[0][0],
                         "big_total")

    def test_stitch_equity_preserves_cumulative_return(self):
        a = _result("a", 1000, 1.0)
        b = _result("b", 500, 1.0)
        eq = stitch_equity([a, b])
        self.assertEqual(eq[0][1], 0.0)
        self.assertEqual(eq[1][1], 1000.0)
        self.assertEqual(eq[2][1], 1000.0)
        self.assertEqual(eq[-1][1], 1500.0)


if __name__ == "__main__":
    unittest.main()
