# Informe M1 — Prototipo CPU de síntesis castellana (M1-E01)

- **Run:** `2026-12-18T13-43-40Z`
- **Generado automáticamente:** `2026-12-18T17:39:54Z` desde `fingerprint.json`, `summary.json` y `quality_summary.json` (sin cifras escritas a mano).
- **Estado del hito:** **M1 ABIERTO** — correcciones `M1-T3a` aplicadas; auditoría independiente `M1-T3` por GLM 5.3 Flash (`nan/glm5.3-flash`, `variant: "xhigh"`) con veredicto `PASS_WITH_MINOR_NOTES` (0 CRITICAL/HIGH/MEDIUM, 5 LOW remediados en `M1-T4`); pendientes evaluación auditiva humana (`M1-AC-10`), re-verificación independiente `M1-T5` (GLM 5.3 Flash), decisión del propietario sobre `M1-AC-11` y aprobación final de Orchestrator (Neon); el implementador no concede el cierre.

## 1. Huella de entorno y reproducibilidad

| Campo | Valor |
|---|---|
| Host | antares-monitor |
| OS / kernel | Ubuntu 26.04.1 LTS / `7.0.0-48-generic` |
| CPU | AMD Ryzen 7 7730U with Radeon Graphics |
| Núcleos / hilos lógicos | 8 / 16 |
| RAM total | 11885113344 B |
| Gobernador | powersave |
| Flags AVX2 / AVX-512 | True / False |
| loadavg inicio / fin | [0.9736328125, 0.8291015625, 0.67919921875] / [1.9208984375, 2.6611328125, 2.74072265625] |
| Energía RAPL | disponible=False; energy_j=None (no_permission) |
| kernel cmdline sanitizado | UUID raíz redactado (`root=UUID=<REDACTED>`) |

### Motor, modelos y artefactos

| Artefacto | Versión / SHA-256 / comprobación | Estado |
|---|---|---|
| Binario Rust `pocket-tts` | `pocket-tts 3.3.0`; `3bb8962b52b04be0144fba2ac01f4a9f2b390337649d7b2460b722f1830f4c51`; flags Q8_0 `['serve', '--quantize']` / FP32 `['serve']` | coincide |
| Castilian 24L (model.safetensors) | repo `inferencekey/pocket-tts-spanish-24l-castilian`; `c40496bfc6357a56dccfd836d698b7f420f5d9eaa1072efde40bde049d7d690d`; 1344315200 B; licencia `CC-BY-4.0 + Prohibited use` | coincide |
| Spanish 6L (model.safetensors) | repo `kyutai/pocket-tts-without-voice-cloning`; `c4988ff376692f2ab1e85b17350755b08f16e49c0b5f0de8b271efa9abd71de7`; 219029196 B | coincide |
| Tokenizer | `kyutai/pocket-tts-without-voice-cloning` / `languages/spanish_24l/tokenizer.json`; `9ade09bbdc64ab2b59952b90773fa0890b780ece4fd5aef0d36a00c6ad5f0531` | True |
| Estado de voz Alba Castilian 24L | `c6dd3095535cf41885da9069e567c6f3136c3daf86984079f3f3b4ee50f062bf`; voice manifest `5a26f92538fac010bd8245645588391ea93911ed566ec740c238a1717532bc6f`; pesos=True, config=True, audio fuente=True, estado=True | compatible |
| Runtime Python API | Python `3.12.16`; torch=None, onnxruntime=None, torchao=None, pocket_tts=None | sin motores en proceso |
| Herramientas externas | ffmpeg `ffmpeg version 8.0.1-3ubuntu2 Copyright (c) 2000-2025 the FFmpeg developers`; strace `strace -- version 6.19`; CrispASR `=== build info ===` (`4d29d4c23777ac9de64f2e122a1b575cb0ffb9eff224029f23d7cc3cb5d05f3b`); Cohere Nano Q4_K `8371a9b6f043166d2775094de78bf070f949959abb5739be247c5300b8deb3b6` | solo lectura |
| Corpus y diccionario | `a50fe935f0cb18ce7f2359453c2d765bcda36bbd69e9d97df54fbf2fd5ef3053`; diccionario `7cc65b39763def64685d25cd273635802a1a0500845d5a8aa6af7e1360bc99a9`; normalizer `0.1` | fijados por SHA-256 |

## 2. Protocolo y metodología

- Semilla de generación `1234`; bootstrap con `1000` remuestreos, semilla `20261218`; `3` calentamientos registrados aparte en `warmups.jsonl` y excluidos de los estadísticos; `5` repeticiones medidas por caso en régimen `warm`.
- Filas medidas: `212`; filas de calentamiento: `21`; errores: `0`; duración total del run `1384.3 s`.
- Métricas separadas explícitamente: `internal_rtf`/`internal_rtfx` (líneas `Generated:` de stderr del motor Rust, sin carga), `wall_rtf`/`wall_rtfx` (extremo a extremo vía HTTP API/servicio, incluyendo `text_norm`) y `ttfa_s` (primer byte PCM real: `byte > 44` en WAV, `byte > 0` en PCM).
- La configuración `rust-castilian24l-q8-raw` ejecuta `text_norm=OFF` a través de `SynthesisService` (transporte sin uvicorn; diagnóstico A/B pareado); el resto de configuraciones usan la API HTTP real `/v1/audio/speech`.
- El arranque frío se etiqueta `cold_uncontrolled`: no se vació la caché del SO; `load_time_s` y `voice_state_time_s` se midieron con timestamps `strace openat` sobre procesos nuevos (ver columna de método en `results.jsonl`).
- `voice_state_time_s` en workers residentes (`warm`) es `null` con `voice_state_time_reason = not_separated_in_serve` porque el servidor Rust no separa esa fase en ejecución caliente; nunca se estimó.
- La referencia Python FP32 (entorno de solo lectura de M0) es una **referencia experimental auxiliar (Q-003)** y no un candidato de runtime.
- Energía: todos los resultados llevan `energy_j: null` y `energy_reason: no_permission` (RAPL no legible sin `sudo`).

## 3. Rendimiento

### 3.1. Agregados por sistema

