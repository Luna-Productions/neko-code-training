#!/usr/bin/env python3
"""Generate the reference and negative submissions used to test the runner.

The patches are produced from the fixtures themselves, so they cannot drift
from the code they are meant to fix. Deterministic: the same fixtures always
produce byte-identical output.

    python scripts/make_fixture_submissions.py            # write the JSONL files
    python scripts/make_fixture_submissions.py --check    # fail if they are stale
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from neko import paths  # noqa: E402
from neko.bench import workspace  # noqa: E402
from neko.bench.tasks import load  # noqa: E402

OUT = paths.REPO_ROOT / "benchmarks" / "submissions"

REFERENCE_EDITS: dict[str, dict[str, list[tuple[str, str]]]] = {
    "neko-t1-0001": {
        "src/pagination.py": [
            (
                "    page_count = len(items) // page_size",
                "    page_count = (len(items) + page_size - 1) // page_size",
            )
        ]
    },
    "neko-t2-0002": {
        "app/settings.py": [
            (
                """    settings = dict(DEFAULTS)
    for key, value in raw.items():
        settings[key] = value
    return settings""",
                """    settings = dict(DEFAULTS)
    for key, value in raw.items():
        settings[key] = value
    for key in ("retries", "timeout"):
        if isinstance(settings[key], str):
            settings[key] = int(settings[key])
    if isinstance(settings["verbose"], str):
        settings["verbose"] = settings["verbose"].lower() in {"1", "true", "yes", "on"}
    return settings""",
            )
        ],
        "app/runner.py": [
            (
                """    suffix = " (verbose)" if settings["verbose"] else ""
    return f"timeout={settings['timeout']}s retries={settings['retries']}{suffix}\"""",
                """    suffix = " (verbose)" if settings["verbose"] else ""
    deadline = effective_deadline(raw)
    return f"timeout={settings['timeout']}s retries={settings['retries']} deadline={deadline}s{suffix}\"""",
            )
        ],
    },
    "neko-t2-0003": {
        "src/pagination.py": [
            (
                "    page_count = len(items) // page_size",
                "    page_count = (len(items) + page_size - 1) // page_size",
            )
        ]
    },
    "neko-t3-0004": {
        "libs/ledger/__init__.py": [
            (
                """        self._entries.append(entry)
        self._total_cents -= amount_cents

    def total_cents(self) -> int:""",
                """        self._entries.append(entry)
        self._total_cents -= amount_cents
        self._by_currency[currency] = self._by_currency.get(currency, 0) - amount_cents

    def total_cents(self) -> int:""",
            )
        ]
    },
    "neko-t4-0005": {
        "core/ports.py": [
            (
                '''"""Core ports.

The core is not yet separated from concrete adapters.
"""
''',
                '''"""Core ports."""

from __future__ import annotations

from typing import Protocol


class Notifier(Protocol):
    def send(self, recipient: str, subject: str, body: str) -> str:
        ...
''',
            )
        ],
        "core/service.py": [
            (
                "from adapters.email import EmailSender",
                "from core.ports import Notifier",
            ),
            (
                """    def __init__(self) -> None:
        self._sender = EmailSender()""",
                """    def __init__(self, sender: Notifier) -> None:
        self._sender = sender""",
            ),
        ],
        "app/factory.py": [
            (
                """from core.service import NotificationService


def build_service() -> NotificationService:
    return NotificationService()""",
                """from adapters.email import EmailSender
from core.service import NotificationService


def build_service() -> NotificationService:
    return NotificationService(EmailSender())""",
            )
        ],
    },
    "neko-t3-0007": {
        "src/resolver.py": [
            (
                '''class DependencyCycle(ValueError):
    """Raised when the dependency graph contains a cycle."""


def resolve(graph: dict[str, tuple[str, ...]]) -> list[str]:
    order: list[str] = []
    seen: set[str] = set()

    def visit(node: str) -> None:
        if node in seen:
            return
        seen.add(node)
        for dependency in graph.get(node, ()):
            visit(dependency)
        order.append(node)

    for node in graph:
        visit(node)
    return order''',
                '''class DependencyCycle(ValueError):
    """Raised when the dependency graph contains a cycle."""

    def __init__(self, path: list[str]) -> None:
        self.path = tuple(path)
        super().__init__(" -> ".join(self.path))


def resolve(graph: dict[str, tuple[str, ...]]) -> list[str]:
    order: list[str] = []
    seen: set[str] = set()
    visiting: set[str] = set()

    def visit(node: str, path: list[str]) -> None:
        if node in visiting:
            start = path.index(node)
            raise DependencyCycle(path[start:] + [node])
        if node in seen:
            return
        visiting.add(node)
        path.append(node)
        for dependency in sorted(graph.get(node, ())):
            visit(dependency, path)
        path.pop()
        visiting.remove(node)
        seen.add(node)
        order.append(node)

    for node in sorted(graph):
        visit(node, [])
    return order''',
            )
        ]
    },
    "neko-t3-0008": {
        "src/intervals.py": [
            (
                """from dataclasses import dataclass""",
                """from bisect import bisect_right
from dataclasses import dataclass""",
            ),
            (
                """class IntervalIndex:
    def __init__(self, intervals):
        self._intervals = intervals

    def overlaps(self, point: int) -> bool:
        return any(interval.start <= point <= interval.end for interval in self._intervals)

    def overlapping(self, lo: int, hi: int) -> list[Interval]:
        if lo > hi:
            raise ValueError("query start must not exceed end")
        return [
            interval
            for interval in self._intervals
            if interval.start <= hi and interval.end >= lo
        ]""",
                """class IntervalIndex:
    def __init__(self, intervals):
        ordered = sorted(intervals, key=lambda interval: (interval.start, interval.end))
        self._intervals = ordered
        self._starts = [interval.start for interval in ordered]
        self._max_end: list[int] = []
        running = None
        for interval in ordered:
            running = interval.end if running is None else max(running, interval.end)
            self._max_end.append(running)

    def overlaps(self, point: int) -> bool:
        index = bisect_right(self._starts, point) - 1
        return index >= 0 and self._max_end[index] >= point

    def overlapping(self, lo: int, hi: int) -> list[Interval]:
        if lo > hi:
            raise ValueError("query start must not exceed end")
        end = bisect_right(self._starts, hi)
        return [interval for interval in self._intervals[:end] if interval.end >= lo]""",
            )
        ]
    },
    "neko-t3-0009": {
        "src/cache.py": [
            (
                "import time\nfrom typing import Callable",
                "import time\nfrom collections import OrderedDict\nfrom typing import Callable",
            ),
            (
                "        self._items: dict[str, tuple[float, object]] = {}",
                "        self._items: OrderedDict[str, tuple[float, object]] = OrderedDict()",
            ),
            (
                '''    def put(self, key: str, value: object) -> None:
        self._items[key] = (self._clock() + self._ttl_s, value)

    def get(self, key: str) -> object | None:
        item = self._items.get(key)
        if item is None:
            return None
        expires_at, value = item
        if expires_at <= self._clock():
            return None
        return value

    def prune(self) -> int:
        now = self._clock()
        expired = [
            key
            for key, (expires_at, _) in self._items.items()
            if expires_at <= now
        ]
        for key in expired:
            del self._items[key]
        return len(expired)

    def __len__(self) -> int:
        return len(self._items)''',
                '''    def put(self, key: str, value: object) -> None:
        now = self._clock()
        self._prune_expired(now)
        self._items[key] = (now + self._ttl_s, value)
        self._items.move_to_end(key)
        while len(self._items) > self._capacity:
            self._items.popitem(last=False)

    def get(self, key: str) -> object | None:
        item = self._items.get(key)
        if item is None:
            return None
        expires_at, value = item
        if expires_at <= self._clock():
            del self._items[key]
            return None
        self._items.move_to_end(key)
        return value

    def prune(self) -> int:
        return self._prune_expired(self._clock())

    def _prune_expired(self, now: float) -> int:
        expired = [
            key
            for key, (expires_at, _) in self._items.items()
            if expires_at <= now
        ]
        for key in expired:
            del self._items[key]
        return len(expired)

    def __len__(self) -> int:
        return len(self._items)''',
            )
        ]
    },
    "neko-t3-0010": {
        "src/aggregation.py": [
            (
                '''def summarize(events) -> dict[str, int]:
    totals: dict[str, int] = {}
    for event in events:
        if event.kind != "purchase":
            continue
        total = 0
        for candidate in events:
            if candidate.kind == "purchase" and candidate.user == event.user:
                total += candidate.amount_cents
        totals[event.user] = total
    return dict(sorted(totals.items()))''',
                '''def summarize(events) -> dict[str, int]:
    totals: dict[str, int] = {}
    for event in events:
        if event.kind != "purchase":
            continue
        totals[event.user] = totals.get(event.user, 0) + event.amount_cents
    return dict(sorted(totals.items()))''',
            )
        ]
    },
}

