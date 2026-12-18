# Protocolo de validación: benchmarks y calidad TTS

Versión: `0.1` (M0, 2026-12-18). Inspirado en `docs/benchmark_protocol.md` de
Voxmancer, adaptado a síntesis de voz. **Este documento define el método, no es un
resultado.** Las sondas desechables de M0 están en
[benchmarks/m0/m0_probe_report.md](benchmarks/m0/m0_probe_report.md) y no sustituyen
a los benchmarks de M1.

Regla superior: **si no está en un fichero de resultados con su fingerprint de
entorno, no es un resultado.** Una métrica no medida se registra como `null` con
`reason`; nunca como `0`. En Prometheus se expone `*_available 0`.

## 1. Principios

1. Medir el sistema completo text → audio, separando rendimiento (RTF, TTFA, memoria,
   CPU) de calidad (inteligibilidad, prosodia, distinción, naturalidad, similitud).
2. Reportar distribución, no solo media: mediana, IQR, p50/p95/p99, `n`.
3. Separar `cold` y `warm`, y motor interno (`internal_*`) de pared (`wall_*`).
4. Incluir fallos, cancelaciones y casos degradados; no solo los mejores clips.
5. Atribuir cifras de terceros (con hardware/versión) y no mezclarlas con las propias.
6. Un cambio de versión de motor, modelo, quantización, config, tokenizer, flags o
   hardware invalida la comparación; se vuelve a medir y se registra nuevo `run_id`.
7. `n < 3` se marca como **preliminar**; no se extraen conclusiones de un solo run
   (como las sondas M0).

## 2. Métricas de rendimiento

| Métrica | Definición | Unidad | Nota |
|---|---|---|---|
| `audio_duration_s` | Duración del audio generado (`num_samples / sample_rate` o `ffprobe`) | s | 24.000 Hz mono esperado |
| `gen_time_s` | Tiempo de pared de la llamada de generación completa (stream) | s | Separado de carga y de estado de voz |
| `internal_gen_time_s` | Tiempo interno del motor reportado o instrumentado | s | En Rust se deriva de la suma de líneas `Generated: X ms of audio in Y ms`; no confundir `audio_ms` y `gen_ms` |
| `internal_rtf` | `internal_gen_time_s / internal_audio_s` (menor es mejor) | ratio | Frontera de motor, sin carga |
| `internal_rtfx` | `internal_audio_s / internal_gen_time_s` (mayor es mejor) | × | En M0: `audio_ms / gen_ms` |
| `RTF` / `wall_rtf` | `gen_time_s / audio_duration_s` de pared (menor es mejor) | ratio | Incluye serialización/streaming de la API si aplica |
| `RTFx` / `wall_rtfx` | `audio_duration_s / gen_time_s` | × | — |
| `TTFA` / `ttfa_s` | Tiempo desde el inicio de la petición hasta el primer chunk de audio PCM real recibido | s | En API incluye cola + preprocesado + primer chunk del motor; en WAV el primer byte PCM es `byte > 44` (cabecera WAV de 44 B) y en `pcm` es `byte > 0` |
| `load_time_s` | Tiempo de carga de pesos y preparación del motor en frío | s | Solo si el motor lo separa de verdad; nunca estimar |
| `voice_state_time_s` | Tiempo de construir/recuperar el estado de voz (clonación o carga `.safetensors`) | s | Separado de `gen_time_s`; `lola` precargada es ~ms; clonación es mayor |
| `peak_rss_mb` | RSS pico del proceso del motor medido con `VmHWM` (`/proc/<pid>/status`) en MB (`kB/1024`) | MB | Para árboles, muestreo agregado; `RUSAGE_CHILDREN` no se atribuye a una ejecución individual |
| `rss_steady_mb` | RSS estacionaria (`VmRSS`) tras warmup/última generación | MB | Sirve para detectar crecimiento en soak |
| `cpu_percent` | `% CPU` del proceso (`/usr/bin/time -v` o muestreo `/proc/<pid>/stat`) | % | Se registra el método; puede superar 100% con varios hilos |
| `threads` | Número real de hilos del worker (`/proc/<pid>/task` o `Threads:` en status) | — | No basta con el flag: medir hilos calientes y afinidad |
| `concurrency` | Nº de peticiones concurrentes admitidas/ejecutándose | — | Escenario explícito con presupuesto de RAM |
| `weighted_rtf` | `Σ gen_time_s / Σ audio_duration_s` sobre la ventana | ratio | Distinto de la media aritmética de RTF; se reportan ambos etiquetados |
| `weight_bytes` | Tamaño de pesos/artefacto del modelo (bytes y MB) | bytes | Incluir quant y fuente |
| `energy_j` | Integral de potencia CPU durante la ejecución | J | En este host **no disponible** sin sudo; `null` + `reason: "no_permission"` |
| `rapl_available` | ¿RAPL legible sin privilegios? | bool | `false` en el host M0 (`/sys/class/powercap/intel-rapl:0/energy_uj` `PermissionError`) |
| `process_kind` | `resident_server` / `cli_per_job` | — | Declarar siempre |
| `run_kind` | `cold` / `warm` / `cold_uncontrolled` | — | No llamar `cold` si la caché del SO no se controló; documentar |
| `status` | `ok` / `error` / `cancelled` / `timeout` | — | Un fallo se registra con código; no se reintenta en silencio |
| `error_code` | Código estable de Voxforge/motor | — | `null` si `ok` |

