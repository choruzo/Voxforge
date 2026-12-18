# Inferencia, cuantización y runtimes de Pocket TTS

Fecha: 2026-12-18. Todo lo afirmado como `confirmado` se ejecutó en la sonda M0 o se
leyó en el código fuente inspeccionado en `/tmp/voxforge-m0-probe/evidence/` y
`docs/benchmarks/m0/runtime_compat.json`. Las versiones y hashes completos están en
[../benchmarks/m0/m0_probe_report.md](../benchmarks/m0/m0_probe_report.md).

## 1. Resumen técnico

A fecha 2026-12-18 existen rutas listas para ejecutar el fine-tune castellano 24L
(`inferencekey/pocket-tts-spanish-24l-castilian`) con **dos** runtimes verificados
empíricamente: el paquete Python `pocket-tts 4.0.1` y el binario Rust oficial
publicado como `pocket-tts-3.3.0-x86_64-unknown-linux-gnu.tar.gz` en la release
`v4.0.1` de `kyutai-labs/pocket-tts`. En el host de referencia (Ryzen 7 7730U,
AVX2), la ruta práctica es **Rust con `--quantize` (Q8_0)**: `internal_rtfx`
`2.69–2.92` en castilian 24L y RSS pico `~1.75 GB`. Python FP32 se queda en
`0.87–0.90` RTFx (más lento que tiempo real) y torchao 0.18.0+cpu es una regresión
~3× en este CPU sin Triton.

El ecosistema GGUF/GGML es real y tiene paquetes precompilados para `spanish_24l`
oficial, pero **no existe todavía artefacto GGUF/ONNX del fine-tune castilian**. Se
puede explorar su conversión en M3, no asumirla en M1.

## 2. Rust oficial `pocket-tts` (`xn-ptts`, `xn`)

### 2.1. Versión y discrepancia de release

- Release: `v4.0.1` (`kyutai-labs/pocket-tts`, publicada `2026-10-21T13:14:05Z`).
- Asset descargado: `pocket-tts-3.3.0-x86_64-unknown-linux-gnu.tar.gz`, SHA-256
  `9abff0aa138a804e44052952d8c3bdaae247fb267ca8f4b83fe178897d1a0559` (coincide con
  `SHA256SUMS` de la release); tamaño del binario extraído `24.634.728` bytes.
- `--version` responde `pocket-tts 3.3.0` y la ayuda dice 3.3.0, pero el `Cargo.toml`
  de `main` declara `version = "4.0.1"`.
- **Confirmado empíricamente y en código `main`**: el binario 3.3.0 sí soporta
  `--language spanish_24l`, `--config hf://…`, tokenizer JSON y `--quantize`; los 12
  casos de la sonda terminaron con código 0. No es un binario limitado al inglés.
- Código inspeccionado en `main` (`046e5cbb9fe36424d36922533b6f93a05ea68aaf`,
  `2026-12-15T16:53:22Z`), guardado en `/tmp/voxforge-m0-probe/evidence/rust_src_main/`:
  - `rust/src/main.rs`: macro `with_backend!`; con `--quantize` usa
    `xn::quantized::Q80F32`, sin cuantizar `xn::Unquantized<f32, xn::CpuDevice>`.
  - `rust/src/config.rs`: `LANGUAGE_HELP` incluye `spanish_24l`; `Config::load`
    acepta ruta local, URL `https://` o `hf://`; los fines-tune personalizados usan
    clonación desde audio (`DEFAULT_VOICE_FOR_CUSTOM_MODEL`) y `insert_bos_before_voice`.
  - `rust/src/tokenizer.rs`: `Tokenizer::SentencePiece` o `Tokenizer::Json`
    (`tokenizers = "0.23.1"` en `Cargo.toml`), elige JSON si el config apunta a
    `tokenizer.json`.
  - `rust/src/model.rs` (~líneas 148-159): intenta pesos gated y cae al repo
    `without-voice-cloning`.
  - `rust/src/server.rs`: rutas `GET /`, `GET /health`, `POST /tts`; `/tts` acepta
    formulario multipart o urlencoded con `text`, `voice_url`, `voice_wav`; devuelve
    WAV en streaming con `Body::from_stream(ReceiverStream)`; `App.generation:
    Mutex<()>` serializa las generaciones por proceso; caché LRU de 2 voces por URL;
    `ChannelWriter::write` activa `stop: AtomicBool` si el receptor cae (cliente
    desconectado) y aborta la generación.