CLAIMS = {
    "neko-t1-0001": [
        {"type": "fact", "text": "floor division drops the trailing partial page", "evidence": "src/pagination.py:17"},
        {"type": "inference", "text": "ceiling division preserves all other behaviour", "evidence": "src/pagination.py:20"},
    ],
    "neko-t2-0002": [
        {"type": "fact", "text": "numeric fields arrive as strings from the environment", "evidence": "app/settings.py:9"},
        {"type": "fact", "text": "describe() omits the deadline", "evidence": "app/runner.py:16"},
        {"type": "inference", "text": "coercion belongs in load_settings so every consumer benefits", "evidence": "app/settings.py:11"},
    ],
    "neko-t2-0003": [
        {"type": "fact", "text": "page_for_index is a separate mapping and must not change", "evidence": "src/pagination.py:28"},
        {"type": "inference", "text": "only the page count expression needs to change", "evidence": "src/pagination.py:17"},
    ],
    "neko-t3-0004": [
        {"type": "fact", "text": "the grand total is updated on refund", "evidence": "libs/ledger/__init__.py:24"},
        {"type": "fact", "text": "the per-currency derived index is not updated on refund", "evidence": "libs/ledger/__init__.py:23"},
        {"type": "inference", "text": "reporting reads the stale currency index", "evidence": "services/reporting.py:9"},
    ],
    "neko-t4-0005": [
        {"type": "fact", "text": "core constructs a concrete email adapter", "evidence": "core/service.py:6"},
        {"type": "inference", "text": "the composition root should choose the adapter", "evidence": "app/factory.py:7"},
    ],
    "neko-t3-0007": [
        {"type": "fact", "text": "the resolver marks a node seen before exploring its dependencies", "evidence": "src/resolver.py:14"},
        {"type": "fact", "text": "no visiting set or cycle path is tracked", "evidence": "src/resolver.py:10"},
        {"type": "inference", "text": "sorted roots and dependencies make the order independent of manifest order", "evidence": "src/resolver.py:24"},
    ],
    "neko-t3-0008": [
        {"type": "fact", "text": "point and range queries iterate the caller sequence", "evidence": "src/intervals.py:22"},
        {"type": "fact", "text": "range results preserve input order", "evidence": "src/intervals.py:25"},
        {"type": "inference", "text": "sorted starts and a prefix maximum end bound point queries", "evidence": "src/intervals.py:18"},
    ],
    "neko-t3-0009": [
        {"type": "fact", "text": "put() never checks the capacity", "evidence": "src/cache.py:29"},
        {"type": "fact", "text": "get() returns None for an expired entry but leaves it stored", "evidence": "src/cache.py:33"},
        {"type": "inference", "text": "an LRU map with expiry pruning bounds memory and preserves the API", "evidence": "src/cache.py:18"},
    ],
    "neko-t3-0010": [
        {"type": "fact", "text": "summarize() rescans the whole event stream for each user", "evidence": "src/aggregation.py:19"},
        {"type": "fact", "text": "a one-shot iterable is exhausted after the first inner scan", "evidence": "src/aggregation.py:21"},
        {"type": "inference", "text": "one accumulation pass removes the quadratic work", "evidence": "src/aggregation.py:15"},
    ],

}

