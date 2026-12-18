# Hito M0 — Investigación, viabilidad, arquitectura y planificación

Estado: **CERRADO Y APROBADO (2026-12-18; ver
[ADR 0004](../decisions/0004-m0-approval-and-m1-authorization.md)).** M0-T4 devolvió
`PASS_WITH_MINOR_NOTES`, M0-T5 aplicó la remediación de F-01..F-09, M0-T6 verificó
`PASS` (`9/9` hallazgos resueltos), Orchestrator (Neon) concedió aprobación técnica
y el propietario (Javier) resolvió `Q-001`..`Q-008` autorizando el cierre formal de
M0 y el inicio inmediato de M1 en la rama `m1/cpu-prototype`.

## 1. Objetivo

Reducir la incertidumbre técnica, legal y de producto antes de escribir código de
producción:

- Verificar empíricamente si Pocket TTS y sus runtimes son viables en CPU en el host
  objetivo (Ryzen 7 7730U, ~11,1 GiB, AVX2 sin AVX-512) para español castellano.
- Auditar Voxmancer para reutilizar patrones probados sin arrastrar complejidad STT.
- Separar y verificar licencias de motores, dependencias, pesos y voces, incluyendo
  la tensión `CC-BY-4.0 + Prohibited use`.
- Fijar arquitectura propuesta, protocolo de validación, roadmap M0–M10, hitos M0/M1
  y preguntas abiertas Q-001..Q-008.
- Producir documentación viva que permita retomar el proyecto en frío y auditarse de
  forma independiente.

## 2. Alcance

- Sondas desechables M0-T1: Python `pocket-tts 4.0.1` (6L/24L base, castilian 24L,
  FP32 y torchao INT8, 1 hilo y 4 hilos, frío/caliente/offline), binario Rust oficial
  (12 casos, FP32 y `--quantize`, `generate`), retro-transcripción con Voxmancer
  (`CrispASR 0.8.57` + `Cohere Transcribe 2.0 Nano Q4_K`), verificación de 45 WAV.
- Inspección read-only de runtimes alternativos vía GitHub/HF API y código fuente
  (sherpa-onnx, GGML/GGUF, ONNX C++, Candle).
- Auditoría de Voxmancer y matriz de licencias M0-T2.
- Redacción M0-T3: `.gitignore`, `.opencode/opencode.jsonc`, `AGENTS.md`, `README.md`,
  `docs/project_status.md`, `docs/architecture.md`, `docs/research/*`,
  `docs/security/licenses_and_privacy.md`, `docs/validation.md`, ADRs 0001–0003,
  `docs/open_questions.md`, `docs/roadmap.md`, hitos M0/M1, evidencias JSON
  sanitizadas y `m0_probe_report.md`.
- Corrección obligatoria del parser Rust multi-chunk.

## 3. Exclusiones

- Código de producción en `src/` o prototipo funcional.
- Entrenamiento/fine-tuning, conversión GGUF/ONNX ejecutada, clonación habilitada.
- UI, Docker, releases, publicación, `git push`, merge o commits en `main`.
- `sudo`, instalaciones globales, cambios de gobernador/drivers/kernel.
- Modificar `/home/ai/Documentos/Voxmancer` o `/tmp/voxforge-m0-probe/evidence/`.
- Commitear `.wav`, `.safetensors`, `.onnx`, `.gguf`, `.pt`, `.env` o secretos.

## 4. Dependencias

| Dependencia | Estado | Nota |
|---|---|---|
| Evidencia bruta M0-T1 | Disponible (solo lectura) | `/tmp/voxforge-m0-probe/evidence/` |
| Auditoría M0-T2 | Disponible | Gemini 4 Hydrogen, verificada 2026-12-18 |
| Voxmancer repo | Solo lectura | `/home/ai/Documentos/Voxmancer` @ `217bc2f4…` |
| Red / HF / GitHub | Usada solo en M0-T1 para descargas/inspección | Sin token HF; pesos gated fallan 401 |
| Auditoría M0-T4 | Completada | Gemini 4 Carbon (`gemini-4-carbon`): `PASS_WITH_MINOR_NOTES` (0 CRITICAL, 0 HIGH, 3 MEDIUM, 6 LOW; F-01..F-09) |
| Remediación M0-T5 | Completada | DeepSeek V4 Flash (`nan/deepseek-v4-flash`): F-01..F-09 corregidos y trazados en `docs/reviews/m0-audit.md` |
| Re-verificación M0-T6 | Completada (`PASS`) | Gemini 4 Carbon (`gemini-4-carbon`) con `thought_level: "medium"` |
| Aprobación técnica | Completada | Orchestrator Neon (`gemini-4-neon`), 2026-12-18 |
| Decisión estratégica propietario | **Completada (Aprobada)** | Javier: `Q-001`..`Q-008` y 8 directivas registradas en `ADR 0004`; cierre de M0 y apertura de M1 autorizados |

