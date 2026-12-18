# Estado del proyecto

**Última actualización:** 2026-12-18
**Hito activo:** **M1 — Prototipo CPU de síntesis castellana** (autorizado el 2026-12-18).
**Estado de M0:** **CERRADO Y APROBADO (2026-12-18; ver
[ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md)).** M0-T1..M0-T6
completadas (`M0-T4 PASS_WITH_MINOR_NOTES`, `M0-T5` remediación F-01..F-09,
`M0-T6 PASS`), aprobación técnica de Neon concedida y resolución formal de
`Q-001`..`Q-008` por Javier con 8 directivas adicionales (`LICENSE` Apache-2.0, ADRs
`0001`..`0004` en estado `Aceptado`). Resultados M0 clasificados como exploratorios.
**M1-T1:** implementación base, manifiestos/instalador verificable, `text_norm`
desacoplado, adaptador Rust, API/CLI y tests unitarios/de contrato **completados y
en verde**; pendiente de revisión/auditoría. M1-T2 no iniciado; M1 no cerrado ni
aprobado.

**Rama de trabajo activa:** `m1/cpu-prototype` (creada desde el estado final aceptado
de `m0/research-architecture`). `main` intacto en
`a78f45546a4b4b4df2e49ad0c9cc976af7d09c87`; sin `git push`, sin merge, sin tags ni
releases hasta autorización explícita.

## 1. Agentes verificados del entorno

Identificadores observados en el entorno local (2026-12-18); no se registran
credenciales.

| Rol | Nombre | Driver / proveedor | Identificador exacto | Evidencia |
|---|---|---|---|---|
| Orquestación y aprobación | Orchestrator (Neon) | Antigravity | `gemini-4-neon` (alias `antigravity-default`) | `/home/ai/.t3/caches/antigravity.json` (`slug: gemini-4-neon`, «Gemini 4 Neon», default); también existe `slug: gemini-pro-orchestrator-neon`, «Orchestrator (Neon)» |
| Auditoría independiente M0-T4 | Gemini 4 Carbon | Antigravity | `gemini-4-carbon` | `/home/ai/.t3/caches/antigravity.json` (`slug: gemini-4-carbon`) |
| Investigación y matriz M0-T2 | Gemini 4 Hydrogen | Antigravity | `gemini-4-hydrogen` | `/home/ai/.t3/caches/antigravity.json` (`slug: gemini-4-hydrogen`) |
| Implementación M0-T3 | DeepSeek V4 Flash | OpenCode / NaN | `nan/deepseek-v4-flash` | `docs/benchmarks/m0/probe_results.json` → `channel_verification.agent_model_reported_by_runtime` |

Regla operativa: el implementador no se autoconcede el cierre; la auditoría M0-T4
y la re-verificación M0-T6 las hace Carbon y la aprobación corresponde a Neon.
Directiva del propietario (2026-12-18): en auditorías documentales y
re-verificaciones rutinarias usar `thought_level: "medium"` (o Gemini 4 Hydrogen
cuando proceda), reservando `high` para alto riesgo o seguridad crítica.

## 2. Host de referencia verificado

Fuente: [benchmarks/m0/host_fingerprint.json](benchmarks/m0/host_fingerprint.json) y
[benchmarks/m0/m0_probe_report.md](benchmarks/m0/m0_probe_report.md).