Definiciones clave:

- `RTF` y `RTFx` se reportan con su frontera: **motor** (`internal_*`, sin carga) y
  **pared** (`gen_time_s`, con streaming y overhead). No se mezclan.
- `TTFA` se mide desde que el cliente envía la petición (o desde que empieza la
  llamada al motor, declarándolo) hasta el primer byte de muestra PCM real: en WAV
  `byte > 44` (la cabecera WAV de 44 B con placeholder `0xFFFFFFFF` que el worker
  escribe antes de sintetizar no cuenta) y en `pcm` `byte > 0`; en benchmarks de API
  se incluye cola y preprocesado y se declara. La API retiene el flush de cabeceras
  HTTP (incluida `X-Voxforge-TTFA-Ms`) hasta recibir ese primer chunk PCM del worker.
- Un fallo o timeout a mitad de generación después de enviar `200 OK` chunked se
  registra con `status: "error"` y `error_code`; la API cierra abruptamente el stream
  chunked e incrementa la métrica de error Prometheus correspondiente, ya que no
  puede emitir el cuerpo JSON de error.
- `weighted_rtf` y media aritmética se reportan juntos, etiquetados; el ponderado se
  usa para capacidad/throughput.
- Un dato no medido: `null` + `reason` de enum acotado (`no_device`, `not_supported`,
  `no_permission`, `timeout`, `provider_error`, `not_configured`). Nunca `0`.

## 3. Escenarios y procedimiento

### 3.1. Escenarios

| Escenario | Descripción | Métricas |
|---|---|---|
| `short-es` | Frases cotidianas `S_CAST` y variantes (5–15 s de audio) | RTF, RTFx, TTFA, RSS, CPU, hilos |
| `tech-es` | Frases técnicas `S_TECH` y set de números/fechas/horas/siglas/IT/code-switching | RTF, TTFA, WER/CER auxiliar, calidad humana |
| `long-es` | Textos largos o múltiples chunks (p. ej. 1–5 min) | RTF ponderado, RSS estacionaria, estabilidad de chunks, prosodia |
| `cold-start` | Arranque de API + worker + carga de modelo + primera síntesis | `load_time_s`, `cold_start_s`, `voice_state_time_s`, TTFA primera petición |
| `warm` | Peticiones tras warmup en el mismo proceso residente | TTFA/RTF calientes, RSS estacionaria |
| `concurrency` | 1, 2 (y 4 si se autoriza) peticiones simultáneas y cola | throughput, p95 de TTFA, errores, RSS agregado, `MemAvailable` |
| `cancel` | Cliente desconecta a mitad de generación | tiempo hasta parada del worker, bytes emitidos, procesos huérfanos |
| `slow-reader` | Cliente deja de leer sin cerrar el socket; el proxy aplica timeout de escritura/drenaje y cierra upstream | tiempo hasta timeout/cierre, parada del worker, siguiente petición servida sin bloqueo del `Mutex` |
| `offline` | Red bloqueada tras cachear modelos | éxito, TTFA/RTF, intentos de red (strace/logs) |
| `soak` | Sesión/servicio continuo ≥ 2 h (o mínimo declarado) con peticiones repetidas | deriva RSS, errores, fugas de hilos/fds, latencia por ventana |
| `lm-eval` (comparativa) | Otros modelos/runtimes (Piper/Kokoro/Qwen/Supertonic) | mismas métricas + calidad; etiquetar `n` y versión |

### 3.2. Procedimiento de ejecución

1. **Fingerprint antes de medir** (sección 6). Sin fingerprint no hay resultado.
2. Fijar versiones por SHA-256: binario Rust (tarball y binario), pesos
   (`model.safetensors`), config, tokenizer, voz/estado `.safetensors`, entorno Python,
   `ffmpeg`/`ffprobe`.
