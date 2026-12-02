import unittest

from src.pagination import paginate


class TestBounds(unittest.TestCase):
    def test_odd_remainder_is_kept(self):
        self.assertEqual(paginate([1, 2, 3, 4, 5], 2), [[1, 2], [3, 4], [5]])

    def test_single_item_pages(self):
        self.assertEqual(paginate([1, 2, 3], 1), [[1], [2], [3]])

    def test_empty_input(self):
        self.assertEqual(paginate([], 4), [])


if __name__ == "__main__":
    unittest.main()