| Sistema | n | Modelo / quant | Rayon / hilos reales | internal_rtf mediana | internal_rtfx mediana | wall_rtf mediana | wall_rtf IQR | wall_rtf bootstrap IC95 | ttfa_s mediana | ttfa_s p95 | weighted_rtf | weighted_internal_rtf | peak RSS MB (máx) | RSS steady MB (máx) | MemAvailable MB (mín) | errores |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `rust-castilian24l-fp32` | 30 | castilian-24l / fp32 | 4 / [20, 21] | 0.8559 | 1.17 | 0.8477 | 0.0279 | [0.8322, 0.8546] | 0.337 | 0.500 | 0.8491 | 0.8574 | 2579.1 | 1695.1 | 2821.4 | 0 |
| `rust-castilian24l-q8` | 60 | castilian-24l / q8_0 | 4 / [20, 21] | 0.3455 | 2.89 | 0.3435 | 0.0131 | [0.3392, 0.3478] | 0.261 | 0.419 | 0.3460 | 0.3472 | 1748.3 | 675.7 | 3717.3 | 0 |
| `rust-castilian24l-q8-raw` | 35 | castilian-24l / q8_0 | 4 / [21] | 0.3433 | 2.91 | 0.3414 | 0.0130 | [0.3385, 0.3446] | 0.253 | 0.300 | 0.3431 | 0.3451 | 1738.6 | 667.8 | 3867.5 | 0 |
| `rust-castilian24l-q8-t1` | 15 | castilian-24l / q8_0 | 1 / [17, 18] | 0.5470 | 1.83 | 0.5452 | 0.0246 | [0.5382, 0.5648] | 0.656 | 0.947 | 0.5481 | 0.5502 | 1748.3 | 571.7 | 4073.1 | 0 |
| `rust-castilian24l-q8-t2` | 15 | castilian-24l / q8_0 | 2 / [18, 19] | 0.3834 | 2.61 | 0.3815 | 0.0150 | [0.3797, 0.3911] | 0.422 | 0.599 | 0.3880 | 0.3886 | 1748.2 | 596.2 | 3936.1 | 0 |
| `rust-castilian24l-q8-t4` | 15 | castilian-24l / q8_0 | 4 / [20, 21] | 0.3502 | 2.86 | 0.3503 | 0.0080 | [0.3436, 0.3519] | 0.297 | 0.423 | 0.3471 | 0.3474 | 1748.1 | 658.8 | 3968.5 | 0 |
| `rust-spanish6l-q8` | 30 | spanish-6l / q8_0 | 4 / [21] | 0.1473 | 6.79 | 0.1488 | 0.0120 | [0.1453, 0.1537] | 0.095 | 0.135 | 0.1490 | 0.1477 | 631.3 | 506.0 | 4073.3 | 0 |

Nota: `weighted_rtf = Σ gen_time_s / Σ audio_duration_s`; la media aritmética y demás estadísticos están en `summary.json`. `internal_rtf` y `wall_rtf` no se mezclan; `ttfa_s` se reporta aparte.

### 3.2. Detalle por sistema y frase

#### `rust-castilian24l-q8`

| Frase | n | wall_rtf mediana | wall_rtf IQR | internal_rtf mediana | internal_rtfx mediana | ttfa_s mediana | ttfa_s p95 | weighted_rtf | duración audio s |
|---|---|---|---|---|---|---|---|---|---|
| `P01_S_CAST` | 5 | 0.3391 | 0.0066 | 0.3426 | 2.92 | 0.239 | 0.243 | 0.3429 | 6.12 |
| `P02_S_TECH` | 5 | 0.3497 | 0.0015 | 0.3504 | 2.85 | 0.419 | 0.438 | 0.3505 | 11.16 |
| `P03_DISTINCION` | 5 | 0.3326 | 0.0038 | 0.3357 | 2.98 | 0.214 | 0.220 | 0.3331 | 6.84 |
| `P04_PROSODIA` | 5 | 0.3324 | 0.0032 | 0.3344 | 2.99 | 0.250 | 0.257 | 0.3348 | 8.60 |
| `P05_NUM_APOCOPE` | 5 | 0.3444 | 0.0097 | 0.3466 | 2.89 | 0.269 | 0.277 | 0.3507 | 9.48 |
| `P06_FECHAS_HORAS_DIVISA` | 5 | 0.3367 | 0.0132 | 0.3377 | 2.96 | 0.188 | 0.190 | 0.3419 | 12.76 |
| `P07_TECH_NET_VER` | 5 | 0.3450 | 0.0050 | 0.3455 | 2.89 | 0.261 | 0.301 | 0.3453 | 15.64 |
| `P08_UNIDADES_SIGLAS` | 5 | 0.3623 | 0.0148 | 0.3634 | 2.75 | 0.364 | 0.426 | 0.3601 | 13.88 |
| `P09_CODE_SWITCH` | 5 | 0.3399 | 0.0070 | 0.3424 | 2.92 | 0.252 | 0.255 | 0.3453 | 7.40 |
| `P10_ROMAN_ABREV` | 5 | 0.3394 | 0.0043 | 0.3409 | 2.93 | 0.266 | 0.276 | 0.3400 | 11.00 |
| `P11_CUSTOM_DICT` | 5 | 0.3370 | 0.0067 | 0.3394 | 2.95 | 0.263 | 0.271 | 0.3436 | 7.48 |
| `P12_LONG_FORM` | 5 | 0.3495 | 0.0040 | 0.3492 | 2.86 | 0.292 | 0.324 | 0.3483 | 33.08 |

#### `rust-castilian24l-q8-raw`

| Frase | n | wall_rtf mediana | wall_rtf IQR | internal_rtf mediana | internal_rtfx mediana | ttfa_s mediana | ttfa_s p95 | weighted_rtf | duración audio s |
|---|---|---|---|---|---|---|---|---|---|
| `P01_S_CAST` | 5 | 0.3446 | 0.0184 | 0.3498 | 2.86 | 0.229 | 0.229 | 0.3502 | 6.12 |
| `P02_S_TECH` | 5 | 0.3415 | 0.0025 | 0.3433 | 2.91 | 0.186 | 0.187 | 0.3429 | 12.36 |
| `P05_NUM_APOCOPE` | 5 | 0.3543 | 0.0224 | 0.3564 | 2.81 | 0.296 | 0.302 | 0.3509 | 11.48 |
| `P06_FECHAS_HORAS_DIVISA` | 5 | 0.3377 | 0.0120 | 0.3389 | 2.95 | 0.281 | 0.299 | 0.3402 | 15.64 |
| `P07_TECH_NET_VER` | 5 | 0.3349 | 0.0042 | 0.3357 | 2.98 | 0.215 | 0.237 | 0.3362 | 16.84 |
| `P08_UNIDADES_SIGLAS` | 5 | 0.3405 | 0.0015 | 0.3423 | 2.92 | 0.290 | 0.293 | 0.3431 | 12.12 |
| `P09_CODE_SWITCH` | 5 | 0.3456 | 0.0174 | 0.3491 | 2.86 | 0.253 | 0.272 | 0.3468 | 8.28 |

#### `rust-castilian24l-fp32`

