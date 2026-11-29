# 07 — Platforms, Hardware, and Compute Strategy

Normative reference: [`../SPECIFICATION.md`](../SPECIFICATION.md) §10.
Probe tool: [`../platforms/probe_env.py`](../platforms/probe_env.py).

## 1. Strategy in one sentence

Three environments, one provider-independent pipeline: the local CPU-only workspace builds and
validates everything; Google Colab and Kaggle Notebooks execute GPU experiments interchangeably; no
artefact, path, or workflow may depend on either provider.

This is decision D16 (provisional, free tier first) in
[`09`](09-open-decisions.md). Source control and data collection target
GitHub (D15); GitLab is deferred.

## 2. Environment roles

| Environment | Measured / verified capability | Role | Must not be used for |
|-------------|-------------------------------|------|----------------------|
| **Local workspace** (this container) | 4 CPU cores, 15 GB RAM, 25 GB disk, no GPU, Python 3.13, no ML libraries (measured 2026-11-29) | Specification, data curation, schema validation, dedup, secret scanning, benchmark harness development, CPU-only unit tests | Any GPU training; large dataset storage |
| **Google Colab** | See §3.1 | QLoRA experiments, small-model SFT, evaluation runs, reward-hacking probes | Anything requiring guaranteed uptime or a specific GPU |
| **Kaggle Notebooks** | See §3.2 (unverified — must be measured) | Independent experiments, dataset hosting, comparative runs | Same as Colab |

## 3. Verified platform facts

### 3.1 Colab (verified)

