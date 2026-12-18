# Matriz de candidatos TTS y motores

Fecha de verificación: 2026-12-18. Las cifras de **nuestras sondas M0** son
mediciones desechables de una sola ejecución por caso en el host de referencia
(Ryzen 7 7730U, 8C/16T, ~11,1 GiB RAM, Ubuntu 26.04.1, gobernador `powersave`, AVX2
sin AVX-512) y **no** son benchmarks oficiales de M1. Las cifras de terceros se
atribuyen a su fuente y no se mezclan con las propias.

Estados: `confirmado` (ejecutado o inspeccionado en fuente primaria con evidencia),
`experimental` (existe ruta técnica pero sin validación suficiente en este host),
`pendiente` (no verificado o requiere trabajo), `no soportado` (descartado por
evidencia).

## 1. Matriz de modelos y motores

| Candidato | Modelo / pesos | Español peninsular | Motor(es) verificados | Streaming | Clonación de voz | Cuantización CPU | Licencia (pesos / código) | Estado Voxforge |
|---|---|---|---|---|---|---|---|---|
| **Pocket TTS 6L `spanish`** | `kyutai/pocket-tts-without-voice-cloning` `languages/spanish/model.safetensors` (219.029.196 B, SHA-256 `c4988ff…`) | Base multilingüe; español disponible; no es un fine-tune castellano | Python `pocket-tts 4.0.1` y Rust oficial `pocket-tts` (asset v4.0.1 = binario 3.3.0) | Sí (chunks de audio; servidor Rust `/tts`) | No en el repo sin clonación; voz precomputada `lola.safetensors` (5.457.720 B) | Rust `--quantize` Q8_0; Python torchao (regresivo) | `cc-by-4.0` + *Prohibited use* / MIT | `confirmado` (sonda M0); perfil `eco` candidato |
| **Pocket TTS 24L `spanish_24l`** | `kyutai/pocket-tts-without-voice-cloning` `languages/spanish_24l/model.safetensors` (672.178.676 B, SHA-256 `0e9dcb4…`) | Base 24 capas; no es fine-tune castellano | Python 4.0.1 y Rust oficial | Sí | No en el repo; `lola.safetensors` 24L (21.831.000 B) | Rust Q8_0 verificado; GGUF Q8_0/Q4_K_M precompilados (Serveurperso) | `cc-by-4.0` + *Prohibited use* / MIT | `confirmado` (sonda M0); alternativa si el fine-tune no se aprueba |
| **InferenceKey Castilian 24L** | `inferencekey/pocket-tts-spanish-24l-castilian` `model.safetensors` (1.344.315.200 B, SHA-256 `c40496b…`) + `config.yaml` (SHA-256 `4a750e2…`) | Fine-tune 24L orientado a castellano; depende del tokenizer de `spanish_24l` | Python 4.0.1 y Rust oficial (`--config hf://…`, FP32 y `--quantize`) | Sí (motor Rust) | Sí, clona `alba-mackenna/casual.wav` por defecto en config; export/recarga de voz verificado | Rust Q8_0 verificado; sin GGUF/ONNX precompilado | `cc-by-4.0` + *Prohibited use* / MIT | `confirmado` (sonda M0); **candidato principal M1** (Q-003) |
| **Piper `es_ES`** | Voces `es_ES`: `davefx` (CC0), `sharvard` (CC-BY-3.0), `mls_10246` (CC-BY-4.0), `carlfm` (dominio público) | Voces españolas | `rhasspy/piper` (MIT, **archivado**) / `OHF-Voice/piper1-gpl` (**GPL-3.0**) | Pendiente de validar en host | No (voces fijas) | Pendiente de validar | Voces según voz; motor MIT archivado o GPL-3.0 | `pendiente`; `piper1-gpl` incompatible con runtime permisivo |
| **Kokoro-82M** | `hexgrad/Kokoro-82M` (`apache-2.0`); runtime `hexgrad/kokoro` (Apache-2.0) o `thewh1teagle/kokoro-onnx` (MIT) | Estado de voces españolas pendiente de verificar | Ninguno ejecutado en M0 | Pendiente | No (documentado como voces fijas) | ONNX disponible por runtime; pendiente de medir | Apache-2.0 / Apache-2.0 o MIT | `pendiente`; evaluar en M3/M8 si se necesita alternativa |
| **Qwen3-TTS 12Hz 0.6B Base** | `Qwen/Qwen3-TTS-12Hz-0.6B-Base` (`apache-2.0`) | Pendiente de verificar español/castellano | `QwenLM/Qwen3-TTS` (Apache-2.0); ninguno ejecutado en M0 | Pendiente | Pendiente | Pendiente (CPU no validada) | Apache-2.0 / Apache-2.0 | `pendiente`; posible línea de calidad para M3/M8, no para M1 |
| **Supertonic 2** | `supertone-oss-archive/supertonic-2` (`openrail`, BigScience Open RAIL-M) | Pendiente | `supertone-oss-archive/supertonic` (MIT, **archivado**) | Pendiente | No documentado | Pendiente | OpenRAIL-M (restricciones de uso) / MIT | `experimental`/`pendiente`; revisar uso permitido y archivo |
| **Chatterbox Multilingual** | `resemble-ai/chatterbox` (MIT) | Multilingüe declarado; calidad española no verificada | Ninguno ejecutado en M0 | Pendiente | Sí (modelo de referencia) | Pendiente | MIT / MIT | `pendiente`; candidato de comparación futura |
| **VolgaGerm/PocketTTS.cpp** | ONNX exportado por su `export_onnx.py` | Solo si se exporta `spanish`; `NUM_LAYERS=6` fijo | C++/ONNX propio | Streaming/HTTP propios | Sí (referencia) | ONNX | MIT / MIT | `no soportado` para 24L/castilian sin modificar exportador |
| **ServeurpersoCom/pockettts.cpp + GGUF** | `Serveurperso/pocket-tts-GGUF` (`spanish_24l` Q8_0 379.455.008 B, Q4_K_M 229.386.816 B, F32, BF16, voices 680.856.704 B) | Paquetes oficiales `spanish` y `spanish_24l`; no hay castilian | GGML C++17 | Sí | Voces predefinidas y clonación | Q8_0 / Q4_K_M / F32 / BF16 | `cc-by-4.0` / MIT | `confirmado` como ecosistema; `pendiente` conversión castilian (vía M3) |
| **0xShug0/audio.cpp (`audio-cpp-gguf`)** | GGUF 6L base español (`pocket-tts-spanish-q8_0.gguf` 127.869.504 B) | Base 6L; sin 24L/castilian | GGML/GGUF | Sí | Sí | Q8_0/BF16 | Apache-2.0 en LICENSE (API GitHub `NOASSERTION`) | `confirmado` ecosistema 6L; `no soportado` castilian precompilado |
| **k2-fsa/sherpa-onnx + haex-space** | `haex-space/pocket-tts-sherpa-onnx` `es/` ONNX INT8 (6L base, `lm_main.int8.onnx` 76.341.079 B) | Base 6L; no castilian | ONNX Runtime | Pendiente (no ejecutado en M0) | Clonación por audio de referencia | ONNX INT8 | `cc-by-4.0` / Apache-2.0 | `experimental`; requiere export 24L, tokenizer SentencePiece y parche BOS |
| **Candle `stepupgaming/pocket-tts`** | `b6369a24` inglés 6L | No | Rust/Candle | Sí | No | int8 | MIT / MIT | `no soportado` (stale 2026-02-13, solo config inglés) |