3. Preparar host: no ejecutar otros trabajos propios; registrar `loadavg`,
   gobernador, `MemAvailable`, temperatura/energía si está disponible. No modificar
   gobernador, afinidades ni configuración del sistema.
4. Warmup: 3 ejecuciones descartadas por configuración (cuando el escenario sea
   `warm`/servicio residente); para `cold-start` medir proceso nuevo.
5. Repeticiones: 5 por clip/configuración (9 si inestable). Intercalar A/B/A/B.
6. Hilos: probar 1, 2, 4 y el default real del motor; registrar hilos reales; no
   asumir que el flag cambia los hilos.
7. Memoria: medir `VmHWM` del worker y RSS de la API por separado; vigilar
   `MemAvailable`; abortar y registrar si baja de 1 GiB.
8. Concurrencia segura: fijar presupuesto de RAM antes; si aparece OOM/swap
   intenso/degradación, bajar nivel y registrar.
9. Cancelación y backpressure: desconectar cliente a mitad; verificar con `/proc` y
   logs que el worker deja de generar y no quedan huérfanos; medir tiempo de parada.
   Repetir con un cliente lento que deja de leer sin cerrar: el proxy debe vencer por
   timeout de drenaje, cerrar la conexión upstream y liberar el worker para la
   siguiente petición. Probar también un fallo intra-stream tras `200 OK` (cierre
   abrupto + incremento de métrica de error).
10. Congelar resultados: `results.jsonl` + `summary.json` + fingerprint; no editar a
    mano las cifras del informe.

### 3.3. Formato de resultados

`docs/benchmarks/m1/<experiment_id>/<run_id>/results.jsonl` (una línea por ejecución):

```json
{
  "experiment_id": "M1-E01",
  "run_id": "2026-12-20T10-00-00Z",
  "system": "rust-pocket-castilian24-q8",
  "engine": "rust-pocket-tts",
  "engine_version": "3.3.0",
  "binary_sha256": "…",
  "model": "castilian-24l",
  "weights_sha256": "…",
  "config_sha256": "…",
  "quant": "q8_0",
  "phrase_id": "S_CAST",
  "run_kind": "cold",
  "process_kind": "resident_server",
  "seed": 1234,
  "threads": 4,
  "concurrency": 1,
  "load_time_s": null,
  "voice_state_time_s": null,
  "ttfa_s": 0.0,
  "gen_time_s": 0.0,
  "audio_duration_s": 0.0,
  "internal_audio_ms_total": null,
  "internal_gen_ms_total": null,
  "internal_rtf": null,
  "internal_rtfx": null,
  "rtf": 0.0,
  "rtfx": 0.0,
  "weighted_rtf": null,
  "peak_rss_mb": 0.0,
  "rss_steady_mb": 0.0,
  "cpu_percent": 0.0,
  "energy_j": null,
  "energy_reason": "no_permission",
  "status": "ok",
  "error_code": null,
  "wav_sha256": "…",
  "text_normalized": "…",
  "normalizer_version": "0.1"
}
```

Los agregados (mediana, IQR, p50/p95/p99, `weighted_rtf`, throughput) se calculan
desde `results.jsonl` y se guardan en `summary.json`; no se copian cifras a mano al
informe. Las muestras de audio y los pesos no se commitean; se guardan fuera de Git
con sus hashes.

### 3.4. Intervalos de confianza y comparación

- Bootstrap sobre clips/frases o peticiones: 1.000 remuestreos, IC 95 %, semilla fija
  registrada en el manifiesto (propuesta Voxforge `20261218`; no cambiarla tras ver
  resultados).
- Comparaciones A/B (p. ej. Q8_0 vs Q4_K, con/sin `text_norm`, 6L vs 24L): bootstrap
  **pareado por clip/petición**; se reporta diferencia media e IC. Si el IC cruza 0,
  no se declara ganador.
- No se declara equivalencia por un IC que no muestre diferencia; se exige margen de
  no inferioridad predeclarado y muestra suficiente.

### 3.5. Fingerprint JSON mínimo

