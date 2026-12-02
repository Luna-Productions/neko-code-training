"""Process-runner tests: argv execution, timeouts, and environment hygiene."""

from __future__ import annotations

import os
import sys
import unittest

from neko import proc


class TestEnvironment(unittest.TestCase):
    def test_default_environment_excludes_parent_secrets(self):
        os.environ["NEKO_TEST_SECRET"] = "do-not-leak"
        try:
            result = proc.run([sys.executable, "-c", "import os; print(os.environ.get('NEKO_TEST_SECRET', ''))"])
        finally:
            del os.environ["NEKO_TEST_SECRET"]
        self.assertTrue(result.ok, result.stderr)
        self.assertEqual(result.stdout.strip(), "")

    def test_explicit_environment_is_passed_through(self):
        result = proc.run(
            [sys.executable, "-c", "import os; print(os.environ['NEKO_TEST_VALUE'])"],
            env={"NEKO_TEST_VALUE": "ok"},
        )
        self.assertTrue(result.ok, result.stderr)
        self.assertEqual(result.stdout.strip(), "ok")


if __name__ == "__main__":
    unittest.main()