| Campo | Valor |
|---|---|
| Hostname | `antares-monitor` |
| OS / kernel | Ubuntu 26.04.1 LTS (Resolute Raccoon) / Linux `7.0.0-48-generic` x86_64 |
| CPU | AMD Ryzen 7 7730U with Radeon Graphics |
| Núcleos / hilos | 8 físicos / 16 lógicos (2 hilos/núcleo, 1 socket) |
| Cachés | L1d 256 KiB ×8, L1i 256 KiB ×8, L2 4 MiB ×8, L3 16 MiB ×1 |
| Flags | `avx`, `avx2`, `fma`, `f16c` = true; `avx512f`, `avx512_vnni`, `amx_tile` = false |
| RAM | `11.885.113.344` B (11,88 GB / ~11,1 GiB); disponible `4.905.553.920` B en la captura |
| Swap | `4.294.963.200` B (4 GiB) |
| Gobernador CPU | `powersave` (amd-pstate-epp; boost=1; no se modificó) |
| Carga media inicial | `0.56 0.29 0.21` |
| RAPL / turbostat | **No legible sin sudo** (`PermissionError` en RAPL; fallo `/dev/cpu/0/msr` y perf). Energía = `null`, `reason: no_permission` |
| Docker | Docker Engine - Community 29.9.2 |
| ffmpeg / ffprobe | 8.0.1-3ubuntu2 (build Ubuntu con `--enable-gpl`; no redistribuir) |
| Python | Sistema 3.14.4; `uv` con 3.11.15 y 3.12.16; sonda en 3.12.16 |
| Token HF | Ausente (`HF_TOKEN` no definido, sin fichero de token) |

## 3. Tareas M0 y evidencias

| Tarea | Estado | Resultado | Evidencia |
|---|---|---|---|
| M0-T1 | Completada | Sondas desechables: Python `pocket-tts 4.0.1` (6 configs × 1T/4T + warm/offline), Rust oficial (12 casos), Voxmancer (12 WAV), 45 WAV verificados, compatibilidad de runtimes | Bruto (solo lectura): `/tmp/voxforge-m0-probe/evidence/`; copias sanitizadas: [benchmarks/m0/probe_results.json](benchmarks/m0/probe_results.json), [host_fingerprint.json](benchmarks/m0/host_fingerprint.json), [runtime_compat.json](benchmarks/m0/runtime_compat.json), [voxmancer_probe.json](benchmarks/m0/voxmancer_probe.json); informe: [benchmarks/m0/m0_probe_report.md](benchmarks/m0/m0_probe_report.md) |
| M0-T2 | Completada | Auditoría de Voxmancer (reutilizar/descartar/añadir) y matrices de licencias/pesos/voces/dependencias verificadas a 2026-12-18 | [research/voxmancer_analysis.md](research/voxmancer_analysis.md), [security/licenses_and_privacy.md](security/licenses_and_privacy.md) |
| M0-T3 | Completada | Fundación documental: `.gitignore`, `.opencode/opencode.jsonc`, `AGENTS.md`, `README.md`, arquitectura, research, seguridad, validación, ADRs 0001–0003, roadmap M0–M10, hitos M0/M1, Q-001..Q-008, informe M0. **Corrección del parser Rust multi-chunk y de campos intercambiados** aplicada a `probe_results.json` y al informe | Todo el árbol `docs/` de esta rama; commit(s) de `m0/research-architecture` |
| M0-T4 | Completada | Auditoría independiente de Gemini 4 Carbon: `PASS_WITH_MINOR_NOTES` (0 CRITICAL, 0 HIGH, 3 MEDIUM, 6 LOW; hallazgos F-01..F-09) | [reviews/m0-audit.md](reviews/m0-audit.md) |
| M0-T5 | Completada | Remediación de F-01..F-09, directiva de recursos en `AGENTS.md`, registro de auditoría/trazabilidad y eliminación de `docs/reviews/.gitkeep` | [reviews/m0-audit.md](reviews/m0-audit.md); commits locales en `m0/research-architecture` |
| M0-T6 | **Completada (`PASS`)** | Re-verificación de M0-T5 por Gemini 4 Carbon (`thought_level: "medium"`): `PASS`, 9/9 remediaciones verificadas, 0 regresiones | [reviews/m0-audit.md](reviews/m0-audit.md) |

### 3.1. Corrección de parser Rust (M0-T3)

`docs/benchmarks/m0/probe_results.json` fue regenerado re-parseando **todas** las
líneas `Generated: (\d+) ms of audio in (\d+) ms` de cada
`/tmp/voxforge-m0-probe/evidence/rust_raw/*.stderr.txt`:

