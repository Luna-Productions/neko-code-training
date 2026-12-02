"""Environment detection shared by Colab, Kaggle, and local machines.

Nothing here assumes a GPU model, VRAM, or session length: every value is
measured at run time or reported as ``None``. Session limits are platform
policy, not hardware, so they are declared estimates and marked unverified.
"""

from __future__ import annotations

import os
import platform
import shutil
from dataclasses import dataclass
from pathlib import Path

from neko import jsonio, proc

SESSION_HOURS = {"colab": 12.0, "kaggle": 9.0, "local": None}
SESSION_HOURS_VERIFIED = False


def detect_kind() -> str:
    if os.environ.get("KAGGLE_KERNEL_RUN_TYPE") or Path("/kaggle/working").is_dir():
        return "kaggle"
    if os.environ.get("COLAB_RELEASE_TAG") or os.environ.get("COLAB_GPU") or Path("/content").is_dir():
        return "colab"
    return "local"


def default_home(kind: str) -> Path:
    override = os.environ.get("NEKO_HOME")
    if override:
        return Path(override).expanduser()
    if kind == "kaggle":
        return Path("/kaggle/working/neko")
    if kind == "colab":
        return Path("/content/neko")
    return Path.cwd() / ".neko"


def gpu_info() -> tuple[str | None, float | None]:
    try:
        result = proc.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            timeout_s=15,
        )
        if result.ok and result.stdout.strip():
            name, memory = (part.strip() for part in result.stdout.strip().splitlines()[0].split(","))
            return name, round(float(memory) / 1024, 2)
    except (OSError, ValueError, IndexError):
        pass
    return None, None


def ram_gb() -> float | None:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return round(int(line.split()[1]) / 1024 / 1024, 2)
    except (OSError, ValueError):
        return None
    return None


@dataclass
class Environment:
    kind: str
    home: Path
    workdir: Path
    checkpoint_dir: Path
    gpu: str | None
    vram_gb: float | None
    ram_gb: float | None
    disk_free_gb: float
    python: str
    session_hours: float | None
    session_hours_verified: bool
    probed_at: str

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "home": str(self.home),
            "workdir": str(self.workdir),
            "checkpoint_dir": str(self.checkpoint_dir),
            "gpu": self.gpu,
            "vram_gb": self.vram_gb,
            "ram_gb": self.ram_gb,
            "disk_free_gb": self.disk_free_gb,
            "python": self.python,
            "session_hours": self.session_hours,
            "session_hours_verified": self.session_hours_verified,
            "probed_at": self.probed_at,
        }

    @property
    def has_gpu(self) -> bool:
        return bool(self.gpu and self.vram_gb)


def detect(workdir: Path | None = None) -> Environment:
    kind = detect_kind()
    home = default_home(kind)
    home.mkdir(parents=True, exist_ok=True)
    checkpoint_dir = Path(os.environ.get("NEKO_CHECKPOINT_DIR", home / "checkpoints"))
    gpu, vram = gpu_info()
    work = workdir or (Path.cwd() if kind == "local" else home / "work")
    work.mkdir(parents=True, exist_ok=True)
    try:
        disk = round(shutil.disk_usage(home).free / 1e9, 2)
    except OSError:
        disk = 0.0
    return Environment(
        kind=kind,
        home=home,
        workdir=work,
        checkpoint_dir=checkpoint_dir,
        gpu=gpu,
        vram_gb=vram,
        ram_gb=ram_gb(),
        disk_free_gb=disk,
        python=platform.python_version(),
        session_hours=SESSION_HOURS.get(kind),
        session_hours_verified=SESSION_HOURS_VERIFIED,
        probed_at=jsonio.utc_now(),
    )


def from_probe(path: Path) -> Environment:
    """Build an Environment from a probe_env.py report (the evidence base)."""
    report = jsonio.read_json(path)  # type: ignore[assignment]
    gpus = report.get("gpu") or []
    gpu = gpus[0] if gpus else {}
    kind = report.get("platform", "local")
    home = default_home(kind)
    return Environment(
        kind=kind,
        home=home,
        workdir=home / "work",
        checkpoint_dir=Path(os.environ.get("NEKO_CHECKPOINT_DIR", home / "checkpoints")),
        gpu=gpu.get("name"),
        vram_gb=gpu.get("vram_gb"),
        ram_gb=(report.get("memory") or {}).get("total_gb"),
        disk_free_gb=(report.get("disk") or {}).get("free_gb", 0.0),
        python=(report.get("python") or {}).get("version", "unknown"),
        session_hours=SESSION_HOURS.get(kind),
        session_hours_verified=False,
        probed_at=report.get("collected_at", jsonio.utc_now()),
    )


def budget_seconds(env: Environment, *, fraction: float = 0.7) -> float | None:
    """Session budget to plan around: 70 % of the declared limit, if any."""
    if env.session_hours is None:
        return None
    return env.session_hours * 3600 * fraction