## 5. Entregables

- [x] Repositorio: `.gitignore`, `.opencode/opencode.jsonc`, `AGENTS.md`, `README.md`.
- [x] Estado vivo: `docs/project_status.md`.
- [x] Arquitectura: `docs/architecture.md`.
- [x] Investigación: `docs/research/voxmancer_analysis.md`,
  `docs/research/tts_candidates.md`, `docs/research/inference_and_quantization.md`.
- [x] Seguridad y licencias: `docs/security/licenses_and_privacy.md`.
- [x] Validación: `docs/validation.md`.
- [x] ADRs propuestos: `docs/decisions/0001..0003`.
- [x] Planificación: `docs/roadmap.md`, este documento,
  `docs/milestones/m1-cpu-prototype-plan.md`, `docs/open_questions.md`.
- [x] Evidencias M0: `docs/benchmarks/m0/{host_fingerprint,probe_results,runtime_compat,voxmancer_probe}.json`
  y `docs/benchmarks/m0/m0_probe_report.md`.
- [x] Auditoría independiente M0-T4 (`docs/reviews/m0-audit.md`) con veredicto
  `PASS_WITH_MINOR_NOTES` y hallazgos F-01..F-09.
- [x] Remediación M0-T5 de F-01..F-09 y sección de trazabilidad en
  `docs/reviews/m0-audit.md`; `docs/reviews/.gitkeep` eliminado.
- [x] Re-verificación independiente M0-T6 (`thought_level: "medium"`) completada con
  `PASS` y registrada en `docs/reviews/m0-audit.md`.
- [x] Aprobación técnica registrada por Orchestrator (Neon).
- [x] Decisión estratégica del propietario (Javier) sobre `Q-001`..`Q-008` y cierre
  formal de M0 con apertura de M1 (`ADR 0004`, `LICENSE` Apache-2.0).

## 6. Criterios de aceptación verificables

| ID | Criterio | Evidencia | Estado |
|---|---|---|---|
| M0-AC-01 | Cada capacidad está etiquetada `confirmado`/`experimental`/`pendiente`/`no soportado` con fuente primaria | `docs/research/*.md`, `runtime_compat.json` | Cumplido (sujeto a auditoría) |
| M0-AC-02 | `probe_results.json` Rust coincide 1:1 con todos los stderr (multi-chunk y campos corregidos) y con el informe | Script de verificación M0-T3, `m0_probe_report.md` | Cumplido |
| M0-AC-03 | JSON/JSONC válidos, enlaces relativos válidos, sin binarios ni secretos en Git | Verificaciones automáticas M0-T3 | Cumplido |
| M0-AC-04 | Q-001..Q-008 con Contexto, Opciones, Consecuencias, Qué bloquea y Recomendación | `docs/open_questions.md` | Cumplido |
| M0-AC-05 | Roadmap M0–M10 con las 10 secciones obligatorias en cada hito | `docs/roadmap.md` | Cumplido |
| M0-AC-06 | Plan M1 con AC ejecutables (M1-AC-01..AC-12) alineados a Rust `--quantize`, `text_norm`, CLI/servicio, benchmark y Voxmancer | `docs/milestones/m1-cpu-prototype-plan.md` | Cumplido |
| M0-AC-07 | Auditoría independiente M0-T4, remediación M0-T5, re-verificación M0-T6 y aprobación registradas | `docs/reviews/m0-audit.md`, `docs/project_status.md`, `docs/decisions/0004-m0-approval-and-m1-authorization.md` | **Cumplido** (`M0-T6 PASS`, aceptación técnica Neon y cierre formal aprobado por Javier) |

