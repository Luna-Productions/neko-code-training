"""Candidate base-model registry.

Nothing here downloads weights. The registry records what must be true before a
model is worth evaluating: licence, size, context, quantisation and adapter
support, and the languages it claims. Licence strings carry a ``verified`` flag
because a wrong licence is a legal problem, not a benchmark detail.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from neko import paths

REQUIRED = ("id", "family", "params_b", "context_tokens", "license", "license_verified", "quantization", "adapters", "languages")


@dataclass
class Candidate:
    raw: dict

    @property
    def id(self) -> str:
        return self.raw["id"]

    @property
    def params_b(self) -> float:
        return float(self.raw["params_b"])

    @property
    def context(self) -> int:
        return int(self.raw["context_tokens"])

    @property
    def quantization(self) -> list[str]:
        return list(self.raw["quantization"])

    @property
    def adapters(self) -> list[str]:
        return list(self.raw["adapters"])

    @property
    def languages(self) -> list[str]:
        return list(self.raw["languages"])

    def supports(self, scheme: str) -> bool:
        return scheme in self.quantization

    def supports_adapter(self, kind: str) -> bool:
        return kind in self.adapters


def load(path: Path | None = None) -> list[Candidate]:
    data = json.loads((path or paths.MODEL_CANDIDATES).read_text(encoding="utf-8"))
    return [Candidate(raw) for raw in data["candidates"]]


def validate(candidates: list[Candidate]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for cand in candidates:
        missing = [field for field in REQUIRED if field not in cand.raw]
        for field in missing:
            errors.append(f"{cand.raw.get('id', '?')}: missing {field}")
        if missing:
            continue
        if cand.id in seen:
            errors.append(f"{cand.id}: duplicate id")
        seen.add(cand.id)
        if not cand.raw.get("license_verified", False):
            warnings.append(f"{cand.id}: licence not verified against the model card ({cand.raw.get('license')})")
        if not cand.raw.get("license_url"):
            warnings.append(f"{cand.id}: no license_url")
        if cand.params_b <= 0:
            errors.append(f"{cand.id}: params_b must be positive")
        if cand.context < 2048:
            warnings.append(f"{cand.id}: context {cand.context} is small for repository work")
        if not cand.supports("4bit"):
            warnings.append(f"{cand.id}: no 4-bit quantisation, QLoRA may not be possible")
        if not cand.supports_adapter("lora"):
            warnings.append(f"{cand.id}: no LoRA support recorded")
    return errors, warnings


def by_id(candidates: list[Candidate]) -> dict[str, Candidate]:
    return {c.id: c for c in candidates}
