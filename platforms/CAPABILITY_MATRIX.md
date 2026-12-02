# Capability Matrix

Measured capability of each training environment, one row per probe session.

Rules:

1. Rows are appended by `platforms/probe_env.py --append-matrix`, never typed by hand.
2. `tok/s` / `TFLOPS` are measured, not vendor-quoted; `not measured` is a valid value.
3. This table is the evidence base for decisions D1 (base model), D2 (size vs. tooling), and
   D9 (RL algorithm). No sizing decision is made from vendor specifications.
4. Rows older than 90 days are marked stale rather than deleted, because platform capacity changes.
5. Free tiers change without notice: re-probe at the start of every session.

## Observed sessions

| Date | Platform | Accelerator | VRAM | RAM | Disk | TFLOPS | Notes |
|------|----------|-------------|------|-----|------|--------|-------|
| 2026-11-29 | local | none | n/a GB | 15.62 GB | 26.22 GB free | not measured | torch absent |
| 2026-12-02 | local | none | n/a GB | 15.62 GB | 26.18 GB free | not measured | torch absent |
