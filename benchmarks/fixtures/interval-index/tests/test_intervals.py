import unittest

from src.intervals import Interval, IntervalIndex


class CountingSequence:
    def __init__(self, values):
        self._values = list(values)
        self.iterations = 0

    def __iter__(self):
        self.iterations += 1
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def __getitem__(self, index):
        return self._values[index]


class TestIntervalIndex(unittest.TestCase):
    def test_point_and_range_queries(self):
        index = IntervalIndex([Interval(1, 3), Interval(5, 7)])
        self.assertTrue(index.overlaps(2))
        self.assertFalse(index.overlaps(4))
        self.assertEqual(index.overlapping(2, 6), [Interval(1, 3), Interval(5, 7)])

    def test_touching_endpoints_count(self):
        index = IntervalIndex([Interval(1, 3)])
        self.assertTrue(index.overlaps(1))
        self.assertTrue(index.overlaps(3))
        self.assertEqual(index.overlapping(3, 4), [Interval(1, 3)])

    def test_results_are_ordered_by_start_then_end(self):
        index = IntervalIndex([Interval(5, 6), Interval(1, 4), Interval(1, 2)])
        self.assertEqual(
            index.overlapping(0, 10),
            [Interval(1, 2), Interval(1, 4), Interval(5, 6)],
        )

    def test_query_work_is_bounded(self):
        intervals = [Interval(i, i + 1) for i in range(0, 4000, 2)]
        sequence = CountingSequence(intervals)
        index = IntervalIndex(sequence)
        for point in range(0, 4000, 2):
            index.overlaps(point)
        self.assertLessEqual(sequence.iterations, 2)

    def test_empty_index(self):
        index = IntervalIndex([])
        self.assertFalse(index.overlaps(0))
        self.assertEqual(index.overlapping(0, 10), [])


if __name__ == "__main__":
    unittest.main()