```json
{
  "experiment_id": "M1-E01",
  "run_id": "2026-12-20T10-00-00Z",
  "host": {
    "hostname": "…", "os": "Ubuntu 26.04.1", "kernel": "7.0.0-48-generic",
    "cpu": "AMD Ryzen 7 7730U", "cores": 8, "threads": 16,
    "ram_total_bytes": 11885113344, "governor": "powersave",
    "cpu_flags": ["avx2", "fma", "f16c"], "avx512": false,
    "loadavg_start": [0.5, 0.3, 0.2], "loadavg_end": [0.5, 0.3, 0.2],
    "cgroup_limits": {"cpu_quota": null, "memory_max_bytes": null}
  },
  "gpu": [{"available": false, "reason": "not_configured"}],
  "energy": {"rapl_available": false, "turbostat_available": false, "reason": "no_permission"},
  "engine": {"id": "rust-pocket-tts", "version": "3.3.0", "binary_sha256": "…", "flags": ["serve", "--quantize"]},
  "model": {"repo": "inferencekey/pocket-tts-spanish-24l-castilian", "revision": "main-sha", "file": "model.safetensors", "sha256": "…", "quant": "q8_0"},
  "tokenizer": {"repo": "kyutai/pocket-tts-without-voice-cloning", "file": "languages/spanish_24l/tokenizer.json", "sha256": "…"},
  "runtime": {"python": "3.12.16", "torch": null, "pocket_tts": null, "ffmpeg": "8.0.1-3ubuntu2"},
  "created_at": "2026-12-20T10:00:00Z"
}
```

Campos no disponibles: `null` con `reason`.

## 4. Evaluación de calidad en español peninsular

La evaluación de calidad es **dual y obligatoria**:

### 4.1. Lista de verificación humana (obligatoria)

Una persona nativa escucha cada muestra (o una muestra estratificada declarada) y
puntúa/registra por escrito, con muestra ciega cuando se comparen sistemas:

1. **Inteligibilidad:** ¿se entiende todo el mensaje sin esfuerzo? ¿hay omisiones,
   sustituciones, repeticiones o alucinaciones?
2. **Distinción castellana `/θ/` vs `/s/`:** verificar palabras con `c`/`z`/`s`
   (p. ej. «cero», «código», «siete», «dirección», «veintiséis») para confirmar
   *distinción* y no *seseo*. **Un ASR no sirve para esto** (su normalización y
   modelo pueden colapsar el contraste); requiere escucha humana.
3. **Naturalidad:** prosodia, entonación interrogativa `¿…?` y exclamativa `¡…!`,
   pausas, ritmo, ausencia de cortes/artefactos metálicos o ruido.
4. **Números, decimales, fechas, horas y moneda:** leer `422` («cuatrocientos
   veintidós»), `0,35` («cero coma treinta y cinco»), `18/12/2026`, `14:30`,
   `12,50 €`, `7730U` de forma natural y correcta.
5. **Siglas y acrónimos:** `HTTP`, `RTF`, `CPU`, `JSON`, `API`, `GPU`, `RAM`, `URL`,
   `LLM`, `TTS`, `ASR`, `Docker`, `Ryzen`, `Linux`; verificar deletreo/expansión
   acordada y consistencia.
6. **Terminología IT y *code-switching* es/en:** pronunciación de términos ingleses
   integrados, nombres de producto, carga de trabajo y legibilidad.
7. **Prosodia en textos largos:** cambios de entonación, pausas en puntuación,
   consistencia entre chunks y ausencia de truncamientos en fronteras.
8. **Similitud de voz en clonación** (solo cuando aplique y con consentimiento):
   similitud timbre/acento, naturalidad de la voz clonada, identidad percibida y
   prueba ABX/MOS con al menos 3 oyentes y escala documentada; no se evalúa con voz
   clonada sin consentimiento ni con voces `CC-BY-NC`.

### 4.2. Taxonomía de defectos (para registrar cada fallo humano)

| Código | Defecto | Ejemplo |
|---|---|---|
| `D-PHON` | Sustitución/error fonético | decir «sis» por «ciz» o «vano visa visa» |
| `D-SESEO` | *Seseo* / pérdida de *distinción* | `cero` → `sero`, `código` → `código` con /s/ |
| `D-OMIT` | Omisión de palabra o sílaba | saltarse una cifra o un acrónimo |
| `D-HALL` | Alucinación/repetición | añadir sílabas o palabras no presentes |
| `D-TRUNC` | Corte final o de chunk | audio incompleto o silencio prematuro |
| `D-PROSO` | Prosodia incorrecta | entonación afirmativa en pregunta, ritmo entrecortado |
| `D-NUM` | Número/fecha/hora mal leído | `0,35` leído como `treinta y cinco` |
| `D-ACRO` | Sigla/acrónimo mal deletreado o pronunciado | `JSON` ininteligible |
| `D-CODE` | *Code-switching* deficiente | anglicismo pronunciado de forma confusa |
| `D-VOICE` | Problema de similitud/identidad de voz clonada | timbre muy distinto |
| `D-ART` | Artefacto acústico | clic, ruido, saturación, corte metálico |

