import unittest

from src.cache import TTLCache


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class TestTTLCache(unittest.TestCase):
    def test_put_get_and_expiry(self):
        clock = Clock()
        cache = TTLCache(2, 10, clock)
        cache.put("a", 1)
        self.assertEqual(cache.get("a"), 1)
        clock.now = 10
        self.assertIsNone(cache.get("a"))

    def test_capacity_evicts_least_recently_used(self):
        clock = Clock()
        cache = TTLCache(2, 10, clock)
        cache.put("a", 1)
        cache.put("b", 2)
        self.assertEqual(cache.get("a"), 1)
        cache.put("c", 3)
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("c"), 3)

    def test_expired_entry_is_removed_on_get(self):
        clock = Clock()
        cache = TTLCache(2, 10, clock)
        cache.put("a", 1)
        clock.now = 10
        self.assertIsNone(cache.get("a"))
        self.assertEqual(len(cache), 0)

    def test_prune_removes_expired_entries(self):
        clock = Clock()
        cache = TTLCache(2, 10, clock)
        cache.put("a", 1)
        cache.put("b", 2)
        clock.now = 10
        self.assertEqual(cache.prune(), 2)
        self.assertEqual(len(cache), 0)

    def test_update_existing_key_does_not_grow(self):
        clock = Clock()
        cache = TTLCache(2, 10, clock)
        cache.put("a", 1)
        cache.put("b", 2)
        cache.put("a", 3)
        self.assertEqual(len(cache), 2)
        self.assertEqual(cache.get("a"), 3)

    def test_empty_cache(self):
        cache = TTLCache(2, 10, lambda: 0.0)
        self.assertIsNone(cache.get("missing"))
        self.assertEqual(cache.prune(), 0)
        self.assertEqual(len(cache), 0)

    def test_invalid_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            TTLCache(0, 10)
        with self.assertRaises(ValueError):
            TTLCache(1, 0)


if __name__ == "__main__":
    unittest.main()
