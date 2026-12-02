import unittest

from src.cache import TTLCache


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class TestBoundedCacheContract(unittest.TestCase):
    def test_expired_entry_is_evicted_before_lru(self):
        clock = Clock()
        cache = TTLCache(1, 2, clock)
        cache.put("old", 1)
        clock.now = 3
        cache.put("new", 2)
        self.assertEqual(len(cache), 1)
        self.assertIsNone(cache.get("old"))
        self.assertEqual(cache.get("new"), 2)

    def test_put_existing_key_updates_recency(self):
        clock = Clock()
        cache = TTLCache(2, 10, clock)
        cache.put("a", 1)
        cache.put("b", 2)
        cache.put("a", 3)
        cache.put("c", 4)
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.get("a"), 3)
        self.assertEqual(cache.get("c"), 4)

    def test_expired_get_is_removed_and_does_not_promote(self):
        clock = Clock()
        cache = TTLCache(2, 10, clock)
        cache.put("a", 1)
        clock.now = 5
        cache.put("b", 2)
        clock.now = 10
        self.assertIsNone(cache.get("a"))
        cache.put("c", 3)
        self.assertEqual(cache.get("b"), 2)
        self.assertEqual(cache.get("c"), 3)

    def test_capacity_is_never_exceeded(self):
        clock = Clock()
        cache = TTLCache(5, 100, clock)
        for index in range(100):
            cache.put(f"k{index}", index)
        self.assertEqual(len(cache), 5)
        self.assertEqual(cache.get("k99"), 99)
        self.assertIsNone(cache.get("k0"))

    def test_prune_removes_only_expired_entries(self):
        clock = Clock()
        cache = TTLCache(3, 10, clock)
        cache.put("a", 1)
        clock.now = 5
        cache.put("b", 2)
        clock.now = 11
        self.assertEqual(cache.prune(), 1)
        self.assertEqual(len(cache), 1)
        self.assertEqual(cache.get("b"), 2)

    def test_expiry_boundary_is_inclusive(self):
        clock = Clock()
        cache = TTLCache(1, 10, clock)
        cache.put("a", 1)
        clock.now = 9.999
        self.assertEqual(cache.get("a"), 1)
        clock.now = 10
        self.assertIsNone(cache.get("a"))
        self.assertEqual(len(cache), 0)

    def test_replacing_a_value_does_not_grow(self):
        clock = Clock()
        cache = TTLCache(1, 10, clock)
        cache.put("a", 1)
        cache.put("a", 2)
        self.assertEqual(len(cache), 1)
        self.assertEqual(cache.get("a"), 2)

    def test_invalid_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            TTLCache(0, 1)
        with self.assertRaises(ValueError):
            TTLCache(1, 0)


if __name__ == "__main__":
    unittest.main()