## 7. Plan de pruebas

1. Verificar JSON/JSONC de todo el repo (strip de comentarios para `.jsonc`).
2. Comprobar que todos los enlaces Markdown relativos en `README.md`, `AGENTS.md` y
   `docs/**/*.md` resuelven a ficheros reales del repo.
3. `git ls-files` sin `.wav`, `.mp3`, `.flac`, `.pcm`, `.safetensors`, `.onnx`,
   `.gguf`, `.pt`, `.env` ni ficheros grandes accidentales.
4. Verificación programática Rust: re-parsear cada `rust_raw/*.stderr.txt`, comparar
   `chunks`, `internal_audio_ms_total`, `internal_gen_ms_total`, `internal_rtf`,
   `internal_rtfx`, `total_wall_rtf`, `peak_rss_mb` con `probe_results.json` y con las
   tablas del informe.
5. Verificar que cada hito `M0..M10` del roadmap contiene las 10 secciones numeradas.
6. `git status` limpio y revisión de `git log --oneline --stat main..HEAD`.
7. Auditoría independiente M0-T4: revisión adversarial de coherencia, licencias,
   afirmaciones no soportadas y reproducibilidad.
8. Verificaciones M0-T5 tras la remediación: JSON/JSONC válidos (con denylist
   reforzada), 100 % de enlaces relativos válidos, `git ls-files` sin
   binarios/secretos, consistencia numérica Markdown vs JSON M0, roadmap con 10
   secciones por hito y `git status` limpio.
9. Re-verificación M0-T6 por Gemini 4 Carbon (`thought_level: "medium"`).

## 8. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Sondas con `n=1` y dos frases | Conclusiones preliminares | Marcadas como desechables; M1 exige 5 reps + IC + set mínimo |
| Causa de `S_TECH` no aislada entre TTS y ASR | Diagnóstico incierto | Evaluación dual con escucha humana y segundo ASR si disponible |
| Pesos `CC-BY-4.0 + Prohibited use` | Bloqueo legal/distribución | Q-001, no redistribuir pesos, revisión legal M7 |
| Rust `serve`/offline no probados en M0 | Sorpresas en M1 | AC específicos M1 (streaming, cancelación, offline) |
| Discrepancia versión release v4.0.1 vs binario 3.3.0 | Reproducibilidad | Fijar SHA-256 del tarball/binario |
| RAPL no legible sin sudo | Sin energía medida | `null` + `no_permission`, nunca 0 |
| Evidencia bruta en `/tmp` | Pérdida si se limpia | Copias JSON sanitizadas en repo + hashes en informe |

## 9. Evidencias requeridas

- `docs/benchmarks/m0/probe_results.json` (corregido), `host_fingerprint.json`,
  `runtime_compat.json`, `voxmancer_probe.json`.
- `docs/benchmarks/m0/m0_probe_report.md` con comandos, hashes y limitaciones.
- Hashes SHA-256 de pesos, config, tokenizer, voz y binario Rust.
- Salidas de las verificaciones automáticas M0-T3 (JSON, enlaces, Git, Rust, roadmap).
- `docs/reviews/m0-audit.md` con veredicto M0-T4, remediación M0-T5 trazada por
  hallazgo y bloque de re-verificación M0-T6 completado.
- Registro de aprobación/resolución de Q-001..Q-008 en `docs/project_status.md`.

## 10. Condiciones de cierre

M0 se considerará cerrado solo cuando:

1. La auditoría independiente M0-T4 (`docs/reviews/m0-audit.md`) esté realizada y la
   remediación M0-T5 de sus hallazgos esté re-verificada en M0-T6, sin bloqueos
   críticos abiertos.
2. El propietario/Neon haya resuelto Q-001..Q-008 (al menos Q-001..Q-005 y Q-008)
   con decisión registrada.
3. Los criterios M0-AC-01..M0-AC-07 estén cumplidos.
4. El repositorio esté limpio en la rama `m0/research-architecture`, sin secretos ni
   binarios, y `docs/project_status.md` refleje el cierre.
5. Neon apruebe explícitamente el cierre y autorice M1.
