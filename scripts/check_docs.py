#!/usr/bin/env python3
"""Validate documentation links, anchors, and chapter discoverability.

Checks:
  1. every relative link resolves to a file,
  2. every ``#anchor`` matches a heading in the target file,
  3. every chapter in ``public-docs/`` is listed in ``README.md``.

    python scripts/check_docs.py            # repo root
    python scripts/check_docs.py --root DIR
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

LINK = re.compile(r"\]\(([^)\s]+)\)")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)


def slug(text: str) -> str:
    text = re.sub(r"[`*_]", "", text.strip().lower())
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s+", "-", text).strip("-")


def anchors(path: Path) -> set[str]:
    return {slug(m.group(2)) for m in HEADING.finditer(path.read_text(encoding="utf-8"))}


def check(root: Path) -> list[str]:
    problems: list[str] = []
    markdown = sorted(p for p in root.rglob("*.md") if ".git" not in p.parts and ".openhands" not in p.parts)
    cache: dict[Path, set[str]] = {}

    for doc in markdown:
        text = doc.read_text(encoding="utf-8")
        for target in LINK.findall(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path_part, _, fragment = target.partition("#")
            dest = (doc.parent / path_part).resolve() if path_part else doc.resolve()
            if not dest.exists():
                problems.append(f"{doc.relative_to(root)}: missing link target {target}")
                continue
            if fragment and dest.suffix == ".md":
                known = cache.setdefault(dest, anchors(dest))
                if fragment.lower() not in known:
                    problems.append(f"{doc.relative_to(root)}: missing anchor #{fragment} in {dest.name}")

    readme = root / "README.md"
    if readme.is_file():
        readme_text = readme.read_text(encoding="utf-8")
        for chapter in sorted((root / "public-docs").glob("*.md")):
            if chapter.name not in readme_text:
                problems.append(f"README.md: chapter not listed: public-docs/{chapter.name}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args(argv)
    problems = check(args.root)
    for problem in problems:
        print(f"ERROR {problem}")
    print(f"{'FAIL' if problems else 'OK'}: {len(problems)} documentation problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
