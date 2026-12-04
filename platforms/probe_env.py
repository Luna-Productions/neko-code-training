#!/usr/bin/env python3
"""Record the capabilities of the current training environment.

Runs on the local workspace, Google Colab, and Kaggle Notebooks with the standard
library only. Optional flags probe deeper with whatever is installed.

The output is the evidence base for the capability matrix (public-docs/testing.md
section 6): every GPU session should append one row before a training run, so that
sizing decisions rest on measurements rather than assumptions.

Examples:
    python platforms/probe_env.py
    python platforms/probe_env.py --out probes/2026-11-29-colab.json
    python platforms/probe_env.py --torch --bench --append-matrix
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

PACKAGES = (
    "torch",
    "transformers",
    "datasets",
    "accelerate",
    "peft",
    "trl",
    "bitsandbytes",
    "tokenizers",
    "huggingface-hub",
    "vllm",
)


def detect_platform() -> str:
    if os.environ.get("KAGGLE_KERNEL_RUN_TYPE") or Path("/kaggle/working").is_dir():
        return "kaggle"
    try:
        import google.colab  # noqa: F401

        return "colab"
    except ImportError:
        pass
    if os.environ.get("COLAB_RELEASE_TAG") or os.environ.get("COLAB_GPU"):
        return "colab"
    return "local"


def cpu_info() -> dict:
    model = "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
    except OSError:
        model = platform.processor() or "unknown"
    return {"logical_cores": os.cpu_count(), "model": model, "machine": platform.machine()}


def memory_info() -> dict:
    total_kb = available_kb = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                total_kb = int(line.split()[1])
            elif line.startswith("MemAvailable:"):
                available_kb = int(line.split()[1])
    except OSError:
        pass
    return {
        "total_gb": round(total_kb / 1024 / 1024, 2) if total_kb else None,
        "available_gb": round(available_kb / 1024 / 1024, 2) if available_kb else None,
    }


def disk_info(root: Path) -> dict:
    usage = shutil.disk_usage(root)
    return {
        "path": str(root),
        "total_gb": round(usage.total / 1e9, 2),
        "free_gb": round(usage.free / 1e9, 2),
    }


def gpu_info() -> list[dict]:
    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            gpus = []
            for line in out.stdout.strip().splitlines():
                name, mem, driver = (p.strip() for p in line.split(","))
                gpus.append({"name": name, "vram_gb": round(float(mem) / 1024, 2), "driver": driver})
            return gpus
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return []


def package_versions() -> dict:
    from importlib import metadata

    found = {}
    for name in PACKAGES:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return found


def torch_details() -> dict | None:
    try:
        import torch
    except (ImportError, OSError):
        return None
    info = {
        "version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cuda_version": getattr(torch.version, "cuda", None),
        "device_count": torch.cuda.device_count() if torch.cuda.is_available() else 0,
    }
    if torch.cuda.is_available():
        info["devices"] = [
            {
                "name": torch.cuda.get_device_name(i),
                "vram_gb": round(torch.cuda.get_device_properties(i).total_memory / 1e9, 2),
                "capability": ".".join(map(str, torch.cuda.get_device_capability(i))),
            }
            for i in range(torch.cuda.device_count())
        ]
    return info


def matmul_benchmark(size: int = 2048, iters: int = 20) -> dict | None:
    """Rough effective TFLOPS for fp16 matmul, to compare accelerators across sessions."""
    try:
        import torch
    except (ImportError, OSError):
        return None
    if not torch.cuda.is_available():
        return None
    device = torch.device("cuda:0")
    dtype = torch.float16
    a = torch.randn(size, size, device=device, dtype=dtype)
    b = torch.randn(size, size, device=device, dtype=dtype)
    for _ in range(3):
        a @ b
    torch.cuda.synchronize()
    start = time.perf_counter()
    for _ in range(iters):
        a @ b
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start
    flops = 2 * size**3 * iters
    return {
        "op": f"fp16 matmul {size}x{size}",
        "iters": iters,
        "seconds": round(elapsed, 3),
        "tflops": round(flops / elapsed / 1e12, 2),
    }


def build_report(args: argparse.Namespace) -> dict:
    report = {
        "probe_version": "1",
        "probed_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "platform": detect_platform(),
        "python": sys.version.split()[0],
        "kernel": platform.release(),
        "cpu": cpu_info(),
        "memory": memory_info(),
        "disk": disk_info(Path(args.workdir)),
        "gpu": gpu_info(),
        "packages": package_versions(),
    }
    if args.torch or args.bench:
        report["torch"] = torch_details()
    if args.bench:
        report["benchmark"] = matmul_benchmark(args.matmul_size, args.matmul_iters)
    return report


def matrix_row(report: dict) -> str:
    gpu = report["gpu"][0] if report["gpu"] else {}
    bench = report.get("benchmark") or {}
    torch_info = report.get("torch") or {}
    return "| {date} | {platform} | {accel} | {vram} | {ram} | {disk} | {tflops} | {note} |".format(
        date=report["probed_at"][:10],
        platform=report["platform"],
        accel=gpu.get("name", "none"),
        vram=f"{gpu.get('vram_gb', 'n/a')} GB",
        ram=f"{report['memory'].get('total_gb', 'n/a')} GB",
        disk=f"{report['disk']['free_gb']} GB free",
        tflops=bench.get("tflops", "not measured"),
        note=f"torch {torch_info.get('version', 'absent')}",
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Probe the training environment.")
    ap.add_argument("--out", type=Path, help="write the JSON report here")
    ap.add_argument("--workdir", default=os.getcwd(), help="directory whose disk usage is reported")
    ap.add_argument("--torch", action="store_true", help="import torch and report device details")
    ap.add_argument("--bench", action="store_true", help="run a small fp16 matmul benchmark (implies --torch)")
    ap.add_argument("--matmul-size", type=int, default=2048)
    ap.add_argument("--matmul-iters", type=int, default=20)
    ap.add_argument(
        "--append-matrix",
        type=Path,
        help="append a row to a capability matrix markdown file",
    )
    args = ap.parse_args(argv)

    if not Path(args.workdir).is_dir():
        print(f"error: workdir not found: {args.workdir}", file=sys.stderr)
        return 2

    report = build_report(args)
    payload = json.dumps(report, indent=2, sort_keys=True)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")
    print(payload)

    if args.append_matrix:
        if not args.append_matrix.is_file():
            print(f"error: matrix file not found: {args.append_matrix}", file=sys.stderr)
            return 2
        with args.append_matrix.open("a", encoding="utf-8") as fh:
            fh.write(matrix_row(report) + "\n")
        print(f"\nappended one row to {args.append_matrix}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
