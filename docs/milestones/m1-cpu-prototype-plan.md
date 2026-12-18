# Hito M1 — Plan del prototipo CPU de síntesis castellana

Estado: **CERRADO Y APROBADO (2026-12-18; ver
[ADR 0005](../decisions/0005-m1-approval-baseline-and-m2-authorization.md) y
[m1-closure-report.md](m1-closure-report.md)) — M1-T1, M1-T2, M1-T3a, auditoría
independiente M1-T3 (GLM 5.3 Flash, `PASS_WITH_MINOR_NOTES`), remediación M1-T4,
re-verificación independiente M1-T5 (GLM 5.3 Flash, `PASS` sobre `3d9f2b1`),
aprobación técnica de Orchestrator (Neon) y cierre formal del Product Owner
(Javier).** M0 quedó formalmente cerrado (`M0-T6 PASS`, `Q-001`..`Q-008` resueltas) y
M1 se ejecuta en la rama `m1/cpu-prototype`. Duración orientativa: 5–8 jornadas
efectivas (estimación, no compromiso). Ver resultados exactos de M1-T2 en
[§11](#11-estado-de-ejecución-m1-t2-2026-12-18), de M1-T3a en
[§12](#12-estado-de-ejecución-m1-t3a-2026-12-18) y de M1-T3/M1-T4 en
[§13](#13-estado-de-ejecución-m1-t3-y-m1-t4-2026-12-18).

## 1. Objetivo

Demostrar con mediciones propias y reproducibles que Voxforge puede sintetizar
español peninsular en CPU con el binario Rust oficial de Pocket TTS (`serve
--quantize`, Q8_0) y el fine-tune Castilian 24L (o la alternativa aprobada en
Q-003), con:

- motor fuera de proceso, streaming real y cancelación por desconexión;
- prototipo de Normalización de Texto Español (`text_norm`) que reduzca el fallo
  observado en `S_TECH` (WER auxiliar M0 0,60–0,85);
- CLI y servicio local mínimos;
- benchmark reproducible con fingerprint (no cifras ad hoc);
- evaluación dual: retro-transcripción auxiliar con Voxmancer + escucha humana
  obligatoria para naturalidad y *distinción* `/θ/` vs `/s/`.

## 2. Alcance

Dentro:

- Worker Rust `pocket-tts serve --quantize` lanzado como proceso hijo en
  `127.0.0.1`, puerto dinámico, `idle_timeout` y cierre limpio; fixación por SHA-256
  de binario, pesos, config y tokenizer.
- Adaptador `Synthesizer` mínimo con capacidades declaradas (`supports_streaming`,
  `supports_voice_cloning`, `supports_quantization`, `sample_rate`,
  `max_concurrency_per_worker`, `supports_cancel`, `supported_languages`).
- Gestión de voz Castilian 24L (corrección F-01): exportar el estado `.safetensors`
  de la voz seleccionada específicamente con
  `pocket-tts export-voice --config <castilian>` (nunca reutilizar el embedding
  precomputado de `spanish_24l`), inyectarlo con
  `--default-voice /ruta/local.safetensors` al arrancar `serve` y servir los
  `.safetensors` locales por un endpoint interno `http://127.0.0.1:...` en
  `voice_url` para selección multi-voz vía `voice_cache`.
- Prototipo `text_norm` para español **desacoplado del motor de inferencia** (Q-005):
  números enteros/decimales, fechas, unidades, direcciones IP, versiones de software,
  horas, moneda, siglas/acrónimos, terminología informática (`HTTP`, `RTF`, `CPU`,
  `JSON`, `Docker`, `Ryzen 7 7730U`), textos bilingües es/en, **diccionarios de
  pronunciación configurables** y preservación de puntuación/entonación; API con
  trazabilidad y tests independientes.
- CLI `voxforge synth` (salida WAV) y servicio HTTP mínimo: `/health`, `/ready`,
  `/v1/audio/speech` (subconjunto de ADR 0003: `wav`/`pcm`, `voice`, `model`,
  `input`), streaming y cancelación por desconexión, con pruebas de contrato SDK
  OpenAI / LiteLLM.
- Arnés de benchmark y evaluación: manifiesto, fingerprint, calentamiento, 5
  repeticiones, semillas, hilos y dispersión (mediana/IQR/p50/p95), frío/caliente,
  separación estricta de `internal_*`, RTF extremo a extremo y TTFA, RSS, CPU,
  `voice_state_time_s`, offline; roster de frases; comparativa de rendimiento y
  **calidad acústica entre FP32 y Q8_0** (directiva #4 ADR 0004);
  retro-transcripción Voxmancer y formulario de escucha humana ciega.
- Verificación offline con red bloqueada tras cachear modelos.
- Informe de M1 y actualización de `docs/project_status.md`.

Fuera:

- UI web, SQLite/producto, cola persistente completa, auth completa, retención
  productiva, Docker/release.
- Clonación de voces de usuario (M6); en M1 solo voz del catálogo permitido
  (estado exportado para Castilian 24L desde `alba-mackenna/casual.wav` CC-BY-4.0 o
  el clip público CC0 de Common Voice `common_voice_es_19762977` si está disponible,
  con atribución).
- GGUF/ONNX/castilian, Piper/Kokoro/Qwen/Supertonic/Chatterbox (M3/M8).
- Fine-tuning/entrenamiento, GPU, formatos MP3/OPUS/FLAC.

## 3. Exclusiones

- Cualquier código de producción fuera del prototipo mínimo.
- Voces `CC-BY-NC` (`expresso/`, `ears/`, `ex04_narration_longform_00001.wav`) o sin
  licencia/consentimiento.
- Binarios, WAV, pesos o `.safetensors` en Git; secretos/tokens en repo.
- Presentar las sondas M0 como resultados M1; presentar WER ASR como prueba de
  *distinción*.
- Cambiar el modelo/motor por defecto sin ADR y sin medir.

## 4. Dependencias

| Dependencia | Requisito | Estado |
|---|---|---|
| M0 aprobado | M0-T4 + M0-T6 + decisiones Q-001..Q-008 | **Completado** ([ADR 0004](../decisions/0004-m0-approval-and-m1-authorization.md)) |
| Binario Rust | `pocket-tts` release v4.0.1 (asset 3.3.0), SHA-256 del tarball/binario | Verificado en M0 (`generate`); `serve` pendiente M1 |
| Pesos Castilian 24L | `inferencekey/pocket-tts-spanish-24l-castilian` (`model.safetensors` SHA-256 `c40496bf…`, `config.yaml` `4a750e2…`), `gated=false` | Cacheado en M0 sin token; redescarga explícita en M1 |
| Tokenizer | `kyutai/pocket-tts-without-voice-cloning` `languages/spanish_24l/tokenizer.json@4e1e0a3e…` | Cacheado y verificado |
| Voz Castilian 24L | `alba-mackenna/casual.wav` (CC-BY-4.0) o clip público CC0 de Common Voice `common_voice_es_19762977` si está disponible; estado `.safetensors` exportado específicamente con `pocket-tts export-voice --config <castilian>` (no reutilizar `languages/spanish_24l/embeddings/lola.safetensors`, 21.831.000 B, calculado con pesos base) | `casual.wav` cacheado en M0; export específico pendiente M1 |
| Python referencia | venv Python 3.12 con `pocket-tts 4.0.1`, `tokenizers<1` (0.23.3), `torch 2.16.0+cpu`; solo export/diagnóstico | Verificado en M0 |
| Voxmancer aux | CrispASR 0.8.57 (SHA-256 `4d29d4c2…`) + Cohere Nano Q4_K (SHA-256 `8371a9b6…`) solo lectura | Verificado en M0 |
| `ffprobe`/`ffmpeg` | Sistema 8.0.1-3ubuntu2 (GPL en este build; solo invocación externa, no redistribuir) | Disponible |
| Oyente nativo | Persona humana para escucha ciega | A designar |

## 5. Entregables

- `src/voxforge/`: `config.py`, `engines/base.py`, `engines/registry.py`,
  `engines/rust_pocket.py`, `text_norm/` (reglas, glosario, API), `synthesis/`,
  `api/` mínimo; sin imports de motores en la API.
- Tests: unitarios (`text_norm` golden ≥20 casos, capacidades, config, imports),
  contrato con motor falso (streaming/422/cancelación) y integración real marcada.
- CLI `voxforge synth` y servicio local (`voxforge serve` o equivalente) con
  `/health`, `/ready`, `/v1/audio/speech`.
- `tools/bench/`: manifiesto, fingerprint, runner, scorer auxiliar, generador de
  informe; `docs/benchmarks/m1/<experiment_id>/<run_id>/{results.jsonl,summary.json,fingerprint.json}`
  y `docs/benchmarks/m1/m1_report.md`.
- Roster de frases M1 (S_CAST, S_TECH y 5+ frases nuevas: pregunta, exclamación,
  números/decimales, fecha/hora/moneda, siglas/IT, code-switching, frase larga).
- Formularios de escucha humana (ciega) con taxonomía de defectos de
  `docs/validation.md`.
- `docs/project_status.md` actualizado; ADR si alguna decisión cambia.

## 6. Criterios de aceptación verificables (M1-AC-01..AC-12)

| ID | Criterio | Verificación |
|---|---|---|
| M1-AC-01 | El motor Rust `pocket-tts serve --quantize` se ejecuta como proceso hijo en loopback; la API no importa `torch`, `onnxruntime`, `torchao` ni `pocket_tts` | Test de imports (AST/import hook) sobre `src/voxforge` en verde; inspección de `/proc`/proceso y puerto del worker |
| M1-AC-02 | Carga del modelo Castilian 24L (o alternativa aprobada) sin token HF y con hashes fijados; binario y config/pesos registrados por SHA-256; estado de voz `.safetensors` exportado específicamente con `pocket-tts export-voice --config <castilian>` (hash de pesos compatible, sin reutilizar `spanish_24l`), inyectado con `--default-voice` o servido por endpoint interno en `voice_url`; sin binarios en Git | `fingerprint.json` con SHA-256; `git ls-files` limpio; ejecución desde caché/descarga pública sin `HF_TOKEN`; verificación de hash de modelo en el estado de voz y de carga vía `voice_cache` |
| M1-AC-03 | Streaming real en `POST /v1/audio/speech` (WAV `audio/wav` chunked) con TTFA medido al primer byte PCM (`byte > 44` en WAV; `byte > 0` en `pcm`), cabeceras HTTP retenidas hasta ese chunk, timeout de drenaje ante lector lento y cierre abrupto + métrica de error si falla tras `200 OK` | Test de contrato + medición M1: primer chunk PCM antes de terminar la generación; `ttfa_s` reportado por frase con `n=5`; p50 TTFA ≤ 2,0 s en `S_CAST` con 24L Q8_0 (si no se cumple, se reporta y se investiga, no se oculta); test de cliente lento que dispara cierre upstream y libera el worker; test de fallo intra-stream con cierre de stream e incremento de `voxforge_engine_errors_total` |
| M1-AC-04 | Cancelación por desconexión del cliente: el worker deja de generar en ≤ 500 ms y no quedan procesos huérfanos | Test integración: cliente cierra a mitad; medir tiempo hasta parada con logs/`/proc`; verificar siguiente petición funciona |
| M1-AC-05 | Prototipo `text_norm` desacoplado funcional con números, fechas, unidades, direcciones IP, versiones de software, horas, siglas/IT, textos bilingües, diccionarios de pronunciación configurables y preservación de `¿¡`/puntuación; ≥20 golden tests | `pytest tests/unit/test_text_norm.py` en verde (sin importar motores); `normalize(S_TECH)` y diccionario configurable verificados; validación humana de reglas |
| M1-AC-06 | Mejora medible en `S_TECH`: retro-transcripción auxiliar antes/después de `text_norm` con misma semilla/modelo, reportada por clip y agregada | WER/CER auxiliares con CrispASR+Nano; objetivo de trabajo WER ≤ 0,30 o reducción relativa ≥ 50 % frente al baseline M0 (0,60–0,85); si no se alcanza, se documenta y se revisa `text_norm`/causa ASR. La mejora se confirma con escucha humana |
| M1-AC-07 | CLI mínima `voxforge synth` y servicio mínimo (`/health`, `/ready`, `/v1/audio/speech`) operativos con WAV 24 kHz mono PCM s16le, 1 canal, RMS no nulo | Tests CLI/HTTP; `ffprobe` y `ffmpeg volumedetect`/RMS sobre todos los WAV; `/ready` 200 con worker y modelo disponibles |
| M1-AC-08 | Benchmark reproducible con manifiesto, fingerprint, 5 repeticiones, frío/caliente, métricas `internal_rtf`/`internal_rtfx` y de pared, `weighted_rtf`, RSS (`VmHWM`), hilos reales, `voice_state_time_s`, `load_time_s`; energía `null`+`reason` | `results.jsonl` + `summary.json` + `fingerprint.json`; repetir genera resultados comparables (±10 % RTF); informe generado desde JSON; sin cifras copiadas a mano |
| M1-AC-09 | Funcionamiento offline verificado con red bloqueada tras cachear modelos, incluido el worker Rust (`HF_HUB_OFFLINE=1` o equivalente) | Prueba con red bloqueada/monkeypatch/sin proxy: `/v1/audio/speech` exitoso; WAV equivalente o documentado; intentos de red registrados en log/strace; resultado documentado |
| M1-AC-10 | Evaluación dual completa y comparativa FP32 vs Q8_0: retro-transcripción Voxmancer de todas las muestras + evaluación auditiva humana comparando explícitamente FP32 vs Q8_0 (inteligibilidad, naturalidad, *distinción* `/θ/` vs `/s/`, prosodia, números/IPs/versiones/siglas/IT/bilingüe) | Salidas WER/CER por clip (sin sustituir la escucha); formularios/guía de escucha ciega comparativa FP32 vs Q8_0 con taxonomía de defectos y verificación de que Q8_0 no introduce regresiones acústicas |
| M1-AC-11 | Presupuesto de recursos: pico RSS del worker 24L Q8_0 ≤ 2,0 GB (objetivo observado ~1,75 GB); perfil eco 6L Q8_0 ≤ 600 MB (~441 MB); API < 200 MB; `MemAvailable` ≥ 1 GiB durante los benchmarks | Medición `VmHWM`/RSS en `results.jsonl` y muestreo de `MemAvailable`; si se excede, falla el criterio y se documenta |
| M1-AC-12 | Documentación y evidencias: informe M1, fingerprint, tabla de frases, límites y decisiones; `text_norm` documentado; estado actualizado; sin binarios/secretos en Git; revisión QA y auditoría | Revisión de `docs/benchmarks/m1/`, `docs/project_status.md`, `git ls-files`, salida de tests/lint/tipado; aprobación de Neon |

## 7. Plan de pruebas

1. **Unitarias:** `text_norm` (≥20 golden: números, `0,35`, `422`, fechas, horas,
   moneda, siglas, IT, code-switching, `¿¡`), capacidades `Synthesizer`, config,
   mapeo de errores, test de imports prohibidos.
2. **Contrato (motor falso HTTP):** streaming chunked, cabeceras retenidas hasta el
   primer chunk PCM, `ttfa_s` con `byte > 44` en WAV / `byte > 0` en `pcm`,
   `response_format` wav/pcm, 422 por `speed`/campos no soportados/voz desconocida/
   texto vacío, 503/504, cancelación simulada, lector lento con timeout de drenaje y
   fallo intra-stream tras `200 OK` (cierre abrupto + métrica); cliente `openai`
   básico si aplica.
3. **Integración real:** arranque del worker Rust `serve --quantize` (castilian 24L
   y eco 6L) con `--default-voice` apuntando al `.safetensors` exportado para
   castilian, `/health`, síntesis de las frases M1, `ffprobe`/RMS, streaming, cierre
   de cliente a mitad y comprobación de proceso parado, lector lento/backpressure,
   timeout/sustitución de worker.
4. **Offline:** con modelos ya cacheados, bloquear red (monkeypatch/proxy sin salida)
   y repetir síntesis; comprobar que Rust no requiere red o documentar/ajustar
   (`HF_HUB_OFFLINE=1`) y medir latencia.
5. **Benchmark M1:** manifiesto previo, fingerprint, warmup 3, 5 repeticiones por
   frase/config, frío/caliente, 1 hilo/4 hilos/real, castilian 24L Q8_0 vs eco 6L Q8_0
   (y Python FP32 referencia si aporta), `text_norm` on/off; bootstrap IC 95 % semilla
   `20261218`; `weighted_rtf`.
6. **Calidad:** retro-transcripción Voxmancer por clip (WER/CER) + escucha humana
   ciega con al menos un oyente nativo en M1 (3 oyentes en M8) y foco explícito en
   `/θ/` vs `/s/`, prosodia y defectos.
7. **Verificación de repositorio:** sin binarios/secretos, enlaces/JSON válidos,
   `ruff`/`pytest`/`mypy` en verde (cuando exista código), `git status` limpio.

## 8. Riesgos

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| `serve` Rust no se comporta como `generate` (streaming/cancelación) | Media | Alto | AC-03/AC-04 con prueba real; plan de contingencia: worker por petición que se mata al desconectar, o ADR de cambio |
| Cliente lento bloquea `app.generation: Mutex<()>` por backpressure | Media | Medio | Timeout de escritura/drenaje en el proxy streaming y cierre upstream para activar `AtomicBool stop`; prueba `slow-reader` en M1-AC-03 |
| Voz `.safetensors` exportada con pesos base incompatible | Media | Medio | Exportar con `export-voice --config <castilian>` y verificar hash de modelo antes de inyectar; invalidar por `model_weights_sha256` |
| Rust sigue contactando HF en offline | Media | Medio | Probar `HF_HUB_OFFLINE=1`/red bloqueada; si falla, documentar y evaluar parche/wrapper o caché env |
| Discrepancia versión v4.0.1/3.3.0 | Alta | Medio | Fijar SHA-256 del tarball/binario; registrar en fingerprint |
| `text_norm` introduce errores o no reduce WER | Media | Alto | Golden tests, escucha humana, iteración con reglas trazables; no sobreajustar a 1 frase |
| WER de `S_TECH` causado en parte por el ASR | Alta | Medio | Evaluación dual, segundo ASR si disponible, no concluir solo por WER |
| Presupuesto de RAM ajustado | Media | Medio | Empezar 1 worker; medir `MemAvailable`; perfil eco 6L; suelo 1 GiB |
| Licencia de pesos no aprobada (Q-001) | Media | Alto | Bloqueo previo; alternativa `spanish_24l` Q8_0 o modelos permisivos |
| `torchao`/`tokenizers` en entorno Python de referencia | Baja | Bajo | `tokenizers<1`; no usar torchao por defecto |

## 9. Evidencias requeridas

- `docs/benchmarks/m1/<experiment_id>/<run_id>/results.jsonl`, `summary.json`,
  `fingerprint.json` (todas las frases, configs, frío/caliente, offline, cancelación).
- `docs/benchmarks/m1/m1_report.md` generado desde resultados, con tablas por
  sistema/frase, IC, `weighted_rtf`, RSS, hilos reales y limitaciones.
- WAV de muestra y estados de voz fuera de Git, referenciados por SHA-256.
- Salidas de `pytest`, `ruff`, `mypy` y test de imports; `git ls-files` sin binarios.
- Resultados de retro-transcripción Voxmancer por clip (JSON/stdout) y formularios de
  escucha humana (fecha, oyente, muestra ciega, puntuación, defectos, notas).
- Prueba de cancelación (tiempos, procesos) y prueba offline (comando, resultado).
- `docs/project_status.md` actualizado y aprobación/revisión.

## 10. Condiciones de cierre

M1 se cierra solo si:

1. M1-AC-01..M1-AC-12 están verificados con evidencia reproducible.
2. El benchmark M1 cumple `docs/validation.md` (fingerprint, ≥5 reps, frío/caliente,
   `null`+reason, sin cifras a mano) y la evaluación dual incluye escucha humana.
3. No hay binarios/secretos en Git y las licencias de pesos/voces usados están
   aprobadas (Q-001/Q-004).
4. `docs/project_status.md` refleja resultados, limitaciones y riesgos residuales.
5. La auditoría independiente habitual (GLM 5.3 Flash en M1-T3/M1-T5) revisa y
   Orchestrator (Neon) aprueba el cierre y autoriza M2. El implementador no se
   autoconcede el cierre.

## 11. Estado de ejecución M1-T2 (2026-12-18)

**M1 sigue ABIERTO.** M1-T2 ejecutó los tests de integración reales, el corpus, el
benchmark reproducible `M1-E01` (`run_id` `2026-12-18T13-43-40Z`), la evaluación
auxiliar Voxmancer/acústica y el pack de escucha ciega. Evidencia principal:

- Informe generado desde JSON: [benchmarks/m1/m1_report.md](../benchmarks/m1/m1_report.md).
- Run: `docs/benchmarks/m1/M1-E01/2026-12-18T13-43-40Z/{fingerprint.json,results.jsonl,warmups.jsonl,summary.json,quality_summary.json}`.
- Hoja ciega: [benchmarks/m1/human_listening_sheet.md](../benchmarks/m1/human_listening_sheet.md)
  (`pendiente_escucha_humana`); muestras y clave ciega solo en
  `artifacts/m1/listening_pack/` (`blind_key.json` fuera de `docs/`).
- Tests reales: `tests/integration/test_rust_worker_real.py`; scripts
  `tools/bench/{run_m1,score_m1,report_m1,m1_common,python_ref_m1}.py`; corpus
  `tools/bench/phrases_m1.json` y diccionario configurable
  `tools/bench/m1_custom_dictionary.json`.

Resumen exacto medido en `summary.json` / `quality_summary.json` (`212` filas
medidas: `200` warm + `6` cold + `6` referencia Python; `21` warmups aparte):

- Castilian 24L Q8_0 (`n=60`, 12 frases, 4 hilos): `internal_rtf` mediana
  `0.345499` (`internal_rtfx` `2.894363`), `wall_rtf` mediana `0.343470` (IQR
  `0.013096`, bootstrap IC95 `[0.339217, 0.347823]`), `weighted_rtf` `0.345985`,
  `ttfa_s` mediana `0.260502` / p95 `0.419292`, `P01_S_CAST` p50 TTFA `0.238960 s`
  (objetivo ≤2,0 s cumplido), peak RSS `1748.31 MB`, hilos reales 20–21.
- Castilian 24L FP32 (`n=30`, 6 core): `internal_rtf` `0.855851`, `wall_rtf`
  `0.847737`, `weighted_rtf` `0.849119`, `ttfa_s` `0.337460`, peak RSS `2579.05 MB`.
- Spanish 6L Q8_0 (`n=30`, 6 core): `internal_rtf` `0.147328`, `wall_rtf`
  `0.148827`, `ttfa_s` `0.094701`, peak RSS `631.32 MB`.
- Barrido de hilos Q8_0 (core): `wall_rtf` mediana `0.545154` (1), `0.381538` (2),
  `0.350273` (4); hilos reales 17–21.
- Frío `cold_uncontrolled` (`n=3`): Castilian 24L Q8 `load_time_s` `0.989466`,
  `voice_state_time_s` `0.027239`, primer `ttfa_s` `0.391016`, primer `wall_rtf`
  `0.388706`; Spanish 6L Q8 `0.335547`, `0.009600`, `0.200197`, `0.176675`.
- Referencia auxiliar Python FP32 (Q-003, `n=6` = 3 reps P01/P02): `wall_rtf`
  mediana `1.146301`, `ttfa_s` `0.783998`, peak RSS `2933.62 MB`, `internal_rtf =
  null` (`not_supported`).
- `text_norm` OFF vs ON (7 frases pareadas): ΔWER (OFF−ON) `0.134331` IC95
  `[0.061654, 0.211905]`; ΔCER `0.058389` IC95 `[-0.001363, 0.132743]` (cruza 0);
  `P02_S_TECH` WER OFF `0.815789` → ON `0.784211` (reducción relativa `0.039`).
- Q8_0 vs FP32 (6 core): ΔWER `0.003367` IC95 `[0.0, 0.007071]`; ΔCER `0.004139`
  IC95 `[0.000208, 0.008145]`; acústica: Δduración mediana `0.0 s`, Δ`mean_volume`
  `+0.5 dB`, Δ`max_volume` `-0.1 dB`, `0` clips y `0` silencios anómalos en ambos.
- Verificación real: 165 muestras HTTP con primer chunk antes de completar y
  cabeceras streaming coherentes (delta máx `0.010739 s`); PCM OK (`ttfa 0.233187 s`);
  cancelación `0.032032 s` y `0` huérfanos; `slow-reader` con timeout observado
  `21.6037 s` (drain 0,5 s, métrica +1, siguiente petición `1.357840 s`, mismo PID);
  offline `strace`: `0` conexiones externas; `233` WAV validados (24 kHz mono s16le,
  RMS no nulo).
- Retro-transcripción auxiliar (212 muestras): WER/CER corpus Q8 `0.398000`/
  `0.344232`, `text_norm` OFF `0.618100`/`0.503037`, FP32 `0.392070`/`0.324597`,
  Spanish 6L `0.386784`/`0.320968`.

Criterios `M1-AC` al cierre de M1-T2 (ver tabla detallada en el informe):

- `M1-AC-01..05`, `M1-AC-07..09`: evidencia automática en verde.
- `M1-AC-06`: **objetivo auxiliar no alcanzado** en `P02_S_TECH` (WER ON `0.784211`,
  ≤0,30/≥50 % no cumplido); se documenta y queda pendiente revisar `text_norm`/causa
  ASR y la escucha humana.
- `M1-AC-10`: **`pendiente_escucha_humana`** (hoja y pack listos; no se inventan
  puntuaciones).
- `M1-AC-11`: **no cumple en perfil eco Spanish 6L Q8_0** (`631.32 MB` > 600 MB);
  Castilian 24L Q8 (`1748.31 MB`), API (`83.21 MB`) y `MemAvailable` mínimo
  (`2821.4 MB`) cumplen. Se documenta sin cambiar el umbral.
- `M1-AC-12`: **`pendiente_auditoría_M1-T3`** en el estado de M1-T2 (posteriormente
  `M1-T3` por GLM 5.3 Flash devolvió `PASS_WITH_MINOR_NOTES` y `M1-T4` remedió los
  5 LOW; ver §13); el implementador no concede el cierre de M1.

Trazabilidad: `summary.json → post_run_refresh` registra el refresco posterior al
primer run (probe `slow-reader` con warmup para no disparar el watchdog antes del
primer chunk y referencia Python auxiliar con 3 reps exactas). Límites: frío
`cold_uncontrolled`; `voice_state_time_s = null` en warm (`not_separated_in_serve`);
RAPL no legible → `energy_j = null`, `energy_reason = "no_permission"`.

## 12. Estado de ejecución M1-T3a (2026-12-18)

**M1 sigue ABIERTO.** M1-T3a aplica las correcciones detectadas en la revisión
arquitectónica previa a la auditoría independiente M1-T3 (ejecutada después por GLM
5.3 Flash), sin re-ejecutar el benchmark de 23 minutos ni alterar `results.jsonl`,
`warmups.jsonl`, `fingerprint.json`, los WAV de `M1-E01` ni `human_listening_sheet.md`:

- **Seguridad:** `voice_url_base` se deriva solo de loopback local
  (`http://127.0.0.1:<puerto>`) y nunca de la cabecera `Host`; el adaptador Rust
  valida `voice_url` con `validate_internal_voice_url` (`invalid_voice_url`);
  `voxforge serve` falla cerrado con rc `2` si el host no es loopback; todos los
  clientes HTTP internos usan `trust_env=False`.
- **Integridad de artefactos:** copias siempre con `shutil.copyfile` (sin inodos
  compartidos con cachés) y descargas solo `https` con corte al superar
  `size_bytes`.
- **`text_norm` 0.1.1:** enteros `≥ 10^9` leídos dígito a dígito (la API responde
  `200` a un número de 12 dígitos) y regla `paths` para rutas POSIX
  (`/datos/Voxforge` → `barra datos barra vóxforch`) sin romper fechas, unidades ni
  URLs. La regla de rutas se añadió después de `M1-E01` (WAVs generados con `0.1`).
- **Scoring:** `quality_summary.json` y `m1_report.md` regenerados desde la caché
  ASR de 212 transcripciones con dos métricas limpias y Bootstrap IC95 (seed
  `20261218`): `orthographic` (principal no circular, frente a `raw_text`) y
  `spoken_canonical` (simétrica, `normalize_spanish` en ambos lados); la antigua
  `asymmetric_vs_spoken_ref` queda como diagnóstico legado.
- **`M1-AC-06`:** `P02_S_TECH` cumple el umbral auxiliar en ambas métricas limpias:
  ortográfica OFF `0.740000` → ON `0.160000` (reducción `0.784`); canónica OFF
  `0.800000` → ON `0.147369` (reducción `0.816`); confirmación humana pendiente
  (`M1-AC-10`).
- **`M1-AC-11`:** se mantiene el umbral `600 MB` sin cambios; el `VmHWM` del perfil
  eco Spanish 6L Q8_0 es `631.32 MB` (pico de cuantización al arranque) frente a
  RSS estable máximo `506.00 MB`, documentado honestamente como no cumplimiento de
  `VmHWM`.
- **Puertas locales M1-T3a:** `pytest -m "not integration" -q` **205 passed**;
  `pytest -m integration -v` **8 passed**; `ruff check`/`ruff format --check`/`mypy`
  en verde; JSON de benchmarks/manifiestos válidos (7/7); 0 UUID raíz y 0
  binarios/WAVs en `git ls-files`; `main` intacto.
- **Pendiente:** escucha humana `M1-AC-10` (`pendiente_escucha_humana`, 18 muestras
  ciegas intactas), re-verificación independiente `M1-T5` (GLM 5.3 Flash), decisión
  del propietario sobre `M1-AC-11` y aprobación final de Orchestrator (Neon); el
  implementador no concede el cierre de M1.

## 13. Estado de ejecución M1-T3 y M1-T4 (2026-12-18)

**M1 sigue ABIERTO.** La auditoría independiente `M1-T3` fue ejecutada por **GLM 5.3
Flash (`nan/glm5.3-flash`, `variant: "xhigh"`)** sobre `fbf0f7b` con veredicto
**`PASS_WITH_MINOR_NOTES`**: `0 CRITICAL`, `0 HIGH`, `0 MEDIUM` y `5 LOW`
(`M1-F01`..`M1-F05`, más `M1-F06` informativo). La remediación `M1-T4` (DeepSeek V4
Flash) aplicó los 5 LOW sin re-ejecutar el benchmark ni alterar `results.jsonl`,
`warmups.jsonl`, `fingerprint.json`, `quality_summary.json`, los 18 WAVs ni
`blind_key.json` de `artifacts/m1/`:

- **`M1-F01`:** nota exacta `12/12` bajo normalizador `0.1` (WAVs de `M1-E01` y hoja
  ciega) frente a `11/12` bajo `0.1.1` por la expansión de `/datos/Voxforge` en
  `P07_TECH_NET_VER` (`report_m1.py`, `m1_report.md`).
- **`M1-F02`:** preservación explícita de URLs `https?://[^\s]+` en `text_norm`
  (`rules.py`) con golden tests de URLs junto a rutas, fechas y siglas.
- **`M1-F03`:** conteo de `git ls-files` etiquetado como instantánea del cierre del
  run `M1-E01` (`65` ficheros rastreados; binarios `[]`).
- **`M1-F04`:** directiva del propietario registrada en `AGENTS.md` §2 (GLM 5.3 Flash
  como validación/auditoría independiente habitual) y referencias actualizadas en
  `report_m1.py`, `m1_report.md`, este plan y `docs/project_status.md`.
- **`M1-F05`:** `voice_url_base` soporta IPv6 loopback `http://[::1]:<puerto>` con
  tests de API (con y sin cabecera `Host: evil.attacker.com:9999`) y de
  `validate_internal_voice_url`, que mantiene el rechazo de hosts externos, traversal,
  query, fragment y credenciales.

Registro completo y tabla `M1-AC-01..M1-AC-12`:
[docs/reviews/m1-audit.md](../reviews/m1-audit.md). La re-verificación
independiente `M1-T5` (GLM 5.3 Flash sobre `3d9f2b1`) cerró con veredicto **`PASS`**
(`0` hallazgos abiertos) y Orchestrator (Neon) registró su aprobación técnica
condicionada en [docs/reviews/m1-audit.md §4.1](../reviews/m1-audit.md#41-aprobación-técnica-condicionada--orchestrator-neon-2026-12-18).

## 14. Cierre formal de M1 y resoluciones del Product Owner (2026-12-18)

El 2026-12-18, el Product Owner (Javier) aceptó la aprobación técnica de M1, la
línea base reproducible `M1-E01` y el veredicto **`PASS`** de `M1-T5` (GLM 5.3
Flash), resolviendo formalmente las dos puertas abiertas y cerrando M1
([ADR 0005](../decisions/0005-m1-approval-baseline-and-m2-authorization.md),
[informe de cierre M1](m1-closure-report.md)):

- **`M1-AC-10` — Evaluación auditiva humana:** cerrada mediante **aprobación
  cualitativa del Product Owner** tras escuchar las muestras del pack ciego, sin
  inventar puntuaciones individuales, MOS ni preferencias. Muestras originales,
  [`human_listening_sheet.md`](../benchmarks/m1/human_listening_sheet.md) y
  `blind_key.json` conservados intactos. La evaluación auditiva humana volverá a ser
  obligatoria ante cambios significativos de modelos, cuantizaciones, normalización o
  runtime.
- **`M1-AC-11` — Presupuesto de memoria del perfil Eco (`Spanish 6L Q8_0`,
  combinación B+C):** se preserva el criterio original (`≤ 600 MB`), la desviación
  observada (`VmHWM` pico de cuantización en arranque `631,32 MB`) y el RSS estable
  máximo (`506,00 MB`). Se fija límite provisional de `VmHWM` al arranque **`≤ 700 MB`**,
  RSS estable **`≤ 600 MB`**, y objetivo de optimización para **M3** **`VmHWM ≤ 600 MB`**
  (incorporando a M3 GGUF precuantizados, cuantización offline, reducción de copias
  temporales, `mmap`, cuantizaciones Q4/Q5/Q6/Q8, precisiones mixtas y optimización de
  RAM en arranque/inferencia frente a `M1-E01`). Ningún otro criterio se relaja.
- **Línea base `M1-E01` e inicio de M2:** se preservan intactos los artefactos y
  cifras brutos de `M1-E01` como primera línea base reproducible de Voxforge y se
  autoriza el inicio inmediato de **M2** en la rama `m2/text-norm-and-api`, manteniendo
  `main` intacto (`a78f45546a4b4b4df2e49ad0c9cc976af7d09c87`) y las restricciones sobre
  `push`/`merge`/tags/releases.