From the official FAQ (<https://research.google.com/colaboratory/faq.html>), retrieved 2026-11-29:

> "Colab resources are not guaranteed and not unlimited, and usage limits sometimes fluctuate."

> "In the version of Colab that is free of charge notebooks can run for at most 12 hours, depending on
> availability and your usage patterns."

> "Colab prioritizes interactive compute. Runtimes will time out if you are idle."

> "In the version of Colab that is free of charge you are able to access VMs with a standard system
> memory profile. In paid versions of Colab you are able to access machines with a high memory system
> profile subject to availability and your compute unit balance."

> "Colab Pro+ supports continuous code execution for up to 24 hours if you have sufficient compute
> units."

Operational consequences:

1. **A 12-hour ceiling is a hard design constraint.** Any experiment longer than the session budget
   must be sharded into resumable segments.
2. **Idle timeout** kills runs that stop printing or are waiting on a human. Long silent phases need
   heartbeat output or background execution on a paid plan.
3. **The accelerator assigned varies.** The FAQ does not promise a specific GPU on the free tier, so
   the probe measures it per session and the run record stores it.
4. **Local disk is ephemeral.** Checkpoints must be written to external storage during the run.

### 3.2 Kaggle (unverified — measure, do not assume)

Kaggle's notebook and accelerator documentation
(<https://www.kaggle.com/docs/efficient-gpu-usage>, <https://www.kaggle.com/docs/notebooks>) could not
be retrieved from this environment: the pages are served behind a bot challenge, so no quote is
recorded here. Per the specification's evidence rule, **no Kaggle limit is treated as fact**.

Instead:

- `platforms/probe_env.py` records the actual accelerator, VRAM, RAM, disk, and library versions of
  every Kaggle session.
- Session limits, accelerator availability, and quota behaviour are recorded in the capability matrix
  (§6) as observed measurements with timestamps, and re-measured when they change.
- Design decisions never depend on a Kaggle-specific guarantee.

This is deliberate: the user requirement is "never assume that a particular GPU is always available on
either platform". An assumption written into a document becomes a false constraint in code; a
measurement does not.

## 4. Provider-independence rules

| Rule | Reason | Implementation |
|------|--------|----------------|
| **R1** No absolute paths | `/content` (Colab) and `/kaggle/working` differ | Resolve roots from environment variables; config file, not hardcoded |
| **R2** External persistence | Free-tier disks are destroyed at session end | Checkpoints → Hugging Face Hub (private repo) or Google Drive; datasets pulled by manifest hash |
| **R3** Resumable training | Sessions end without warning | Save every N steps with optimizer state, RNG state, and dataloader position; `--resume` must reproduce the run |
| **R4** Session-length-aware sizing | A job that cannot finish in one session must be split | Estimate wall time before launch (§5); if > 70 % of budget, shard |
| **R5** Same config, both platforms | Comparisons are only valid if identical | One YAML config; platform is a field, not a branch |
| **R6** Record the platform | Results are not comparable without hardware context | Run record stores platform, GPU, VRAM, versions, wall time |
| **R7** No secrets in notebooks | Notebooks are easy to leak | Tokens via platform secret stores / environment variables |
| **R8** Datasets by hash | "Latest" is not reproducible | Manifests pinned by sha256 |

## 5. Compute budgeting

### 5.1 Memory (QLoRA, estimate)

```
VRAM ≈ weights_4bit + lora_params + optimizer + activations + overhead

weights_4bit        ≈ N_params × 0.55 bytes      (4-bit + quantisation metadata)
lora_params + opt   ≈ 0.02 × N_params × 16 bytes (small fraction, fp32 states)
activations         ≈ batch × seq × hidden × layers × k   (k ≈ 10–20, ÷3–5 with
                                                           gradient checkpointing)
overhead            ≈ 1–2 GB (CUDA context, fragmentation)
```

Worked example, 7 B model, 4-bit, seq 2048, batch 1, gradient checkpointing:

```
weights ≈ 7e9 × 0.55 B            ≈ 3.9 GB
lora + opt ≈ small                ≈ 0.3 GB
activations ≈ 1×2048×4096×32×12/4 ≈ 0.8 GB
overhead                          ≈ 1.5 GB
total                             ≈ 6.5 GB   (budget 8–10 GB for safety)
```

Conclusion: a 7 B QLoRA run is plausible on a 16 GB accelerator and marginal below that. This is an
estimate, not a measurement; the probe and a smoke run confirm it per platform.

### 5.2 Time (estimate)

```
train_tokens_per_second ≈ (achievable_FLOPs × MFU) / (6 × N_params)
wall_time_hours        ≈ total_tokens / train_tokens_per_second / 3600
```

Worked example with explicit assumptions (16 GB-class accelerator, ~15 TFLOPS effective, MFU folded
in, 7 B model):

```
tok/s ≈ 15e12 / (6 × 7e9) ≈ 357
20 M training tokens → 20e6 / 357 ≈ 15.6 h
```

15.6 h exceeds the 12 h Colab ceiling, so the run must be sharded into two segments with checkpoint
resume, or the corpus reduced. This arithmetic — not intuition — decides experiment size, and it is
recomputed with measured throughput after the first smoke run.

### 5.3 Sizing table (estimates, to be replaced by measurements)

| Experiment | Est. VRAM | Est. time | Fits free session? |
|------------|-----------|-----------|--------------------|
| Data preprocessing / tokenisation | CPU | hours, resumable | Yes |
| QLoRA 1–3 B, 5 M tokens, seq 2k | 4–8 GB | 1–3 h | Yes |
| QLoRA 7 B, 5 M tokens, seq 2k | 8–12 GB | 3–5 h | Yes, with checkpointing |
| QLoRA 7 B, 20 M tokens, seq 8k | 12–16 GB | > 12 h | No — shard |
| Evaluation sweep, 1–3 B, 500 tasks | 4–8 GB | 2–6 h | Yes |
| RL rollouts, k=8, 50 prompts | 8–16 GB | > 12 h | No — batch across sessions |
| Full fine-tune 7 B | 80 GB+ | days | No |

### 5.4 Selecting a configuration from measured VRAM

Never assume the accelerator. Probe the session, then select a rung from the ladder in
[`13`](13-experimental-standards.md) §10, which maps measured VRAM to model size, sequence length, LoRA
rank, and batch policy. Two rules from that ladder matter most in practice:

1. **Reduce sequence length before model size** when the rung does not fit — capability comes from
   parameters, context can be recovered through retrieval.
2. **Never exceed 85 % of measured VRAM**, and predict completion time from the first 50 steps before
   committing a session.

The ladder is heuristic until the capability matrix has measured entries; replace each rung with
observed numbers as they arrive.

## 6. Capability matrix (living document)

Maintained in `platforms/CAPABILITY_MATRIX.md`, one row per probe session:

| Date | Platform | Accelerator | VRAM | RAM | Disk | tok/s (ref model) | Session observed | Notes |
|------|----------|-------------|------|-----|------|-------------------|------------------|-------|

Rules: a row is added by the probe, never typed by hand; the matrix is the evidence base for D1, D2,
and D9; stale rows (> 90 days) are marked stale, not deleted.

## 7. What free tiers can and cannot do

**Can:** schema validation, tokenisation, dataset assembly, small-model QLoRA, short SFT runs,
evaluation of small models, reward-hacking probes, RL pilot runs with few prompts, pipeline debugging.

**Cannot:** full fine-tuning of 7 B+, long-context repository-scale training, RL at useful scale,
multi-seed ablation grids, reliable multi-day jobs.

The programme is designed so that the "cannot" list is a scheduling problem, not a redesign problem:
every job is resumable, shardable, and provider-neutral.

## 8. When to consider paid compute

Only after: (a) the capability matrix shows the free tiers cannot complete a required stage within a
reasonable number of sessions, (b) measured throughput makes the cost predictable, and (c) the stage
gate is otherwise met. The decision then becomes an explicit registry entry with a cost estimate, not
an improvisation.

## Change log

| Version | Change |
|---------|--------|
| 0.1 | Initial chapter. Colab facts verified; Kaggle marked unverified pending measurement. |
