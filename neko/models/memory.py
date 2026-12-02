"""Memory estimation for inference and adapter training.

The weights term is arithmetic and trustworthy. The activation term is a
heuristic: it depends on hidden size, layer count, sequence length, batch, and
whether activation checkpointing is on. It is exposed as a coefficient so it can
be calibrated against measured runs (`platforms/CAPABILITY_MATRIX.md`), and every
estimate is labelled as such. Do not treat these numbers as measurements.
"""

from __future__ import annotations

from dataclasses import dataclass

BYTES_PER_PARAM = {"4bit": 0.55, "8bit": 1.05, "bf16": 2.0, "fp32": 4.0}

# Adapter parameters as a fraction of the base model at r=16, scaled linearly.
ADAPTER_FRACTION_AT_R16 = 0.005
# bf16 weights + bf16 grads + fp32 Adam moments, per adapter parameter.
ADAPTER_BYTES_PER_PARAM = 12.0
# Activations, GB per (batch * 1024 tokens) for a 1B model without checkpointing.
# Calibrated so the estimator reproduces the rung table in public-docs/testing.md section 10:
# 7B QLoRA seq2048 fits 16 GB but not 8 GB; 14B QLoRA seq2048 does not fit 16 GB.
ACTIVATION_GB_PER_KTOKEN_PER_B = 1.0
ACTIVATION_SAVING_CHECKPOINTING = 0.35
GIB = 1024 ** 3


@dataclass
class Estimate:
    weights_gb: float
    adapters_gb: float
    activations_gb: float
    overhead_gb: float

    @property
    def total_gb(self) -> float:
        return round(self.weights_gb + self.adapters_gb + self.activations_gb + self.overhead_gb, 2)

    def to_dict(self) -> dict:
        return {
            "weights_gb": round(self.weights_gb, 2),
            "adapters_gb": round(self.adapters_gb, 2),
            "activations_gb": round(self.activations_gb, 2),
            "overhead_gb": round(self.overhead_gb, 2),
            "total_gb": self.total_gb,
            "method": "heuristic: weights are arithmetic, activations are a coefficient",
        }


def weights_gb(params_b: float, scheme: str) -> float:
    if scheme not in BYTES_PER_PARAM:
        raise ValueError(f"unknown quantisation scheme: {scheme}")
    return params_b * 1e9 * BYTES_PER_PARAM[scheme] / GIB


def inference(params_b: float, scheme: str, *, kv_cache_gb: float = 0.0) -> Estimate:
    return Estimate(
        weights_gb=weights_gb(params_b, scheme),
        adapters_gb=0.0,
        activations_gb=kv_cache_gb,
        overhead_gb=0.6,
    )


def training(
    params_b: float,
    scheme: str,
    *,
    lora_r: int = 16,
    seq_len: int = 2048,
    batch: int = 1,
    gradient_checkpointing: bool = True,
    full_finetune: bool = False,
) -> Estimate:
    weights = weights_gb(params_b, scheme)
    if full_finetune:
        adapters = params_b * 1e9 * 16 / GIB  # weights + grads + Adam, bf16/fp32 mix
        activation_factor = 1.0
    else:
        adapter_params = params_b * 1e9 * ADAPTER_FRACTION_AT_R16 * (lora_r / 16)
        adapters = adapter_params * ADAPTER_BYTES_PER_PARAM / GIB
        activation_factor = ACTIVATION_SAVING_CHECKPOINTING if gradient_checkpointing else 1.0
    activations = (
        ACTIVATION_GB_PER_KTOKEN_PER_B
        * params_b
        * (batch * seq_len / 1024)
        * activation_factor
    )
    return Estimate(weights_gb=weights, adapters_gb=adapters, activations_gb=activations, overhead_gb=0.8)


def fits(estimate: Estimate, vram_gb: float | None, ram_gb: float | None, *, headroom: float = 0.85) -> tuple[bool, str]:
    """Decide feasibility with the 85 % rule from public-docs/testing.md section 10."""
    if vram_gb is None or vram_gb <= 0:
        if ram_gb is None:
            return False, "no GPU and no measured RAM: cannot decide"
        ok = estimate.total_gb <= ram_gb * headroom
        return ok, f"CPU only: needs {estimate.total_gb} GB RAM of {ram_gb} GB" if ok else f"CPU only: needs {estimate.total_gb} GB RAM, have {ram_gb} GB"
    budget = vram_gb * headroom
    if estimate.total_gb <= budget:
        return True, f"fits: {estimate.total_gb} GB of {round(budget, 2)} GB usable"
    if ram_gb and estimate.total_gb <= (vram_gb + ram_gb * 0.5) * headroom:
        return False, f"needs offload: {estimate.total_gb} GB against {vram_gb} GB VRAM"
    return False, f"does not fit: {estimate.total_gb} GB against {vram_gb} GB VRAM"