### 2.2. Comportamiento observado

- 12 casos (`3 modelos × FP32/Q8_0 × S_CAST/S_TECH`), todos exit 0, WAV 24 kHz mono
  PCM s16le, todos con RMS no nulo.
- En `serve`, el streaming WAV está implementado en el servidor Rust, pero M0 no
  probó los endpoints `/health` y `/tts` en ejecución real; queda como tarea M1.
- `strace` mostró que el binario carga pesos desde la caché local de Hugging Face
  pero sigue haciendo conexiones HTTPS de metadatos cuando hay red. **No se probó
  Rust en modo offline**; M1 debe verificarlo (por ejemplo `HF_HUB_OFFLINE=1`) y
  documentar el resultado.
- Prompting de audio en castilian (clonación de `alba-mackenna/casual.wav`): el
  stderr reporta `Encoding audio prompt took 1505–1686 ms`, `Prompting audio took
  475–618 ms` y `Size of the model state for audio prompt: 24 MB`.

## 3. Python `pocket-tts 4.0.1` en PyTorch CPU

### 3.1. Entorno y bug de `tokenizers`

- Python `3.12.16`, `pocket-tts 4.0.1`, `torch 2.16.0+cpu`, `torchao 0.18.0+cpu`,
  `tokenizers 0.23.3`, `sentencepiece 0.2.3`, `numpy 2.5.5`, `scipy 1.18.1`,
  `soundfile 0.14.0`, `safetensors 0.8.0`. Sin `onnxruntime` ni `sherpa-onnx`.
- **Incidencia**: el resolver instaló `tokenizers 1.0.0` (porque `pocket-tts` exige
  `>=0.21` sin techo) y `TTSModel.load_model` falló con
  `AttributeError: 'tokenizers.Tokenizer' object has no attribute 'get_vocab_size'`
  en `pocket_tts/modules/text_conditioner.py:61`. Solución: fijar `tokenizers<1`
  (`0.23.3`). Cualquier despliegue Python de referencia debe fijar `tokenizers<1`.
- `pocket_tts/models/tts_model.py` llama a `torch.set_num_threads(1)` al importar:
  el valor por defecto medido es 1 hilo; los runs de 4 hilos fuerzan
  `torch.set_num_threads(4)` después del import. `torch.get_num_interop_threads()`
  devuelve 16.

### 3.2. Regresión de torchao INT8 sin Triton

`torchao 0.18.0+cpu` emitió `Detected no triton, on systems without Triton certain
kernels will not work` y `_get_backend()` devolvió `torchao`. El resultado medido es
peor que FP32 en todas las configuraciones:

| Config | TTFA 1T (s) | RTF 1T | RTF 4T | Peak RSS (MB) |
|---|---:|---:|---:|---:|
| 6L FP32 S_CAST | 0.2787 | 0.3858 | 0.3736 | 1000.17 |
| 6L torchao INT8 S_CAST | 1.5008 | 0.9324 | 0.5081 | 1000.06 |
| Castilian 24L FP32 S_CAST | 0.6052 | 1.1495 | 1.1119 | 2909.54 |
| Castilian 24L torchao INT8 S_CAST | 5.8933 | 3.4311 | 1.5814 | 2939.87 |

Con 24L castilian, 1T torchao es ~3,0× más lento que FP32 y 4T ~1,4× más lento; el
RSS pico es casi idéntico (~2940 frente a ~2910 MB), a diferencia de Rust. No se
probó el fallback `torch.ao` porque `torchao` cargó correctamente. Conclusión: la
cuantización útil en CPU es la del binario Rust (`xn::quantized::Q80F32`), no
`torchao` en Python con este stack.

### 3.3. Voz y exportación de estado

`cfgs` castilian usa `voice_source = hf://kyutai/tts-voices/alba-mackenna/casual.wav`
(clonación en tiempo de ejecución). La sonda exportó y recargó el estado de voz:
- Fichero `.safetensors`: `24,976,728` bytes (~24,98 MB; no se commitear).
- Exportación: `0.019 s`.
- Recarga: `0.0013 s` (1,3 ms), `keys_shapes_match=true`, `max_abs_diff=0.0`.
- Coste de construir la voz clonada en cold start: `3.0188 s` (FP32 1T), `1.6036 s`
  (FP32 4T), `22.2157 s` (torchao INT8 1T; primera llamada con cuantización) y
  `7.8195 s` (INT8 4T). La medición de 22,2 s no se repitió y debe tratarse como
  observación, no como constante.