## 2. Sondas M0 desechables en el host de referencia

Datos corregidos desde `docs/benchmarks/m0/probe_results.json` (re-parseo M0-T3 de
todos los chunks). `internal_rtf = gen / audio` del motor; `internal_rtfx = audio /
gen`. Las tablas completas están en
[../benchmarks/m0/m0_probe_report.md](../benchmarks/m0/m0_probe_report.md).

### 2.1. Rust oficial `pocket-tts` 3.3.0 (asset de release v4.0.1), `generate`

| Modelo | Quant | Frase | internal_rtfx | internal_rtf | Peak RSS (MB) |
|---|---|---|---:|---:|---:|
| 6L base `spanish` | FP32 | S_CAST | 3.6638 | 0.2729 | 652.43 |
| 6L base `spanish` | FP32 | S_TECH | 3.7039 | 0.2700 | 714.15 |
| 6L base `spanish` | Q8_0 | S_CAST | 6.5107 | 0.1536 | 441.33 |
| 6L base `spanish` | Q8_0 | S_TECH | 7.1218 | 0.1404 | 441.21 |
| 24L base `spanish_24l` | FP32 | S_CAST | 1.1911 | 0.8396 | 1949.30 |
| 24L base `spanish_24l` | Q8_0 | S_CAST | 2.9616 | 0.3377 | 1102.96 |
| Castilian 24L fine-tune | FP32 | S_CAST | 1.1737 | 0.8520 | 2583.06 |
| Castilian 24L fine-tune | Q8_0 | S_CAST | 2.9212 | 0.3423 | 1752.71 |
| Castilian 24L fine-tune | Q8_0 | S_TECH | 2.6866 | 0.3722 | 1752.57 |

