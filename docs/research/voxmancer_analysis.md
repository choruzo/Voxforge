# Análisis de Voxmancer y decisiones de reutilización

Fecha: 2026-12-18. Fuente auditada: `/home/ai/Documentos/Voxmancer` en
`217bc2f4ffa494c0bd7a82b51871f18c611950ce` (solo lectura; sin cambios). Este documento
resume qué patrones de Voxmancer se reutilizan en Voxforge, qué complejidad propia de
STT se descarta y qué capacidades nuevas exige TTS. Las referencias a ficheros de
Voxmancer son rutas de ese repositorio hermano, no enlaces a este repositorio.

## 1. Resumen ejecutivo

Voxmancer es una plataforma de transcripción local con un historial de hitos M0–M8,
decisiones arquitectónicas documentadas y mediciones reproducibles. Voxforge nace
como proyecto hermano de **síntesis de voz en español peninsular**, no como un fork:
comparte disciplina de ingeniería y contratos, pero cambia el problema central
(TTS en lugar de ASR), la modalidad de salida (audio en streaming en lugar de texto) y
la evaluación (calidad de pronunciación/prosodia y clonación consentida en lugar de
WER/CER de transcripción).

De Voxmancer se reutilizan ocho patrones probados y se descartan cinco bloques de
complejidad que solo tienen sentido para transcripción. TTS añade cinco capacidades
propias que no existen en Voxmancer y que se documentan en la arquitectura de
Voxforge.

## 2. Patrones reutilizados

| # | Patrón | Evidencia en Voxmancer | Aplicación en Voxforge |
|---|---|---|---|
| 1 | Monolito modular Python 3.12 con motores **fuera de proceso**; la API nunca importa `torch`, `transformers`, etc.; workers residentes bajo demanda con `idle_timeout` | `AGENTS.md:59-61`, `docs/architecture.md:36-62`, `docs/adr/0001-project-scope.md`, `docs/adr/0003-technology-stack.md`, `docs/adr/0004-inference-strategy.md`, `docs/adr/0015-persistent-engine.md`, `docs/adr/0028-resident-workers.md` | API FastAPI/uvicorn sin `torch`/`onnxruntime`/`torchao`/`pocket_tts`; motor Rust `pocket-tts serve --quantize` como proceso hijo en `127.0.0.1` con puerto dinámico, arranque bajo demanda, `idle_timeout` y apagado limpio |
| 2 | Protocolo adaptador con capacidades declaradas y `/ready`; prohibido `if engine == ...` fuera de adaptadores | `AGENTS.md:74-76`, `docs/architecture.md:142-175` | `Synthesizer` con `supports_streaming`, `supports_voice_cloning`, `supports_quantization`, `sample_rate`, `max_concurrency_per_worker`, `supports_cancel`, `supported_languages`; validado al arrancar y expuesto en `/ready` |
| 3 | Contrato OpenAI estricto y honesto: HTTP 422 para parámetros no soportados, sin simularlos en silencio; validación con cliente oficial OpenAI y proxy LiteLLM contra servidor simulado | `docs/adr/0005-openai-compatibility.md` | `POST /v1/audio/speech` con tabla normativa por parámetro, 422 con códigos estables, pruebas con cliente `openai` y LiteLLM contra motor falso en loopback (ADR 0003 de Voxforge) |
| 4 | Protocolo de benchmark reproducible: «sin fingerprint no es un resultado», métricas ausentes como `null` + `reason` (nunca `0`), bootstrap pareado con semilla fija, separación explícita `cold` vs `warm`, `weighted_rtf` | `docs/benchmark_protocol.md`, `docs/project_status.md` | Adaptado a TTS en [../validation.md](../validation.md): TTFA, RTF/RTFx interno y de pared, `load_time_s`, `voice_state_time_s`, `gen_time_s`, `peak_rss_mb` (`VmHWM`), RSS estacionaria, CPU, hilos, concurrencia, soak, energía con `null`+`reason` |
| 5 | Perfiles de ejecución CPU explícitos, seleccionables por entorno, sin autoajuste oculto | `docs/profiles.md`, `docs/adr/0013-execution-profiles.md` | Perfiles iniciales de Voxforge: `castilian24-q8` (1–2 workers 24L Q8_0 ~1.75 GB RSS cada uno), `eco-6l-q8` (~441 MB RSS) y `benchmark`; la decisión final corresponde a Q-003 |
| 6 | Auth Argon2id con scopes (`read`/`write`/`admin`), verificación fuera del event loop, fail-closed fuera de loopback | `docs/adr/0008-api-key-auth.md` | Mismo modelo para `/api/v1` de administración de voces y claves; loopback sin auth permitido; bind no loopback sin auth impide arrancar |
| 7 | Observabilidad Prometheus/Grafana con semántica `*_available 0` cuando falta una métrica | `docs/observability.md`, `deploy/prometheus/prometheus.yml`, `deploy/grafana/voxmancer.json` | Métricas `voxforge_*` de síntesis (RTF, RTFx, TTFA, cola, RSS de API y worker, cancelaciones, errores, disponibilidad de energía/GPU) y dashboard mínimo; sin etiquetas con texto de usuario |
| 8 | Documentación viva: interna en español, README/código/API en inglés, ADRs numerados, `open_questions.md`, `project_status.md` | `AGENTS.md`, `docs/open_questions.md`, `docs/project_status.md`, `docs/adr/` | Estructura replicada en [../project_status.md](../project_status.md), [../open_questions.md](../open_questions.md), [../decisions/](../decisions/) y [../architecture.md](../architecture.md) |