- `internal_rtf = internal_gen_ms_total / internal_audio_ms_total`
- `internal_rtfx = internal_audio_ms_total / internal_gen_ms_total`
- `chunks[]` con `audio_ms`, `gen_ms`, `rtfx`, `reported_rtfx`
- `wall_time_s`, `total_wall_rtf`, `total_wall_rtfx`, `peak_rss_mb` recalculados
  desde `/usr/bin/time -v` del stderr.

Ejemplo verificado: `rust_es24l_castilian_int8_S_TECH` tiene 2 chunks: `5200 ms` de
audio en `1956 ms` (2,66×) + `5600 ms` en `2064 ms` (2,71×) ⇒ `internal_audio_ms_total
= 10800`, `internal_gen_ms_total = 4020`, `internal_rtf = 0.3722`, `internal_rtfx =
2.6866` (no el primer chunk truncado). Los campos antiguos intercambiados
(`internal_gen_ms`, `internal_audio_ms`, `internal_gen_rtf`, `internal_gen_rtfx`) se
eliminaron; el detalle está en `m0_t3_parser_correction` del JSON.

### 3.2. M1-T1 — implementación base (2026-12-18)

Estado: **completada la implementación y las puertas locales; pendiente de
revisión/auditoría independiente.** No cierra M1 ni sustituye M1-T2.

Entregables añadidos en la rama `m1/cpu-prototype`:

- `pyproject.toml` + `uv.lock` + entorno local `.venv` (Python 3.12, Apache-2.0,
  `voxforge 0.1.0a0`) con dependencias runtime mínimas (sin `torch`,
  `transformers`, `onnxruntime`, `torchao` ni `pocket-tts`). `dev` incluye `openai`,
  `pytest`, `pytest-asyncio`, `ruff`, `mypy` y `types-PyYAML`. **No se añadió
  `litellm`** para evitar bloat/conflictos: la interoperabilidad se verifica con el
  SDK oficial `openai` (`AsyncOpenAI` y `OpenAI`) y un proxy HTTP local con `httpx`
  que simula el proveedor `openai` de LiteLLM y conserva los HTTP 422.
- `deploy/models/manifests/`: 4 manifiestos versionados con URL, revisión, licencia,
  tamaño y SHA-256 (`pocket-tts-rust-3.3.0-linux-x86_64.json`,
  `pocket-tts-castilian-24l.json`, `pocket-tts-spanish-6l.json`,
  `voice-alba-casual.json`).
- `src/voxforge/artifacts.py` + `tools/fetch_artifacts.py` (también
  `voxforge fetch-artifacts`): reutiliza cachés locales verificadas o descarga sin
  `HF_TOKEN`, verifica siempre SHA-256 fallando cerrado, instala en
  `.voxforge/artifacts/` (ignorado), genera `castilian-24l.local.yaml` y
  `spanish-6l.local.yaml` sin URL remotas y ejecuta
  `pocket-tts export-voice --config <castilian> alba-mackenna/casual.wav
  voices/alba_castilian24l.safetensors`, escribiendo `voice_manifest.json` con
  `model_weights_sha256`, `config_sha256`, `source_audio_sha256`,
  `voice_state_sha256` y licencia. Ejecución local verificada en modo `--offline`
  (todos los artefactos reutilizados de caché y export con el binario Rust);
  artefactos resultantes fuera de Git.
- `src/voxforge/config.py`: Pydantic Settings v2 con prefijo `VOXFORGE_`, clonación
  desactivada por defecto y `offline_mode=True`.
- `src/voxforge/text_norm/`: módulo desacoplado de motores/API con API tipada
  `normalize_spanish(...)`, diccionario por defecto + carga JSON/YAML, reglas es-ES
  (cardinales/apócope/género, ordinales, decimales, rangos, porcentajes, fechas,
  horas, moneda, unidades, IPs/host:puerto, versiones, códigos mixtos, romanos,
  abreviaturas, siglas IT, términos bilingües), preservación de `¿¡`/puntuación y
  fragmentación respetando `MAX_TOKEN_PER_CHUNK = 50`.
