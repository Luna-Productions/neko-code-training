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

    def test_timeout_kills_the_process_group(self):
        result = proc.run(
            [sys.executable, "-c", "import time; time.sleep(5)"],
            timeout_s=0.2,
        )
        self.assertTrue(result.timed_out)
        self.assertFalse(result.ok)
        self.assertLess(result.duration_s, 3.0)

    def test_address_space_limit_is_enforced(self):
        result = proc.run(
            [sys.executable, "-c", "x = bytearray(3 * 1024 * 1024 * 1024)"],
            timeout_s=10,
        )
        self.assertFalse(result.ok)


if __name__ == "__main__":
    unittest.main()