### 2.1. Lectura de los ADR de Voxmancer aplicables

- `docs/adr/0001-project-scope.md`: fija alcance cerrado, evidencias etiquetadas y la
  regla de no escribir código funcional antes de aprobar M0. Voxforge la mantiene
  literalmente.
- `docs/adr/0003-technology-stack.md`: Python 3.12, FastAPI + Uvicorn, Pydantic v2,
  SQLite/WAL, httpx, `prometheus-client`, `ffmpeg`/`ffprobe` del sistema. Voxforge
  añade `text_norm` y el motor TTS fuera de proceso.
- `docs/adr/0004-inference-strategy.md`: todo motor vive fuera del proceso y declara
  capacidades; el rendimiento se mide, no se supone.
- `docs/adr/0015-persistent-engine.md`: documenta que un motor persistente solo se
  adopta si mejora el rendimiento **y** conserva cancelación, timeouts y supervisión.
  En Voxforge la cancelación por desconexión está en el servidor Rust de Pocket TTS
  (`AtomicBool` en `server.rs`), pero debe verificarse empíricamente en M1.
- `docs/adr/0028-resident-workers.md`: plazas de workers residentes bajo demanda,
  descarga por inactividad (`300 s` por defecto), entorno reducido, puerto local
  dinámico en `127.0.0.1`, verificación del proceso propietario del puerto y
  `PR_SET_PDEATHSIG`. Voxforge lo aplica al worker `pocket-tts serve`.

## 3. Complejidad de Voxmancer descartada

Estos bloques de Voxmancer son específicos de transcripción de audio/vídeo largo y
no se copian en Voxforge:

| Bloque descartado | Dónde está en Voxmancer | Motivo |
|---|---|---|
| Diarización con `pyannote`/`sherpa-onnx` (`analysis`) | `pyproject.toml` extra `diarization`, `docs/adr/0020-diarization.md`, `docs/m6_plan.md` | TTS no tiene hablantes que separar; añade dependencias pesadas y modelos con licencias propias |
| VAD + segmentación en directo por WebSocket de micrófono (`live`) | `docs/adr/0016-live-transcription-protocol.md`, `0017`, `0018`, `0019`, `docs/architecture.md` §4.1 | El streaming de Voxforge es de **salida** (chunks de audio sintetizado), no de entrada de micrófono |
| Índice FTS5 de transcripciones y exports SRT/VTT/MD (`search`, `export`) | `docs/adr/0025-search-and-templates.md`, `docs/architecture.md:101` | No hay transcripciones que indexar ni subtítulos que exportar |
| Extracción/demuxing de vídeo largo con `ffmpeg` (límite 1 GB / 4 h) | `docs/adr/0009-input-limits.md`, `docs/adr/0027-docker-local-media.md` | Voxforge recibe texto y devuelve audio; no ingiere vídeo de usuario |
| Análisis/resúmenes con LLM y contenedor `litellm` en `compose.yaml` | `compose.yaml:118-128`, `docs/adr/0021-llm-integration.md`, `0030-ai-providers.md` | Fuera del alcance de un motor TTS local; LiteLLM solo se usa en tests de contrato del cliente OpenAI |

## 4. Capacidades TTS añadidas por Voxforge

