# Informe de sondas M0 (evidencia desechable)

Fecha de ejecución: 2026-12-18. Tarea fuente: M0-T1. Re-parseo y corrección de
parser: M0-T3 (2026-12-18). Todo el material bruto original está en
`/tmp/voxforge-m0-probe/evidence/` (solo lectura); las copias JSON sanitizadas están
en este directorio: `host_fingerprint.json`, `probe_results.json`,
`runtime_compat.json` y `voxmancer_probe.json`.

> **Aviso:** estas son **sondas desechables de M0** para reducir incertidumbre:
> `n = 1` por configuración/frase (más una pasada caliente en dos configs INT8 y una
> pasada offline en dos configs), dos frases, un solo host, sin repeticiones ni
> bootstrap. **No son benchmarks finales de M1** ni sustituyen a
> [../../validation.md](../../validation.md).

## 1. Corrección obligatoria del parser Rust (M0-T3)

El parser original de M0-T1 cometió dos errores en `rust_probes.json` (y por extensión
en `probe_results.json`):

1. **Campos intercambiados.** La línea de stderr del binario Rust es
   `Generated: <audio_ms> ms of audio in <gen_ms> ms so <rtfx>x faster than real-time`.
   El parser guardaba `<audio_ms>` en `internal_gen_ms` y `<gen_ms>` en
   `internal_audio_ms`. Ejemplo: `Generated: 5200 ms of audio in 1956 ms so 2.66x
   faster than real-time` se guardó como `internal_gen_ms=5200`,
   `internal_audio_ms=1956`.
2. **Multi-chunk truncado.** En ejecuciones con varias líneas `Generated:` (por
   ejemplo `S_TECH`), solo se conservaba la primera. En
   `rust_raw/rust_es24l_castilian_int8_S_TECH.stderr.txt` hay dos chunks:
   `5200 ms` de audio en `1956 ms` (2.66×) y `5600 ms` de audio en `2064 ms`
   (2.71×). El total correcto es `10800 ms` de audio en `4020 ms` ⇒
   `internal_rtf = 0.3722`, `internal_rtfx = 2.6866`.

M0-T3 re-parseó **todas** las líneas de todos los
`/tmp/voxforge-m0-probe/evidence/rust_raw/*.stderr.txt` mediante un script temporal
`/tmp/opencode/fix_m0_probe.py` y sustituyó en `probe_results.json`:

- `chunks: [{audio_ms, gen_ms, rtfx, reported_rtfx}]`
- `internal_audio_ms_total`, `internal_gen_ms_total`
- `internal_rtf = internal_gen_ms_total / internal_audio_ms_total`
- `internal_rtfx = internal_audio_ms_total / internal_gen_ms_total`
- `wall_time_s`, `total_wall_rtf`, `total_wall_rtfx`, `peak_rss_kb`,
  `peak_rss_mb`, `cpu_percent`, `user_time_s`, `system_time_s`, `stderr_sha256`
  recalculados desde el bloque `/usr/bin/time -v` del mismo stderr.

Se eliminaron los campos ambiguos antiguos (`internal_gen_ms`, `internal_audio_ms`,
`internal_gen_rtf`, `internal_gen_rtfx`, `driver_wall_s`). El detalle de la corrección
queda en `probe_results.json` → `m0_t3_parser_correction`. Las tablas de este informe
citan las cifras corregidas.

## 2. Host y huella de entorno

Resumen de `host_fingerprint.json` y `probe_results.json`:

| Campo | Valor |
|---|---|
| Hostname | `antares-monitor` |
| OS / kernel | Ubuntu 26.04.1 LTS (Resolute Raccoon) / Linux `7.0.0-48-generic` |
| CPU | AMD Ryzen 7 7730U with Radeon Graphics; 8 núcleos físicos, 16 hilos |
| Flags relevantes | `avx=true`, `avx2=true`, `fma=true`, `f16c=true`, `avx512f=false`, `avx512_vnni=false`, `amx_tile=false` |
| RAM total / disponible | `11.885.113.344` B (~11,1 GiB) / `4.905.553.920` B (~4,57 GiB) en la captura |
| Swap total | `4.294.963.200` B (4 GiB) |
| Gobernador CPU | `powersave` (amd-pstate-epp; boost=1; no se modificó) |
| Carga media inicial | `0.56 0.29 0.21` |
| RAPL / turbostat | No legible sin `sudo` (`PermissionError` en `/sys/class/powercap/intel-rapl:0/energy_uj`; `turbostat` falla en `/dev/cpu/0/msr` y contador perf) |
| Docker | Docker Engine - Community 29.9.2 |
| ffmpeg / ffprobe | 8.0.1-3ubuntu2, build con `--enable-gpl` (no redistribuir) |
| Python disponibles | `/usr/bin/python3` 3.14.4; `uv` 3.11.15 y 3.12.16; sonda en Python **3.12.16** |
| Token HF | Ausente (`HF_TOKEN` no definido, sin fichero de token) |
| Voxmancer local | `/home/ai/Documentos/Voxmancer` @ `217bc2f4ffa494c0bd7a82b51871f18c611950ce`; solo lectura, sin cambios |

