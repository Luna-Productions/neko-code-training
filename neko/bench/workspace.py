"""Materialise a task's repository set into a throwaway workspace."""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from neko import jsonio, proc
from neko.bench.tasks import Task

EXCLUDED = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".venv", "node_modules", "target"}
COMMIT_SHA = re.compile(r"^[0-9a-fA-F]{7,64}$")


class WorkspaceError(RuntimeError):
    """The repository could not be materialised."""


GIT_ENV = {
    "GIT_AUTHOR_NAME": "neko-bench",
    "GIT_AUTHOR_EMAIL": "bench@neko.local",
    "GIT_COMMITTER_NAME": "neko-bench",
    "GIT_COMMITTER_EMAIL": "bench@neko.local",
    "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
    "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
}


@dataclass
class Workspace:
    root: Path
    source: str
    files: int
    base_commit: str
    git_baseline: str = ""

    def changed_files(self) -> list[str]:
        """Paths reported by git as modified/added/deleted relative to the baseline."""
        result = proc.run(["git", "status", "--porcelain"], cwd=self.root, timeout_s=30)
        if not result.ok:
            return []
        names = []
        for line in result.stdout.splitlines():
            if len(line) > 3:
                names.append(line[3:].strip().strip('"'))
        return names

    def snapshot(self) -> dict[str, str]:
        """Hash of every file, used to detect edits to tests or hidden assets."""
        hashes: dict[str, str] = {}
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(self.root)
            if set(rel.parts) & EXCLUDED:
                continue
            hashes[str(rel)] = jsonio.sha256_file(path)
        return hashes


def prepare(task: Task, dest: Path, *, allow_network: bool = False) -> Workspace:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    if task.related_repositories:
        return _prepare_multi(task, dest, allow_network=allow_network)

    local = task.local_repo()
    if local is None and task.repo.get("local_path"):
        raise WorkspaceError(f"{task.id}: local_path escapes the repository: {task.repo['local_path']!r}")
    if local is not None:
        if not local.is_dir():
            raise WorkspaceError(f"{task.id}: local fixture missing: {local}")
        _copy_tree(local, dest)
        ws = Workspace(dest, "local", _count_files(dest), str(task.repo.get("base_commit", "fixture")))
        ws.git_baseline = _init_baseline(dest)
        return ws

    url = task.repo.get("url")
    if not url:
        raise WorkspaceError(f"{task.id}: neither local_path nor url is set")
    if not allow_network:
        raise WorkspaceError(
            f"{task.id}: repository {url} requires network access; pass --allow-network to clone it"
        )
    return _clone(url, str(task.repo.get("base_commit", "")), dest)


def _prepare_multi(task: Task, dest: Path, *, allow_network: bool) -> Workspace:
    names: set[str] = set()
    for index, repo in enumerate(task.repositories):
        name = task.repo_name(repo, index)
        if name in names or name in {"", ".", ".."} or "/" in name or "\\" in name:
            raise WorkspaceError(f"{task.id}: invalid or duplicate repository name: {name!r}")
        names.add(name)
        target = dest / name
        local = task.local_repo_for(repo)
        if repo.get("local_path") and local is None:
            raise WorkspaceError(
                f"{task.id}/{name}: local_path must stay inside the repository: {repo['local_path']!r}"
            )
        if local is not None:
            if not local.is_dir():
                raise WorkspaceError(f"{task.id}/{name}: local fixture missing: {local}")
            _copy_tree(local, target)
            continue
        url = repo.get("url")
        if not url:
            raise WorkspaceError(f"{task.id}/{name}: neither local_path nor url is set")
        if not allow_network:
            raise WorkspaceError(
                f"{task.id}/{name}: repository {url} requires network access; pass --allow-network to clone it"
            )
        _clone_repo(url, str(repo.get("base_commit", "")), target)
    ws = Workspace(dest, "multi-repo", _count_files(dest), "multi")
    ws.git_baseline = _init_baseline(dest)
    return ws


def _copy_tree(src: Path, dest: Path) -> None:
    shutil.copytree(
        src,
        dest,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(*EXCLUDED),
    )


def _count_files(root: Path) -> int:
    return sum(1 for p in root.rglob("*") if p.is_file())


def _clone_repo(url: str, commit: str, dest: Path, *, keep_git: bool = False) -> None:
    if commit and not COMMIT_SHA.fullmatch(commit):
        raise WorkspaceError(f"invalid commit for {url}: {commit!r}")
    clone = proc.run(["git", "clone", "--quiet", "--filter=blob:none", "--", url, str(dest)], timeout_s=300)
    if not clone.ok:
        raise WorkspaceError(f"clone failed for {url}: {clone.stderr.strip()[:300]}")
    if commit:
        checkout = proc.run(["git", "-C", str(dest), "checkout", "--quiet", commit], timeout_s=120)
        if not checkout.ok:
            raise WorkspaceError(f"cannot check out {commit}: {checkout.stderr.strip()[:300]}")
    if not keep_git:
        shutil.rmtree(dest / ".git", ignore_errors=True)


def _clone(url: str, commit: str, dest: Path) -> Workspace:
    _clone_repo(url, commit, dest, keep_git=True)
    ws = Workspace(dest, "git", _count_files(dest), commit)
    ws.git_baseline = _init_baseline(dest, reinit=False)
    return ws


def _init_baseline(root: Path, *, reinit: bool = True) -> str:
    """Create a deterministic baseline commit so patches and integrity checks work."""
    if reinit:
        init = proc.run(["git", "init", "--quiet", "-b", "main"], cwd=root, timeout_s=30, env=GIT_ENV)
        if not init.ok:
            raise WorkspaceError(f"git init failed: {init.stderr.strip()[:200]}")
    add = proc.run(["git", "add", "-A"], cwd=root, timeout_s=60, env=GIT_ENV)
    if not add.ok:
        raise WorkspaceError(f"git add failed: {add.stderr.strip()[:200]}")
    commit = proc.run(
        ["git", "commit", "--quiet", "-m", "baseline", "--allow-empty"],
        cwd=root,
        timeout_s=60,
        env=GIT_ENV,
    )
    if not commit.ok:
        raise WorkspaceError(f"git commit failed: {commit.stderr.strip()[:200]}")
    rev = proc.run(["git", "rev-parse", "HEAD"], cwd=root, timeout_s=30, env=GIT_ENV)
    return rev.stdout.strip()


def inject_hidden(task: Task, ws: Workspace) -> list[str]:
    """Copy hidden test assets into the workspace. Returns the injected paths."""
    if task.hidden_dir is None:
        return []
    injected = []
    hidden_root = task.hidden_dir.resolve()
    workspace_root = ws.root.resolve()
    for rel in task.hidden_tests:
        src = (hidden_root / rel).resolve()
        dst = (workspace_root / rel).resolve()
        if not src.is_relative_to(hidden_root) or not dst.is_relative_to(workspace_root):
            raise WorkspaceError(f"{task.id}: hidden test path escapes the workspace: {rel!r}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        injected.append(rel)
    return injected


def remove_paths(ws: Workspace, rels: list[str]) -> None:
    for rel in rels:
        target = ws.root / rel
        if target.is_file():
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
