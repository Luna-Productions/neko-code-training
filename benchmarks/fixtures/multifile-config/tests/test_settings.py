import unittest

from app.settings import load_settings


class TestLoadSettings(unittest.TestCase):
    def test_defaults_preserved(self):
        self.assertEqual(load_settings({})["retries"], 2)

    def test_override_applied(self):
        self.assertEqual(load_settings({"retries": 5})["retries"], 5)


if __name__ == "__main__":
    unittest.main()