1. **Streaming de chunks de audio de salida y cancelación inmediata.** El servidor Rust
   de Pocket TTS (`rust/src/server.rs` en `kyutai-labs/pocket-tts`, commit
   `046e5cbb9fe36424d36922533b6f93a05ea68aaf` del 2026-12-15) expone `POST /tts` y
   devuelve `Body::from_stream(ReceiverStream)` con WAV en streaming. Cuando el
   cliente se desconecta, `ChannelWriter::write` pone `stop: AtomicBool` a `true` y la
   generación termina en vez de completar para nadie (`server.rs:238-267, 282-305`).
   Voxforge debe medir TTFA y tiempo de parada real en M1.
2. **Normalización de Texto Español (`text_norm`) como módulo crítico de primera
   clase.** Evidencia M0-T1 (`docs/benchmarks/m0/`): la frase cotidiana `S_CAST`
   obtuvo WER `0.00` en Voxmancer/CrispASR+Cohere Nano en las variantes medidas,
   mientras `S_TECH` —con dígitos `422`, decimal `0,35`, sigla de modelo `7730U`,
   acrónimos `HTTP`/`RTF`/`CPU`/`JSON` y anglicismos `Docker`/`Ryzen`— sufrió WER
   `0.60–0.85` con alucinaciones fonéticas como `"vano visa visa"` o `"hijón"`. La
   causa exacta (pronunciación TTS frente a debilidad del ASR) no está aislada sin
   escucha humana; en cualquier caso, el texto tal cual no es suficiente para TTS
   técnico en español. Ver [../architecture.md](../architecture.md) §7.
3. **Catálogo de voces y ciclo de vida del estado KV-cache `.safetensors`.**
   `export-voice` genera un `.safetensors` de `24,976,728` bytes (≈24,98 MB) con el
   estado de voz; la recarga medida fue de `1.3 ms` con `max_abs_diff = 0.0` y
   claves/formas idénticas (evidencia en `probe_results.json`, `castilian_extra`).
   Voxforge exige invalidación por hash del modelo/pesos/config, LRU acotada en RAM,
   borrado por expiración/retención y exclusión estricta de voces `CC-BY-NC`.
4. **Consentimiento y trazabilidad en clonación de voces.** Cada voz clonada necesita
   registro de consentimiento (identidad, fecha, finalidad, alcance, caducidad),
   hash del audio de referencia y del estado exportado, y borrado verificable. Sin
   consentimiento válido no se crea la voz; la clonación queda desactivada por
   defecto hasta M6 (Q-007).
5. **Evaluación dual de calidad.** Retro-transcripción automática con Voxmancer
   (`CrispASR 0.8.57` + `Cohere Transcribe 2.0 Nano` Q4_K, ya verificado por SHA-256
   en M0-T1) para inteligibilidad/omisiones + **escucha humana obligatoria** para
   naturalidad y *distinción* castellana `/θ/` vs `/s/`. Un ASR no puede distinguir
   *seseo* de *distinción* de forma fiable; no se usa como único juez.

## 5. Lo que no se hereda de Voxmancer

- Su configuración de motores ASR (CrispASR, vLLM, transformers de transcripción),
  modelos ASR y datasets FLEURS/MUSAN/AMI como corpus propios de Voxforge.
- Sus valores por defecto, perfiles, roadmap, identificadores de requisitos o
  decisiones de producto (por ejemplo, retención de audio de 24 h de ASR). Voxforge
  define los suyos en [../open_questions.md](../open_questions.md) y
  [../roadmap.md](../roadmap.md).
- El estado de trabajo de Voxmancer (incluidas sus modificaciones locales
  preexistentes en `.opencode/opencode.jsonc`, `AGENTS.md`, `docs/project_status.md`
  y `.opencode/d1-guard.json`). No se copió ningún fichero de estado.

## 6. Referencias primarias de Voxmancer

- `AGENTS.md` — principios, entorno, reglas de código, documentación, seguridad y Git.
- `docs/architecture.md` — monolito modular, motores fuera de proceso, `Transcriber` y
  capacidades declaradas.
- `docs/benchmark_protocol.md` — protocolo v0.2 y correcciones M4 (§19).
- `docs/profiles.md` y `docs/adr/0013-execution-profiles.md` — perfiles CPU.
- `docs/adr/0005-openai-compatibility.md` — contrato OpenAI estricto y LiteLLM.
- `docs/adr/0008-api-key-auth.md` — Argon2id, scopes y fail-closed.
- `docs/adr/0015-persistent-engine.md` y `docs/adr/0028-resident-workers.md` — motor
  persistente y workers residentes con `idle_timeout`.
- `docs/observability.md`, `deploy/prometheus/prometheus.yml`,
  `deploy/grafana/voxmancer.json` — métricas y paneles.
- `docs/open_questions.md`, `docs/project_status.md` — formato de preguntas abiertas
  y estado persistente.
