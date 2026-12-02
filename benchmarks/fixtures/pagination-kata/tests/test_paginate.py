import unittest

from src.pagination import page_for_index, paginate


class TestPaginate(unittest.TestCase):
    def test_exact_multiple(self):
        self.assertEqual(paginate([1, 2, 3, 4], 2), [[1, 2], [3, 4]])

    def test_partial_last_page(self):
        self.assertEqual(paginate([1, 2, 3, 4], 3), [[1, 2, 3], [4]])

    def test_page_size_larger_than_input(self):
        self.assertEqual(paginate([1, 2], 10), [[1, 2]])

    def test_rejects_non_positive_page_size(self):
        with self.assertRaises(ValueError):
            paginate([1], 0)


class TestPageForIndex(unittest.TestCase):
    def test_maps_index_to_page(self):
        self.assertEqual(page_for_index(0, 3), 0)
        self.assertEqual(page_for_index(3, 3), 1)


if __name__ == "__main__":
    unittest.main()