La energía CPU no se midió: en todos los resultados debe figurar como `null` con
`reason: "no_permission"` (nunca `0`).

## 3. Entorno Python y pesos

Versiones instaladas en `/tmp/voxforge-m0-probe/venv-py` (`python_env.json`):

- `pocket-tts 4.0.1`, `torch 2.16.0+cpu`, `torchao 0.18.0+cpu`, `numpy 2.5.5`,
  `scipy 1.18.1`, `tokenizers 0.23.3`, `sentencepiece 0.2.3`,
  `huggingface-hub 2.8.0`, `soundfile 0.14.0`, `safetensors 0.8.0`,
  `fastapi 0.168.3`, `uvicorn 0.58.0`. Sin `onnxruntime` ni `sherpa-onnx`.

Incidencia: `tokenizers 1.0.0` (resuelto inicialmente) rompe `pocket-tts 4.0.1` con
`AttributeError: 'tokenizers.Tokenizer' object has no attribute 'get_vocab_size'` en
`pocket_tts/modules/text_conditioner.py:61`; se fijó `tokenizers<1` → `0.23.3`.
`torchao 0.18.0+cpu` avisó de que no hay Triton y resultó una regresión de rendimiento
frente a FP32 (ver tabla B).

Ficheros cacheados y verificados sin token (`hf_cache_manifest.json`):

| Repo | Fichero | Bytes | SHA-256 |
|---|---|---:|---|
| `kyutai/pocket-tts-without-voice-cloning` | `languages/spanish/model.safetensors` | 219.029.196 | `c4988ff376692f2ab1e85b17350755b08f16e49c0b5f0de8b271efa9abd71de7` |
| `kyutai/pocket-tts-without-voice-cloning` | `languages/spanish/tokenizer.json` | 246.610 | `9ade09bbdc64ab2b59952b90773fa0890b780ece4fd5aef0d36a00c6ad5f0531` |
| `kyutai/pocket-tts-without-voice-cloning` | `languages/spanish/embeddings/lola.safetensors` | 5.457.720 | `967b8f08639345ff5ad1a912a5542fe421518c3f80b87d52078c6726348ab1e7` |
| `kyutai/pocket-tts-without-voice-cloning` | `languages/spanish_24l/model.safetensors` | 672.178.676 | `0e9dcb4dbd3da8a2bd3570e9bd3aeb4f3588164fe357fb19980472457863818f` |
| `kyutai/pocket-tts-without-voice-cloning` | `languages/spanish_24l/tokenizer.json` | 246.610 | `9ade09bbdc64ab2b59952b90773fa0890b780ece4fd5aef0d36a00c6ad5f0531` |
| `kyutai/pocket-tts-without-voice-cloning` | `languages/spanish_24l/embeddings/lola.safetensors` | 21.831.000 | `3faac2398fb97f01c11af3ce45023063b0aa30b7b5569ab724fe57b87f46e43a` |
| `inferencekey/pocket-tts-spanish-24l-castilian` | `config.yaml` | 1.276 | `4a750e2156aac45825a1c2015f24376dfbe4ed7471ebe64cf729abca86fb4402` |
| `inferencekey/pocket-tts-spanish-24l-castilian` | `model.safetensors` | 1.344.315.200 | `c40496bfc6357a56dccfd836d698b7f420f5d9eaa1072efde40bde049d7d690d` |
| `kyutai/tts-voices` | `alba-mackenna/casual.wav` | 958.542 | `46264e83cb99115c3d210260e029117566d9c64f20266d10daa78107759ede3e` |

