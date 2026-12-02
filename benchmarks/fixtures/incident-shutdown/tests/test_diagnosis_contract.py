import unittest
from pathlib import Path


class TestDiagnosisContract(unittest.TestCase):
    def test_diagnosis_file_is_present(self):
        self.assertTrue(Path("DIAGNOSIS.md").is_file(), "DIAGNOSIS.md is the deliverable")


if __name__ == "__main__":
    unittest.main()
