# Repository boundary

`neko-code-training` is public. The private Luna 1 repository is the authoritative home for internal
specifications, teacher details, evaluation contracts, training plans, private corpora, experiment
records, and model artifacts.

| Public | Private |
|---|---|
| Public tests and validation tools | Internal training implementation |
| Public schemas and interfaces | Private corpora and manifests |
| Public benchmark tasks and fixtures | Internal evaluation suite and answer keys |
| Public methodology and sanitized results | Restricted experiment records |
| Public documentation | Internal specifications and decision rationale |
| Distribution policy | Model weights, tokenizers, adapters, and release artifacts |

The public repository must not read, import, or link to a private path. Public results must not be
presented as private capability measurements. Luna 1 is Category C proprietary; see
[`distribution-policy.md`](distribution-policy.md).