| Frase | n | wall_rtf mediana | wall_rtf IQR | internal_rtf mediana | internal_rtfx mediana | ttfa_s mediana | ttfa_s p95 | weighted_rtf | duración audio s |
|---|---|---|---|---|---|---|---|---|---|
| `P01_S_CAST` | 5 | 0.8536 | 0.0467 | 0.8731 | 1.15 | 0.325 | 0.349 | 0.8515 | 6.28 |
| `P02_S_TECH` | 5 | 0.8660 | 0.0053 | 0.8755 | 1.14 | 0.498 | 0.510 | 0.8631 | 11.40 |
| `P03_DISTINCION` | 5 | 0.8175 | 0.0103 | 0.8352 | 1.20 | 0.295 | 0.313 | 0.8257 | 6.84 |
| `P07_TECH_NET_VER` | 5 | 0.8400 | 0.0163 | 0.8472 | 1.18 | 0.337 | 0.350 | 0.8418 | 15.56 |
| `P09_CODE_SWITCH` | 5 | 0.8325 | 0.0187 | 0.8478 | 1.18 | 0.334 | 0.344 | 0.8343 | 7.96 |
| `P12_LONG_FORM` | 5 | 0.8551 | 0.0033 | 0.8576 | 1.17 | 0.385 | 0.400 | 0.8556 | 32.60 |

#### `rust-spanish6l-q8`

| Frase | n | wall_rtf mediana | wall_rtf IQR | internal_rtf mediana | internal_rtfx mediana | ttfa_s mediana | ttfa_s p95 | weighted_rtf | duración audio s |
|---|---|---|---|---|---|---|---|---|---|
| `P01_S_CAST` | 5 | 0.1458 | 0.0089 | 0.1442 | 6.94 | 0.087 | 0.091 | 0.1477 | 6.44 |
| `P02_S_TECH` | 5 | 0.1656 | 0.0070 | 0.1651 | 6.06 | 0.131 | 0.138 | 0.1653 | 11.96 |
| `P03_DISTINCION` | 5 | 0.1425 | 0.0122 | 0.1409 | 7.10 | 0.086 | 0.087 | 0.1430 | 5.88 |
| `P07_TECH_NET_VER` | 5 | 0.1518 | 0.0035 | 0.1508 | 6.63 | 0.095 | 0.102 | 0.1516 | 15.56 |
| `P09_CODE_SWITCH` | 5 | 0.1479 | 0.0073 | 0.1452 | 6.89 | 0.094 | 0.102 | 0.1469 | 6.68 |
| `P12_LONG_FORM` | 5 | 0.1429 | 0.0055 | 0.1421 | 7.04 | 0.104 | 0.123 | 0.1434 | 30.92 |

### 3.3. Barrido de hilos (`RAYON_NUM_THREADS` 1/2/4, subset core)

| Sistema | RAYON_NUM_THREADS config | hilos reales medidos | internal_rtf mediana | internal_rtfx mediana | wall_rtf mediana | weighted_rtf | ttfa_s mediana | peak RSS MB | wall_rtf mediana por frase |
|---|---|---|---|---|---|---|---|---|---|
| `rust-castilian24l-q8-t1` | 1 | [17, 18] | 0.5470 | 1.83 | 0.5452 | 0.5481 | 0.656 | 1748.3 | P01_S_CAST:0.537, P02_S_TECH:0.565, P12_LONG_FORM:0.544 |
| `rust-castilian24l-q8-t2` | 2 | [18, 19] | 0.3834 | 2.61 | 0.3815 | 0.3880 | 0.422 | 1748.2 | P01_S_CAST:0.378, P02_S_TECH:0.398, P12_LONG_FORM:0.382 |
| `rust-castilian24l-q8-t4` | 4 | [20, 21] | 0.3502 | 2.86 | 0.3503 | 0.3471 | 0.297 | 1748.1 | P01_S_CAST:0.344, P02_S_TECH:0.351, P12_LONG_FORM:0.344 |

### 3.4. Arranque frío (`cold_uncontrolled`, 3 arranques por modelo)

| Sistema | n | load_time_s mediana | load_time_s p95 | voice_state_time_s mediana | primer ttfa_s mediana | primer ttfa_s p95 | primer wall_rtf mediana | primer gen_time_s mediana |
|---|---|---|---|---|---|---|---|---|
| `rust-castilian24l-q8` | 3 | 0.9895 | 0.9898 | 0.0272 | 0.3910 | 0.3941 | 0.3887 | 2.4100 |
| `rust-spanish6l-q8` | 3 | 0.3355 | 0.3381 | 0.0096 | 0.2002 | 0.2003 | 0.1767 | 1.1237 |

### 3.5. Referencia auxiliar Python FP32 (Q-003, experimental)

| Frase | rep | load_time_s | voice_state_time_s | ttfa_s | wall_rtf | peak RSS MB | RSS steady MB | torch threads | internal_rtf |
|---|---|---|---|---|---|---|---|---|---|
| `P01_S_CAST` | 1 | 2.1095 | 0.0011 | 0.6359 | 1.1548 | 2933.5 | 1707.0 | 1 | null |
| `P01_S_CAST` | 2 | 2.1095 | 0.0011 | 0.6136 | 1.1293 | 2933.5 | 1750.1 | 1 | null |
| `P01_S_CAST` | 3 | 2.1095 | 0.0011 | 0.6141 | 1.1427 | 2933.5 | 1715.6 | 1 | null |
| `P02_S_TECH` | 1 | 2.1308 | 0.0011 | 0.9477 | 1.1365 | 2933.6 | 1728.4 | 1 | null |
| `P02_S_TECH` | 2 | 2.1308 | 0.0011 | 0.9321 | 1.1499 | 2933.6 | 1792.9 | 1 | null |
| `P02_S_TECH` | 3 | 2.1308 | 0.0011 | 0.9345 | 1.1503 | 2933.6 | 1814.3 | 1 | null |

Agregado Python FP32 (n=6): wall_rtf mediana 1.1463, ttfa_s mediana 0.7840, peak RSS MB 2933.6. `internal_rtf` es `null` con motivo `not_supported` (no expone líneas `Generated:`).

### 3.6. Presupuesto de recursos observado (M1-AC-11)

- Pico RSS worker Castilian 24L Q8_0: `1748.31 MB` (objetivo ≤ 2048 MB): `cumple`.
- Pico RSS perfil eco Spanish 6L Q8_0 (`VmHWM`): `631.32 MB` (objetivo ≤ 600 MB): `no cumple`; RSS estable máximo en `spanish-6l` (`VmRSS`): `506.00 MB`.
- RSS máximo del proceso API/arnés: `83.21 MB` (objetivo < 200 MB): `cumple`.
- `MemAvailable` mínimo muestreado: `2821.39 MB` (suelo ≥ 1024 MB): `cumple`.