## 4. Ecosistema GGML/GGUF

Existe soporte GGUF real para Pocket TTS, pero el fine-tune castilian no está
publicado en GGUF a 2026-12-18:

| Proyecto | Licencia | Soporte de capas / modelo | Artefactos relevantes | Estado castilian |
|---|---|---|---|---|
| `ServeurpersoCom/pockettts.cpp` | MIT | C++17/GGML (CPU/CUDA/Metal/Vulkan), lee `pocket.flow.n_layers` (6 o 24), 7 idiomas, voces predefinidas y clonación | — | Motor compatible con 24L en principio |
| `Serveurperso/pocket-tts-GGUF` | CC-BY-4.0 (pesos) | Paquetes oficiales Kyutai | `spanish_24l`: F32 1.344.376.608 B, BF16 687.408.608 B, **Q8_0 379.455.008 B**, **Q4_K_M 229.386.816 B**, voices.gguf 680.856.704 B; `spanish` 6L Q8_0 138.500.256 B | **No existe** GGUF castilian; `convert.py` espera layout de checkpoint oficial y reglas de texto por pack |
| `0xShug0/audio.cpp` | Apache-2.0 en LICENSE (API GitHub `NOASSERTION`) | GGML/GGUF, `flow_layers` deducido de `_24l` o del YAML; soporta TTS+clonación, offline+streaming | `audio-cpp/audio.cpp-gguf` solo trae 6L base; español `pocket-tts-spanish-q8_0.gguf` 127.869.504 B + `lola.safetensors` 5.948.664 B | Sin 24L ni castilian en `audio-cpp-gguf` |
| `cstr/pocket-tts-GGUF` (CrispASR) | CC-BY-4.0 | GGUF para CrispASR 0.8.57 | Español 6L `f16` 219.236.032 B y `q8_0` 123.634.464 B; francés 24L sí | Sin `spanish_24l` ni castilian |
| `storyteller-platform/pocket-tts-spanish` | CC-BY-4.0 | Espejo GGUF de audio.cpp | `q8_0` 127.858.240 B + 27 embeddings | Base 6L, no castilian |

Conclusión: para M1 no se depende de GGUF. En **M3** se puede intentar convertir el
fine-tune castilian a GGUF (preparar directorio compatible + `convert.py` de
Serveurperso o equivalente) y medir calidad/rendimiento antes de adoptarlo.

## 5. ONNX y Sherpa-ONNX

- `k2-fsa/sherpa-onnx` (Apache-2.0) tiene soporte Pocket TTS inspeccionado en
  `offline-tts-pocket-*.cc/.h` (HEAD `279a17d…`, 2026-12-18). El número de capas es
  **agnóstico** en inferencia (`lm_main_init_states_` se dimensiona con
  `lm_main_input_names_.size()-2`), pero exige cinco componentes ONNX: `lm_main`,
  `lm_flow`, `encoder`, `decoder`, `text_conditioner`, más `vocab.json` y
  `token_scores.json` generados desde `tokenizer.model` (SentencePiece). No carga
  `tokenizer.json` directamente.
- La voz se aporta como audio de referencia (no existe campo para estados
  `.safetensors` precomputados); `text_conditioner` es una sesión ORT separada.
- **BOS**: no hay inserción de BOS en el código C++ al HEAD inspeccionado. Los
  modelos multilingües con `insert_bos_before_voice: true` (incluidos `spanish_24l`
  y castilian) requieren parche en el encoder (Concat con `bos_before_voice.npy`);
  `haex-space/pocket-tts-sherpa-onnx` documenta el problema y cita el PR
  `k2-fsa/sherpa-onnx#4148` como propuesto.
- `haex-space/pocket-tts-sherpa-onnx` (HF, CC-BY-4.0, `gated=false`) trae `es/` INT8
  derivado de `KevinAHM/pocket-tts-onnx` 6L base: `lm_main.int8.onnx` = 76.341.079 B
  coincide con el 6L de KevinAHM, no con `spanish_24l` (305.144.125 B). No es
  castilian.
- `KevinAHM/pocket-tts-onnx` ofrece `onnx/spanish_24l` del modelo base (no el
  fine-tune) con `bos_before_voice.npy` aparte. Exportar castilian a sherpa-onnx
  exigiría exportar los 5 ONNX, convertir el tokenizer y parchear el BOS; no hay
  evidencia de que nadie lo haya hecho.