### 4.3. Retro-transcripción automática auxiliar con Voxmancer

- Se usa `CrispASR 0.8.57` + `Cohere Transcribe 2.0 Nano Q4_K` (binario y GGUF
  verificados por SHA-256 en M0) **solo como métrica auxiliar** de inteligibilidad y
  omisiones.
- Normalización de referencia/hipótesis documentada: minúsculas, eliminación de
  tildes/puntuación, colapso de espacios; WER sobre tokens y CER sobre caracteres sin
  espacios. Se reporta WER/CER por clip y agregado; nunca solo el agregado.
- **Salvedad explícita:** un ASR no distingue *seseo* de *distinción* y puede ser la
  causa de parte del WER alto en `S_TECH` (M0 observó WER 0,60–0,85 en `S_TECH`
  frente a 0,00 en `S_CAST`). Si el ASR falla, no se concluye automáticamente que el
  TTS esté mal; se requiere escucha humana y, cuando se pueda, un segundo ASR para
  atribuir la causa. Los resultados automáticos nunca sustituyen la sección 4.1.

### 4.4. Conjuntos de frases de evaluación

- `S_CAST` y `S_TECH` (definidas en `docs/benchmarks/m0/m0_probe_report.md`) como
  referencia de regresión.
- Set mínimo M1 (5–20 frases) con: pregunta con `¿?`, exclamación `¡!`, números
  enteros/decimales, fechas, horas, moneda, siglas IT, `Ryzen 7 7730U`, *code-switching*
  es/en y una frase larga multi-chunk.
- Set ampliado en M8 con corpus propio/CC y validación humana de referencias; si no
  se puede publicar audio, se publican hashes, metadatos y métricas.

## 5. Semántica de disponibilidad y reporte

- Métrica ausente = `null` + `reason`; nunca `0`. En Prometheus: no emitir serie
  numérica y exponer `voxforge_metric_available{metric} 0`.
- Energía: `energy_j = null`, `rapl_available = false`,
  `energy_reason = "no_permission"` en este host; no se estima ni se usa 0.
- Un resultado `n < 3` se marca **preliminar**.
- Tabla por sistema/escenario/motor: mediana + IQR + p50/p95/p99 + `n`; incluir fallos
  y configs descartadas; declarar hardware, versiones y quant en la misma tabla.
- Separar «medido por Voxforge» de «publicado por fabricante» y de «sonda M0
  desechable».

## 6. Conservación de muestras, configs y resultados

- **En Git:** documentos Markdown, manifiestos, `results.jsonl`, `summary.json`,
  fingerprints JSON, configs y scripts; nunca binarios de audio/pesos (`.wav`, `.mp3`,
  `.flac`, `.pcm`, `.safetensors`, `.onnx`, `.gguf`, `.pt`).
- **Fuera de Git (carpeta local/almacenamiento de artefactos):** WAV de muestra,
  estados de voz `.safetensors`, pesos descargados, logs `stderr` crudos. Se indexan
  por SHA-256 en el manifiesto/resultado para reproducibilidad.
- Cada experimento declara antes de medir: hipótesis, sistemas, dataset/frases,
  variables (modelo, quant, hilos, concurrencia, `text_norm` on/off), semilla,
  bootstrap, `run_kind`, repeticiones y orden. Un cambio exige `run_id` nuevo.
- Retención de artefactos temporales del servicio: TTL configurable y borrado
  verificable; no se publican audios con voz identificable sin consentimiento.

## 7. Criterios de aceptación del arnés (M1)

| ID | Criterio |
|---|---|
| V-01 | Un comando ejecuta un manifiesto y genera `results.jsonl` + `summary.json` + `fingerprint.json`. |
| V-02 | Repetir la misma ejecución con la misma semilla produce WAV determinista o se documenta la no determinista, y RTF dentro de ±10 %. |
| V-03 | El scorer WER/CER pasa tests con casos conocidos (inserción, borrado, sustitución, tildes, puntuación, números). |
| V-04 | TTFA y streaming se prueban con un motor falso de latencia controlada y con el worker Rust real. |
| V-05 | Un fallo/cancelación se registra con código y no aborta el resto del manifiesto. |
| V-06 | El informe se genera desde JSONL/summary sin copiar cifras a mano. |
| V-07 | Las métricas ausentes (energía/RAPL) aparecen como `null` + `reason`; nunca 0. |
| V-08 | El benchmark de M1 mide al menos 5 repeticiones × frases `S_CAST`/`S_TECH`/set mínimo en frío y caliente, con escucha humana y retro-transcripción auxiliar. |