Metadatos de repositorio (HF API, 2026-12-18): `kyutai/pocket-tts` = `gated: auto`,
SHA `64d365c78d353ddeadadf12dd2a2baaeeb7ae602`; el intento sin token devuelve
`GatedRepoError 401`. `kyutai/pocket-tts-without-voice-cloning` = `gated: false`,
SHA `0fc18535ef60b43603130f82832a2b6dbbe6b04b`; `inferencekey/pocket-tts-spanish-24l-castilian`
= `gated: false`, SHA `283ca276b39f7aec8f58a88a3e07ef386d69e241`; `kyutai/tts-voices` =
`gated: false`, SHA `323332d33f997de8394f24a193e1a76df720e01a`. En todos los runs,
`kyutai/pocket-tts` falló con 401 y Python/Rust cayeron automáticamente a
`kyutai/pocket-tts-without-voice-cloning`.

## 4. Sonda Python (`run_config.py`)

Frases de prueba (`seed = 1234`):

- `S_CAST = "Perdona, ¿me puedes decir dónde está la parada del autobús que va a la plaza del centro a las siete y cuarto?"`
- `S_TECH = "El servidor HTTP devuelve código 422 con RTF de 0,35 en CPU Ryzen 7 7730U usando Docker y JSON."`

Definiciones de métricas: `ttfa_s` = tiempo desde `generate_audio_stream` hasta el
primer chunk; `gen_time_s` = tiempo de pared total de la llamada de stream;
`audio_duration_s = num_samples / 24000`; `rtf = gen_time_s / audio_duration_s`;
`rtfx = audio_duration_s / gen_time_s`; `peak_rss_mb` = `VmHWM` de
`/proc/self/status` al final del proceso (tras la pasada caliente si la hay).

### 4.1. Carga, voz y memoria

### Python table A: runtime/load/RSS
| Config | Threads | Layers | Quant | load_time_s | voice_state_time_s | peak_rss_mb (VmHWM) | RSS final VmRSS (MB) |
|---|---:|---:|---|---:|---:|---:|---:|
| `py_es6l_fp32` | 1 | 6 | fp32 | 1.0686 | 0.0025 | 1000.17 | 894.07 |
| `py_es6l_fp32` | 4 | 6 | fp32 | 1.0333 | 0.0032 | 1000.25 | 896.29 |
| `py_es6l_int8` | 1 | 6 | torchao | 1.5990 | 0.0010 | 1000.06 | 694.81 |
| `py_es6l_int8` | 4 | 6 | torchao | 1.4669 | 0.0009 | 1001.16 | 744.56 |
| `py_es24l_base_fp32` | 1 | 24 | fp32 | 2.6088 | 0.0097 | 2292.04 | 1710.53 |
| `py_es24l_base_fp32` | 4 | 24 | fp32 | 2.5555 | 0.0122 | 2297.54 | 1730.41 |
| `py_es24l_base_int8` | 1 | 24 | torchao | 4.4594 | 0.0017 | 2298.01 | 929.43 |
| `py_es24l_base_int8` | 4 | 24 | torchao | 3.7733 | 0.0019 | 2298.68 | 933.98 |
| `py_es24l_castilian_fp32` | 1 | 24 | fp32 | 3.0330 | 3.0188 | 2909.54 | 1861.83 |
| `py_es24l_castilian_fp32` | 4 | 24 | fp32 | 2.5630 | 1.6036 | 2934.63 | 1863.96 |
| `py_es24l_castilian_int8` | 1 | 24 | torchao | 4.6565 | 22.2157 | 2939.87 | 1017.90 |
| `py_es24l_castilian_int8` | 4 | 24 | torchao | 4.0888 | 7.8195 | 2939.69 | 1013.88 |

Notas: el default de `pocket-tts` es **1 hilo** porque el paquete llama a
`torch.set_num_threads(1)` al importar. El tiempo de estado de voz de castilian
incluye la clonación de `alba-mackenna/casual.wav`; los 22,2 s de `int8` 1T incluyen
la primera cuantización/torchao y no se repitieron. `castilian_extra`: exportación del
estado de voz `.safetensors` de `24.976.728` B en `0.019 s`, recarga en `0.0013 s`,
claves/formas iguales y `max_abs_diff = 0.0`.

### 4.2. Generación en frío: 1 hilo frente a 4 hilos

