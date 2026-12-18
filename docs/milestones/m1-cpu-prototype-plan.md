# Hito M1 — Plan del prototipo CPU de síntesis castellana

Estado: **EN CURSO — autorizado el 2026-12-18 (ver
[ADR 0004](../decisions/0004-m0-approval-and-m1-authorization.md)).** M0 quedó
formalmente cerrado (`M0-T6 PASS`, `Q-001`..`Q-008` resueltas) y M1 se ejecuta en la
rama `m1/cpu-prototype`. Duración orientativa: 5–8 jornadas efectivas (estimación, no
compromiso).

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
5. Gemini 4 Carbon revisa y Neon aprueba el cierre y autoriza M2. El implementador no
   se autoconcede el cierre.