Nota `M1-AC-11`: el umbral de `600 MB` no se modifica. El `VmHWM` de `631.32 MB` incluye el pico transitorio de cuantización al arranque del worker; el RSS estable medido en `spanish-6l` es `506.00 MB`. El criterio se reporta honestamente con el `VmHWM` tal como exige el protocolo.

## 4. Verificación de runtime y offline

| Prueba | Resultado observado | Estado |
|---|---|---|
| Streaming API WAV + cabeceras | muestras=165; primer chunk antes de completar=True; cabecera WAV streaming coherente=True; `X-Voxforge-TTFA-Ms` presente=True; delta máx cabecera-cliente=0.0107 s | verde |
| Streaming PCM (`byte > 0`) | ttfa_s=0.2332; gen_time_s=2.3481; bytes=332160; content-type=`audio/pcm`; mean/max=-25.70/-7.30 dB | verde |
| CLI `voxforge synth` real | rc=0; duración=3.320 s; mean/max=-25.90/-8.50 dB; engine=`rust-pocket-castilian-24l-q8_0` | verde |
| Cancelación por desconexión | latencia hasta liberar generación=0.0320 s; active_requests=0=True; siguiente petición=True (1.219 s); mismo PID worker=True | verde |
| Backpressure lector lento (timeout de drenaje) | timeout observado=True en 21.60 s; métrica de error +1; siguiente petición=True (1.358 s); mismo PID worker=True | verde |
| Offline estricto + strace | strace_disponible=True; líneas connect totales=0; connects externos=0; loopback=[]; HF_HUB_OFFLINE=1 y proxies inválidos=http://127.0.0.1:9 | verde |
| Validación de todos los WAV guardados | total=233; todos válidos=True; 24 kHz mono s16le=True; RMS no nulo=True; mean_volume dB rango [-31.10, -23.20] | verde |
| Procesos huérfanos y limpieza | huérfanos tras el run=[] | verde |
| Imports prohibidos en `src/voxforge` | ofensores=[] | verde |
| Higiene de repositorio (`git ls-files`) | archivos rastreados al cierre del run M1-E01=65; binarios=[]; rutas ignoradas rastreadas=[] | verde |

## 5. Evaluación de calidad automática y acústica

- **Estado de escucha humana:** `pendiente_escucha_humana`. No se han inventado ni rellenado puntuaciones; la retro-transcripción es auxiliar.
- **ASR auxiliar:** `CrispASR 0.8.57` + `Cohere Transcribe 2.0 Nano Q4_K`; muestras transcritas=212; ejecuciones CrispASR únicas=0; caché=212; no disponibles=0.
- **Salvedad:** Auxiliary ASR only; never replaces human listening and cannot verify Castilian /θ/ vs /s/ distinction.
- **Métrica principal no circular (`orthographic`):** Primary non-circular metric: CrispASR transcript vs corpus raw_text, both in orthographic space (numbers/acronyms preserved); text_norm is not used in this scoring path.
- **Métrica complementaria simétrica (`spoken_canonical`):** Complementary symmetric metric: normalize_spanish(..., dictionary=custom dictionary) applied to BOTH raw_text and transcript before WER/CER, resolving spoken/orthographic equivalences such as 21 <-> veintiún or 99,5% <-> noventa y nueve coma cinco por ciento. (normalizer `0.1.1`).
- **Diagnóstico legado (`asymmetric_vs_spoken_ref`):** Legacy diagnostic retained only for transparency with the previous M1-E01 scoring: raw transcript vs expanded spoken_reference; it penalised orthographic ITN output from CrispASR and is not used for acceptance.
- **Trazabilidad de normalizer:** M1-E01 WAVs were generated with normalizer 0.1; the POSIX path rule (paths: /datos/Voxforge -> barra datos barra vóxforch) was added in 0.1.1 after the benchmark run without regenerating WAVs, results or fingerprint.

### 5.1. WER/CER auxiliares por sistema (métricas limpias)

| Sistema | n | WER corpus ortográfica | CER corpus ortográfica | WER macro ortográfica | WER corpus canónica | CER corpus canónica | WER mediana canónica | coincidencia exacta canónica |
|---|---|---|---|---|---|---|---|---|
| `python-castilian24l-fp32-aux` | 6 | 0.0476 | 0.0063 | 0.0500 | 0.0500 | 0.0245 | 0.0789 | 0.5000 |
| `rust-castilian24l-fp32` | 30 | 0.1138 | 0.0758 | 0.1305 | 0.0952 | 0.0531 | 0.1111 | 0.2000 |
| `rust-castilian24l-q8` | 60 | 0.1829 | 0.1512 | 0.2216 | 0.0965 | 0.0559 | 0.0278 | 0.4000 |
| `rust-castilian24l-q8-raw` | 35 | 0.5138 | 0.6108 | 0.5058 | 0.6135 | 0.5007 | 0.6744 | 0.1429 |
| `rust-castilian24l-q8-t1` | 15 | 0.0643 | 0.0441 | 0.0628 | 0.0459 | 0.0268 | 0.0227 | 0.3333 |
| `rust-castilian24l-q8-t2` | 15 | 0.0730 | 0.0534 | 0.0674 | 0.0541 | 0.0314 | 0.0227 | 0.3333 |
| `rust-castilian24l-q8-t4` | 15 | 0.0957 | 0.0672 | 0.0890 | 0.0770 | 0.0476 | 0.0341 | 0.3333 |
| `rust-spanish6l-q8` | 30 | 0.1127 | 0.0710 | 0.1248 | 0.0908 | 0.0521 | 0.0789 | 0.1667 |

Detección: minúsculas, NFD sin tildes, puntuación a espacios y colapso de espacios; WER sobre tokens y CER sobre caracteres sin espacios. `orthographic` compara la transcripción frente a `raw_text` sin usar `text_norm` en el scoring; `spoken_canonical` normaliza ambos lados con `normalize_spanish` y el diccionario configurable. El diagnóstico asimétrico legado se conserva en `quality_summary.json` → `systems.<sistema>.asymmetric_vs_spoken_ref` y `samples.<i>.metrics.asymmetric_vs_spoken_ref`.

#### Diagnóstico legado asimétrico (no usado para aceptación)

