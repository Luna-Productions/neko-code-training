# Platforms

Local workspace, Google Colab, and Kaggle Notebooks — one provider-independent pipeline.

- Strategy, verified limits, compute budgeting: [`../public-docs/testing.md`](../public-docs/testing.md)
- Probe: [`probe_env.py`](probe_env.py)
- Measured capability: [`CAPABILITY_MATRIX.md`](CAPABILITY_MATRIX.md)

## Probe

Run this **before** any training run, on whichever platform you are using:

```bash
python platforms/probe_env.py --out probes/$(date +%F)-$(hostname).json \
    --append-matrix platforms/CAPABILITY_MATRIX.md
```

With PyTorch available, add device details and a throughput number:

```bash
python platforms/probe_env.py --bench --append-matrix platforms/CAPABILITY_MATRIX.md
```

The probe is stdlib-only so it works on a fresh Colab or Kaggle runtime before installing anything.

## Colab bootstrap (copy into cells)

```python
# 1. Probe the accelerator actually assigned to this session
!git clone https://github.com/Luna-Productions/neko-code-training.git /content/neko
%cd /content/neko
!python platforms/probe_env.py --append-matrix platforms/CAPABILITY_MATRIX.md
```

```python
# 2. Persist checkpoints outside the ephemeral VM
from google.colab import drive
drive.mount('/content/drive')
import os
os.environ['NEKO_ARTIFACTS'] = '/content/drive/MyDrive/neko-code'
```

```python
# 3. Install pinned dependencies, then verify
!pip install -q -r requirements-dev.txt
!python -m unittest discover -s tests -v
```

```python
# 4. Pull a dataset by manifest hash and verify integrity
#    (implementation lands in phase P3; the rule is that no run uses an unpinned dataset)
```

## Kaggle bootstrap (copy into cells)

```python
!git clone https://github.com/Luna-Productions/neko-code-training.git /kaggle/working/neko
%cd /kaggle/working/neko
!python platforms/probe_env.py --append-matrix platforms/CAPABILITY_MATRIX.md
```

Kaggle session and accelerator limits are **not** documented here as fact — the documentation pages
are bot-walled and the platform changes. Record what you observe in `CAPABILITY_MATRIX.md` instead of
trusting a number from a document.

## Rules for either platform

1. Probe first; never assume an accelerator.
2. Write checkpoints to external storage every N steps, with optimizer and RNG state.
3. If the estimated wall time exceeds ~70 % of the session budget, shard the run.
4. Use one config file for both platforms; `platform` is a field, not a branch.
5. Record platform, accelerator, versions, and wall time in the run record.
6. Never store tokens in a notebook; use the platform secret store or environment variables.

## Session checklist

- [ ] Probe run and row appended
- [ ] Dataset manifest hash matches the run config
- [ ] Checkpoint path on external storage verified writable
- [ ] Resume path tested once with a short run
- [ ] Run record created before the job starts

## Runtime helpers

```bash
python -m neko.platforms info                  # kind, GPU, VRAM, RAM, disk, session budget
python -m neko.platforms store save --source adapter.bin --name step-100.bin --step 100
python -m neko.platforms store verify --name step-100.bin
python -m neko.platforms state mark --task neko-t1-0001
```

`notebooks/neko_colab.ipynb` and `notebooks/neko_kaggle.ipynb` are thin wrappers over these
commands. Session limits are declared estimates (`session_hours_verified: false`) until measured.