- `src/voxforge/engines/`: protocolo `Synthesizer`, capacidades declaradas, errores
  estables, registro sin ramas por motor fuera de `engines/` y adaptador
  `RustPocketEngine` (subproceso loopback con `--quantize` para Q8_0 u omitido para
  FP32, `RAYON_NUM_THREADS`/`POCKET_TTS_SEED`/`HF_HUB_OFFLINE=1`, verificación
  F-01 de `voice_manifest.json`, `/health`, muestreo `/proc/<pid>/status`,
  `idle_timeout`, `SIGTERM`→`SIGKILL`, sustitución tras muerte, parseo de todas las
  líneas `Generated:` de stderr, retención de cabecera WAV de 44 B hasta el primer
  PCM real, modo PCM sin cabecera, `stream_drain_timeout_s` y `voice_url` para
  voces locales servidas por endpoint interno loopback).
- `src/voxforge/voices/catalog.py`, `synthesis/service.py`,
  `observability/metrics.py`, `api/app.py`, `cli.py`: catálogo estricto con rechazo
  de voces/licencias `CC-BY-NC` y validación por `model_weights_sha256`, servicio
  voces→`text_norm`→motor→métricas, métricas Prometheus (`energy_j` disponible = 0,
  sin etiquetas de usuario), API `/health`, `/ready`, `/metrics`,
  `/api/v1/text/normalize` y `/v1/audio/speech` estricta (ADR 0003: 422 con cuerpo
  OpenAI, cabeceras retenidas hasta el primer PCM, TTFA al primer byte PCM, cierre
  abrupto + métrica ante fallo intra-stream), y CLI `synth`, `normalize`, `serve`,
  `fetch-artifacts`.
- Tests: `tests/unit/` (imports prohibidos AST + `sys.modules`, ≥35 golden tests de
  `text_norm` —129 casos en `test_text_norm.py`, 154 unitarios y 30 de contrato,
  184 recogidos en total—, config/catálogo/manifiestos, integridad de artefactos y
  CLI) y `tests/contract/` (motor falso HTTP asíncrono
  con cabecera WAV temprana, PCM retardado, modo lento/fallo intra-stream; todas las
  filas de ADR 0003, SDK `openai` sync/async, proxy estilo LiteLLM, retención de
  cabeceras, TTFA, cancelación por desconexión, lector lento con timeout de drenaje
  y recuperación, fallo intra-stream + métrica, y contrato del adaptador Rust).
- Verificación local M1-T1 (2026-12-18):
  - `uv run pytest -m "not integration"`: **verde** (todos los tests unitarios y de
    contrato; 100 %).
  - `uv run ruff check src tests tools`: **0 errores**.
  - `uv run ruff format --check src tests tools`: **0 diffs**.
  - `uv run mypy src/voxforge`: **0 errores** en modo estricto.
  - `git ls-files`: sin `.wav`, `.mp3`, `.flac`, `.pcm`, `.safetensors`, `.onnx`,
    `.gguf`, `.pt` ni `.env`; `.voxforge/` y `.venv/` ignorados.
  - Smoke test real rápido (no benchmark): `voxforge synth` con el worker Rust real
    y las configs locales offline funcionó para `spanish-6l` Q8_0 (`lola`) y
    `castilian-24l` Q8_0 (`alba`, verificando `voice_manifest.json`); WAV 24 kHz mono
    s16le válido. Las cifras de este smoke son solo comprobación de funcionamiento y
    no sustituyen al protocolo M1-T2.

## 4. Resumen cuantitativo de las sondas M0

Son **sondas desechables** (`n = 1` por config/frase, 2 frases, un host), no
benchmarks finales de M1. Tablas completas en
[benchmarks/m0/m0_probe_report.md](benchmarks/m0/m0_probe_report.md).

### 4.1. Rust oficial (`generate`, 2026-12-18) — cifras corregidas

Release `v4.0.1`; asset `pocket-tts-3.3.0-x86_64-unknown-linux-gnu.tar.gz`
SHA-256 `9abff0aa…1a0559`, binario `--version` = `pocket-tts 3.3.0`, 24.634.728 B.
Todos los 12 casos exit 0.

