"""Verification steps: setup, acceptance, hidden, regression."""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field
from pathlib import Path

from neko.bench.tasks import Task
from neko.bench.workspace import Workspace
from neko.sandbox import Sandbox


class CommandError(ValueError):
    """A task command cannot be executed without a shell."""


@dataclass
class Step:
    label: str
    argv: list[str]
    ok: bool
    returncode: int
    duration_s: float
    timed_out: bool
    stdout: str = ""
    stderr: str = ""

    def to_dict(self, include_output: bool = False) -> dict:
        data = {
            "label": self.label,
            "argv": self.argv,
            "ok": self.ok,
            "returncode": self.returncode,
            "duration_s": round(self.duration_s, 3),
            "timed_out": self.timed_out,
        }
        if include_output:
            data["stdout"] = self.stdout
            data["stderr"] = self.stderr
        return data


@dataclass
class StepGroup:
    name: str
    steps: list[Step] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(s.ok for s in self.steps) if self.steps else True

    @property
    def ran(self) -> bool:
        return bool(self.steps)

    @property
    def failed(self) -> list[Step]:
        return [s for s in self.steps if not s.ok]

    def to_dict(self, include_output: bool = False) -> dict:
        return {
            "name": self.name,
            "ok": self.ok,
            "ran": self.ran,
            "steps": [s.to_dict(include_output) for s in self.steps],
        }


def split_command(command: str) -> list[str]:
    """Turn a task command string into argv. Pipes and redirection are rejected."""
    if any(tok in command for tok in ("|", ">", "<", "&&", ";", "`", "$(")):
        raise CommandError(
            f"command uses shell syntax, which is not supported: {command!r}. "
            "Use a single argv command (wrap logic in a script inside the repository)."
        )
    argv = shlex.split(command)
    if not argv:
        raise CommandError("empty command")
    return argv


def run_group(
    sandbox: Sandbox,
    ws: Workspace,
    commands: list[str],
    *,
    name: str,
    timeout_s: float,
    env_extra: dict | None = None,
) -> StepGroup:
    group = StepGroup(name)
    for command in commands:
        argv = split_command(command)
        result = sandbox.run(argv, workdir=ws.root, timeout_s=timeout_s, env_extra=env_extra)
        group.steps.append(
            Step(
                label=command,
                argv=argv,
                ok=result.ok,
                returncode=result.returncode,
                duration_s=result.duration_s,
                timed_out=result.timed_out,
                stdout=result.stdout,
                stderr=result.stderr,
            )
        )
        if result.timed_out:
            break
    return group


def hidden_group(task: Task, sandbox: Sandbox, ws: Workspace, injected: list[str], timeout_s: float) -> StepGroup:
    """Run hidden tests.

    A task may declare ``acceptance.hidden_command`` with a ``{path}`` placeholder;
    otherwise Python unittest discovery is used, which keeps fixtures hermetic.
    """
    group = StepGroup("hidden")
    template = task.acceptance.get("hidden_command")
    for rel in injected:
        if template:
            command = template.format(path=rel)
            argv = split_command(command)
        else:
            parent = str(Path(rel).parent) or "."
            argv = ["python3", "-m", "unittest", "discover", "-s", parent, "-p", Path(rel).name]
            command = " ".join(argv)
        result = sandbox.run(argv, workdir=ws.root, timeout_s=timeout_s)
        group.steps.append(
            Step(
                label=command,
                argv=argv,
                ok=result.ok,
                returncode=result.returncode,
                duration_s=result.duration_s,
                timed_out=result.timed_out,
                stdout=result.stdout,
                stderr=result.stderr,
            )
        )
        if result.timed_out:
            break
    return group
