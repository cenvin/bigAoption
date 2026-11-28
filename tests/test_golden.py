"""Golden master：重构不得改变数据与结论。

默认跳过（全量回测约 10 秒）。CI 或本地验证时：

    BIGOPTION_GOLDEN=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(os.environ.get("BIGOPTION_GOLDEN"), "需设置 BIGOPTION_GOLDEN=1")
class TestGoldenMaster(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = json.loads(
            (ROOT / "tests/golden.json").read_text(encoding="utf-8"))

    def test_raw_data_unchanged(self):
        for path, expected in self.baseline.items():
            if path.endswith("summary.csv"):
                continue
            self.assertEqual(_sha(ROOT / path), expected, path)

    def test_full_backtest_matches_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [sys.executable, "-m", "bigoption", "backtest", "--output", tmp],
                cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            actual = _sha(Path(tmp) / "summary.csv")
        self.assertEqual(actual, self.baseline["reports_v2/summary.csv"])


if __name__ == "__main__":
    unittest.main()