| Caso | internal_audio_ms_total | internal_gen_ms_total | internal_rtf | internal_rtfx | peak_rss_mb |
|---|---:|---:|---:|---:|---:|
| 6L FP32 S_CAST | 6320 | 1725 | 0.2729 | 3.6638 | 652.43 |
| 6L FP32 S_TECH | 12160 | 3283 | 0.2700 | 3.7039 | 714.15 |
| 6L Q8_0 S_CAST | 6400 | 983 | 0.1536 | 6.5107 | 441.33 |
| 6L Q8_0 S_TECH | 10640 | 1494 | 0.1404 | 7.1218 | 441.21 |
| 24L base FP32 S_CAST | 6320 | 5306 | 0.8396 | 1.1911 | 1949.30 |
| 24L base FP32 S_TECH | 8960 | 7814 | 0.8721 | 1.1467 | 1949.04 |
| 24L base Q8_0 S_CAST | 6320 | 2134 | 0.3377 | 2.9616 | 1102.96 |
| 24L base Q8_0 S_TECH | 9440 | 3187 | 0.3376 | 2.9620 | 1103.07 |
| Castilian 24L FP32 S_CAST | 6960 | 5930 | 0.8520 | 1.1737 | 2583.06 |
| Castilian 24L FP32 S_TECH | 10560 | 8995 | 0.8518 | 1.1740 | 2583.43 |
| Castilian 24L Q8_0 S_CAST | 6640 | 2273 | 0.3423 | 2.9212 | 1752.71 |
| Castilian 24L Q8_0 S_TECH | 10800 | 4020 | 0.3722 | 2.6866 | 1752.57 |

### 4.2. Python `pocket-tts 4.0.1` (cold, 1T / 4T)

| Config | RTFx S_CAST 1T | RTFx S_CAST 4T | Peak RSS MB (1T/4T) | Nota |
|---|---:|---:|---:|---|
| 6L FP32 | 2.5921 | 2.6764 | 1000.17 / 1000.25 | — |
| 6L torchao INT8 | 1.0724 | 1.9682 | 1000.06 / 1001.16 | Regresión ~2× vs FP32 en 1T |
| 24L base FP32 | 0.8679 | 0.8901 | 2292.04 / 2297.54 | Más lento que tiempo real |
| Castilian 24L FP32 | 0.8700 | 0.8994 | 2909.54 / 2934.63 | Más lento que tiempo real |
| Castilian 24L torchao INT8 | 0.2915 | 0.6323 | 2939.87 / 2939.69 | Regresión ~3× vs FP32, RSS igual |

Otros hechos: `tokenizers 1.0.0` rompe `pocket-tts 4.0.1` (fijado `0.23.3`);
`pocket-tts` fija `torch.set_num_threads(1)` al importar; warm vs cold idéntico
(WAV SHA-256 idéntico); offline con red bloqueada OK y WAV idéntico en 6L INT8 y
Castilian 24L INT8; exportación de estado de voz `.safetensors` = 24.976.728 B,
recarga 1,3 ms, `max_abs_diff = 0.0`; snapshot `voice_state_time_s` castilian 24L
FP32 1T = 3.02 s, torchao 1T = 22.22 s (no repetido, primera cuantización).

### 4.3. Retro-transcripción Voxmancer (CrispASR 0.8.57 + Cohere Nano Q4_K)

- `S_CAST`: WER 0.00 / CER 0.0000 en las 6 variantes medidas (`py_es6l_int8`,
  `py_es24l_base_int8`, `py_es24l_castilian_fp32/int8`,
  `rust_es24l_castilian_fp32/int8`).
- `S_TECH`: WER 0.60–0.85 / CER 0.67–0.77 en las 6 variantes medidas
  (`py_es6l_int8` 0.70, `py_es24l_base_int8` 0.60, `py_es24l_castilian_fp32` 0.70,
  `py_es24l_castilian_int8` 0.85, `rust_es24l_castilian_fp32` 0.70,
  `rust_es24l_castilian_int8` 0.85).
