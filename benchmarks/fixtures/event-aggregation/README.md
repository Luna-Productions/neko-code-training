# Event aggregation fixture

A monthly purchase report used by a public performance-regression benchmark. The
baseline recomputes every user's total by rescanning the whole event stream. The
public tests check correctness and a one-pass budget; hidden tests add large
inputs, one-shot iterables, mixed kinds, and negative amounts.