| Sistema | n | WER corpus legado | CER corpus legado | WER macro legado |
|---|---|---|---|---|
| `python-castilian24l-fp32-aux` | 6 | 0.4833 | 0.4082 | 0.3816 |
| `rust-castilian24l-fp32` | 30 | 0.3921 | 0.3246 | 0.3339 |
| `rust-castilian24l-q8` | 60 | 0.3980 | 0.3442 | 0.3597 |
| `rust-castilian24l-q8-raw` | 35 | 0.6181 | 0.5030 | 0.5435 |
| `rust-castilian24l-q8-t1` | 15 | 0.4095 | 0.3207 | 0.3761 |
| `rust-castilian24l-q8-t2` | 15 | 0.4216 | 0.3299 | 0.3839 |
| `rust-castilian24l-q8-t4` | 15 | 0.4324 | 0.3399 | 0.3909 |
| `rust-spanish6l-q8` | 30 | 0.3868 | 0.3210 | 0.3307 |

#### WER/CER por frase — `rust-castilian24l-q8`

| Frase | n | WER corpus ortográfica | CER corpus ortográfica | WER corpus canónica | CER corpus canónica | coincidencia exacta canónica |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |
| `P02_S_TECH` | 5 | 0.1600 | 0.0453 | 0.1474 | 0.0712 | 0.0000 |
| `P03_DISTINCION` | 5 | 0.2000 | 0.0656 | 0.2000 | 0.0656 | 0.0000 |
| `P04_PROSODIA` | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |
| `P05_NUM_APOCOPE` | 5 | 0.1481 | 0.1556 | 0.0000 | 0.0000 | 1.0000 |
| `P06_FECHAS_HORAS_DIVISA` | 5 | 0.4667 | 0.6577 | 0.0278 | 0.0264 | 0.4000 |
| `P07_TECH_NET_VER` | 5 | 0.3143 | 0.3605 | 0.2372 | 0.1731 | 0.0000 |
| `P08_UNIDADES_SIGLAS` | 5 | 0.2500 | 0.3333 | 0.1500 | 0.0854 | 0.0000 |
| `P09_CODE_SWITCH` | 5 | 0.0778 | 0.0357 | 0.0778 | 0.0357 | 0.4000 |
| `P10_ROMAN_ABREV` | 5 | 0.3071 | 0.3955 | 0.0000 | 0.0000 | 1.0000 |
| `P11_CUSTOM_DICT` | 5 | 0.6727 | 0.2000 | 0.4444 | 0.2636 | 0.0000 |
| `P12_LONG_FORM` | 5 | 0.0630 | 0.0551 | 0.0295 | 0.0200 | 0.0000 |

#### WER/CER por frase — `rust-castilian24l-q8-raw`

| Frase | n | WER corpus ortográfica | CER corpus ortográfica | WER corpus canónica | CER corpus canónica | coincidencia exacta canónica |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |
| `P02_S_TECH` | 5 | 0.7400 | 0.6747 | 0.8000 | 0.5875 | 0.0000 |
| `P05_NUM_APOCOPE` | 5 | 0.4519 | 0.5733 | 0.4615 | 0.4554 | 0.0000 |
| `P06_FECHAS_HORAS_DIVISA` | 5 | 0.7810 | 1.8231 | 0.7833 | 0.6755 | 0.0000 |
| `P07_TECH_NET_VER` | 5 | 0.5929 | 0.8302 | 0.6651 | 0.5483 | 0.0000 |
| `P08_UNIDADES_SIGLAS` | 5 | 0.7750 | 0.8242 | 0.8500 | 0.6976 | 0.0000 |
| `P09_CODE_SWITCH` | 5 | 0.2000 | 0.0690 | 0.2000 | 0.0738 | 0.0000 |

#### WER/CER por frase — `rust-castilian24l-fp32`

| Frase | n | WER corpus ortográfica | CER corpus ortográfica | WER corpus canónica | CER corpus canónica | coincidencia exacta canónica |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |
| `P02_S_TECH` | 5 | 0.1600 | 0.0427 | 0.1263 | 0.0650 | 0.0000 |
| `P03_DISTINCION` | 5 | 0.2000 | 0.0656 | 0.2000 | 0.0656 | 0.0000 |
| `P07_TECH_NET_VER` | 5 | 0.3071 | 0.3698 | 0.2372 | 0.1682 | 0.0000 |
| `P09_CODE_SWITCH` | 5 | 0.0667 | 0.0238 | 0.0667 | 0.0238 | 0.2000 |
| `P12_LONG_FORM` | 5 | 0.0493 | 0.0399 | 0.0182 | 0.0073 | 0.0000 |

#### WER/CER por frase — `rust-spanish6l-q8`

| Frase | n | WER corpus ortográfica | CER corpus ortográfica | WER corpus canónica | CER corpus canónica | coincidencia exacta canónica |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |
| `P02_S_TECH` | 5 | 0.1000 | 0.0133 | 0.0789 | 0.0375 | 0.0000 |
| `P03_DISTINCION` | 5 | 0.1700 | 0.0557 | 0.1700 | 0.0557 | 0.0000 |
| `P07_TECH_NET_VER` | 5 | 0.3071 | 0.3558 | 0.2326 | 0.1771 | 0.0000 |
| `P09_CODE_SWITCH` | 5 | 0.1111 | 0.0238 | 0.1111 | 0.0238 | 0.0000 |
| `P12_LONG_FORM` | 5 | 0.0603 | 0.0418 | 0.0273 | 0.0127 | 0.0000 |

### 5.2. `text_norm` OFF vs ON (Q-005)

- `system_a=rust-castilian24l-q8-raw`, `system_b=rust-castilian24l-q8`. delta = error(system_a) - error(system_b); positive delta means text_norm ON reduces WER/CER.

**Métrica ortográfica no circular (`orthographic`).**

- Diferencia pareada por frase WER: media `0.3034` IC95 `[0.1579, 0.4453]` (n=7).
- Diferencia pareada por frase CER: media `0.4581` IC95 `[0.2091, 0.7511]`.
- Diferencia a nivel de muestra WER: media `0.3034` IC95 `[0.2386, 0.3661]` (n=35).

| Frase | WER a | WER b | ΔWER (a−b) | CER a | CER b | ΔCER (a−b) |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `P02_S_TECH` | 0.7400 | 0.1600 | 0.5800 | 0.6747 | 0.0453 | 0.6293 |
| `P05_NUM_APOCOPE` | 0.4519 | 0.1481 | 0.3037 | 0.5733 | 0.1556 | 0.4178 |
| `P06_FECHAS_HORAS_DIVISA` | 0.7810 | 0.4667 | 0.3143 | 1.8231 | 0.6577 | 1.1654 |
| `P07_TECH_NET_VER` | 0.5929 | 0.3143 | 0.2786 | 0.8302 | 0.3605 | 0.4698 |
| `P08_UNIDADES_SIGLAS` | 0.7750 | 0.2500 | 0.5250 | 0.8242 | 0.3333 | 0.4909 |
| `P09_CODE_SWITCH` | 0.2000 | 0.0778 | 0.1222 | 0.0690 | 0.0357 | 0.0333 |

