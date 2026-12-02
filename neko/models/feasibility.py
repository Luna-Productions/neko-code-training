"""Feasibility table for a measured environment."""

from __future__ import annotations

from dataclasses import dataclass

from neko.models import memory, registry


@dataclass
class Row:
    model: str
    params_b: float
    inference_4bit: memory.Estimate
    qlora_16: memory.Estimate
    verdict: str
    reason: str
    licence: str
    licence_verified: bool

    def to_dict(self) -> dict:
        return {
            "model": self.model,
            "params_b": self.params_b,
            "licence": self.licence,
            "licence_verified": self.licence_verified,
            "inference_4bit_gb": self.inference_4bit.total_gb,
            "qlora_r16_seq2048_gb": self.qlora_16.total_gb,
            "verdict": self.verdict,
            "reason": self.reason,
        }


def table(
    candidates: list[registry.Candidate],
    *,
    vram_gb: float | None,
    ram_gb: float | None,
    seq_len: int = 2048,
    lora_r: int = 16,
) -> list[Row]:
    rows: list[Row] = []
    for cand in candidates:
        scheme = "4bit" if cand.supports("4bit") else ("8bit" if cand.supports("8bit") else "bf16")
        infer = memory.inference(cand.params_b, scheme)
        train = memory.training(cand.params_b, scheme, lora_r=lora_r, seq_len=seq_len)
        ok, reason = memory.fits(train, vram_gb, ram_gb)
        if vram_gb is None or vram_gb <= 0:
            # No accelerator measured: the project does not train on CPU, so the
            # honest verdict is inference-only regardless of RAM arithmetic.
            ok = False
            reason = "no GPU measured: inference only; adapter training needs an accelerator"
            verdict = "inference_only" if memory.fits(infer, vram_gb, ram_gb)[0] else "not_feasible"
        else:
            verdict = "trainable" if ok else ("inference_only" if memory.fits(infer, vram_gb, ram_gb)[0] else "not_feasible")
            if ok and not cand.supports_adapter("lora"):
                verdict, reason = "inference_only", "no LoRA support recorded"
        rows.append(
            Row(
                model=cand.id,
                params_b=cand.params_b,
                inference_4bit=infer,
                qlora_16=train,
                verdict=verdict,
                reason=reason,
                licence=cand.raw.get("license", "unknown"),
                licence_verified=bool(cand.raw.get("license_verified", False)),
            )
        )
    return rows


def markdown(rows: list[Row], *, vram_gb: float | None, ram_gb: float | None) -> str:
    lines = [
        "# Base-model feasibility",
        "",
        f"Measured environment: VRAM {f'{vram_gb} GB' if vram_gb else 'none (CPU only)'}, RAM {ram_gb} GB.",
        "Estimates are heuristics (see `neko/models/memory.py`); they gate which model is *worth* evaluating, not what fits in practice.",
        "",
        "| Model | Params | Licence | Verified | Inference 4-bit | QLoRA r16 seq2048 | Verdict | Reason |",
        "|-------|--------|---------|----------|-----------------|-------------------|---------|--------|",
    ]
    for row in rows:
        lines.append(
            f"| {row.model} | {row.params_b}B | {row.licence} | {'yes' if row.licence_verified else 'no'} | "
            f"{row.inference_4bit.total_gb} GB | {row.qlora_16.total_gb} GB | {row.verdict} | {row.reason} |"
        )
    return "\n".join(lines) + "\n"
