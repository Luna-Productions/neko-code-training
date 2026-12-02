# Bounded cache fixture

A session cache with TTL expiry and a capacity limit used by a public
memory and resource benchmark. The public tests check correctness, expiry, and
capacity; hidden tests add clock boundaries, one-entry caches, recency updates,
and expired-entry eviction.
