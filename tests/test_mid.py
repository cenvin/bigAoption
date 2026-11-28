import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.charts import equity_svg
from bigoption.data import check_manifest, manifest, write_manifest
from bigoption.verify import compare_points


class TestManifest(unittest.TestCase):
    def test_manifest_and_check(self):
        raw = ROOT / "data" / "raw"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for name in ("index_daily.csv", "option_daily.csv", "futures_daily.csv"):
                (out / name).write_bytes((raw / name).read_bytes())
            target = write_manifest(out)
            data = manifest({name: out / name for name in
                             ("index_daily.csv", "option_daily.csv", "futures_daily.csv")})
            self.assertEqual(data["files"]["index_daily.csv"]["rows"], 3561)
            self.assertEqual(check_manifest(out),
                             {n: "ok" for n in data["files"]})
            (out / "index_daily.csv").write_text("tampered")
            self.assertEqual(check_manifest(out)["index_daily.csv"], "MISMATCH")
            target.unlink()
            self.assertEqual(check_manifest(out), {"MANIFEST.json": "MISSING"})


class TestComparePoints(unittest.TestCase):
    def test_tolerance_and_missing(self):
        r = compare_points([(1.0, 1.005), (2.0, 2.5)], tol=0.01)
        self.assertEqual(r["n"], 2)
        self.assertEqual(r["matched"], 1)
        self.assertEqual(r["mismatched"], 1)
        self.assertAlmostEqual(r["max_abs_diff"], 0.5)
        self.assertEqual(compare_points([], 0.01)["n"], 0)


class TestCharts(unittest.TestCase):
    def test_svg_contains_series_and_legend(self):
        pts = [(date(2025, 1, 1), 0.0), (date(2025, 1, 2), 1000.0)]
        svg = equity_svg({"A": pts, "B": pts}, title="测试")
        self.assertIn("<svg", svg)
        self.assertIn("<polyline", svg)
        self.assertIn("测试", svg)
        self.assertIn(">A<", svg)
        self.assertIn("</svg>", svg)

    def test_empty_series(self):
        self.assertIn("无数据", equity_svg({}))


if __name__ == "__main__":
    unittest.main()