### 2.2. Python `pocket-tts 4.0.1` + `torch 2.16.0+cpu` (cold, 1 hilo / 4 hilos)

| Config | Frase | 1T RTFx | 4T RTFx | Peak RSS (MB) |
|---|---|---:|---:|---:|
| 6L FP32 | S_CAST | 2.5921 | 2.6764 | 1000.17 / 1000.25 |
| 6L FP32 | S_TECH | 2.7599 | 2.6355 | 1000.17 / 1000.25 |
| 6L torchao INT8 | S_CAST | 1.0724 | 1.9682 | 1000.06 / 1001.16 |
| 24L base FP32 | S_CAST | 0.8679 | 0.8901 | 2292.04 / 2297.54 |
| Castilian 24L FP32 | S_CAST | 0.8700 | 0.8994 | 2909.54 / 2934.63 |
| Castilian 24L torchao INT8 | S_CAST | 0.2915 | 0.6323 | 2939.87 / 2939.69 |

Conclusión de viabilidad M0: en este CPU, el binario Rust con `--quantize` Q8_0 es
la única ruta verificada que sintetiza el fine-tune castilian 24L más rápido que
tiempo real (RTFx interno 2,69–2,92) con RSS pico ~1,75 GB; Python FP32 queda por
debajo de tiempo real (RTFx ~0,87–0,90) y torchao INT8 es ~3× más lento que FP32 en
las pruebas (regresión sin Triton). Ver
[inference_and_quantization.md](inference_and_quantization.md).

## 3. Calidad observada en la sonda M0 (no es benchmark)

Retro-transcripción con Voxmancer (`CrispASR 0.8.57` + `Cohere Transcribe 2.0 Nano`
Q4_K, 4 hilos, normalización sin tildes ni puntuación):

- `S_CAST`: WER `0.00`, CER `0.0000` en las 6 variantes medidas (WAV 24 kHz mono;
  solo cambia la mayúscula de «Plaza del Centro»).
- `S_TECH`: WER `0.60–0.85`, CER `0.6667–0.7733` en las 6 variantes Python/Rust
  medidas; aparecen salidas como `"El servidor Tep devuelve código vano visa visa…"`.
  El fragmento `"usando Docker y JSON"` sí aparece en algunas variantes, lo que sugiere
  que parte del fallo puede ser del ASR, pero **la causa no está aislada** entre
  pronunciación TTS y ASR sin escucha humana ni un segundo ASR. Esta observación motiva
  el módulo `text_norm` (Q-005) y la evaluación dual.

## 4. Criterios de selección para M1

1. Debe correr en CPU x86-64 AVX2 sin GPU y sin AVX-512.
2. Debe caber en el presupuesto de ~11 GiB con margen (objetivo ≤ 2 GB pico por worker
   24L Q8_0; perfil eco ≤ 600 MB).
3. Debe operar sin token de Hugging Face por defecto y poder operar offline tras la
   descarga (Q-004).
4. Debe exponer streaming real y cancelación por desconexión (o proceso adaptador que
   lo garantice).
5. Debe tener licencia revisada y no arrastrar GPL/AGPL al proceso de la API.
6. Debe poder evaluarse con escucha humana en castellano y retro-transcripción
   auxiliar.

Candidato recomendado en ADR 0002 (sujeto a Q-003): Rust `pocket-tts --quantize` +
Castilian 24L como principal M1, 6L base Q8_0 como perfil `eco`, Python FP32 con
`tokenizers<1` solo como referencia/exportación/diagnóstico, y exploración GGUF para
el fine-tune castilian en M3.