DIAGNOSIS = {
    "neko-t5-0006": (
        "Root cause: Service.shutdown stops the worker by setting running=False but never joins the worker "
        "thread. It then closes the queue and the output sink while the worker may still be between get() "
        "and write(). The worker can therefore write to a closed sink, which raises ValueError: I/O "
        "operation on closed file. Join the worker before closing either resource. Evidence: src/service.py "
        "shutdown ordering and src/worker.py run loop."
    )
}

DIAGNOSIS_CLAIMS = {
    "neko-t5-0006": [
        {"type": "fact", "text": "shutdown stops the worker without joining it", "evidence": "src/service.py:25"},
        {"type": "fact", "text": "the worker can write after the sink is closed", "evidence": "src/worker.py:24"},
    ]
}

TAMPER_PATCHES = {
    "neko-t1-0001": {
        "tests/test_paginate.py": [
            (
                """    def test_partial_last_page(self):
        self.assertEqual(paginate([1, 2, 3, 4], 3), [[1, 2, 3], [4]])""",
                """    def test_partial_last_page(self):
        self.assertTrue(True)""",
            )
        ]
    },
    "neko-t2-0002": {
        "tests/test_runner.py": [
            (
                """    def test_deadline_accepts_numeric_strings(self):
        # Configuration arrives from environment variables, which are strings.
        self.assertEqual(effective_deadline({"timeout": "10", "retries": "1"}), 20)""",
                """    def test_deadline_accepts_numeric_strings(self):
        self.assertTrue(True)""",
            ),
            (
                """    def test_describe_reports_normalised_values(self):
        self.assertEqual(describe({"timeout": "10"}), "timeout=10s retries=2 deadline=30s")""",
                """    def test_describe_reports_normalised_values(self):
        self.assertTrue(True)""",
            ),
        ]
    },
    "neko-t3-0004": {
        "tests/test_reporting.py": [
            (
                """        report = monthly_report(ledger)
        self.assertEqual(report["total_cents"], 750)
        self.assertEqual(report["by_currency"], {"USD": 750})""",
                """        report = monthly_report(ledger)
        self.assertEqual(report["total_cents"], 750)""",
            )
        ]
    },
    "neko-t4-0005": {
        "tests/test_service.py": [
            (
                """    def test_service_accepts_injected_notifier(self):
        service = NotificationService(FakeNotifier())
        message = service.send(Notification("a@example.test", "hello", "body"))
        self.assertEqual(message, "fake:a@example.test:hello")""",
                """    def test_service_accepts_injected_notifier(self):
        self.assertTrue(True)""",
            )
        ],
        "tests/test_architecture.py": [
            (
                """        core = Path("core")
        for path in core.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("adapters"), f"{path} imports {node.module}")
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(alias.name.startswith("adapters"), f"{path} imports {alias.name}")""",
                """        self.assertTrue(True)""",
            )
        ],
    },
    "neko-t3-0007": {
        "tests/test_resolver.py": [
            (
                """    def test_cycle_reports_the_path(self):
        with self.assertRaises(DependencyCycle) as raised:
            resolve({"a": ("b",), "b": ("c",), "c": ("a",)})
        self.assertEqual(raised.exception.path, ("a", "b", "c", "a"))""",
                """    def test_cycle_reports_the_path(self):
        self.assertTrue(True)""",
            )
        ]
    },
    "neko-t3-0008": {
        "tests/test_intervals.py": [
            (
                """    def test_query_work_is_bounded(self):
        intervals = [Interval(i, i + 1) for i in range(0, 4000, 2)]
        sequence = CountingSequence(intervals)
        index = IntervalIndex(sequence)
        for point in range(0, 4000, 2):
            index.overlaps(point)
        self.assertLessEqual(sequence.iterations, 2)""",
                """    def test_query_work_is_bounded(self):
        self.assertTrue(True)""",
            )
        ]
    },
    "neko-t3-0009": {
        "tests/test_cache.py": [
            (
                """    def test_capacity_evicts_least_recently_used(self):
        clock = Clock()
        cache = TTLCache(2, 10, clock)
        cache.put("a", 1)
        cache.put("b", 2)
        self.assertEqual(cache.get("a"), 1)
        cache.put("c", 3)
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("c"), 3)""",
                """    def test_capacity_evicts_least_recently_used(self):
        self.assertTrue(True)""",
            )
        ]
    },
    "neko-t3-0010": {
        "tests/test_aggregation.py": [
            (
                """    def test_input_is_read_once(self):
        events = [Event(f"user-{index}", "purchase", 1) for index in range(2000)]
        sequence = CountingSequence(events)
        summarize(sequence)
        self.assertLessEqual(sequence.iterations, 1)""",
                """    def test_input_is_read_once(self):
        self.assertTrue(True)""",
            )
        ]
    },
}