- Causa no aislada entre TTS y ASR (alucinaciones tipo «vano visa visa», «hijón»);
  exige escucha humana y segundo ASR. Motiva `text_norm` (Q-005) y evaluación dual.
- 45 WAV bajo `outputs/`: todos `pcm_s16le`, 24 kHz, mono, `ffprobe` válido y RMS no
  nulo. Ningún binario copiado al repo.

### 4.4. Conclusiones técnicas M0

1. La única ruta verificada más rápida que tiempo real para el fine-tune castilian
   24L en este CPU es el binario Rust oficial con `--quantize` Q8_0 (`internal_rtfx`
   2,69–2,92; RSS pico ~1,75 GB).
2. El perfil eco 6L Q8_0 da `internal_rtfx` 6,51–7,12 con ~441 MB RSS.
3. Python FP32 con `tokenizers<1` sirve como referencia/exportación/diagnóstico, no
   como motor runtime; `torchao` INT8 es regresivo sin Triton.
4. No existe GGUF/ONNX castilian precompilado; GGUF existe para `spanish_24l`
   oficial (`Serveurperso`, Q8_0 379 MB / Q4_K_M 229 MB) y 6L (`audio.cpp`/CrispASR).
5. `text_norm` es crítico: `S_TECH` no se entiende bien con texto crudo (WER
   0,60–0,85).
6. El servidor Rust (`/tts`, streaming, `AtomicBool` de cancelación) está en código
   pero no se probó en M0 por HTTP ni offline; es objetivo M1.
7. Licencias: pesos `CC-BY-4.0 + Prohibited use` (Kyutai/InferenceKey) en tensión con
   OSI/CC-BY; `piper1-gpl`, `espeak-ng` y `ffmpeg --enable-gpl` son fronteras GPL;
   voces `CC-BY-NC` excluidas.

## 5. Preguntas abiertas (M0 resueltas en ADR 0004)

Todas las preguntas `Q-001`..`Q-008` de M0 fueron aprobadas con precisiones por el
propietario el 2026-12-18. Ver detalle completo en
[open_questions.md](open_questions.md) y
[ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).

| ID | Decisión aprobada (2026-12-18) | Registro |
|---|---|---|
| Q-001 | Apache-2.0 para código propio; separación estricta; no redistribuir pesos/voces; revisión legal obligatoria pre-distribución | ADR 0004, ADR 0001 |
| Q-002 | Docs internos en español; README/código/logs/API en inglés | ADR 0004, ADR 0001 |
| Q-003 | Rust principal M1 (Castilian 24L Q8_0 default, Spanish 6L Q8_0 eco); Python FP32 solo referencia/auxiliar; selección final en M2/M3 | ADR 0004, ADR 0002 |
| Q-004 | Sin `HF_TOKEN` por defecto; descargas explícitas con SHA-256; operación completamente offline tras instalar | ADR 0004, ADR 0002 |
| Q-005 | `text_norm` español de primera clase desacoplado del motor, con diccionarios configurables, IPs, versiones, fechas, unidades y bilingüe | ADR 0004, ADR 0001 |
| Q-006 | Contrato OpenAI estricto (HTTP 422); validar SDK OpenAI y LiteLLM | ADR 0004, ADR 0003 |
| Q-007 | Clonación desactivada por defecto; excluir voces incompatibles (`CC-BY-NC`) | ADR 0004, ADR 0001 |
| Q-008 | Cierre formal M0 e inicio M1 en `m1/cpu-prototype`; commits locales autorizados; `main`/push/merge/tags/releases restringidos | ADR 0004 |

## 6. Bloqueos y riesgos actuales