### Python table B: generation cold (1T vs 4T)
| Config | Phrase | t1 TTFA s | t1 gen s | t1 audio s | t1 RTF | t1 RTFx | t4 TTFA s | t4 gen s | t4 audio s | t4 RTF | t4 RTFx |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `py_es6l_fp32` | S_CAST | 0.2787 | 2.4382 | 6.32 | 0.3858 | 2.5921 | 0.1432 | 2.3614 | 6.32 | 0.3736 | 2.6764 |
| `py_es6l_fp32` | S_TECH | 0.1620 | 4.4349 | 12.24 | 0.3623 | 2.7599 | 0.1061 | 4.6442 | 12.24 | 0.3794 | 2.6355 |
| `py_es6l_int8` | S_CAST | 1.5008 | 5.8931 | 6.32 | 0.9324 | 1.0724 | 0.5576 | 3.2111 | 6.32 | 0.5081 | 1.9682 |
| `py_es6l_int8` | S_TECH | 1.1240 | 10.8254 | 11.84 | 0.9143 | 1.0937 | 0.4181 | 5.9290 | 11.84 | 0.5008 | 1.9969 |
| `py_es24l_base_fp32` | S_CAST | 0.6815 | 7.1896 | 6.24 | 1.1522 | 0.8679 | 0.4370 | 7.0103 | 6.24 | 1.1234 | 0.8901 |
| `py_es24l_base_fp32` | S_TECH | 0.5271 | 12.3868 | 10.88 | 1.1385 | 0.8784 | 0.3257 | 12.0271 | 10.88 | 1.1054 | 0.9046 |
| `py_es24l_base_int8` | S_CAST | 5.9307 | 21.5289 | 6.24 | 3.4501 | 0.2898 | 2.0589 | 10.0870 | 6.24 | 1.6165 | 0.6186 |
| `py_es24l_base_int8` | S_TECH | 4.4457 | 35.6061 | 10.00 | 3.5606 | 0.2809 | 1.5597 | 16.1255 | 10.00 | 1.6125 | 0.6201 |
| `py_es24l_castilian_fp32` | S_CAST | 0.6052 | 7.4486 | 6.48 | 1.1495 | 0.8700 | 0.3793 | 7.2051 | 6.48 | 1.1119 | 0.8994 |
| `py_es24l_castilian_fp32` | S_TECH | 0.4976 | 13.9777 | 12.24 | 1.1420 | 0.8757 | 0.3237 | 13.7796 | 12.24 | 1.1258 | 0.8883 |
| `py_es24l_castilian_int8` | S_CAST | 5.8933 | 21.9590 | 6.40 | 3.4311 | 0.2915 | 2.0454 | 10.1211 | 6.40 | 1.5814 | 0.6323 |
| `py_es24l_castilian_int8` | S_TECH | 4.4327 | 44.9237 | 13.92 | 3.2273 | 0.3099 | 1.5774 | 16.2821 | 10.08 | 1.6153 | 0.6191 |

### 4.3. Frío frente a caliente (1 hilo, configs INT8)

### Python table C: warm vs cold (1T)
| Config | Phrase | cold TTFA s | warm TTFA s | cold RTF | warm RTF | cold RTFx | warm RTFx | WAV identical |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `py_es6l_int8` | S_CAST | 1.5008 | 1.4828 | 0.9324 | 0.9306 | 1.0724 | 1.0746 | true |
| `py_es6l_int8` | S_TECH | 1.1240 | 1.1286 | 0.9143 | 0.9113 | 1.0937 | 1.0974 | true |
| `py_es24l_castilian_int8` | S_CAST | 5.8933 | 5.8740 | 3.4311 | 3.4009 | 0.2915 | 0.2940 | true |
| `py_es24l_castilian_int8` | S_TECH | 4.4327 | 4.4381 | 3.2273 | 3.2100 | 0.3099 | 0.3115 | true |

### 4.4. Offline (red bloqueada, 1 hilo, frío)

Método: `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_DATASETS_OFFLINE=1 BLOCK_NET=1`
(monkeypatch de `socket.socket.connect/connect_ex/create_connection` para lanzar
error) y `HTTP(S)_PROXY=http://127.0.0.1:9`. `unshare -rn` no estaba permitido en el
host (`/proc/self/uid_map EPERM`). Todos los WAV offline fueron idénticos por SHA-256
a los online. En el caso 6L, el fallback gated→without-voice-cloning encontró el
modelo en caché (`LocalEntryNotFoundError` del repo gated y éxito desde caché local).