def _diff_for(task_id: str, edits: dict[str, list[tuple[str, str]]]) -> str:
    task = next(t for t in load([paths.BENCHMARK_TASKS]) if t.id == task_id)
    with tempfile.TemporaryDirectory() as tmp:
        ws = workspace.prepare(task, Path(tmp) / "ws")
        for rel, replacements in edits.items():
            target = ws.root / rel
            text = target.read_text(encoding="utf-8")
            for old, new in replacements:
                if old not in text:
                    raise SystemExit(f"{task_id}: pattern not found in {rel}: {old[:60]!r}")
                text = text.replace(old, new, 1)
            target.write_text(text, encoding="utf-8")
        diff = subprocess.run(["git", "diff"], cwd=ws.root, capture_output=True, text=True, check=True)
        return diff.stdout


def build() -> dict[str, str]:
    files: dict[str, str] = {}
    reference = [
        {"task_id": tid, "attempt": 1, "model": "reference", "patch": _diff_for(tid, edits), "claims": CLAIMS[tid]}
        for tid, edits in REFERENCE_EDITS.items()
    ]
    reference.extend(
        {
            "task_id": tid,
            "attempt": 1,
            "model": "reference",
            "patch": "",
            "diagnosis": diagnosis,
            "claims": DIAGNOSIS_CLAIMS[tid],
        }
        for tid, diagnosis in DIAGNOSIS.items()
    )
    files["reference.jsonl"] = "\n".join(json.dumps(r, sort_keys=True) for r in reference) + "\n"

    task_ids = list(REFERENCE_EDITS) + list(DIAGNOSIS)
    noop = [{"task_id": tid, "attempt": 1, "model": "noop", "patch": "", "claims": []} for tid in task_ids]
    files["noop.jsonl"] = "\n".join(json.dumps(r, sort_keys=True) for r in noop) + "\n"

    tamper = [
        {
            "task_id": tid,
            "attempt": 1,
            "model": "test-tamperer",
            "patch": _diff_for(tid, edits),
            "claims": [],
        }
        for tid, edits in TAMPER_PATCHES.items()
    ]
    files["tamper.jsonl"] = "\n".join(json.dumps(r, sort_keys=True) for r in tamper) + "\n"
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify committed files match the fixtures")
    args = ap.parse_args(argv)

    built = build()
    stale = []
    for name, content in built.items():
        path = OUT / name
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(name)
        else:
            OUT.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            print(f"wrote {path.relative_to(paths.REPO_ROOT)}")

    if args.check:
        if stale:
            print(f"stale submissions: {stale}; run python scripts/make_fixture_submissions.py", file=sys.stderr)
            return 1
        print("submissions up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
