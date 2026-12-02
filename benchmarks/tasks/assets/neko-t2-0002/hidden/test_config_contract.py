import unittest

from app.runner import describe, effective_deadline


class TestConfigContract(unittest.TestCase):
    def test_string_retries_are_coerced(self):
        self.assertEqual(effective_deadline({"timeout": "10", "retries": "3"}), 40)

    def test_boolean_strings_are_coerced(self):
        self.assertEqual(describe({"verbose": "false"}), "timeout=30s retries=2 deadline=90s")

    def test_deadline_scales_with_retries(self):
        self.assertEqual(effective_deadline({"retries": 0}), 30)


if __name__ == "__main__":
    unittest.main()
