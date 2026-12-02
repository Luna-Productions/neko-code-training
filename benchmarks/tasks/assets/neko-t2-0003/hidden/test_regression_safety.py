import unittest

from src.pagination import page_for_index, paginate


class TestRegressionSafety(unittest.TestCase):
    def test_page_for_index_unchanged(self):
        self.assertEqual(page_for_index(0, 4), 0)
        self.assertEqual(page_for_index(4, 4), 1)
        self.assertEqual(page_for_index(11, 4), 2)

    def test_full_coverage_of_items(self):
        items = list(range(17))
        flat = [x for page in paginate(items, 5) for x in page]
        self.assertEqual(flat, items)


if __name__ == "__main__":
    unittest.main()