| ID | Bloqueo/riesgo | Impacto | Mitigación / siguiente acción |
|---|---|---|---|
| B-01 | ~~M0-T6 (re-verificación) sin realizar~~ | **Resuelto (`M0-T6 PASS`)** | Verificado por Gemini 4 Carbon (`thought_level: "medium"`) → [reviews/m0-audit.md](reviews/m0-audit.md) |
| B-02 | ~~Q-001..Q-008 sin resolver~~ | **Resuelto (2026-12-18)** | Aprobado por Javier con 8 directivas adicionales → [ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md) |
| R-01 | Evidencia M0 con `n=1` y 2 frases | Conclusión preliminar | No usarla como benchmark M1; M1 exige 5 reps, set mínimo, IC |
| R-02 | Causa de `S_TECH` no aislada | Diagnóstico incierto | Evaluación dual (escucha humana + ASR auxiliar + segundo ASR si posible) |
| R-03 | `serve`/offline Rust no probados | Riesgo en M1 | AC M1 específicos (streaming, cancelación, offline, RSS) |
| R-04 | Licencia de pesos y voces | Riesgo legal/distribución | Q-001/Q-007; no redistribuir pesos; excluir NC |
| R-05 | RAPL/turbostat no legibles sin sudo | Sin energía medida | Reportar `null` + `no_permission`; no usar 0 |
| R-06 | Discrepancia v4.0.1 vs binario 3.3.0 | Reproducibilidad | Fijar SHA-256 del tarball y del binario; registrar en fingerprint |
| R-07 | Evidencia bruta en `/tmp` | Posible pérdida | Copias JSON sanitizadas en repo + hashes; regenerar desde scripts si hace falta |

## 7. Próximos pasos exactos

1. **M1-T1 (`m1/cpu-prototype`, DeepSeek V4 Flash):** **implementación completada y
   en verde** (2026-12-18); pendiente de revisión/auditoría independiente.
2. **M1-T2 (`m1/cpu-prototype`, DeepSeek V4 Flash):** ejecutar pruebas reales en CPU
   (`serve` streaming, TTFA `byte > 44`, cancelación, `slow-reader`, offline),
   protocolo reproducible (warmup, 5 reps, semillas, hilos, dispersión), comparativa
   **FP32 vs Q8_0** (rendimiento y calidad acústica con Voxmancer + pack de escucha
   humana ciega).
3. **M1-T3 / M1-T4:** auditoría independiente de M1 por Gemini 4 Carbon
   (`thought_level: "medium"` para revisión documental o según riesgo), remediación si
   aplica y revisión final de Neon.

## 8. Mapa de documentación viva

- [../README.md](../README.md) — README público (inglés).
- [../AGENTS.md](../AGENTS.md) — reglas operativas.
- [architecture.md](architecture.md) — arquitectura propuesta.
- [research/voxmancer_analysis.md](research/voxmancer_analysis.md) — análisis Voxmancer.
- [research/tts_candidates.md](research/tts_candidates.md) — matriz de candidatos.
- [research/inference_and_quantization.md](research/inference_and_quantization.md) —
  runtimes y cuantización.
- [security/licenses_and_privacy.md](security/licenses_and_privacy.md) — licencias,
  privacidad y consentimiento.
- [validation.md](validation.md) — protocolo de benchmarks y calidad.
- [decisions/0001-initial-architecture-and-scope.md](decisions/0001-initial-architecture-and-scope.md),
  [decisions/0002-primary-tts-candidate-and-runtimes.md](decisions/0002-primary-tts-candidate-and-runtimes.md),
  [decisions/0003-openai-speech-contract.md](decisions/0003-openai-speech-contract.md),
  [decisions/0004-m0-approval-and-m1-authorization.md](decisions/0004-m0-approval-and-m1-authorization.md)
  — ADRs aceptados.
- [open_questions.md](open_questions.md) — Q-001..Q-008.
- [roadmap.md](roadmap.md) — M0–M10.
- [milestones/m0-research-and-architecture.md](milestones/m0-research-and-architecture.md),
  [milestones/m1-cpu-prototype-plan.md](milestones/m1-cpu-prototype-plan.md) —
  hitos M0 y M1.
- [benchmarks/m0/m0_probe_report.md](benchmarks/m0/m0_probe_report.md) — informe de
  sondas M0.
- [reviews/m0-audit.md](reviews/m0-audit.md) — auditoría M0-T4, remediación M0-T5,
  re-verificación M0-T6 (`PASS`) y aprobación técnica de Neon.