## 6. Otros runtimes

- **`VolgaGerm/PocketTTS.cpp`** (MIT): C++/ONNX con clonación, streaming y HTTP,
  pero su `export_onnx.py` fija `NUM_LAYERS = 6` en `FlowLMMainWrapper` (línea 287;
  estados `state_0..11`, bucles sobre `self.NUM_LAYERS`). Además usa SentencePiece
  únicamente (`sentencepiece_processor.h`) y descarga pesos de
  `Verylicious/pocket-tts-ungated` por defecto. No soporta `spanish_24l`/castilian
  sin modificar el exportador.
- **Candle `stepupgaming/pocket-tts`** (MIT, fork de `kyutai-labs/pocket-tts`):
  puerto Rust/Candle con int8, streaming, HTTP y WASM, pero solo config
  `b6369a24` inglés (6L) y sin commits desde `2026-02-13`. `unistorm10/pocket-tts-rs`
  (MIT, activo en 2026-10) declara configs multiidioma YAML, sin castilian declarado
  ni probado en M0.

## 7. Streaming, formato de audio y estado de voz

- **Mimi a 12,5 Hz** (`frame_rate: 12.5` en `config.yaml` castilian) ⇒ un frame de
  80 ms. El modelo genera audio a 24 kHz mono; los WAV de la sonda son `pcm_s16le`,
  24.000 Hz, 1 canal, con `rms` no nulo. `StreamingWavWriter` del servidor Rust
  escribe cabecera WAV y chunks PCM conforme se generan.
- **TTFA medido en Python FP32 (cold)**: 0,10–0,68 s según config y hilos; la voz
  clonada añade `voice_state_time_s`. En Rust `generate` no se midió TTFA del
  servidor `/tts`; es un objetivo de M1.
- **Cancelación**: el `AtomicBool` del servidor Rust es la única cancelación
  intra-generación verificada en código; debe probarse por HTTP real en M1.
- **Estado de voz** (`.safetensors`, ~24,98 MB, recarga 1,3 ms) pertenece al formato
  Kyutai/Python y al binario Rust (export-voice). No es portable tal cual a
  sherpa-onnx (que usa audio de referencia) ni hay conversión demostrada a GGUF.
  En Voxforge se trata como caché derivada invalidable por hash de modelo/pesos y se
  excluye de Git.

## 8. Entrenamiento y fine-tuning (receta a documentar en M3)

- El repositorio `kyutai-labs/pocket-tts` incluye `training/` para entrenar/ajustar
  modelos Pocket TTS; M0 **no** ejecutó entrenamiento. El fine-tune
  `inferencekey/pocket-tts-spanish-24l-castilian` se apoya en la arquitectura 24L
  (`flow_lm.transformer.num_layers: 24`, `dim: 1024`, `num_heads: 16`, `depth: 6`,
  `insert_bos_before_voice: true`) y en el tokenizer
  `kyutai/pocket-tts-without-voice-cloning/languages/spanish_24l/tokenizer.json@4e1e0a…`.
- La experiencia pública de InferenceKey cita entrenamiento/fine-tuning en ROCm; para
  Voxforge cualquier reentrenamiento futuro pertenece a hitos posteriores (M3/M8) y
  exige licencia de datos, consentimiento y evaluación propia. No se asume que un
  GGUF pueda convertirse sin validar el grafo exportado (24 capas + BOS + tokenizer).

## 9. Riesgos técnicos abiertos

1. El asset Rust de la release v4.0.1 se identifica como 3.3.0; fijar el SHA-256 del
   tarball y no confiar solo en la etiqueta de versión.
2. El servidor Rust no se probó en M0 por HTTP ni offline; su comportamiento de
   streaming, cancelación y red debe medirse en M1.
3. `torchao` INT8 en Python es una regresión; no debe activarse por defecto.
4. `tokenizers 1.0.0` rompe `pocket-tts 4.0.1`; fijar `tokenizers<1`.
5. No hay GGUF/ONNX castilian; M3 debe medir antes de prometer despliegue alternativo.
6. Licencia `CC-BY-4.0` + cláusula *Prohibited use* de pesos Kyutai/InferenceKey:
   revisión legal en [../security/licenses_and_privacy.md](../security/licenses_and_privacy.md)
   y Q-001.