### Python table D: offline (blocked network, 1T cold)
| Config | Phrase | TTFA s | gen s | audio s | RTF | RTFx | peak_rss_mb |
|---|---|---:|---:|---:|---:|---:|---:|
| `py_es6l_int8` | S_CAST | 1.5050 | 5.9183 | 6.32 | 0.9364 | 1.0679 | 999.95 |
| `py_es6l_int8` | S_TECH | 1.1246 | 10.8398 | 11.84 | 0.9155 | 1.0923 | 999.95 |
| `py_es24l_castilian_int8` | S_CAST | 5.9006 | 21.9402 | 6.40 | 3.4282 | 0.2917 | 2938.39 |
| `py_es24l_castilian_int8` | S_TECH | 4.4268 | 44.8364 | 13.92 | 3.2210 | 0.3105 | 2938.39 |

## 5. Sonda Rust oficial (`generate`)

Procedencia: release `v4.0.1` (publicada 2026-10-21T13:14:05Z), asset
`pocket-tts-3.3.0-x86_64-unknown-linux-gnu.tar.gz`, SHA-256 observado
`9abff0aa138a804e44052952d8c3bdaae247fb267ca8f4b83fe178897d1a0559` (coincide con
`SHA256SUMS`). Binario extraído reporta `pocket-tts 3.3.0`, tamaño `24.634.728` B.
Los 12 casos terminaron con exit 0. `internal_audio_ms_total`,
`internal_gen_ms_total`, `internal_rtf`, `internal_rtfx` están re-parseados desde
todas las líneas `Generated:` de cada stderr; `wall_time_s` y `total_wall_rtf` usan el
`Elapsed (wall clock) time` de `/usr/bin/time -v` y la duración del WAV (`ffprobe`);
`peak_rss_mb` es `Maximum resident set size (kbytes) / 1024`.

### Rust corrected table
| Case | Model | Quant | Phrase | Chunks | internal_audio_ms_total | internal_gen_ms_total | internal_rtf | internal_rtfx | wall_time_s | total_wall_rtf | peak_rss_mb | WAV duration s |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `rust_es6l_fp32_S_CAST` | 6L base (`spanish`) | FP32 | S_CAST | 1 | 6320 | 1725 | 0.2729 | 3.6638 | 2.3000 | 0.3528 | 652.43 | 6.52 |
| `rust_es6l_fp32_S_TECH` | 6L base (`spanish`) | FP32 | S_TECH | 2 | 12160 | 3283 | 0.2700 | 3.7039 | 3.7900 | 0.3066 | 714.15 | 12.36 |
| `rust_es6l_int8_S_CAST` | 6L base (`spanish`) | Q8_0 (`--quantize`) | S_CAST | 1 | 6400 | 983 | 0.1536 | 6.5107 | 1.5500 | 0.2348 | 441.33 | 6.60 |
| `rust_es6l_int8_S_TECH` | 6L base (`spanish`) | Q8_0 (`--quantize`) | S_TECH | 2 | 10640 | 1494 | 0.1404 | 7.1218 | 2.0500 | 0.1891 | 441.21 | 10.84 |
| `rust_es24l_base_fp32_S_CAST` | 24L base (`spanish_24l`) | FP32 | S_CAST | 1 | 6320 | 5306 | 0.8396 | 1.1911 | 6.6500 | 1.0199 | 1949.30 | 6.52 |
| `rust_es24l_base_fp32_S_TECH` | 24L base (`spanish_24l`) | FP32 | S_TECH | 2 | 8960 | 7814 | 0.8721 | 1.1467 | 9.3000 | 1.0153 | 1949.04 | 9.16 |
| `rust_es24l_base_int8_S_CAST` | 24L base (`spanish_24l`) | Q8_0 (`--quantize`) | S_CAST | 1 | 6320 | 2134 | 0.3377 | 2.9616 | 3.4100 | 0.5230 | 1102.96 | 6.52 |
| `rust_es24l_base_int8_S_TECH` | 24L base (`spanish_24l`) | Q8_0 (`--quantize`) | S_TECH | 2 | 9440 | 3187 | 0.3376 | 2.9620 | 4.4300 | 0.4595 | 1103.07 | 9.64 |
| `rust_es24l_castilian_fp32_S_CAST` | Castilian 24L fine-tune | FP32 | S_CAST | 1 | 6960 | 5930 | 0.8520 | 1.1737 | 9.9800 | 1.3939 | 2583.06 | 7.16 |
| `rust_es24l_castilian_fp32_S_TECH` | Castilian 24L fine-tune | FP32 | S_TECH | 2 | 10560 | 8995 | 0.8518 | 1.1740 | 13.0100 | 1.2091 | 2583.43 | 10.76 |
| `rust_es24l_castilian_int8_S_CAST` | Castilian 24L fine-tune | Q8_0 (`--quantize`) | S_CAST | 1 | 6640 | 2273 | 0.3423 | 2.9212 | 5.9700 | 0.8728 | 1752.71 | 6.84 |
| `rust_es24l_castilian_int8_S_TECH` | Castilian 24L fine-tune | Q8_0 (`--quantize`) | S_TECH | 2 | 10800 | 4020 | 0.3722 | 2.6866 | 7.9600 | 0.7236 | 1752.57 | 11.00 |

