import unittest
from pathlib import Path


class TestDiagnosisContractHidden(unittest.TestCase):
    def test_diagnosis_names_the_shutdown_lifecycle(self):
        text = Path("DIAGNOSIS.md").read_text(encoding="utf-8").lower()
        for term in ("join", "worker", "shutdown", "close"):
            self.assertIn(term, text)

    def test_diagnosis_cites_both_lifecycle_files(self):
        text = Path("DIAGNOSIS.md").read_text(encoding="utf-8")
        self.assertIn("src/service.py", text)
        self.assertIn("src/worker.py", text)


if __name__ == "__main__":
    unittest.main()
