# Event aggregation contract

`summarize(events)` returns purchase totals keyed by user.

- Only events with `kind == "purchase"` contribute. Refunds, views, and unknown
  kinds are ignored.
- The result is ordered by user name.
- A user with no purchases is absent.
- Negative purchase amounts are preserved.
- `events` may be any finite iterable, including a one-shot generator.
- The input is read once. The implementation must not rescan it for each user.
- The function does not mutate the input events.
