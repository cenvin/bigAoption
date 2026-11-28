import statistics
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption import stats as ST


class TestStats(unittest.TestCase):
    def test_binomial_two_sided(self):
        self.assertAlmostEqual(ST.binom_test(5, 10), 1.0)
        self.assertLess(ST.binom_test(0, 10), 0.01)
        self.assertLess(ST.binom_test(10, 10), 0.01)
        self.assertEqual(ST.binom_test(3, 0), 1.0)

    def test_bootstrap_ci_contains_mean(self):
        vals = list(range(1, 101))
        lo, hi = ST.bootstrap_ci(vals, statistics.mean, n_boot=500)
        self.assertLess(lo, statistics.mean(vals))
        self.assertGreater(hi, statistics.mean(vals))
        self.assertEqual(ST.bootstrap_ci([]), (None, None))

    def test_bh_fdr(self):
        self.assertEqual(ST.bh_fdr([0.01, 0.02, 0.04, 0.5], 0.05),
                         [True, True, False, False])
        self.assertEqual(ST.bh_fdr([], 0.05), [])

    def test_sign_test_and_label(self):
        self.assertGreaterEqual(ST.sign_test_p([1, 1, 1, -1]), 0.0)
        self.assertLessEqual(ST.sign_test_p([1, 1, 1, -1]), 1.0)
        self.assertEqual(ST.significance_label(0.01, 10), "显著")
        self.assertEqual(ST.significance_label(0.5, 10), "不显著")
        self.assertEqual(ST.significance_label(0.01, 3), "样本不足")


if __name__ == "__main__":
    unittest.main()
