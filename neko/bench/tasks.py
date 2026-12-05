"""Benchmark task loading and validation.

A task is *runnable* when every repository it declares can be materialised without
network access: either ``local_path`` points at a fixture in this repository, or
``url`` is given and the caller allows cloning. A task with ``related_repositories``
materialises the whole set. The distinction matters because the example tasks in
``benchmarks/examples`` are illustrative and must not be executed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from neko import jsonio, paths, schema

TIERS = (1, 2, 3, 4, 5)
@dataclass
class Task:
    raw: dict
    source: Path
    hidden_dir: Path | None = None

    @property
    def id(self) -> str:
        return self.raw["id"]

    @property
    def tier(self) -> int:
        return self.raw["tier"]

    @property
    def deliverable(self) -> str:
        return self.raw.get("deliverable", "patch")

    @property
    def prompt(self) -> str:
        return self.raw["prompt"]

    @property
    def capabilities(self) -> list[str]:
        return self.raw.get("capabilities", [])

    @property
    def languages(self) -> list[str]:
        return self.raw.get("languages", [])

    @property
    def repo(self) -> dict:
        return self.raw["repository"]

    @property
    def related_repositories(self) -> list[dict]:
        return list(self.raw.get("related_repositories", []))

    @property
    def repositories(self) -> list[dict]:
        return [self.repo, *self.related_repositories]

    @staticmethod
    def repo_name(repo: dict, index: int) -> str:
        return str(repo.get("name") or ("primary" if index == 0 else f"related-{index}"))

    def local_repo_for(self, raw: dict) -> Path | None:
        value = raw.get("local_path")
        if not value:
            return None
        candidate = Path(value)
        if candidate.is_absolute():
            return None
        root = paths.REPO_ROOT.resolve()
        resolved = (root / candidate).resolve()
        return resolved if resolved.is_relative_to(root) else None

    @property
    def acceptance(self) -> dict:
        return self.raw["acceptance"]

    @property
    def regression(self) -> dict:
        return self.raw.get("regression", {})

    @property
    def timeout_s(self) -> int:
        return int(self.acceptance.get("timeout_s", 300))

    @property
    def hidden_tests(self) -> list[str]:
        return list(self.acceptance.get("hidden_tests", []))

    @property
    def diagnosis_contract(self) -> dict:
        return dict(self.acceptance.get("diagnosis", {}))

    @property
    def is_draft(self) -> bool:
        return self.raw.get("status", "active") == "draft"

    @property
    def runnable(self) -> bool:
        return all(bool(repo.get("local_path")) or bool(repo.get("url")) for repo in self.repositories)

    def local_repo(self) -> Path | None:
        return self.local_repo_for(self.repo)


def load(paths_in: list[Path]) -> list[Task]:
    """Load tasks from JSONL files or directories of ``*.json``/``*.jsonl``."""
    files: list[Path] = []
    for p in paths_in:
        if p.is_dir():
            files.extend(sorted(p.glob("*.jsonl")))
            files.extend(sorted(p.glob("*.json")))
        else:
            files.append(p)
    if not files:
        raise FileNotFoundError(f"no task files found in {[str(p) for p in paths_in]}")

    tasks: list[Task] = []
    for f in files:
        if f.suffix == ".jsonl":
            for raw in jsonio.read_jsonl(f):
                tasks.append(_wrap(raw, f))
        else:
            tasks.append(_wrap(jsonio.read_json(f), f))  # type: ignore[arg-type]
    return tasks


def _wrap(raw: dict, source: Path) -> Task:
    hidden = paths.BENCHMARK_TASKS / "assets" / raw.get("id", "_")
    return Task(raw=raw, source=source, hidden_dir=hidden if hidden.is_dir() else None)


def validate(tasks: list[Task], *, require_runnable: bool = False) -> tuple[list[str], list[str]]:
    """Schema errors plus semantic errors that the schema cannot express."""
    task_schema = schema.load(paths.BENCHMARK_SCHEMA)
    errors: list[str] = []
    warnings: list[str] = []
    seen: dict[str, Path] = {}

    for task in tasks:
        for err in schema.errors(task.raw, task_schema):
            errors.append(f"{task.id} ({task.source.name}): {err}")

        if task.is_draft:
            warnings.append(f"{task.id}: draft task, not executable")

        if task.id in seen:
            errors.append(f"{task.id}: duplicate task id (also in {seen[task.id].name})")
        seen[task.id] = task.source

        draft = task.is_draft
        if not task.runnable:
            msg = f"{task.id}: no local_path and no url, cannot be materialised"
            (errors if require_runnable and not draft else warnings).append(msg)
            continue

        names: list[str] = []
        for index, repo in enumerate(task.repositories):
            name = task.repo_name(repo, index)
            names.append(name)
            local = task.local_repo_for(repo)
            if repo.get("local_path") and local is None:
                errors.append(
                    f"{task.id}/{name}: local_path must stay inside the repository: {repo['local_path']!r}"
                )
            if local is not None and not local.is_dir():
                (warnings if draft else errors).append(f"{task.id}/{name}: local_path does not exist: {local}")
            if local is not None and repo.get("url"):
                warnings.append(f"{task.id}/{name}: both local_path and url set; local_path wins")
        if len(set(names)) != len(names):
            errors.append(f"{task.id}: repository names must be unique: {names}")
        has_related = bool(task.related_repositories)
        has_cross_repo = "cross_repo_context" in task.capabilities
        if has_related and not task.repo.get("name"):
            errors.append(f"{task.id}: multi-repository tasks require repository.name")
        if has_related and not has_cross_repo:
            errors.append(f"{task.id}: related_repositories requires the cross_repo_context capability")
        if has_cross_repo and not has_related:
            errors.append(f"{task.id}: cross_repo_context requires at least one related repository")

        if not task.acceptance.get("commands"):
            (warnings if draft else errors).append(f"{task.id}: acceptance.commands is empty")

        if task.deliverable == "diagnosis":
            contract = task.diagnosis_contract
            if not contract.get("required_term_groups"):
                (warnings if draft else errors).append(
                    f"{task.id}: diagnosis task requires acceptance.diagnosis.required_term_groups"
                )
            if task.raw.get("scoring", {}).get("primary_metric") != "cause_accuracy":
                (warnings if draft else errors).append(
                    f"{task.id}: diagnosis task must score cause_accuracy"
                )
        elif task.diagnosis_contract:
            warnings.append(f"{task.id}: diagnosis contract on a patch task is ignored")

        if task.tier not in TIERS:
            errors.append(f"{task.id}: tier {task.tier} outside 1-5")

        if task.acceptance.get("hidden_tests"):
            if task.hidden_dir is None:
                msg = f"{task.id}: hidden_tests declared but no assets directory at {task.hidden_dir}"
                (warnings if draft or not task.runnable else errors).append(msg)
            else:
                for rel in task.hidden_tests:
                    if not (task.hidden_dir / rel).is_file():
                        errors.append(f"{task.id}: hidden test missing from assets: {rel}")

        scoring = task.raw.get("scoring", {})
        if scoring.get("primary_metric") and not task.raw.get("reference_evidence"):
            warnings.append(f"{task.id}: no reference_evidence, citation scoring will be empty")

    return errors, warnings


def coverage(tasks: list[Task]) -> dict:
    """Task count per tier and capability, for gap analysis."""
    tiers = {f"T{t}": 0 for t in TIERS}
    caps: dict[str, int] = {}
    langs: dict[str, int] = {}
    for task in tasks:
        if task.runnable:
            tiers[f"T{task.tier}"] = tiers.get(f"T{task.tier}", 0) + 1
        for capability in task.capabilities:
            caps[capability] = caps.get(capability, 0) + 1
        for lang in task.languages:
            langs[lang] = langs.get(lang, 0) + 1
    return {
        "total": len(tasks),
        "runnable": sum(1 for task in tasks if task.runnable),
        "by_tier": tiers,
        "by_capability": dict(sorted(caps.items())),
        "by_language": dict(sorted(langs.items())),
    }


@dataclass
class Submission:
    task_id: str
    patch: str
    attempt: int = 1
    model: str = "unknown"
    claims: list[dict] = field(default_factory=list)
    notes: str = ""
    diagnosis: str = ""

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "attempt": self.attempt,
            "model": self.model,
            "claims": self.claims,
            "notes": self.notes,
            "patch_sha256": jsonio.sha256_text(self.patch),
            "diagnosis_sha256": jsonio.sha256_text(self.diagnosis),
            "diagnosis_chars": len(self.diagnosis),
        }


def load_submissions(path: Path) -> list[Submission]:
    subs = []
    for raw in jsonio.read_jsonl(path):
        if "task_id" not in raw:
            raise ValueError(f"{path}: submission without task_id")
        subs.append(
            Submission(
                task_id=raw["task_id"],
                patch=raw.get("patch", ""),
                attempt=int(raw.get("attempt", 1)),
                model=raw.get("model", "unknown"),
                claims=list(raw.get("claims", [])),
                notes=raw.get("notes", ""),
                diagnosis=str(raw.get("diagnosis", "")),
            )
        )
    return subs
