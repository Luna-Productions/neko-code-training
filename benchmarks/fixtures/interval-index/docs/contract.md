# Interval index contract

`IntervalIndex` accepts any finite iterable of `Interval` objects.

- `overlaps(point)` is true when at least one interval contains the point.
- `overlapping(lo, hi)` returns every interval that intersects `[lo, hi]`,
  ordered by start, then end.
- Endpoints are inclusive.
- An interval whose start is greater than its end is invalid.
- A range query whose start is greater than its end is invalid.

The index may read the input sequence during construction. Queries must not
rescan the input sequence.
