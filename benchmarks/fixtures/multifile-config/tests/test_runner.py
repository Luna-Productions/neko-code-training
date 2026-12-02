import unittest

from app.runner import describe, effective_deadline


class TestRunner(unittest.TestCase):
    def test_deadline_uses_defaults(self):
        self.assertEqual(effective_deadline({}), 90)

    def test_deadline_accepts_numeric_strings(self):
        # Configuration arrives from environment variables, which are strings.
        self.assertEqual(effective_deadline({"timeout": "10", "retries": "1"}), 20)

    def test_describe_reports_normalised_values(self):
        self.assertEqual(describe({"timeout": "10"}), "timeout=10s retries=2 deadline=30s")


if __name__ == "__main__":
    unittest.main()
