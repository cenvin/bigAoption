import math
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.vol import (atm_iv_series, black76, delta, implied_vol,
                           iv_rank, norm_cdf)


class TestBlack76(unittest.TestCase):
    def test_put_call_parity(self):
        F, K, T, sigma, r = 5000.0, 5000.0, 0.25, 0.2, 0.02
        c = black76("C", F, K, T, sigma, r)
        p = black76("P", F, K, T, sigma, r)
        self.assertAlmostEqual(c - p, math.exp(-r * T) * (F - K), places=8)

    def test_implied_vol_roundtrip(self):
        F, K, T, sigma, r = 6200.0, 6000.0, 0.12, 0.28, 0.02
        for cp in ("C", "P"):
            px = black76(cp, F, K, T, sigma, r)
            iv = implied_vol(cp, px, F, K, T, r)
            self.assertIsNotNone(iv)
            self.assertAlmostEqual(iv, sigma, places=4)

    def test_implied_vol_rejects_below_intrinsic(self):
        self.assertIsNone(implied_vol("C", 1.0, 5100, 5000, 0.1, 0.02))

    def test_delta_bounds_and_parity(self):
        F, K, T, sigma = 5000.0, 5000.0, 0.25, 0.2
        self.assertGreater(delta("C", F, K, T, sigma), 0)
        self.assertLess(delta("P", F, K, T, sigma), 0)
        self.assertAlmostEqual(delta("C", F, K, T, sigma)
                               - delta("P", F, K, T, sigma), 1.0, places=10)

    def test_norm_cdf(self):
        self.assertAlmostEqual(norm_cdf(0), 0.5, places=10)
        self.assertAlmostEqual(norm_cdf(1.96), 0.975, places=3)


class TestIvRank(unittest.TestCase):
    def test_rank_bounds(self):
        base = date(2025, 1, 1)
        series = {base + timedelta(days=i): 0.15 + i * 0.001 for i in range(60)}
        day = base + timedelta(days=59)
        self.assertEqual(iv_rank(series, day, 0.0), 0.0)
        self.assertEqual(iv_rank(series, day, 1.0), 1.0)

    def test_rank_needs_history(self):
        base = date(2025, 1, 1)
        series = {base + timedelta(days=i): 0.2 for i in range(10)}
        self.assertIsNone(iv_rank(series, base, 0.2))


class TestAtmIvSeries(unittest.TestCase):
    def test_uses_otm_side(self):
        from bigoption import data as D
        index = D.load_index_daily(ROOT / "data/raw/index_daily.csv")
        options = D.load_option_daily(ROOT / "data/raw/option_daily.csv")
        series = atm_iv_series(index["HO"], options, "HO", 0.02)
        self.assertGreater(len(series), 100)
        self.assertTrue(all(0.01 < v < 3.0 for v in series.values()))


if __name__ == "__main__":
    unittest.main()
