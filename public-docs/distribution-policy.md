# Model distribution and intellectual property policy

**Status:** owner policy, effective 2026-12-01. Normative for distribution decisions. It does not
change the training roadmap, stage gates, or any decision in `SPECIFICATION.md` §12.

Normative references: [`../SPECIFICATION.md`](../SPECIFICATION.md) §12–§14,
[`repository-boundary.md`](repository-boundary.md). This is the central public policy. The private Luna 1 annex is not published.

## 1. Core principle: selective openness

Neko IA uses **selective openness**. Some smaller models may be released under an open-source licence
after explicit approval. Large and strategically important models remain proprietary.

Luna 1 is **Category C — proprietary**. It must never be published as an open-source model. The fact
that some Neko IA projects are public does not grant permission to disclose proprietary model
technology.

Open-source eligibility is not publication. No model or component is released until the review in §5
is complete and the project owner has authorised the exact release.

## 2. Distribution categories

| Category | Scope | Default | Release path |
|---|---|---|---|
| **A — Smaller models** | Small, lower-risk models that do not reveal protected technology from larger models | May be considered for open-source release | Explicit release decision; licensing, security, provenance, and disclosure review; owner approval |
| **B — Experimental and intermediate models** | Research checkpoints, ablations, intermediate models, and derivatives | Evaluated individually | No implied permission from internal use; owner approval; extra disclosure review when derived from proprietary technology |
| **C — Large and strategic models** | Models whose capability, data, architecture, or training investment is strategically important | Proprietary | Controlled access only; no public weights, checkpoints, model-specific training implementation, or confidential technical assets; explicit owner authorisation for every release |
| **Protected — Luna 1** | Luna 1, permanently designated under this policy | Proprietary, private | No public release path; see §3 |

Category A eligibility does not authorise publication. Category B internal use does not authorise
publication. Category C is proprietary by default.

## 3. Luna 1: permanent proprietary designation

Luna 1 is Category C and is permanently designated proprietary under this policy.

The following remain private:

| Protected asset | Examples |
|---|---|
| Model weights and checkpoints | Base, continued-pretraining, SFT, preference, RL, and merged checkpoints |
| Adapters and fine-tuned artifacts | LoRA, QLoRA, prefix, and other trained adapters; merged deltas |
| Model-specific architecture and implementation | Architecture choices, dimensions, layer layout, routing, training objectives, and proprietary implementation details |
| Tokenizer assets and configurations | Vocabulary, merges, tokenizer model, special-token maps, and tokenizer configuration |
| Internal training code and pipelines | Data preparation, filtering, deduplication, curriculum, orchestration, and evaluation harnesses that reveal proprietary method |
| Private datasets and restricted manifests | Corpus contents, repository lists, provenance manifests, and split definitions |
| Training configurations and records | Hyperparameters, schedules, experiment registries, run logs, and internal results |
| Confidential evaluation data and unreleased results | Private test sets, hidden checks, adjudications, and unreleased measurements |
| Internal research and technical decisions | Notes that reveal proprietary implementation or strategy |

No public release of Luna 1 is permitted, including a partial release of weights, adapters, tokenizer
assets, training code, private data, configurations, or confidential evaluation material. Creating or
attempting such a release is a policy violation: stop it, preserve the evidence, notify the owner, and
remove the exposed asset through a reviewed change.

This designation is not changed by an automated agent, a routine documentation edit, a repository
rename, a visibility change, or an inference that public documentation implies permission. A change
requires an explicit owner decision that names this policy and Luna 1, is recorded as a policy
amendment, and updates both this chapter and the private annex.

## 4. Release decisions are component-specific

The following are separate distribution decisions:

| Component | Separate question |
|---|---|
| 1. Source code | May this repository's code be published, and under which licence? |
| 2. Model weights | May these weights or checkpoints be distributed, to whom, and under which terms? |
| 3. Inference implementation | May the runtime or serving code be published independently of the weights? |
| 4. Training implementation | May the pipeline, objectives, or orchestration be published? |
| 5. Datasets and training examples | May the data or derived examples be published, and does every source licence permit it? |
| 6. Tokenizers and model configurations | May the tokenizer and configuration be published? |
| 7. Documentation and specifications | May the non-confidential description be published? |
| 8. APIs and hosted access | May the model be exposed through a service, and under which terms? |

Opening one component does not authorise opening another. A smaller model's inference library may be
published while its training data stays private. Public documentation about Luna 1 does not authorise
publication of its implementation, weights, tokenizer, data, or training process.

## 5. Release review

Every proposed release requires a written review covering:

1. Model classification under §2.
2. Ownership and intellectual-property status.
3. Dataset provenance and licensing.
4. Third-party code, model, and dependency licences.
5. Privacy, security, and credential exposure.
6. Potential disclosure of proprietary technology, including inference from released artifacts.
7. The exact assets to be released, with identifiers and hashes.
8. The distribution licence, permitted uses, and restrictions.
9. Final explicit authorisation from the project owner.

A release record must name the approver, date, exact assets, licence, and access scope. A release with
a missing item is not authorised.

## 6. Approval authority

The project owner is the only release authority. An agent may prepare a review, gather evidence, and
draft a release record. An agent must never independently publish a proprietary model or a restricted
asset, change a repository's visibility, mirror private material, or treat public availability as
permission.

## 7. Repository application

| Repository | Visibility | Distribution role |
|---|---|---|
| `neko-code-training` | Public | Public documentation, non-confidential specifications, public tests, benchmark methodology, eligible test cases, public interfaces, and this policy |
| `luna-1` | Private | Authoritative private repository for Luna 1 development, restricted training assets, and model artifacts |

The public repository must not disclose Luna 1's private implementation, restricted training assets,
confidential research, or unreleased evaluation material. The private repository must not be mirrored,
packaged, published, or exposed through generated documentation or public artifacts.

The dependency direction remains one-way: the public repository must not read, import, or link to a
path that exists only in `luna-1`.

## 8. Current classification

| Model | Category | Public release |
|---|---|---|
| Neko Code Luna 1 | **C — proprietary, permanent** | **Prohibited** |
| Neko Code Venus | Not classified; postponed | No release decision |
| Other Neko IA models | None classified by this policy | None authorised |

No open-source release is approved by this chapter. A future Category A or B release needs its own
review and owner authorisation; it does not inherit approval from this policy.

## 9. Preserved decisions

This policy does not change:

- stages S0–S5 and their current status;
- D1, D7, D28, or L2;
- the optional nature of S1;
- the selected teacher, subject to the private deployment decision and P7;
- Venus remaining postponed;
- the four cognitive pillars or P9.

It does not start training, download weights, select a checkpoint, or publish a model.

## Change log

| Version | Change |
|---|---|
| 0.1 | Established selective openness, Categories A–C, the permanent Luna 1 proprietary designation, component-specific release decisions, the release review, and owner-only approval. |
