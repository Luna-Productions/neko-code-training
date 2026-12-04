"""Checkpoint storage and resumable session state.

Works on any filesystem the platform gives us, including Colab's ephemeral
``/content`` and Kaggle's ``/kaggle/working``. Manifests carry hashes so a
truncated upload is detected instead of silently resumed from.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from neko import jsonio


class StoreError(RuntimeError):
    pass


@dataclass
class Entry:
    name: str
    path: str
    sha256: str
    size_bytes: int
    step: int | None
    created_at: str
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "path": self.path,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "step": self.step,
            "created_at": self.created_at,
            "notes": self.notes,
        }


class CheckpointStore:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.root = self.root.resolve()
        self.manifest_path = self.root / "manifest.json"
        self._manifest = jsonio.read_json(self.manifest_path) if self.manifest_path.is_file() else {"checkpoints": []}
        self._state_path = self.root / "state.json"
        self._state = jsonio.read_json(self._state_path) if self._state_path.is_file() else {"done": []}

    def _checked_name(self, name: str) -> str:
        if (
            not name
            or name in {".", ".."}
            or "/" in name
            or "\\" in name
            or name in {"manifest.json", "state.json"}
        ):
            raise StoreError(f"invalid checkpoint name: {name!r}")
        return name

    def _entry_path(self, entry: Entry) -> Path:
        path = (self.root / entry.path).resolve()
        if not path.is_relative_to(self.root):
            raise StoreError(f"checkpoint path escapes the store: {entry.path!r}")
        return path

    # --- checkpoints ---
    def save(self, source: Path, name: str, *, step: int | None = None, notes: str = "") -> Entry:
        if not source.is_file():
            raise StoreError(f"checkpoint not found: {source}")
        name = self._checked_name(name)
        target = self.root / name
        if target.is_symlink():
            raise StoreError(f"checkpoint target is a symlink: {name!r}")
        if target.exists() and not target.is_file():
            raise StoreError(f"checkpoint target is not a regular file: {name!r}")
        shutil.copy2(source, target)
        entry = Entry(
            name=name,
            path=str(target.relative_to(self.root)),
            sha256=jsonio.sha256_file(target),
            size_bytes=target.stat().st_size,
            step=step,
            created_at=jsonio.utc_now(),
            notes=notes,
        )
        self._manifest["checkpoints"] = [c for c in self._manifest["checkpoints"] if c["name"] != name]
        self._manifest["checkpoints"].append(entry.to_dict())
        jsonio.write_json(self.manifest_path, self._manifest)
        return entry

    def list(self) -> list[Entry]:
        return [Entry(**c) for c in self._manifest["checkpoints"]]

    def verify(self, name: str) -> tuple[bool, str]:
        for entry in self.list():
            if entry.name == name:
                try:
                    path = self._entry_path(entry)
                except StoreError as exc:
                    return False, str(exc)
                if not path.is_file():
                    return False, "file missing"
                actual = jsonio.sha256_file(path)
                if actual != entry.sha256:
                    return False, f"hash mismatch: manifest {entry.sha256[:12]} != file {actual[:12]}"
                return True, "ok"
        return False, "not in manifest"

    def prune(self, keep: int) -> list[str]:
        entries = sorted(self.list(), key=lambda e: (e.step is None, e.step or 0, e.created_at))
        removed = []
        for entry in entries[:-keep] if keep > 0 else entries:
            self._entry_path(entry).unlink(missing_ok=True)
            removed.append(entry.name)
        if removed:
            self._manifest["checkpoints"] = [c for c in self._manifest["checkpoints"] if c["name"] not in removed]
            jsonio.write_json(self.manifest_path, self._manifest)
        return removed

    # --- resumable state ---
    def mark_done(self, task_id: str, attempt: int = 1) -> None:
        key = f"{task_id}#{attempt}"
        if key not in self._state["done"]:
            self._state["done"].append(key)
            jsonio.write_json(self._state_path, self._state)

    def is_done(self, task_id: str, attempt: int = 1) -> bool:
        return f"{task_id}#{attempt}" in self._state["done"]

    def done(self) -> list[str]:
        return list(self._state["done"])

    def reset(self) -> None:
        self._state = {"done": []}
        jsonio.write_json(self._state_path, self._state)
