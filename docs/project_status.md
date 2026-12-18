# Estado del proyecto

**Última actualización:** 2026-12-18
**Hito activo:** **M2 — Normalización v1, backend modular y contrato OpenAI** (autorizado el 2026-12-18 en [ADR 0005](decisions/0005-m1-approval-baseline-and-m2-authorization.md)).
**Estado de M0:** **CERRADO Y APROBADO (2026-12-18; ver
[ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md)).** Resultados M0 clasificados como exploratorios.
**Estado de M1:** **CERRADO Y APROBADO (2026-12-18; ver
[ADR 0005](decisions/0005-m1-approval-baseline-and-m2-authorization.md) e
[informe de cierre M1](milestones/m1-closure-report.md)).** Completadas `M1-T1`,
`M1-T2` (`M1-E01` `2026-12-18T13-43-40Z`), `M1-T3a`, auditoría independiente `M1-T3`
(GLM 5.3 Flash, `PASS_WITH_MINOR_NOTES`), remediación `M1-T4` y re-verificación
independiente `M1-T5` (GLM 5.3 Flash, **`PASS`** sobre `3d9f2b1`), aprobación
técnica de Orchestrator (Neon) y cierre formal del Product Owner (Javier) resolviendo
`M1-AC-10` (aprobación cualitativa tras escucha, sin puntuaciones/MOS inventados) y
`M1-AC-11` (combinación B+C: `VmHWM` arranque `≤ 700 MB`, RSS estable `≤ 600 MB`,
objetivo M3 `≤ 600 MB` + 7 ejes de investigación). Los resultados `M1-E01` quedan
fijados como la **primera línea base reproducible de Voxforge** (con sus evidencias
brutas preservadas sin modificación; ver [3.6](#36-cierre-formal-de-m1-y-línea-base-reproducible-m1-e01-2026-12-18)
y [reviews/m1-audit.md](reviews/m1-audit.md)).

**Rama de trabajo activa:** `m2/text-norm-and-api` (creada tras el cierre formal de M1
en `m1/cpu-prototype`). `main` intacto en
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
| Implementación M0-T3 / M0-T5 | DeepSeek V4 Flash | OpenCode / NaN | `nan/deepseek-v4-flash` | `docs/benchmarks/m0/probe_results.json` → `channel_verification.agent_model_reported_by_runtime` |
| Validación y auditoría independiente habitual (M1) | GLM 5.3 Flash | OpenCode / NaN | `nan/glm5.3-flash` | `AGENTS.md` §2 (directiva del propietario 2026-12-18); `M1-T3` con `variant: "xhigh"` y `M1-T5` |

Regla operativa: el implementador no se autoconcede el cierre; la auditoría M0-T4
y la re-verificación M0-T6 las hace Carbon y la aprobación corresponde a Neon. En M1
las auditorías independientes habituales (`M1-T3`, `M1-T5`) las ejecuta GLM 5.3 Flash
y la aprobación técnica final corresponde a Orchestrator (Neon).
Directivas del propietario (2026-12-18): (histórica M0) en auditorías documentales y
re-verificaciones rutinarias de Gemini 4 Carbon usar `thought_level: "medium"` (o
Gemini 4 Hydrogen cuando proceda), reservando `high` para alto riesgo o seguridad
crítica; (vigente M1) para validar el trabajo y realizar auditorías independientes
habituales usar `GLM 5.3 Flash` (`nan/glm5.3-flash`) en OpenCode/NaN con el `variant`
adecuado, reservando los modelos de Google/Antigravity para arquitectura,
orquestación y tareas complejas.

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

### 3.3. M1-T2 — integración real, benchmark y evaluación (2026-12-18)

Estado: **entregables ejecutados y medidos; M1 ABIERTO / pendiente de re-verificación
independiente `M1-T5` (la auditoría `M1-T3` fue ejecutada después por GLM 5.3 Flash,
`PASS_WITH_MINOR_NOTES`; ver §3.5), escucha humana `M1-AC-10`, decisión sobre
`M1-AC-11` y aprobación.** Todas las cifras siguientes
proceden de `docs/benchmarks/m1/M1-E01/2026-12-18T13-43-40Z/{fingerprint,summary,quality_summary}.json`
y del informe generado automáticamente
[`docs/benchmarks/m1/m1_report.md`](benchmarks/m1/m1_report.md); no se copian a mano
al informe.

Entregables añadidos en `m1/cpu-prototype`:

- `tests/integration/test_rust_worker_real.py`: tests marcados `integration` con
  worker Rust real (`serve --quantize` y FP32), Castilian 24L Q8_0/FP32 y Spanish
  6L Q8_0, CLI real `voxforge synth`, validación `ffprobe`/`ffmpeg volumedetect` de
  WAV/PCM, streaming/TTFA (`byte > 44` WAV, `byte > 0` PCM), `X-Voxforge-TTFA-Ms`,
  cabecera WAV streaming coherente, backpressure `slow-reader`, cancelación por
  desconexión con latencia y cero huérfanos, y offline estricto con `strace` +
  `HF_HUB_OFFLINE=1` + proxies inválidos. (8 tests, verdes en la puerta final.)
- `tools/bench/phrases_m1.json` (12 frases con `id`, `category`, `raw_text`,
  `spoken_reference`, `subset` core/ablation, incluida `P12_LONG_FORM` diseñada para
  >25 s de audio y fragmentación a 50 tokens) y
  `tools/bench/m1_custom_dictionary.json` (diccionario configurable para P11).
- `tools/bench/run_m1.py` (runner reproducible, fingerprint sanitizado sin UUID raíz,
  warmups aparte, 5 reps, semilla 1234, bootstrap 1000/20261218, energía
  `null`/`no_permission`), `tools/bench/score_m1.py` (CrispASR + Cohere Nano Q4_K
  solo lectura, WER/CER, comparaciones pareadas bootstrap, diagnóstico acústico y
  pack ciego), `tools/bench/report_m1.py` y `tools/bench/m1_common.py` /
  `python_ref_m1.py`.
- `docs/benchmarks/m1/M1-E01/2026-12-18T13-43-40Z/`: `fingerprint.json`,
  `results.jsonl` (212 filas medidas), `warmups.jsonl` (21 calentamientos
  excluidos), `summary.json`, `quality_summary.json`. WAVs y pack ciego fuera de
  Git bajo `artifacts/m1/E01/2026-12-18T13-43-40Z/` y
  `artifacts/m1/listening_pack/` (18 muestras `SAMPLE_01.wav`..`SAMPLE_18.wav`,
  clave solo en `artifacts/m1/listening_pack/blind_key.json`).
- `docs/benchmarks/m1/human_listening_sheet.md`: hoja ciega en español con estados
  `pendiente_escucha_humana` y columnas vacías (sin puntuaciones inventadas).
- `src/voxforge/text_norm/rules.py` + `tests/unit/test_text_norm.py`: correcciones
  mínimas descubiertas por el corpus (`14:30 h`, `la versión v2.14.3`,
  `capítulo IV`, `Carlos III`, `Isabel II`) con tests golden nuevos.

Resultados clave medidos (run `2026-12-18T13-43-40Z`, `elapsed_s = 1384.329`):

| Medida | Valor medido (JSON) |
|---|---|
| Castilian 24L Q8_0 (`n=60`, 12 frases, 4 hilos) | `internal_rtf` mediana `0.345499` (`internal_rtfx` `2.894363`), `wall_rtf` mediana `0.343470` (IQR `0.013096`, IC95 bootstrap `[0.339217, 0.347823]`), `weighted_rtf` `0.345985`, `ttfa_s` mediana `0.260502`/p95 `0.419292`, `P01_S_CAST` p50 TTFA `0.238960 s` (≤ 2,0 s), peak RSS `1748.31 MB`, hilos reales 20–21 |
| Castilian 24L FP32 (`n=30`, 6 frases core) | `internal_rtf` mediana `0.855851`, `wall_rtf` mediana `0.847737`, `weighted_rtf` `0.849119`, `ttfa_s` mediana `0.337460`, peak RSS `2579.05 MB` |
| Spanish 6L Q8_0 eco (`n=30`, 6 frases core) | `internal_rtf` mediana `0.147328`, `wall_rtf` mediana `0.148827`, `ttfa_s` mediana `0.094701`, peak RSS **`631.32 MB`** |
| Barrido de hilos Q8_0 (core `P01/P02/P12`) | `wall_rtf` mediana: 1 hilo `0.545154`, 2 hilos `0.381538`, 4 hilos `0.350273`; hilos reales 17–21 según `RAYON_NUM_THREADS` |
| Frío `cold_uncontrolled` (`n=3` cada uno) | Castilian 24L Q8: `load_time_s` `0.989466`, `voice_state_time_s` `0.027239`, primer `ttfa_s` `0.391016`, primer `wall_rtf` `0.388706`; Spanish 6L Q8: `0.335547`, `0.009600`, `0.200197`, `0.176675` |
| Referencia auxiliar Python FP32 (Q-003, `n=6`: 3 reps P01/P02) | `wall_rtf` mediana `1.146301`, `ttfa_s` `0.783998`, peak RSS `2933.62 MB`, `internal_rtf = null` (`not_supported`) |
| Retro-transcripción auxiliar (212 muestras) | WER/CER corpus: Castilian 24L Q8 `0.398000`/`0.344232`; `text_norm` OFF `0.618100`/`0.503037`; FP32 `0.392070`/`0.324597`; Spanish 6L Q8 `0.386784`/`0.320968` |
| `text_norm` OFF vs ON (7 frases pareadas, bootstrap por frase) | ΔWER (OFF−ON) medio `0.134331` IC95 `[0.061654, 0.211905]`; ΔCER medio `0.058389` IC95 `[-0.001363, 0.132743]` (cruza 0); `P02_S_TECH` WER OFF `0.815789` → ON `0.784211` (reducción 3,9 %) |
| Q8_0 vs FP32 (6 frases core) | ΔWER (Q8−FP32) `0.003367` IC95 `[0.0, 0.007071]`; ΔCER `0.004139` IC95 `[0.000208, 0.008145]`; diagnóstico acústico: Δduración mediana `0.0 s`, Δ`mean_volume` `+0.5 dB`, Δ`max_volume` `-0.1 dB`, 0 clips y 0 silencios anómalos en ambos |
| Verificación runtime | streaming 165 muestras HTTP: 100 % primer chunk antes de completar y cabeceras WAV coherentes, delta máx cabecera TTFA-cliente `0.010739 s`; PCM OK; cancelación `0.032032 s` y 0 huérfanos; `slow-reader` timeout observado `21.6037 s` (drain 0,5 s), métrica de error +1, siguiente petición OK, mismo PID; offline `strace`: 0 líneas `connect()` externas; 233 WAV validados (24 kHz mono s16le, RMS no nulo) |

Anomalías y límites observados (no ocultados):

- **`M1-AC-06` no alcanzado:** WER auxiliar de `P02_S_TECH` ON `0.784211` (objetivo
  ≤0,30 o reducción ≥50 % frente a M0); la mejora pareada global en 7 frases sí es
  positiva (IC95 WER excluye 0), pero la causa TTS/ASR en `S_TECH` sigue sin
  aislarse y requiere escucha humana y revisión de `text_norm`/ASR.
- **`M1-AC-11` no cumple en el perfil eco 6L Q8_0:** peak RSS medido `631.32 MB`
  (>600 MB); Castilian 24L Q8 `1748.31 MB` (≤2 GB), API `83.21 MB` (<200 MB) y
  `MemAvailable` mínimo `2821.4 MB` (≥1 GiB) sí cumplen. No se altera el umbral.
- **`M1-AC-10` pendiente de escucha humana:** ASR auxiliar, diagnóstico acústico y
  pack ciego listo; hoja vacía en `pendiente_escucha_humana`; no se ha inventado
  ninguna puntuación.
- **Auditoría independiente `M1-T3`:** ejecutada por GLM 5.3 Flash sobre `fbf0f7b`
  con veredicto `PASS_WITH_MINOR_NOTES` (`5 LOW` remediados en `M1-T4`; ver §3.5);
  `M1-AC-12` queda pendiente de re-verificación `M1-T5` y aprobación; el implementador
  no concede el cierre de M1.
- **Trazabilidad del run:** tras la primera ejecución se corrigieron dos detalles
  de procedimiento con el código final (`slow-reader` con warmup previo para no
  disparar el watchdog antes del primer chunk, y referencia Python auxiliar con
  exactamente 3 repeticiones), y su refresco queda declarado en
  `summary.json → post_run_refresh`; los WAV se revalidaron completos.
- **Límites de método:** el frío es `cold_uncontrolled` (caché del SO no controlada);
  `voice_state_time_s` en `warm` es `null` (`not_separated_in_serve`); RAPL no
  legible sin `sudo` → `energy_j = null`, `energy_reason = "no_permission"`.

### 3.4. M1-T3a — correcciones de seguridad, robustez, `text_norm` y scoring (2026-12-18)

Estado: **correcciones aplicadas y puertas locales en verde; M1 sigue ABIERTO,
pendiente de re-verificación independiente `M1-T5` (GLM 5.3 Flash), escucha humana
`M1-AC-10`, decisión del propietario sobre `M1-AC-11` y aprobación final de
Orchestrator Neon.** La auditoría M1-T3 posterior fue ejecutada por GLM 5.3 Flash
(`PASS_WITH_MINOR_NOTES`) y M1-T4 remedió sus 5 hallazgos LOW (ver §3.5). No se
re-ejecutó el benchmark de 23 minutos ni se alteraron
`results.jsonl`, `warmups.jsonl`, `fingerprint.json`, los WAV de `M1-E01` ni la hoja
ciega `human_listening_sheet.md` (`pendiente_escucha_humana`, 18 muestras ciegas
intactas). No se inventaron puntuaciones humanas ni se modificó el umbral de
`600 MB` de `M1-AC-11`.

Correcciones aplicadas:

- **SSRF por cabecera `Host` (HIGH):** `src/voxforge/api/app.py` ya no usa
  `request.base_url`/`Host` para `voice_url_base`; deriva siempre
  `http://127.0.0.1:<puerto>` desde el puerto del servidor en scope cuando el host
  ligado es loopback o `cfg.port` en caso contrario. Defensa en profundidad en
  `src/voxforge/engines/rust_pocket.py`: `validate_internal_voice_url` exige
  `http`, hostname loopback (`127.0.0.1`/`localhost`/`::1`), path exacto
  `/internal/voices/<archivo>.safetensors` sin `..` ni barras extra y rechaza
  query/fragment/credenciales con `ValidationError(code="invalid_voice_url",
  param="voice")`.
- **Fail-closed fuera de loopback y proxies (MEDIUM):** `voxforge serve` rechaza
  `--host 0.0.0.0` o `VOXFORGE_HOST` no loopback con error claro en `stderr` y
  código de salida `2` (no hay autenticación en M1). Todos los
  `httpx.AsyncClient` internos del adaptador Rust usan `trust_env=False` para que
  `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY` no intercepten el tráfico loopback.
- **Integridad de artefactos (MEDIUM):** `_copy_verified` usa siempre
  `shutil.copyfile` (sin `os.link`) para no compartir inodos con cachés
  `/tmp/voxforge-m0-probe` o `~/.cache/huggingface`; `_download_to_temp` exige
  `https://` y corta descargas que superen `size_bytes` del manifiesto.
- **`text_norm` 0.1.1 (HIGH/MEDIUM):** `number_to_words` lee dígito a dígito en
  español los enteros `≥ 1_000_000_000` en vez de lanzar `ValueError`, por lo que
  `/api/v1/text/normalize` con un número de 12 dígitos devuelve `200`; nueva regla
  `paths` convierte rutas POSIX absolutas (`/datos/Voxforge` →
  `barra datos barra vóxforch`) sin afectar fechas (`18/12/2026`), unidades
  (`km/h`) ni URLs; `NORMALIZER_VERSION = "0.1.1"`. La regla de rutas se incorporó
  **después** de `M1-E01` (WAVs generados con `0.1`) y queda trazada así en el
  informe; los golden tests y el diccionario por defecto incluyen `Voxforge`.
- **Metodología de scoring (HIGH):** `tools/bench/score_m1.py` calcula dos métricas
  limpias con Bootstrap IC95 (seed `20261218`) para cada muestra, sistema y
  comparación pareada: `orthographic` (principal no circular, transcripción frente
  a `raw_text` sin usar `text_norm`) y `spoken_canonical` (complementaria
  simétrica, `normalize_spanish` con diccionario configurable en ambos lados). La
  cifra antigua `asymmetric_vs_spoken_ref` se conserva solo como diagnóstico legado
  documentado en el JSON/informe. `tools/bench/report_m1.py` muestra ambas métricas
  y evalúa `M1-AC-06` con ellas.
- **Tests nuevos:** cabecera `Host: evil.attacker.com:9999` con voz no por defecto
  (el `voice_url` recibido por el motor sigue siendo loopback), rechazo de
  `voice_url` externas/traversal, `trust_env=False` con proxies inválidos, CLI
  `serve --host 0.0.0.0` → rc `2`, inodo distinto frente a caché y rechazo de
  descargas no HTTPS/sobre-tamaño, enteros `≥ 10^9` (incluida API HTTP), rutas
  POSIX y no regresión de fechas/unidades.

Resultados regenerados de calidad (mismas 212 muestras/transcripciones de
`M1-E01`, `quality_summary.json` regenerado):

| Medida | Valor medido (JSON) |
|---|---|
| `P02_S_TECH` WER ortográfica OFF → ON | `0.740000` → `0.160000` (reducción `0.784`, cumple ≤0,30 y ≥50 %) |
| `P02_S_TECH` WER canónica simétrica OFF → ON | `0.800000` → `0.147369` (reducción `0.816`, cumple ≤0,30 y ≥50 %) |
| `P02_S_TECH` WER asimétrica legada OFF → ON | `0.815789` → `0.784211` (solo diagnóstico, no usada para aceptación) |
| `text_norm` OFF vs ON (7 frases) ΔWER ortográfica | `0.303398` IC95 `[0.157899, 0.445306]`; ΔCER `0.458072` IC95 `[0.209111, 0.751132]` |
| `text_norm` OFF vs ON (7 frases) ΔWER canónica | `0.445694` IC95 `[0.235775, 0.634207]`; ΔCER `0.378011` IC95 `[0.179542, 0.550503]` |
| Q8_0 vs FP32 (6 frases) ΔWER ortográfica / canónica | `0.005325` IC95 `[0.001190, 0.010122]` / `0.007255` IC95 `[0.001852, 0.014230]` |
| Q8_0 vs FP32 (6 frases) ΔCER ortográfica / canónica | `0.003410` IC95 `[-0.003226, 0.010023]` / `0.005964` IC95 `[0.001871, 0.010181]` |
| `M1-AC-11` eco Spanish 6L Q8_0 | `VmHWM` `631.32 MB` (pico de cuantización al arranque) frente a RSS estable máximo `506.00 MB`; umbral `600 MB` sin cambios, criterio reportado honestamente como no cumplido con `VmHWM` |
| `M1-AC-10` | `pendiente_escucha_humana` (18 muestras ciegas y hoja intactas; sin puntuaciones inventadas) |
| Estado M1 | **ABIERTO**; M1-T3 por GLM 5.3 Flash `PASS_WITH_MINOR_NOTES` y M1-T4 aplicado; pendientes M1-T5 (GLM 5.3 Flash), `M1-AC-10`, decisión `M1-AC-11` y aprobación final de Neon |

Verificación local M1-T3a (2026-12-18):
- `uv run pytest -m "not integration" -q`: **205 passed**.
- `uv run pytest -m integration -v`: **8 passed** (worker Rust real, WAV/PCM,
  streaming, cancelación, offline; 58,90 s).
- `uv run ruff check src tests tools`: **All checks passed**.
- `uv run ruff format --check src tests tools`: **40 files already formatted**.
- `uv run mypy src/voxforge`: **Success: no issues found in 21 source files**.
- JSON válidos: **7/7** (`docs/benchmarks/m1/**/*.json` y
  `deploy/models/manifests/*.json`).
- Anti-fugas: **0** UUID raíz, **0** binarios/WAVs en `git ls-files` (81 ficheros
  rastreados), `main` intacto en `a78f45546a4b4b4df2e49ad0c9cc976af7d09c87`.

### 3.5. M1-T3 (auditoría independiente) y M1-T4 (remediación) (2026-12-18)

Estado: **M1 ABIERTO / no cerrado.** La auditoría independiente **M1-T3** fue
ejecutada por **GLM 5.3 Flash (`nan/glm5.3-flash`, `variant: "xhigh"`)** sobre
`fbf0f7b` con veredicto **`PASS_WITH_MINOR_NOTES`**: `0 CRITICAL`, `0 HIGH`,
`0 MEDIUM`, `5 LOW` (`M1-F01`..`M1-F05`) e informativo `M1-F06`. La auditoría verificó
`205` tests unitarios/contrato en verde, `8` tests de integración en verde,
reconciliación numérica del `100 %` en ~40 métricas, `P02_S_TECH` ortográfica
`0,74` → `0,16` (`−78,4 %`) y canónica `0,80` → `0,147` (`−81,6 %`), Q8_0 vs FP32
ΔWER `0,0053`, y `VmHWM` `631,32 MB` del perfil eco 6L frente a RSS estable máximo
`506,00 MB` (umbral `600 MB` sin cambios). Registro completo, tabla de hallazgos y
tabla independiente `M1-AC-01..M1-AC-12` en
[reviews/m1-audit.md](reviews/m1-audit.md).

La remediación **M1-T4** (DeepSeek V4 Flash) aplicó los 5 hallazgos LOW sin
re-ejecutar el benchmark ni alterar `results.jsonl`, `warmups.jsonl`,
`fingerprint.json`, `quality_summary.json`, los 18 WAVs ni `blind_key.json` de
`artifacts/m1/`:

- **`M1-F01`:** nota exacta del emparejamiento `12/12` bajo normalizador `0.1`
  (WAVs de `M1-E01` y hoja ciega) frente a `11/12` bajo `0.1.1` únicamente por la
  expansión de `/datos/Voxforge` en `P07_TECH_NET_VER` (`tools/bench/report_m1.py`,
  `docs/benchmarks/m1/m1_report.md`).
- **`M1-F02`:** preservación explícita de URLs `https?://[^\s]+` en
  `src/voxforge/text_norm/rules.py` antes de diccionario/rutas/versiones/espaciado,
  con golden tests en `tests/unit/test_text_norm.py` junto a rutas POSIX, fechas y
  siglas.
- **`M1-F03`:** conteo de `git ls-files` etiquetado como instantánea del cierre del
  run `M1-E01` (`archivos rastreados al cierre del run M1-E01=65; binarios=[];
  rutas ignoradas rastreadas=[]`) en `report_m1.py` y `m1_report.md`.
- **`M1-F04`:** directiva del propietario registrada en `AGENTS.md` §2 (GLM 5.3 Flash,
  `nan/glm5.3-flash`, para validación y auditoría independiente habitual; modelos
  Google/Antigravity reservados a arquitectura/orquestación/tareas complejas) y
  referencias de auditor actualizadas en `report_m1.py`, `m1_report.md`,
  `docs/milestones/m1-cpu-prototype-plan.md`, este documento y
  `docs/reviews/m1-audit.md`.
- **`M1-F05`:** `voice_url_base` soporta IPv6 loopback
  (`http://[::1]:<puerto>`) sin derivar nunca el host de `Host`/`base_url`;
  `validate_internal_voice_url` acepta `http://[::1]:<puerto>/internal/voices/<name>.safetensors`
  y mantiene el rechazo de hosts externos, traversal, query, fragment y credenciales
  (`tests/contract/test_speech_api.py`, `tests/contract/test_rust_pocket_contract.py`).

`M1-AC-10` permanece `pendiente_escucha_humana` (18 muestras ciegas y hoja intactas,
sin puntuaciones inventadas), `M1-AC-11` mantiene el umbral `600 MB` sin cambios
(permanece pendiente la decisión del propietario) y `M1-AC-12` queda
`pendiente_reverificación_M1-T5`. La re-verificación `M1-T5` corresponde a GLM 5.3
Flash; la aprobación técnica final y el cierre de M1 corresponden a Orchestrator
(Neon) y al propietario (Javier).

### 3.6. Cierre formal de M1 y línea base reproducible M1-E01 (2026-12-18)

**Estado:** **M1 CERRADO Y APROBADO (`ADR 0005`).** `M1-T5` (GLM 5.3 Flash, `variant: "high"`, sobre `3d9f2b1`) devolvió **`PASS`** (`5/5` `M1-F01`..`M1-F05` `VERIFIED`, `0` hallazgos abiertos, `224` tests unit/contrato en verde, `0` regresiones); Orchestrator (Neon) otorgó la aprobación técnica y Javier cerró formalmente M1 resolviendo `M1-AC-10` (aprobación cualitativa sin puntuaciones/MOS inventados; nuevas escuchas obligatorias ante cambios futuros) y `M1-AC-11` (combinación B+C: `VmHWM` arranque `≤ 700 MB`, RSS estable `≤ 600 MB`, objetivo M3 `VmHWM ≤ 600 MB` + 7 ejes de investigación).

Línea base oficial preservada para control de regresión en M2+:

| Modelo | Wall RTF | TTFA | RSS pico (`VmHWM`) | Nota adicional |
|---|---:|---:|---:|---|
| Castilian 24L Q8_0 | `0,3435` | `261 ms` | `1748,3 MB` | TTFA p95 `419 ms`; `internal_rtf` `0,3455` (`2,89x`) |
| Castilian 24L FP32 | `0,8477` | `337 ms` | `2579,1 MB` | Q8_0 vs FP32 ΔWER ortográfica `0,0053`; `0` clips |
| Spanish 6L Q8_0 | `0,1488` | `95 ms` | `631,3 MB` | RSS estable máx `506,0 MB`; Eco M1-AC-11 |
| Python FP32 (aux.) | `1,1463` | `784 ms` | `2933,6 MB` | Referencia experimental auxiliar (1 hilo Torch) |

API RSS máx: `83,2 MB` (`83,21 MB`); `P02_S_TECH` WER ortográfica `0,7400` (`text_norm OFF`) → `0,1600` (`text_norm ON`). Registro completo en [milestones/m1-closure-report.md](milestones/m1-closure-report.md) y [decisions/0005-m1-approval-baseline-and-m2-authorization.md](decisions/0005-m1-approval-baseline-and-m2-authorization.md).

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
2. **M1-T2 (`m1/cpu-prototype`, DeepSeek V4 Flash):** **ejecutado** (2026-12-18):
   tests de integración reales, benchmark `M1-E01` (`2026-12-18T13-43-40Z`),
   evaluación auxiliar y pack ciego generados; ver [3.3](#33-m1-t2--integración-real-benchmark-y-evaluación-2026-12-18).
3. **M1-T3a (correcciones previas a auditoría):** **aplicadas** (2026-12-18);
   seguridad SSRF/fail-closed/proxies, integridad de artefactos, `text_norm` 0.1.1 y
   scoring `orthographic`/`spoken_canonical` regenerado desde caché ASR; ver
   [3.4](#34-m1-t3a--correcciones-de-seguridad-robustez-text_norm-y-scoring-2026-12-18).
   `M1-AC-06` cumple ahora el umbral auxiliar en `P02_S_TECH` (pendiente de
   confirmación humana); `M1-AC-11` sigue reportando honestamente `VmHWM` `631.32 MB`
   frente a `506.00 MB` RSS estable sin cambiar el umbral de 600 MB.
4. **Escucha humana nativa (`M1-AC-10`):** completar
   [`docs/benchmarks/m1/human_listening_sheet.md`](benchmarks/m1/human_listening_sheet.md)
   escuchando `artifacts/m1/listening_pack/SAMPLE_01.wav`..`SAMPLE_18.wav` sin leer
   `artifacts/m1/listening_pack/blind_key.json` hasta terminar.
5. **M1 — CERRADO Y APROBADO (2026-12-18):** `M1-T1`..`M1-T5` (`PASS` por GLM 5.3
   Flash), aprobación técnica de Neon y cierre formal de Javier ([ADR 0005](decisions/0005-m1-approval-baseline-and-m2-authorization.md),
   [m1-closure-report.md](milestones/m1-closure-report.md)); línea base `M1-E01`
   preservada sin modificar evidencias brutas.
6. **M2 — EN CURSO (`m2/text-norm-and-api`):** planificar e iniciar de forma autónoma
   el ciclo completo de M2 (`M2-T1` `text_norm` v1 con 16 categorías + corpus `dev`/`eval`
   en 10 dominios, `M2-T2` consolidación API/SDK OpenAI/LiteLLM/storage/jobs/auth,
   `M2-T3` evaluación no circular + benchmark latencia/RSS + regresión vs `M1-E01`,
   `M2-T4` auditoría GLM 5.3 Flash, `M2-T5` remediación, `M2-T6` re-verificación `PASS`).
7. **M3 (programado):** investigación comparada contra `M1-E01` de GGUF precuantizados,
   cuantización offline, eliminación/reducción de copias temporales, carga `mmap`,
   Q4/Q5/Q6/Q8, precisiones mixtas por capa y reducción de RAM (`VmHWM ≤ 600 MB` eco).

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
  [decisions/0004-m0-approval-and-m1-authorization.md](decisions/0004-m0-approval-and-m1-authorization.md),
  [decisions/0005-m1-approval-baseline-and-m2-authorization.md](decisions/0005-m1-approval-baseline-and-m2-authorization.md)
  — ADRs aceptados.
- [open_questions.md](open_questions.md) — Q-001..Q-008.
- [roadmap.md](roadmap.md) — M0–M10.
- [milestones/m0-research-and-architecture.md](milestones/m0-research-and-architecture.md),
  [milestones/m1-cpu-prototype-plan.md](milestones/m1-cpu-prototype-plan.md),
  [milestones/m1-closure-report.md](milestones/m1-closure-report.md) —
  hitos M0 y M1 (cerrados y aprobados).
- [benchmarks/m0/m0_probe_report.md](benchmarks/m0/m0_probe_report.md) — informe de
  sondas M0.
- [benchmarks/m1/m1_report.md](benchmarks/m1/m1_report.md) — informe reproducible
  `M1-E01` (primera línea base oficial).
- [reviews/m0-audit.md](reviews/m0-audit.md) — auditoría M0-T4, remediación M0-T5,
  re-verificación M0-T6 (`PASS`) y aprobación técnica de Neon.
- [reviews/m1-audit.md](reviews/m1-audit.md) — revisión M1-T3a, auditoría M1-T3,
  remediación M1-T4, re-verificación M1-T5 (`PASS` por GLM 5.3 Flash), aprobación
  técnica de Neon y cierre formal de Javier.
