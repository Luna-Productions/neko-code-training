"""Execution isolation for benchmark and pipeline commands.

Three backends are supported. The choice is made from what is actually
installed and usable, never assumed:

===========  ============================================================  ============
backend      isolation                                                 needs
===========  ============================================================  ============
``docker``   container: own pid/net/mount namespaces, dropped caps       docker daemon
``bwrap``    bubblewrap: unshared namespaces, bind-mounted workspace      bwrap binary
``none``     **no isolation** — rlimits and a scrubbed environment only   explicit opt-in
===========  ============================================================  ============

``none`` is not a security boundary. It exists so that trusted fixtures (the
repository's own test fixtures) can be executed on machines that cannot
isolate, such as a Colab or Kaggle session. Callers must pass
``allow_host_execution=True`` and the decision is recorded in every result.

See public-docs/architecture.md § Sandboxing for the measured limitations.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from neko import proc
from neko.proc import Limits, Result

DOCKER = "docker"
BWRAP = "bwrap"
NONE = "none"

ISOLATING = (DOCKER, BWRAP)


class SandboxError(RuntimeError):
    """Raised when a requested sandbox cannot be used."""


@dataclass(frozen=True)
class Capability:
    backend: str
    available: bool
    reason: str

    def to_dict(self) -> dict:
        return {"backend": self.backend, "available": self.available, "reason": self.reason}


def _docker_usable() -> tuple[bool, str]:
    if not shutil.which("docker"):
        return False, "docker CLI not found"
    result = proc.run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout_s=10)
    if result.ok and result.stdout.strip():
        return True, f"daemon {result.stdout.strip()}"
    detail = (result.stderr or result.stdout).strip().splitlines()
    return False, f"daemon unreachable: {detail[-1] if detail else 'unknown error'}"


def _bwrap_usable() -> tuple[bool, str]:
    if not shutil.which("bwrap"):
        return False, "bwrap not found"
    probe = proc.run(["bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/", "/", "true"], timeout_s=10)
    if probe.ok:
        return True, "bubblewrap operational"
    return False, f"bubblewrap unusable: {(probe.stderr or '').strip().splitlines()[-1:] or 'unknown'}"


def capabilities() -> list[Capability]:
    """Probe the machine. Never cached, because sessions differ per platform."""
    docker_ok, docker_reason = _docker_usable()
    bwrap_ok, bwrap_reason = _bwrap_usable()
    return [
        Capability(DOCKER, docker_ok, docker_reason),
        Capability(BWRAP, bwrap_ok, bwrap_reason),
        Capability(NONE, True, "no isolation; rlimits and scrubbed env only"),
    ]


def describe() -> str:
    lines = ["backend      available  detail"]
    for cap in capabilities():
        lines.append(f"{cap.backend:<12} {'yes' if cap.available else 'no':<10} {cap.reason}")
    return "\n".join(lines)


@dataclass
class Sandbox:
    backend: str
    image: str = "python:3.13-slim"
    network: bool = False
    limits: Limits = field(default_factory=Limits)
    cpu_limit: float = 1.0
    memory_mb: int = 2048

    @property
    def isolating(self) -> bool:
        return self.backend in ISOLATING

    def to_dict(self) -> dict:
        return {
            "backend": self.backend,
            "isolating": self.isolating,
            "image": self.image if self.backend == DOCKER else None,
            "network": self.network,
            "limits": self.limits.as_dict(),
        }

    def argv(self, argv: list[str], workdir: Path) -> list[str]:
        """Wrap a command for the selected backend. Pure, so it is unit-testable."""
        if self.backend == DOCKER:
            net = "bridge" if self.network else "none"
            uid, gid = os.getuid(), os.getgid()
            return [
                "docker", "run", "--rm",
                f"--network={net}",
                f"--cpus={self.cpu_limit}",
                f"--memory={self.memory_mb}m",
                "--pids-limit=256",
                "--cap-drop=ALL",
                "--security-opt", "no-new-privileges",
                f"--user={uid}:{gid}",
                "-e", "HOME=/tmp",
                "-e", "PYTHONDONTWRITEBYTECODE=1",
                "--tmpfs", "/tmp:rw,exec,size=256m",
                "-v", f"{workdir.resolve()}:/work",
                "-w", "/work",
                self.image,
                *argv,
            ]
        if self.backend == BWRAP:
            cmd = [
                "bwrap", "--unshare-all", "--die-with-parent", "--new-session",
                "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                "--ro-bind", "/usr", "/usr",
                "--ro-bind", "/bin", "/bin",
                "--ro-bind", "/lib", "/lib",
                "--ro-bind", "/lib64", "/lib64",
                "--bind", str(workdir.resolve()), "/work",
                "--chdir", "/work",
                "--setenv", "HOME", "/tmp",
                "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
            ]
            if not self.network:
                cmd.append("--unshare-net")
            return cmd + argv
        return argv

    def run(
        self,
        argv: list[str],
        *,
        workdir: Path,
        timeout_s: float = 120.0,
        env_extra: dict | None = None,
    ) -> Result:
        if self.backend == NONE:
            return proc.run(
                argv,
                cwd=workdir,
                timeout_s=timeout_s,
                env=proc.scrubbed_env(env_extra),
                limits=self.limits,
            )
        return proc.run(
            self.argv(argv, workdir),
            cwd=workdir,
            timeout_s=timeout_s,
            env=proc.scrubbed_env(env_extra),
            limits=self.limits,
            apply_limits=False,
        )


def select(
    backend: str | None = None,
    *,
    allow_host_execution: bool = False,
    image: str = "python:3.13-slim",
    network: bool = False,
    limits: Limits | None = None,
) -> Sandbox:
    """Choose a backend or raise. Never silently degrades to no isolation."""
    caps = {c.backend: c for c in capabilities()}
    if backend:
        cap = caps.get(backend)
        if cap is None:
            raise SandboxError(f"unknown backend {backend!r}; choose from {sorted(caps)}")
        if not cap.available:
            raise SandboxError(f"backend {backend!r} unavailable: {cap.reason}")
        return Sandbox(backend=backend, image=image, network=network, limits=limits or Limits())

    for candidate in ISOLATING:
        if caps[candidate].available:
            return Sandbox(backend=candidate, image=image, network=network, limits=limits or Limits())

    if allow_host_execution:
        return Sandbox(backend=NONE, image=image, network=network, limits=limits or Limits())

    reasons = "; ".join(f"{c.backend}: {c.reason}" for c in caps.values() if c.backend in ISOLATING)
    raise SandboxError(
        "no isolating sandbox available "
        f"({reasons}). Refusing to execute repository code on the host. "
        "Pass --allow-host-execution only for trusted fixtures, or install docker/bubblewrap."
    )