**Métrica canónica simétrica hablada (`spoken_canonical`).**

- Diferencia pareada por frase WER: media `0.4457` IC95 `[0.2358, 0.6342]` (n=7).
- Diferencia pareada por frase CER: media `0.3780` IC95 `[0.1795, 0.5505]`.
- Diferencia a nivel de muestra WER: media `0.4457` IC95 `[0.3529, 0.5397]` (n=35).

| Frase | WER a | WER b | ΔWER (a−b) | CER a | CER b | ΔCER (a−b) |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `P02_S_TECH` | 0.8000 | 0.1474 | 0.6526 | 0.5875 | 0.0712 | 0.5162 |
| `P05_NUM_APOCOPE` | 0.4615 | 0.0000 | 0.4615 | 0.4554 | 0.0000 | 0.4554 |
| `P06_FECHAS_HORAS_DIVISA` | 0.7833 | 0.0278 | 0.7556 | 0.6755 | 0.0264 | 0.6491 |
| `P07_TECH_NET_VER` | 0.6651 | 0.2372 | 0.4279 | 0.5483 | 0.1731 | 0.3751 |
| `P08_UNIDADES_SIGLAS` | 0.8500 | 0.1500 | 0.7000 | 0.6976 | 0.0854 | 0.6122 |
| `P09_CODE_SWITCH` | 0.2000 | 0.0778 | 0.1222 | 0.0738 | 0.0357 | 0.0381 |

### 5.3. Castilian 24L Q8_0 vs FP32 (Directiva #4)

- `system_a=rust-castilian24l-q8`, `system_b=rust-castilian24l-fp32`. delta = error(Q8_0) - error(FP32); positive delta means Q8_0 has higher WER/CER than FP32.

**Métrica ortográfica no circular (`orthographic`).**

- Diferencia pareada por frase WER: media `0.0053` IC95 `[0.0012, 0.0101]` (n=6).
- Diferencia pareada por frase CER: media `0.0034` IC95 `[-0.0032, 0.0100]`.
- Diferencia a nivel de muestra WER: media `0.0053` IC95 `[-0.0107, 0.0225]` (n=30).

| Frase | WER a | WER b | ΔWER (a−b) | CER a | CER b | ΔCER (a−b) |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `P02_S_TECH` | 0.1600 | 0.1600 | 0.0000 | 0.0453 | 0.0427 | 0.0027 |
| `P03_DISTINCION` | 0.2000 | 0.2000 | 0.0000 | 0.0656 | 0.0656 | 0.0000 |
| `P07_TECH_NET_VER` | 0.3143 | 0.3071 | 0.0071 | 0.3605 | 0.3698 | -0.0093 |
| `P09_CODE_SWITCH` | 0.0778 | 0.0667 | 0.0111 | 0.0357 | 0.0238 | 0.0119 |
| `P12_LONG_FORM` | 0.0630 | 0.0493 | 0.0137 | 0.0551 | 0.0399 | 0.0152 |

**Métrica canónica simétrica hablada (`spoken_canonical`).**

- Diferencia pareada por frase WER: media `0.0073` IC95 `[0.0019, 0.0142]` (n=6).
- Diferencia pareada por frase CER: media `0.0060` IC95 `[0.0019, 0.0102]`.
- Diferencia a nivel de muestra WER: media `0.0073` IC95 `[-0.0088, 0.0253]` (n=30).

| Frase | WER a | WER b | ΔWER (a−b) | CER a | CER b | ΔCER (a−b) |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `P02_S_TECH` | 0.1474 | 0.1263 | 0.0211 | 0.0712 | 0.0650 | 0.0063 |
| `P03_DISTINCION` | 0.2000 | 0.2000 | 0.0000 | 0.0656 | 0.0656 | 0.0000 |
| `P07_TECH_NET_VER` | 0.2372 | 0.2372 | 0.0000 | 0.1731 | 0.1682 | 0.0050 |
| `P09_CODE_SWITCH` | 0.0778 | 0.0667 | 0.0111 | 0.0357 | 0.0238 | 0.0119 |
| `P12_LONG_FORM` | 0.0295 | 0.0182 | 0.0114 | 0.0200 | 0.0073 | 0.0127 |

### 5.4. Spanish 6L Q8_0 vs Castilian 24L Q8_0

- `system_a=rust-spanish6l-q8`, `system_b=rust-castilian24l-q8`. delta = error(Spanish 6L) - error(Castilian 24L Q8_0); positive delta means Spanish 6L has higher WER/CER.

**Métrica ortográfica no circular (`orthographic`).**

- Diferencia pareada por frase WER: media `-0.0111` IC95 `[-0.0344, 0.0108]` (n=6).
- Diferencia pareada por frase CER: media `-0.0119` IC95 `[-0.0204, -0.0050]`.
- Diferencia a nivel de muestra WER: media `-0.0111` IC95 `[-0.0312, 0.0093]` (n=30).

| Frase | WER a | WER b | ΔWER (a−b) | CER a | CER b | ΔCER (a−b) |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `P02_S_TECH` | 0.1000 | 0.1600 | -0.0600 | 0.0133 | 0.0453 | -0.0320 |
| `P03_DISTINCION` | 0.1700 | 0.2000 | -0.0300 | 0.0557 | 0.0656 | -0.0098 |
| `P07_TECH_NET_VER` | 0.3071 | 0.3143 | -0.0071 | 0.3558 | 0.3605 | -0.0047 |
| `P09_CODE_SWITCH` | 0.1111 | 0.0778 | 0.0333 | 0.0238 | 0.0357 | -0.0119 |
| `P12_LONG_FORM` | 0.0603 | 0.0630 | -0.0027 | 0.0418 | 0.0551 | -0.0133 |

**Métrica canónica simétrica hablada (`spoken_canonical`).**

- Diferencia pareada por frase WER: media `-0.0120` IC95 `[-0.0378, 0.0109]` (n=6).
- Diferencia pareada por frase CER: media `-0.0098` IC95 `[-0.0202, -0.0011]`.
- Diferencia a nivel de muestra WER: media `-0.0120` IC95 `[-0.0317, 0.0075]` (n=30).

