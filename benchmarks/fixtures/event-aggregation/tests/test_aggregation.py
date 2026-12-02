import unittest

from src.aggregation import Event, summarize


class CountingSequence:
    def __init__(self, values):
        self._values = list(values)
        self.iterations = 0

    def __iter__(self):
        self.iterations += 1
        return iter(self._values)

    def __len__(self):
        return len(self._values)


class TestSummarize(unittest.TestCase):
    def test_totals_by_user_ignore_refunds(self):
        events = [
            Event("ada", "purchase", 500),
            Event("ada", "refund", -200),
            Event("bob", "purchase", 300),
            Event("ada", "purchase", 100),
        ]
        self.assertEqual(summarize(events), {"ada": 600, "bob": 300})

    def test_empty_input(self):
        self.assertEqual(summarize([]), {})

    def test_negative_purchase_amounts_are_preserved(self):
        events = [Event("ada", "purchase", -50), Event("bob", "purchase", 25)]
        self.assertEqual(summarize(events), {"ada": -50, "bob": 25})

    def test_unknown_event_kinds_are_ignored(self):
        events = [Event("ada", "view", 999), Event("ada", "purchase", 10)]
        self.assertEqual(summarize(events), {"ada": 10})

    def test_input_is_read_once(self):
        events = [Event(f"user-{index}", "purchase", 1) for index in range(2000)]
        sequence = CountingSequence(events)
        summarize(sequence)
        self.assertLessEqual(sequence.iterations, 1)

    def test_one_shot_iterable_is_supported(self):
        events = (Event(user, "purchase", 1) for user in ("ada", "bob", "ada"))
        self.assertEqual(summarize(events), {"ada": 2, "bob": 1})


if __name__ == "__main__":
    unittest.main()