### Desglose de chunks multi-línea

| Case | chunk | audio_ms | gen_ms | rtfx |
|---|---:|---:|---:|---:|
| `rust_es24l_base_fp32_S_TECH` | 1 | 4480 | 3880 | 1.1546 |
| `rust_es24l_base_fp32_S_TECH` | 2 | 4480 | 3934 | 1.1388 |
| `rust_es6l_fp32_S_TECH` | 1 | 4640 | 1256 | 3.6943 |
| `rust_es6l_fp32_S_TECH` | 2 | 7520 | 2027 | 3.7099 |
| `rust_es6l_int8_S_TECH` | 1 | 4640 | 645 | 7.1938 |
| `rust_es6l_int8_S_TECH` | 2 | 6000 | 849 | 7.0671 |
| `rust_es24l_base_int8_S_TECH` | 1 | 4480 | 1515 | 2.9571 |
| `rust_es24l_base_int8_S_TECH` | 2 | 4960 | 1672 | 2.9665 |
| `rust_es24l_castilian_fp32_S_TECH` | 1 | 4400 | 3821 | 1.1515 |
| `rust_es24l_castilian_fp32_S_TECH` | 2 | 6160 | 5174 | 1.1906 |
| `rust_es24l_castilian_int8_S_TECH` | 1 | 5200 | 1956 | 2.6585 |
| `rust_es24l_castilian_int8_S_TECH` | 2 | 5600 | 2064 | 2.7132 |

El stderr del castilian incluye `Encoding audio prompt took 1505–1686 ms`,
`Prompting audio took 471–618 ms`, `Size of the model state for audio prompt: 24 MB`.
`strace` (`rust_openat.trace`) confirma lectura de pesos desde la caché local
(`kyutai/pocket-tts-without-voice-cloning`), pero también conexiones HTTPS salientes
de metadatos; **no se probó Rust offline**.

## 6. Sonda Voxmancer (retro-transcripción auxiliar)

Binario `/home/ai/voxmancer-validation/engines/crispasr-linux-x86_64/crispasr`
(`0.8.57`, git `328e046a`, SHA-256
`4d29d4c23777ac9de64f2e122a1b575cb0ffb9eff224029f23d7cc3cb5d05f3b`) y modelo
`/home/ai/models/voxmancer/cohere-nano/cohere-transcribe-2-nano-q4_k.gguf` (SHA-256
`8371a9b6f043166d2775094de78bf070f949959abb5739be247c5300b8deb3b6`), ambos solo
lectura. Comando por WAV:
`crispasr -m <gguf> -f <wav> -l es -ojf -of <prefix> --threads 4`.
Normalización: minúsculas + NFD sin tildes + puntuación a espacios + colapso de
espacios. WER sobre tokens; CER sobre caracteres sin espacios. Tiempo de pared
~0,98–1,41 s por clip y RSS pico ~585 MB.

