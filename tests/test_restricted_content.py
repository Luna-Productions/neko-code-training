"""Restricted-content scanner tests."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "check_restricted.py"


def run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True,
        text=True,
    )


class TestRestrictedContent(unittest.TestCase):
    def test_repository_is_clean(self):
        result = run(REPO)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_internal_evaluation_identifier_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "note.md").write_text("see CE" + "13 for the contract\n", encoding="utf-8")
            result = run(Path(tmp))
            self.assertEqual(result.returncode, 1)
            self.assertIn("internal evaluation identifier", result.stdout)

    def test_private_repository_path_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "note.md").write_text("luna-1/" + "docs/private.md\n", encoding="utf-8")
            result = run(Path(tmp))
            self.assertEqual(result.returncode, 1)
            self.assertIn("private repository path", result.stdout)

    def test_teacher_identity_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "note.md").write_text("DeepSeek" + " 4.1 " + "Flash\n", encoding="utf-8")
            result = run(Path(tmp))
            self.assertEqual(result.returncode, 1)
            self.assertIn("teacher identity", result.stdout)

    def test_secret_value_is_not_echoed(self):
        secret = "ghp_" + "a" * 30
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "note.md").write_text(secret + "\n", encoding="utf-8")
            result = run(Path(tmp))
            self.assertEqual(result.returncode, 1)
            self.assertIn("credential-like token", result.stdout)
            self.assertNotIn(secret, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