| Frase | WER a | WER b | ΔWER (a−b) | CER a | CER b | ΔCER (a−b) |
|---|---|---|---|---|---|---|
| `P01_S_CAST` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `P02_S_TECH` | 0.0789 | 0.1474 | -0.0684 | 0.0375 | 0.0712 | -0.0338 |
| `P03_DISTINCION` | 0.1700 | 0.2000 | -0.0300 | 0.0557 | 0.0656 | -0.0098 |
| `P07_TECH_NET_VER` | 0.2326 | 0.2372 | -0.0047 | 0.1771 | 0.1731 | 0.0040 |
| `P09_CODE_SWITCH` | 0.1111 | 0.0778 | 0.0333 | 0.0238 | 0.0357 | -0.0119 |
| `P12_LONG_FORM` | 0.0273 | 0.0295 | -0.0023 | 0.0127 | 0.0200 | -0.0073 |

### 5.5. Diagnóstico legado asimétrico vs `spoken_reference`

La cifra antigua comparaba la salida ortográfica con ITN del ASR (p. ej. `HTTP`, `422`, `0,35`, `99,5%`) contra la `spoken_reference` expandida, lo que penalizaba artificialmente a `text_norm ON`; se conserva solo como diagnóstico de transparencia con el run anterior y no se usa para `M1-AC-06`. En `P02_S_TECH` fue WER asimétrico OFF `0.8158` → ON `0.7842`.

### 5.6. Diagnóstico acústico objetivo Q8_0 vs FP32

| Frase | dur Q8 s | dur FP32 s | Δdur | mean_vol Q8 dB | mean_vol FP32 dB | Δmean_vol | max_vol Q8 dB | max_vol FP32 dB | Δmax_vol | clipping samples Q8/FP32 | silencio anómalo Q8/FP32 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `P01_S_CAST` | 6.120 | 6.280 | -0.160 | -26.20 | -28.10 | 1.90 | -8.50 | -8.20 | -0.30 | 0 / 0 | False / False |
| `P02_S_TECH` | 11.160 | 11.400 | -0.240 | -27.90 | -28.70 | 0.80 | -8.80 | -8.70 | -0.10 | 0 / 0 | False / False |
| `P03_DISTINCION` | 6.840 | 6.840 | 0.000 | -28.30 | -27.30 | -1.00 | -9.10 | -8.60 | -0.50 | 0 / 0 | False / False |
| `P07_TECH_NET_VER` | 15.640 | 15.560 | 0.080 | -26.90 | -27.10 | 0.20 | -7.40 | -7.90 | 0.50 | 0 / 0 | False / False |
| `P09_CODE_SWITCH` | 7.400 | 7.960 | -0.560 | -26.50 | -27.00 | 0.50 | -8.60 | -10.00 | 1.40 | 0 / 0 | False / False |
| `P12_LONG_FORM` | 33.080 | 32.600 | 0.480 | -26.70 | -26.70 | 0.00 | -7.60 | -7.00 | -0.60 | 0 / 0 | False / False |

- Mediana Δduración (Q8−FP32): `0.0000 s`; mediana Δ`mean_volume` (Q8−FP32): `0.500 dB`; mediana Δ`max_volume` (Q8−FP32): `-0.100 dB`.
- Frases con clipping: Q8_0=`0`, FP32=`0`; muestras recortadas totales: Q8_0=`0`, FP32=`0`.
- Frases con silencios anómalos: Q8_0=`0`, FP32=`0`.
- Este diagnóstico acústico es objetivo y complementario; la conclusión sobre inteligibilidad/naturalidad queda pendiente de escucha humana (`M1-AC-10`).

## 6. Pack de escucha ciega y hoja humana

- **Estado:** `pendiente_escucha_humana` (sin puntuaciones humanas inventadas).
- **Muestras ciegas:** `18` en `artifacts/m1/listening_pack/` (`SAMPLE_01.wav`..); `9` pares (fp32_vs_q8_castilian24l, castilian24l_vs_spanish6l, text_norm_off_vs_on).
- **Clave ciega:** `artifacts/m1/listening_pack/blind_key.json` (solo bajo `artifacts/`, nunca en `docs/`).
- **Hoja de evaluación humana:** [`human_listening_sheet.md`](human_listening_sheet.md) (en `docs/benchmarks/m1/human_listening_sheet.md`).
- `spoken_reference` normalizada coincide con el normalizador en `12/12` frases del corpus bajo el normalizador `0.1`; normalizer del run `0.1`; diccionario configurable `tools/bench/m1_custom_dictionary.json` (`7cc65b39763def64685d25cd273635802a1a0500845d5a8aa6af7e1360bc99a9`).
- **Nota de trazabilidad (`12/12` vs `11/12`):** el emparejamiento `raw_text`↔`spoken_reference` es `12/12` bajo el normalizador `0.1` (con el que se generaron los WAV de `M1-E01` y la hoja de escucha ciega `human_listening_sheet.md`) y pasa a `11/12` bajo `0.1.1` únicamente porque `P07_TECH_NET_VER` ahora expande la ruta POSIX `/datos/Voxforge` → `barra datos barra vóxforch` mediante la regla `paths`. La regla de rutas se incorporó después del run, sin regenerar los WAV ni alterar `results.jsonl`, `warmups.jsonl` ni `fingerprint.json`.

## 7. Criterios de aceptación M1 (M1-AC-01..M1-AC-12)

