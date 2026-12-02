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


class OneShot:
    def __init__(self, values):
        self._values = list(values)
        self.used = False

    def __iter__(self):
        if self.used:
            raise AssertionError("input was iterated more than once")
        self.used = True
        return iter(self._values)


class TestAggregationContract(unittest.TestCase):
    def test_large_unique_user_stream_is_read_once(self):
        events = [Event(f"user-{index:05d}", "purchase", 1) for index in range(5000)]
        sequence = CountingSequence(events)
        result = summarize(sequence)
        self.assertLessEqual(sequence.iterations, 1)
        self.assertEqual(len(result), 5000)
        self.assertEqual(result["user-00000"], 1)
        self.assertEqual(result["user-04999"], 1)

    def test_one_shot_iterable_is_consumed_once(self):
        events = OneShot(
            [
                Event("ada", "purchase", 5),
                Event("bob", "refund", -3),
                Event("ada", "purchase", 7),
                Event("bob", "purchase", 11),
            ]
        )
        self.assertEqual(summarize(events), {"ada": 12, "bob": 11})

    def test_mixed_kinds_and_duplicate_users(self):
        events = [
            Event("ada", "purchase", 5),
            Event("ada", "view", 100),
            Event("bob", "purchase", 3),
            Event("ada", "refund", -2),
            Event("ada", "purchase", 7),
        ]
        self.assertEqual(summarize(events), {"ada": 12, "bob": 3})

    def test_negative_purchase_amounts(self):
        events = [Event("ada", "purchase", -5), Event("bob", "purchase", -3)]
        self.assertEqual(summarize(events), {"ada": -5, "bob": -3})

    def test_empty_input(self):
        self.assertEqual(summarize([]), {})

    def test_result_is_sorted_by_user(self):
        events = [Event(user, "purchase", 1) for user in ("zoe", "ada", "bob")]
        self.assertEqual(list(summarize(events)), ["ada", "bob", "zoe"])

    def test_input_list_is_not_mutated(self):
        events = [Event("ada", "purchase", 1), Event("bob", "purchase", 2)]
        before = list(events)
        summarize(events)
        self.assertEqual(events, before)


if __name__ == "__main__":
    unittest.main()
