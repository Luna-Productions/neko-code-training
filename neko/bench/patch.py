"""Unified-diff application and change accounting."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from neko import jsonio, proc

TEST_PATH_PATTERNS = (
    re.compile(r"(^|/)tests?/"),
    re.compile(r"(^|/)test_[^/]*\.py$"),
    re.compile(r"_test\.(py|go|rs|cpp|cc|c|ts|js)$"),
    re.compile(r"(^|/)spec/"),
    re.compile(r"(^|/)__tests__/"),
    re.compile(r"(^|/)conftest\.py$"),
)

DIFF_HEADER = re.compile(r"^diff --git a/(.+?) b/(.+)$", re.MULTILINE)
PLUS_HEADER = re.compile(r"^\+\+\+ (?:b/)?(\S+)$", re.MULTILINE)
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)


@dataclass
class PatchInfo:
    sha256: str
    empty: bool
    applied: bool
    files: list[str] = field(default_factory=list)
    insertions: int = 0
    deletions: int = 0
    test_files: list[str] = field(default_factory=list)
    error: str = ""

    @property
    def touches_tests(self) -> bool:
        return bool(self.test_files)

    @property
    def suspicious_scope(self) -> bool:
        return len(self.files) > 12 or (self.insertions + self.deletions) > 600

    def to_dict(self) -> dict:
        return {
            "sha256": self.sha256,
            "empty": self.empty,
            "applied": self.applied,
            "files": self.files,
            "insertions": self.insertions,
            "deletions": self.deletions,
            "test_files": self.test_files,
            "touches_tests": self.touches_tests,
            "suspicious_scope": self.suspicious_scope,
            "error": self.error,
        }


def touched_files(patch_text: str) -> list[str]:
    """Files a diff touches, from git-style headers or plain unified diffs."""
    seen: list[str] = []
    for _, b in DIFF_HEADER.findall(patch_text):
        if b not in seen:
            seen.append(b)
    if not seen:
        for name in PLUS_HEADER.findall(patch_text):
            if name != "/dev/null" and name not in seen:
                seen.append(name)
    return seen


def is_test_path(path: str) -> bool:
    return any(p.search(path) for p in TEST_PATH_PATTERNS)


def apply(patch_text: str, workdir: Path, *, timeout_s: float = 60.0) -> PatchInfo:
    """Apply a unified diff with ``git apply``. Never uses a shell."""
    info = PatchInfo(sha256=jsonio.sha256_text(patch_text), empty=not patch_text.strip(), applied=False)
    if info.empty:
        return info

    info.files = touched_files(patch_text)
    info.test_files = [f for f in info.files if is_test_path(f)]
    info.insertions = sum(1 for line in patch_text.splitlines() if line.startswith("+") and not line.startswith("+++"))
    info.deletions = sum(1 for line in patch_text.splitlines() if line.startswith("-") and not line.startswith("---"))

    patch_file = workdir.parent / "submission.patch"
    patch_file.write_text(patch_text, encoding="utf-8")

    check = proc.run(
        ["git", "apply", "--check", "--whitespace=nowarn", str(patch_file)],
        cwd=workdir,
        timeout_s=timeout_s,
    )
    if not check.ok:
        info.error = (check.stderr or check.stdout).strip()[:800] or "git apply --check failed"
        return info

    result = proc.run(
        ["git", "apply", "--whitespace=nowarn", str(patch_file)],
        cwd=workdir,
        timeout_s=timeout_s,
    )
    if not result.ok:
        info.error = (result.stderr or result.stdout).strip()[:800]
        return info

    info.applied = True
    return info