| ID | Criterio | Evidencia medida (desde JSON) | Estado |
|---|---|---|---|
| M1-AC-01 | Motor Rust fuera de proceso en loopback; API sin imports de motores | imports_ok=True; engine process_kind=`resident_server`; loopback=`True` | verde_automático |
| M1-AC-02 | Carga sin token con hashes fijados y voz Castilian específica | binary_match=True; weights_match=True; voice_manifest=True; repo_hygiene=True | verde_automático |
| M1-AC-03 | Streaming real, TTFA al primer PCM, cabeceras y backpressure | streaming_ok=True; slow_reader_ok=True; PCM_ok=True; p50 TTFA P01(S_CAST)=0.239 s (objetivo ≤ 2.0 s: sí) | verde_automático |
| M1-AC-04 | Cancelación por desconexión y cero procesos huérfanos | cancel_latency=0.0320 s (≤ 500 ms=sí); huérfanos=[] | verde_automático |
| M1-AC-05 | `text_norm` desacoplado, reglas y diccionarios; golden tests | spoken_reference=12/12; version=`0.1`; diccionario configurable=`tools/bench/m1_custom_dictionary.json`; golden tests unitarios en la puerta de entrega | verde_automático |
| M1-AC-06 | Mejora medible en `S_TECH` con ASR auxiliar | P02 WER ortográfica OFF=0.7400, ON=0.1600, reducción=0.784 (≤0,30 y ≥50 %: sí); P02 WER canónica OFF=0.8000, ON=0.1474, reducción=0.816 (≤0,30 y ≥50 %: sí); objetivo auxiliar=sí; confirmación humana pendiente (AC-10) | verde_automático (auxiliar; confirmación humana pendiente) |
| M1-AC-07 | CLI y servicio mínimos; WAV 24 kHz mono s16le con RMS no nulo | cli_ok=True; PCM_ok=True; WAVs válidos=True (233) | verde_automático |
| M1-AC-08 | Benchmark reproducible con manifiesto, fingerprint, 5 reps, frío/caliente, energía null | warmups=3; reps=5; seed=1234; bootstrap_seed=20261218; energy=None/no_permission; errores=0 | verde_automático |
| M1-AC-09 | Funcionamiento offline verificado con red bloqueada/`HF_HUB_OFFLINE=1` | offline_ok=True; strace=True; connects externos=[]; proxy=http://127.0.0.1:9 | verde_automático |
| M1-AC-10 | Evaluación dual completa: ASR + escucha humana (FP32 vs Q8_0, distinción θ/s) | ASR auxiliar muestras=212; escucha humana=pendiente_escucha_humana; hoja=`docs/benchmarks/m1/human_listening_sheet.md` | pendiente_escucha_humana |
| M1-AC-11 | Presupuesto de recursos: RSS 24L ≤2 GB, 6L ≤600 MB, API <200 MB, MemAvailable ≥1 GiB | peak 24L Q8=1748.3 MB; peak 6L Q8 (VmHWM)=631.3 MB; RSS estable 6L=506.0 MB; API RSS máx=83.2 MB; MemAvailable mín=2821.4 MB; umbral 600 MB sin cambios | no cumple (documentar) |
| M1-AC-12 | Documentación, evidencias, higiene y revisión QA/auditoría independiente | informe, fingerprint, resultados, hoja humana y scripts generados; auditoría independiente M1-T3 (GLM 5.3 Flash) PASS_WITH_MINOR_NOTES (0 CRITICAL/HIGH/MEDIUM, 5 LOW remediados en M1-T4); re-verificación M1-T5 pendiente | pendiente_reverificación_M1-T5 |

## 8. Límites, anomalías y trabajo pendiente

- **M1 sigue abierto:** `M1-AC-10` (`pendiente_escucha_humana`), re-verificación independiente `M1-T5` (GLM 5.3 Flash), decisión del propietario sobre `M1-AC-11` y aprobación final de Orchestrator (Neon) están pendientes; el implementador no se autoconcede el cierre.
- No se han inventado ni rellenado puntuaciones de escucha humana; la hoja queda vacía a la espera de una persona nativa.
- El ASR auxiliar no verifica la *distinción* castellana `/θ/` vs `/s/`; esa comprobación requiere escucha humana.
- Comparaciones con IC95 que cruzan 0 (no se declara ganador): `q8_vs_fp32.orthographic.cer`, `spanish6l_vs_castilian24l_q8.orthographic.wer`, `spanish6l_vs_castilian24l_q8.spoken_canonical.wer`
- El arranque frío se midió como `cold_uncontrolled` (caché del SO no controlada); `voice_state_time_s` en régimen `warm` es `null` porque el servidor no separa esa fase y no se estimó.
- Energía CPU: `energy_j = null`, `energy_reason = no_permission` (RAPL no legible sin `sudo`); no se reporta 0 ni estimación.
- La referencia Python FP32 es experimental/auxiliar (Q-003), no sustituye al runtime Rust y no debe compararse como candidato de producción.
- Cualquier fallo registrado: errores en `results.jsonl`=0; fallos de validación WAV=0.
- No se observaron procesos huérfanos tras el run: `[]`.
- `M1-AC-11` no cumple el presupuesto del perfil eco Spanish 6L Q8_0: `VmHWM = 631.32 MB` > 600 MB (pico de cuantización al arranque; RSS estable máximo en `spanish-6l` = `506.00 MB`; 24L Q8_0=1748.31 MB; API=83.21 MB). Se documenta sin ocultar; el umbral de 600 MB no se modifica.
- `M1-AC-06` cumple el umbral auxiliar en `P02_S_TECH` tanto en métrica ortográfica no circular (OFF=0.7400 → ON=0.1600, reducción=0.784) como en canónica simétrica (OFF=0.8000 → ON=0.1474, reducción=0.816); confirmación humana pendiente (`M1-AC-10`).
- Regla de rutas POSIX (normalizer `0.1.1`: `/datos/Voxforge` → `barra datos barra vóxforch`) incorporada después de `M1-E01`, cuyos WAV se generaron con el normalizer `0.1`; no se regeneraron WAV, `results.jsonl`, `warmups.jsonl` ni `fingerprint.json`.
- Metodología de scoring de `M1-E01`: la métrica principal es `orthographic` (transcripción vs `raw_text`, no circular); la complementaria es `spoken_canonical` (normalización simétrica de ambos lados); la cifra antigua `asymmetric_vs_spoken_ref` queda solo como diagnóstico legado.
- La salida JSON del `fingerprint.json` redacta cualquier UUID con forma UUID y en particular `root=UUID=<REDACTED>` en `kernel_cmdline`.
- Nota de trazabilidad del run: slow-reader probe warmed before slow client; Python FP32 auxiliary reference rerun with 3 repetitions using final run_m1.py (2026-12-18T14:10:51Z).

## 9. Rutas de evidencia y comandos

- Fingerprint: [`M1-E01/2026-12-18T13-43-40Z/fingerprint.json`](M1-E01/2026-12-18T13-43-40Z/fingerprint.json).
- Resultados por ejecución: [`M1-E01/2026-12-18T13-43-40Z/results.jsonl`](M1-E01/2026-12-18T13-43-40Z/results.jsonl) y calentamientos [`M1-E01/2026-12-18T13-43-40Z/warmups.jsonl`](M1-E01/2026-12-18T13-43-40Z/warmups.jsonl).
- Agregados: [`M1-E01/2026-12-18T13-43-40Z/summary.json`](M1-E01/2026-12-18T13-43-40Z/summary.json).
- Calidad y ASR: [`M1-E01/2026-12-18T13-43-40Z/quality_summary.json`](M1-E01/2026-12-18T13-43-40Z/quality_summary.json).
- Hoja de escucha humana: [`human_listening_sheet.md`](human_listening_sheet.md).
- WAVs y pack ciego (fuera de Git): `artifacts/m1/E01/2026-12-18T13-43-40Z/` y `artifacts/m1/listening_pack/` (clave solo en `artifacts/m1/listening_pack/blind_key.json`).
- Scripts: `tools/bench/run_m1.py`, `tools/bench/score_m1.py`, `tools/bench/report_m1.py`; tests reales: `tests/integration/test_rust_worker_real.py`.
