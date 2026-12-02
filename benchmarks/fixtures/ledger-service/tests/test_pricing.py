import unittest

from libs.pricing import line_total_cents


class TestPricing(unittest.TestCase):
    def test_line_total_applies_discount(self):
        order = {"items": [{"unit_cents": 500, "quantity": 2}], "discount_cents": 250}
        self.assertEqual(line_total_cents(order), 750)


if __name__ == "__main__":
    unittest.main()