### Voxmancer table
| WAV case | Phrase | WER | CER | edits/ref words | audio_duration_s | transcript |
|---|---|---:|---:|---:|---:|---|
| `py_es24l_castilian_int8_S_CAST` | S_CAST | 0.00 | 0.0000 | 0/22 | 6.40 | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la Plaza del Centro a las siete y cuarto? |
| `py_es24l_castilian_int8_S_TECH` | S_TECH | 0.85 | 0.7600 | 17/20 | 13.92 | El servidor Tep devuelve código vano visa visa con ref de decinto. Bien de qué. En pusen pissen. Vote fe venciendo. Usando doke, hijón. |
| `py_es24l_castilian_fp32_S_CAST` | S_CAST | 0.00 | 0.0000 | 0/22 | 6.48 | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la Plaza del Centro a las siete y cuarto? |
| `py_es24l_castilian_fp32_S_TECH` | S_TECH | 0.70 | 0.7200 | 14/20 | 12.24 | El servidor. Tep devuelve código vano visa visa Ponsfreth de centro. Veinte. Encurrís en Podofaibe. Ventido. Usando Docker. Hijón. |
| `py_es6l_int8_S_CAST` | S_CAST | 0.00 | 0.0000 | 0/22 | 6.32 | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la Plaza del Centro a las siete y cuarto? |
| `py_es6l_int8_S_TECH` | S_TECH | 0.70 | 0.6667 | 14/20 | 11.84 | El servidor ETT devuelve código VEMO basia basia con RAF de SIO, debla de encurisen, burisen, bobo, bobo, enfiando Docker y HON. |
| `py_es24l_base_int8_S_CAST` | S_CAST | 0.00 | 0.0000 | 0/22 | 6.24 | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la Plaza del Centro a las siete y cuarto? |
| `py_es24l_base_int8_S_TECH` | S_TECH | 0.60 | 0.6800 | 12/20 | 10.00 | El servidor TEP devuelve código Venobesa base a contrase de esto. Vendre pen en curricen bordo-boveniantis usando Docker y JSON. |
| `rust_es24l_castilian_fp32_S_CAST` | S_CAST | 0.00 | 0.0000 | 0/22 | 7.16 | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la Plaza del Centro a las siete y cuarto? |
| `rust_es24l_castilian_fp32_S_TECH` | S_TECH | 0.70 | 0.6933 | 14/20 | 10.76 | El servidor devuelve código Venom visa visa pase con Rafa decendo. Venten pusen veto faith verifen usando Docker y Hon. |
| `rust_es24l_castilian_int8_S_CAST` | S_CAST | 0.00 | 0.0000 | 0/22 | 6.84 | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la Plaza del Centro a las siete y cuarto? |
| `rust_es24l_castilian_int8_S_TECH` | S_TECH | 0.85 | 0.7733 | 17/20 | 11.00 | El servidor devuelve código beso visa bacia con raza de cinto vindiga en cus en puis en posa ve bediente usando doquer hijón |

## 7. Verificación de WAV

`wav_verification.json`: 45 WAV bajo `/tmp/voxforge-m0-probe/outputs/` (incluye
`rust_strace.wav`); todos `pcm_s16le`, 24.000 Hz, 1 canal, `ffprobe` válido,
`rms_nonzero = true` y salida 0 de `ffmpeg volumedetect`. Ningún WAV ni
`.safetensors` se copió al repositorio.

## 8. Compatibilidad de runtimes

`runtime_compat.json` (inspección read-only de GitHub/HF API y código fuente,
2026-12-18) resume:

- sherpa-onnx (Apache-2.0) es agnóstico de capas (estados derivados de los inputs de
  `lm_main`), pero requiere 5 ONNX + `vocab.json`/`token_scores.json` desde
  `tokenizer.model` y no implementa todavía el BOS (`insert_bos_before_voice`; PR
  `k2-fsa/sherpa-onnx#4148`). `haex-space/pocket-tts-sherpa-onnx` `es/` es 6L base
  INT8 (`lm_main.int8.onnx` 76.341.079 B), no castilian 24L.
- `VolgaGerm/PocketTTS.cpp` (MIT) fija `NUM_LAYERS=6` en su exportador y usa solo
  SentencePiece.
- GGML/GGUF existe de verdad: `ServeurpersoCom/pockettts.cpp` (MIT, lee
  `pocket.flow.n_layers`, 6/24) + `Serveurperso/pocket-tts-GGUF` (`spanish_24l` Q8_0
  379.455.008 B, Q4_K_M 229.386.816 B); `0xShug0/audio.cpp` (Apache-2.0 en LICENSE,
  API `NOASSERTION`) + `audio-cpp/audio.cpp-gguf` solo 6L base; `cstr/pocket-tts-GGUF`
  para CrispASR 0.8.57 solo 6L español. **Ningún GGUF castilian precompilado.**
