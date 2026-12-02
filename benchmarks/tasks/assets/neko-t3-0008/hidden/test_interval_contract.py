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


class TestIntervalContract(unittest.TestCase):
    def test_nested_and_duplicate_intervals(self):
        index = IntervalIndex(
            [Interval(1, 10), Interval(2, 3), Interval(2, 3), Interval(-5, -1)]
        )
        self.assertTrue(index.overlaps(2))
        self.assertTrue(index.overlaps(-5))
        self.assertEqual(
            index.overlapping(2, 2),
            [Interval(1, 10), Interval(2, 3), Interval(2, 3)],
        )

    def test_negative_and_large_points(self):
        index = IntervalIndex([Interval(-10, -5), Interval(10**9, 10**9 + 2)])
        self.assertTrue(index.overlaps(-7))
        self.assertFalse(index.overlaps(0))
        self.assertTrue(index.overlaps(10**9 + 1))

    def test_range_query_does_not_rescan_the_input(self):
        intervals = [Interval(i, i + 1) for i in range(0, 4000, 2)]
        sequence = CountingSequence(intervals)
        index = IntervalIndex(sequence)
        for start in range(0, 4000, 2):
            index.overlapping(start, start + 1)
        self.assertLessEqual(sequence.iterations, 2)

    def test_invalid_interval_is_rejected(self):
        with self.assertRaises(ValueError):
            Interval(5, 4)

    def test_invalid_range_is_rejected(self):
        index = IntervalIndex([Interval(1, 2)])
        with self.assertRaises(ValueError):
            index.overlapping(5, 4)


if __name__ == "__main__":
    unittest.main()
