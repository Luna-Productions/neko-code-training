# Bounded TTL cache contract

`TTLCache(capacity, ttl_s, clock=time.monotonic)` stores values under string keys.

- `capacity` and `ttl_s` must be positive.
- `put(key, value)` inserts or replaces an entry. The entry expires at
  `clock() + ttl_s`. The key becomes the most recently used key.
- `get(key)` returns the stored value, or `None` when the key is absent or
  expired. Reading an expired entry removes it. A successful read makes the key
  the most recently used key.
- `prune()` removes every expired entry and returns the number removed.
- `len(cache)` reports the number of stored entries.
- The cache must never hold more than `capacity` entries after `put`.
- Eviction removes expired entries first, then the least recently used entry.
- Replacing an existing key must not increase the entry count.
