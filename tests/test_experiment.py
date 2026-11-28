import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bigoption.experiment import Experiment


class TestExperiment(unittest.TestCase):
    def test_load_default(self):
        exp = Experiment.from_file(ROOT / "experiments/default.json")
        self.assertEqual(exp.name, "default")
        self.assertEqual(exp.paths["config"], "config/strategies.json")
        self.assertEqual(exp.study["train_months"], 12)

    def test_one_command_study(self):
        exp = Experiment.from_file(ROOT / "experiments/default.json")
        with tempfile.TemporaryDirectory() as tmp:
            summary = exp.run(only="study", output_root=tmp)
            out = Path(tmp) / "reports_v2_study"
            self.assertTrue((out / "study.md").exists())
            self.assertTrue((out / "study.json").exists())
            self.assertIn("统计检验", (out / "study.md").read_text(encoding="utf-8"))
            self.assertEqual(summary["n_folds"], 2)
            self.assertIn(summary["significance"], ("显著", "不显著", "样本不足"))


if __name__ == "__main__":
    unittest.main()
