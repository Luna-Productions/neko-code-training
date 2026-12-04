"""Bounded subprocess execution.

Every external command in this repository goes through ``run`` so that
timeouts, output limits, and resource limits are applied in one place. Shell
interpretation is never used: callers pass an argv list.
"""

from __future__ import annotations

import os
import resource
import signal
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

MAX_CAPTURE_BYTES = 256 * 1024


@dataclass(frozen=True)
class Limits:
    """Resource limits applied to the child process."""

    cpu_seconds: int = 120
    address_space_mb: int = 2048
    file_size_mb: int = 64
    open_files: int = 256
    # RLIMIT_NPROC is counted per uid and includes every process the user already
    # runs, so a small value makes fork() fail with EAGAIN in a busy container.
    # This bound stops a fork bomb without competing with ambient processes.
    processes: int = 4096

    def as_dict(self) -> dict:
        return {
            "cpu_seconds": self.cpu_seconds,
            "address_space_mb": self.address_space_mb,
            "file_size_mb": self.file_size_mb,
            "open_files": self.open_files,
            "processes": self.processes,
        }


@dataclass
class Result:
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str
    duration_s: float
    timed_out: bool = False
    truncated: bool = False
    limits_applied: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    def to_dict(self) -> dict:
        return {
            "argv": self.argv,
            "returncode": self.returncode,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "duration_s": round(self.duration_s, 3),
            "timed_out": self.timed_out,
            "truncated": self.truncated,
            "limits_applied": self.limits_applied,
        }


def _apply_limits(limits: Limits):
    def preexec() -> None:  # pragma: no cover - runs in the child
        resource.setrlimit(resource.RLIMIT_CPU, (limits.cpu_seconds, limits.cpu_seconds))
        space = limits.address_space_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (space, space))
        fsize = limits.file_size_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
        resource.setrlimit(resource.RLIMIT_NOFILE, (limits.open_files, limits.open_files))
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (limits.processes, limits.processes))
        except (ValueError, OSError):
            pass

    return preexec


def run(
    argv: list[str],
    *,
    cwd: Path | None = None,
    timeout_s: float = 120.0,
    env: dict | None = None,
    limits: Limits | None = None,
    capture_bytes: int = MAX_CAPTURE_BYTES,
    apply_limits: bool = True,
) -> Result:
    """Run argv with a hard timeout, killing the whole process group on expiry.

    ``env`` defaults to a scrubbed environment so a subcommand cannot inherit
    credentials from the parent process by accident. Callers that need extra
    variables pass only those variables.
    """
    limits = limits or Limits()
    started = time.monotonic()
    try:
        proc = subprocess.Popen(
            argv,
            cwd=str(cwd) if cwd else None,
            env=env if env is not None else scrubbed_env(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            preexec_fn=_apply_limits(limits) if apply_limits else None,  # noqa: PLW1509 - rlimits must apply before exec
        )
    except FileNotFoundError:
        return Result(argv, 127, "", f"executable not found: {argv[0]}", 0.0)
    except OSError as exc:
        return Result(argv, 126, "", f"failed to start: {exc}", 0.0)

    timed_out = False
    try:
        out, err = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = proc.communicate()

    duration = time.monotonic() - started
    stdout, cut_out = _decode(out, capture_bytes)
    stderr, cut_err = _decode(err, capture_bytes)
    return Result(
        argv=argv,
        returncode=proc.returncode if proc.returncode is not None else -9,
        stdout=stdout,
        stderr=stderr,
        duration_s=duration,
        timed_out=timed_out,
        truncated=cut_out or cut_err,
        limits_applied=limits.as_dict() if apply_limits else {},
    )


def _decode(raw: bytes, limit: int) -> tuple[str, bool]:
    truncated = len(raw) > limit
    if truncated:
        head = raw[: limit // 2].decode("utf-8", "replace")
        tail = raw[-limit // 2 :].decode("utf-8", "replace")
        return f"{head}\n... [{len(raw) - limit} bytes omitted] ...\n{tail}", True
    return raw.decode("utf-8", "replace"), False


def scrubbed_env(extra: dict | None = None, keep: tuple[str, ...] = ("PATH", "LANG", "LC_ALL", "TZ")) -> dict:
    """Environment for untrusted code: no credentials, no proxy settings, fixed locale."""
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0", "TZ": "UTC"})
    if extra:
        env.update(extra)
    return env
