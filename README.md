# Voxforge

Voxforge is a local, CPU-first text-to-speech project focused on European Spanish
(Castilian). It aims to turn text into natural 24 kHz speech on consumer hardware,
offline by default, with a small, observable and OpenAI-compatible service boundary.

> **Status: M0 closed and approved (2026-12-18,
> [ADR 0004](docs/decisions/0004-m0-approval-and-m1-authorization.md)); M1 CPU
> prototype in progress on branch `m1/cpu-prototype`.** There is no shipped release
> yet; M0 probe figures remain exploratory and non-definitive.

## Why Voxforge exists

Most open TTS stacks are optimised for English or for GPU servers. Voxforge starts
from a different set of constraints observed on the target host (an AMD Ryzen 7
7730U with about 11.1 GiB of RAM, AVX2, no AVX-512 and no usable GPU budget):

- **CPU-first and local-first:** inference must run on the CPU, with no network call
  in the critical path once models are cached.
- **European Spanish quality:** intelligibility, natural prosody and, critically,
  *distinción* (`/θ/` vs `/s/`) rather than *seseo*. Automatic transcription can
  check intelligibility and omissions, but only human listening can confirm
  distinction and naturalness.
- **Spanish text normalisation as a first-class module:** numbers, decimals, dates,
  times, currency, acronyms, IT terminology, Spanish punctuation and Spanish/English
  code-switching must be spoken correctly before synthesis.
- **Honest streaming:** stream audio chunks, report time-to-first-audio, and stop
  generation immediately when a client disconnects.
- **Consent and traceability:** any voice cloning flow requires explicit,
  verifiable consent and retention rules. Cloning is disabled by default during the
  early milestones.

## Relationship with Voxmancer

Voxforge is a sibling project of
[Voxmancer](https://github.com/choruzo/Voxmancer), a local speech-to-text
platform. Voxforge reuses Voxmancer's proven architectural discipline — modular
monolith, inference engines out of process, declared adapter capabilities, strict
OpenAI contract, reproducible benchmark protocol, explicit CPU profiles, API-key auth
and Prometheus observability — while deliberately leaving behind its STT-only
complexity (live microphone VAD, diarization, long-video demuxing, FTS5 search and
LLM summaries). Voxmancer's CrispASR + Cohere Nano stack is used only as an auxiliary
retro-transcription tool for TTS evaluation, with explicit caveats. See
[docs/research/voxmancer_analysis.md](docs/research/voxmancer_analysis.md).

## Planned architecture (M0, proposed)

- **Modular monolith in Python 3.12:** `api`, `synthesis`, `text_norm`, `voices`,
  `engines`, `jobs`, `storage`, `observability`.
- **Inference engines out of process:** the primary M1 candidate is the official
  Rust `pocket-tts serve --quantize` binary (Pocket TTS Castilian 24L fine-tune,
  Q8_0) exposed over loopback HTTP `/tts` with streaming WAV. Python `pocket-tts`
  FP32 with `tokenizers<1` is kept only as a reference/export/diagnostic tool. The
  API never imports `torch`, `onnxruntime` or `torchao`.
- **`Synthesizer` protocol** with declared capabilities, no engine-specific branches
  outside adapters.
- **`text_norm` module** for Spanish text normalisation, justified by M0 evidence:
  the plain sentence scored WER 0.00 while a technical sentence with digits,
  acronyms and IT terms scored WER 0.60–0.85 across all tested variants.
- **Voice catalog and KV-cache state lifecycle** (`.safetensors` export/reload,
  model-hash invalidation, bounded LRU, retention and consent).
- **OpenAI-compatible `POST /v1/audio/speech`** with strict, honest errors (HTTP 422
  for unsupported parameters) and LiteLLM contract tests.

## Repository map

- [AGENTS.md](AGENTS.md) — operating rules for agents and contributors.
- [docs/project_status.md](docs/project_status.md) — persistent source of truth.
- [docs/architecture.md](docs/architecture.md) — proposed M0 architecture.
- [docs/research/voxmancer_analysis.md](docs/research/voxmancer_analysis.md) —
  reused patterns, discarded STT scope and added TTS capabilities.
- [docs/research/tts_candidates.md](docs/research/tts_candidates.md) — model and
  engine candidate matrix.
- [docs/research/inference_and_quantization.md](docs/research/inference_and_quantization.md)
  — runtimes, quantisation, streaming and fine-tuning analysis.
- [docs/security/licenses_and_privacy.md](docs/security/licenses_and_privacy.md) —
  licence matrices, legal analysis, privacy threat model and consent controls.
- [docs/validation.md](docs/validation.md) — reproducible TTS benchmark and quality
  evaluation protocol.
- [docs/decisions/0001-initial-architecture-and-scope.md](docs/decisions/0001-initial-architecture-and-scope.md)
  — ADR 0001: initial architecture and scope.
- [docs/decisions/0002-primary-tts-candidate-and-runtimes.md](docs/decisions/0002-primary-tts-candidate-and-runtimes.md)
  — ADR 0002: primary TTS candidate and runtimes.
- [docs/decisions/0003-openai-speech-contract.md](docs/decisions/0003-openai-speech-contract.md)
  — ADR 0003: OpenAI speech contract (`Accepted`).
- [docs/decisions/0004-m0-approval-and-m1-authorization.md](docs/decisions/0004-m0-approval-and-m1-authorization.md)
  — ADR 0004: formal M0 closure, Q-001..Q-008 resolutions and M1 authorization (`Accepted`).
- [docs/open_questions.md](docs/open_questions.md) — Q-001..Q-008 (resolved in ADR 0004).
- [docs/roadmap.md](docs/roadmap.md) — revised roadmap M0–M10.
- [docs/milestones/m0-research-and-architecture.md](docs/milestones/m0-research-and-architecture.md)
  — M0 specification and acceptance criteria.
- [docs/milestones/m1-cpu-prototype-plan.md](docs/milestones/m1-cpu-prototype-plan.md)
  — M1 CPU prototype plan.
- [docs/benchmarks/m0/m0_probe_report.md](docs/benchmarks/m0/m0_probe_report.md) —
  M0 disposable probe report (not final M1 benchmarks).
- [docs/reviews/m0-audit.md](docs/reviews/m0-audit.md) — independent M0 audit
  (M0-T4), M0-T5 remediation traceability, M0-T6 `PASS` re-verification and Neon
  technical acceptance.

## Licence

Voxforge's own source code is licensed under the **Apache License 2.0**; see
[LICENSE](LICENSE). Model weights, dependencies and voices keep their own licences and
are never redistributed in this repository; see
[docs/security/licenses_and_privacy.md](docs/security/licenses_and_privacy.md) and
[ADR 0004](docs/decisions/0004-m0-approval-and-m1-authorization.md).
