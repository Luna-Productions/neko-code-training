#!/usr/bin/env python3
"""Fail when restricted internal material or credentials reappear in the public tree."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", ".openhands", "__pycache__", ".venv", "node_modules"}
MAX_BYTES = 2_000_000

RULES = [
    ("internal evaluation identifier", re.compile(r"\bCE(?:[1-9]|1[0-9]|2[0-3])\b")),
    ("integration scenario identifier", re.compile(r"\bIS-" + "[A-F]" + r"\b")),
    ("internal capability label", re.compile(r"\bF(?:10|[1-9])\b")),
    ("internal capability label", re.compile(r"\bC[1-4]\b")),
    ("teacher identity", re.compile("DeepSeek" + r"\s+4\.1\s+Flash")),
    ("teacher identity", re.compile("DeepSeek" + r"-V4\.1-Flash")),
    ("teacher policy implementation", re.compile("ALLOWED_TEACHER_" + "PROVIDER|PROHIBITED_TEACHER_" + "PROVIDERS")),
    ("private repository path", re.compile(r"luna-1/(?:docs|training|config|tokenizer|artifacts|manifests|checksums|releases)\b")),
    ("OpenAI API integration", re.compile(r"(?:from\s+openai\s+import|import\s+openai|api\.openai\.com)")),
    ("credential-like token", re.compile(r"(?<![A-Za-z0-9])(?:ghp_|github_pat_|sk-)[A-Za-z0-9_\-]{20,}")),
    ("credential-like token", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----")),
]

PATH_RULES = [
    ("model weight or checkpoint payload", re.compile(r"\.(?:safetensors|ckpt|pt|pth|gguf|onnx|h5|pkl|bin)$", re.IGNORECASE)),
    (
        "tokenizer payload",
        re.compile(
            r"(?:^|/)(?:tokenizer(?:\.json|\.model)?|vocab\.json|merges\.txt|"
            r"special_tokens_map\.json|tokenizer_config\.json)$",
            re.IGNORECASE,
        ),
    ),
]


def iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def iter_text_files(root: Path):
    for path in iter_files(root):
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            yield path, path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue


def check(root: Path) -> list[str]:
    findings: list[str] = []
    for path in iter_files(root):
        rel = path.relative_to(root).as_posix()
        for rule, pattern in PATH_RULES:
            if pattern.search(rel):
                findings.append(f"{rel}: {rule}")
    for path, text in iter_text_files(root):
        rel = path.relative_to(root).as_posix()
        for line_no, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in RULES:
                if pattern.search(line):
                    findings.append(f"{rel}:{line_no}: {rule}")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)

    findings = check(args.root.resolve())
    if findings:
        print("restricted material detected:")
        for finding in findings:
            print(f"  {finding}")
        return 1
    print("OK: no restricted material or credential patterns")
    return 0


if __name__ == "__main__":
    sys.exit(main())