- `stepupgaming/pocket-tts` (MIT) es Candle pero stale (último commit 2026-02-13) y
  solo config inglesa `b6369a24`.

## 9. Comandos exactos ejecutados en M0-T1

```bash
uv venv --python 3.12 /tmp/voxforge-m0-probe/venv-py
uv pip install --python /tmp/voxforge-m0-probe/venv-py/bin/python \
  --extra-index-url https://download.pytorch.org/whl/cpu pocket-tts soundfile torchao
uv pip install --python /tmp/voxforge-m0-probe/venv-py/bin/python \
  --extra-index-url https://download.pytorch.org/whl/cpu "tokenizers<1"  # tras error con 1.0.0
/tmp/voxforge-m0-probe/venv-py/bin/python /tmp/voxforge-m0-probe/scripts/predownload.py
/tmp/voxforge-m0-probe/venv-py/bin/python /tmp/voxforge-m0-probe/scripts/run_config.py \
  --config-id <id> --threads default [--warm] --result evidence/runs/<id>__tdefault__cold.json
/tmp/voxforge-m0-probe/venv-py/bin/python /tmp/voxforge-m0-probe/scripts/run_config.py \
  --config-id <id> --threads 4 --result evidence/runs/<id>__t4__cold.json
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_DATASETS_OFFLINE=1 BLOCK_NET=1 \
  HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 \
  /tmp/voxforge-m0-probe/venv-py/bin/python scripts/run_config.py \
  --config-id <py_es6l_int8|py_es24l_castilian_int8> --threads default --tag offline
gh release download v4.0.1 -R kyutai-labs/pocket-tts \
  --pattern '*x86_64-unknown-linux-gnu*' --pattern 'SHA256SUMS*' --dir /tmp/voxforge-m0-probe/rust-bin
sha256sum /tmp/voxforge-m0-probe/rust-bin/pocket-tts-3.3.0-x86_64-unknown-linux-gnu.tar.gz
tar -xzf /tmp/voxforge-m0-probe/rust-bin/pocket-tts-3.3.0-x86_64-unknown-linux-gnu.tar.gz
/usr/bin/time -v <rust-bin> generate \
  (--language spanish|spanish_24l | --config hf://inferencekey/pocket-tts-spanish-24l-castilian/config.yaml) \
  [--quantize] --text "<S_CAST|S_TECH>" --output-path outputs/rust_<case>.wav
strace -f -e trace=openat,connect -o evidence/rust_openat.trace <rust-bin> generate \
  --language spanish --text "Hola" --output-path outputs/rust_strace.wav --quiet
crispasr -m <cohere-nano-q4_k.gguf> -f <wav> -l es -ojf -of evidence/voxmancer_out/<name> --threads 4
ffprobe / ffmpeg volumedetect sobre los 45 WAV (scripts/verify_wavs.py)
```

Re-parseo M0-T3: `python3 /tmp/opencode/fix_m0_probe.py` (script temporal fuera del
repositorio; lee `probe_results.json` y `rust_raw/*.stderr.txt`, escribe
`docs/benchmarks/m0/probe_results.json` y copia los otros tres JSON sanitizados).

## 10. Incidencias, limitaciones y trabajo pendiente

- `n = 1` por configuración/frase; sin warmup sistemático ni repeticiones; no hay IC.
- El host tenía carga de fondo (`loadavg 0.56`) y gobernador `powersave`; no se tocó.
- El tiempo `voice_state_time_s` de `py_es24l_castilian_int8` 1T (22,2 s) no se
  repitió y probablemente incluye la primera cuantización torchao.
- El parser original estaba mal (sección 1); corregido y verificado en M0-T3.
- Rust no se probó offline ni por HTTP (`serve`); pendiente en M1.
- La causa de la degradación de `S_TECH` no está aislada entre TTS y ASR; hace falta
  escucha humana y un segundo ASR.
- No hay GGUF/ONNX castilian listo; conversión posible solo con trabajo propio (M3).
- RAPL/turbostat no son legibles sin `sudo`; sin métricas de energía.
- Los JSON copiados contienen rutas locales del entorno de pruebas
  (`/home/ai/...`, `/tmp/voxforge-m0-probe/...`) documentadas en el informe; no
  contienen tokens ni credenciales.
