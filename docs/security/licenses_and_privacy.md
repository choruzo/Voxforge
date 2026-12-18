# Licencias, seguridad y privacidad

Fecha de verificación: 2026-12-18. Este documento separa deliberadamente las
licencias de **código/motores**, **dependencias**, **pesos base**, **pesos
fine-tune**, **voces** y **datasets**. Nada de esto constituye asesoría legal
vinculante; los riesgos abiertos se elevan a [../open_questions.md](../open_questions.md)
(Q-001, Q-004, Q-007).

## 1. Matriz de motores y código

| Proyecto / motor | Licencia verificada | Uso previsto | Estado Voxforge | Observaciones |
|---|---|---|---|---|
| `kyutai-labs/pocket-tts` (Python + `rust/`) | MIT | Motor de referencia y binario Rust oficial | `confirmado` | El paquete Python arrastra `torch`; el binario Rust usa `xn-ptts` |
| `gradium-ai/xn-ptts` y `gabrieldemarmiesse/xn-ptts` | Apache-2.0 / `MIT OR Apache-2.0` | Backend tensorial Rust | `confirmado` (metadatos) | El fork usado por pocket-tts está fijado por commit `7efa2697…` |
| crate `xn` (0.2.11) | MIT / Apache-2.0 | Primitivas de cómputo/quantización del binario Rust | `confirmado` (metadatos) | Q8_0 (`xn::quantized::Q80F32`) |
| `k2-fsa/sherpa-onnx` | Apache-2.0 | Motor ONNX candidato (6L/24L con exportación propia) | `experimental` | No hay paquete castilian; requiere tokenizer SentencePiece y parche BOS |
| `VolgaGerm/PocketTTS.cpp` | MIT | Motor C++/ONNX de 6 capas | `no soportado` para 24L/castilian sin cambios | Exportador con `NUM_LAYERS=6` fijo |
| `ServeurpersoCom/pockettts.cpp` | MIT | Motor C++17/GGML con 6/24 capas | `pendiente` (M3) | Lee `pocket.flow.n_layers` |
| `0xShug0/audio.cpp` (`audio.cpp`) | Texto Apache-2.0 en `LICENSE`; GitHub API `NOASSERTION` | Motor GGML/GGUF | `experimental` | Verificar titularidad antes de redistribuir; API GitHub no reconoce la licencia |
| `stepupgaming/pocket-tts` | MIT (fork de `kyutai-labs/pocket-tts`) | Puerto Rust/Candle | `no soportado` | Stale desde 2026-02-13; solo config inglesa `b6369a24` |
| `OHF-Voice/piper1-gpl` | **GPL-3.0** | Motor Piper actual | **Prohibido en runtime permisivo** | Copyleft fuerte; no enlazar ni distribuir con Voxforge sin aprobación legal |
| `rhasspy/piper` | MIT | Motor Piper antiguo | `archivado`; `pendiente` | Archivado; voces `es_ES` existen, motor GPL-3.0 es el sucesor |
| `thewh1teagle/kokoro-onnx` | MIT | Runtime ONNX Kokoro | `pendiente` | Sin ejecutar en M0 |
| `hexgrad/kokoro` | Apache-2.0 | Runtime Kokoro | `pendiente` | Sin ejecutar en M0 |
| `QwenLM/Qwen3-TTS` | Apache-2.0 | Runtime Qwen3-TTS | `pendiente` | Sin ejecutar en M0 |
| `resemble-ai/chatterbox` | MIT | Runtime Chatterbox | `pendiente` | Sin ejecutar en M0 |
| `supertone-oss-archive/supertonic` | MIT | Runtime Supertonic | `archivado`; `pendiente` | Archivado; modelo con OpenRAIL-M |
| `gtubolcev/linux-tts` | **GPL-3.0** | Wrapper de speech-dispatcher (Pocket TTS vía sherpa-onnx, inglés) | `no soportado` | No aporta español/castilian y es GPL-3.0 |

## 2. Matriz de dependencias (runtime, desarrollo y sistema)

| Componente | Versión observada / mínima | Licencia | Ámbito | Notas |
|---|---|---|---|---|
| `torch` | 2.16.0+cpu | Apache-2.0 / BSD-3-Clause / MIT (y otras compatibles) | Solo entorno Python de referencia/entrenamiento | La API no lo importa; no runtime en M1 |
| `torchao` | 0.18.0+cpu | BSD-3-Clause | Solo referencia Python | Regresión sin Triton; no usar por defecto |
| `onnxruntime` | no instalado en M0 | MIT | Motor/extra futuro | No está en el entorno base |
| `tokenizers` | 0.23.3 probado; **`1.0.0` incompatible** | Apache-2.0 | Python de referencia / Rust usa 0.23.1 | Fijar `tokenizers<1` en cualquier entorno Python de `pocket-tts 4.0.1` |
| `sentencepiece` | 0.2.3 | Apache-2.0 | Python de referencia / exportación sherpa | Requerido para `tokenizer.model` |
| `soundfile` + `libsndfile` | 0.14.0 / sistema | BSD-3-Clause + **LGPL-2.1** | Python de referencia | LGPL si se empaqueta; enlazable dinámicamente con atribución |
| `scipy` / `numpy` | 1.18.1 / 2.5.5 | BSD-3-Clause | Python de referencia / tests | — |
| `safetensors` | 0.8.0 | Apache-2.0 | Estado de voz / pesos | Formato de estados `.safetensors` |
| `huggingface-hub` | 2.8.0 | Apache-2.0 | Descarga explícita de modelos | Sin token por defecto; no se usa en runtime offline |
| `espeak-ng` | sistema | **GPL-3.0** | **Prohibido en proceso** | Solo herramienta externa si se autoriza; no enlazar en la API ni en el worker |
| `ffmpeg` / `ffprobe` | host Ubuntu 26.04: 8.0.1-3ubuntu2 con `--enable-gpl` | **GPL** en este build | Solo binario externo para validación/decodificación | Invocar fuera de proceso; **no redistribuir**; para distribución usar build LGPL o cumplir GPL |
| FastAPI | 0.168.3 observado en probe | MIT | API | — |
| Uvicorn | 0.58.0 observado | BSD-3-Clause | API | — |
| SQLAlchemy / Alembic | futuro M2 | MIT | Persistencia | — |
| Argon2-cffi | futuro M2 | MIT | Auth API keys | — |
| Pydantic / pydantic-settings | 2.14.4 observado | MIT | API/config | — |
| `httpx` | futuro M2 | BSD-3-Clause | Cliente HTTP/tests | — |
| `prometheus-client` | futuro M2 | Apache-2.0 & BSD-2-Clause | Métricas | — |
| `pytest` / `ruff` / `mypy` | dev | MIT | Desarrollo | No runtime |

Regla: ninguna dependencia GPL/AGPL entra en el proceso de la API o del worker sin
aprobación explícita. `ffmpeg`/`espeak-ng`/`piper1-gpl` quedan fuera del runtime.

## 3. Matriz de pesos base y fine-tune

| Repo / pesos | Licencia declarada | Gated / acceso | Evidencia | Riesgo |
|---|---|---|---|---|
| `kyutai/pocket-tts` | `cc-by-4.0` + cláusula *Prohibited use* | `gated: auto`; falla 401 sin token | HF metadata, `hf_cache_manifest.json` | Tensión con OSD/CC-BY (ver §5) |
| `kyutai/pocket-tts-without-voice-cloning` | `cc-by-4.0` + *Prohibited use* | `gated: false` | HF metadata; descargado sin token | Misma tensión; usado por fallback y embeddings `lola` |
| `inferencekey/pocket-tts-spanish-24l-castilian` | `cc-by-4.0` + *Prohibited use*; depende del tokenizer de `kyutai/pocket-tts-without-voice-cloning/languages/spanish_24l/tokenizer.json@4e1e0a…` | `gated: false`; HTTP 200 público pese a checkbox `extra_gated_fields` en la card | HF metadata; descargado sin token; sonda M0 | Misma tensión; licencia del fine-tune y del tokenizer dependiente |
| `haex-space/pocket-tts-sherpa-onnx` | `cc-by-4.0` | `gated: false` | HF API; derivado de `KevinAHM/pocket-tts-onnx` 6L base | No es castilian; verificar licencia del derivado |
| `Serveurperso/pocket-tts-GGUF` | `cc-by-4.0` (oficial Kyutai, incluye `spanish_24l`) | público | HF API; Q8_0 379.455.008 B, Q4_K_M 229.386.816 B | Solo `spanish_24l` oficial, no fine-tune castilian |
| `audio-cpp/audio.cpp-gguf` | `other` | público | HF API; solo 6L base | Licencia no estándar; no redistribuir sin revisar |
| `cstr/pocket-tts-GGUF` | `cc-by-4.0` | público | HF API; español 6L, francés 24L | No castilian |
| `hexgrad/Kokoro-82M` | `apache-2.0` | público | ficha HF | — |
| `Qwen/Qwen3-TTS-12Hz-0.6B-Base` | `apache-2.0` | público | ficha HF | — |
| `supertone-oss-archive/supertonic-2` | `openrail` (BigScience Open RAIL-M) | público | ficha HF | Restricciones de uso; no es OSI; revisar antes de distribuirlo |
| Piper `es_ES` | Voces: `davefx` CC0, `sharvard` CC-BY-3.0, `mls_10246` CC-BY-4.0, `carlfm` dominio público | público | inventario Piper | Motor `piper1-gpl` GPL-3.0; no runtime permisivo |

### 3.1. Pesos fine-tune (detalle)

- `inferencekey/pocket-tts-spanish-24l-castilian`: `model.safetensors`
  (1.344.315.200 B, SHA-256 `c40496bf…`), `config.yaml` (1.276 B, SHA-256
  `4a750e2…`). Licencia `cc-by-4.0` + *Prohibited use*. El `config.yaml` referencia
  `weights_path`, `insert_bos_before_voice: true`, 24 capas y tokenizer externo
  `kyutai/pocket-tts-without-voice-cloning/languages/spanish_24l/tokenizer.json`.
  Cualquier uso debe cumplir simultáneamente la licencia del fine-tune y la del
  tokenizer/pesos base.
- No se redistribuyen pesos en el repositorio; las copias locales están fuera de Git.

## 4. Matriz de voces (`kyutai/tts-voices` y otras)

| Voz / carpeta | Licencia verificada | Uso en Voxforge |
|---|---|---|
| `voice-donations/` | CC0 | Permitida (con registro de procedencia) |
| `voice-zero/` | CC0 | Permitida |
| `alba-mackenna/` | CC-BY-4.0 | Permitida con atribución (usada por defecto en el config castilian para clonación) |
| `vctk/` | CC-BY-4.0 | Permitida con atribución |
| `cml-tts/fr/` | CC-BY-4.0 | Permitida con atribución (francés; fuera de catálogo es-ES inicial) |
| `unmute-prod-website/` | Mixto: incluye `ex04_narration_longform_00001.wav` **CC-BY-NC-4.0** | **Excluida por defecto**; requiere filtrado fichero a fichero y descartar todo lo NC |
| `expresso/` | **CC-BY-NC-4.0** | **EXCLUIDA** (catálogo, tests, evaluación, entrenamiento) |
| `ears/` | **CC-BY-NC-4.0** | **EXCLUIDA** |
| Voz `lola` | Audio origen `common_voice_es_19762977-enhanced-v2.mp3` (Common Voice **CC0**); embeddings precomputados en `kyutai/pocket-tts-without-voice-cloning` `languages/spanish/embeddings/lola.safetensors` (5.457.720 B) y `languages/spanish_24l/embeddings/lola.safetensors` (21.831.000 B), bajo `cc-by-4.0` + *Prohibited use* | Voz por defecto propuesta; sujeto a Q-001/Q-007 |
| Piper `es_ES` (si se evalúa) | `davefx` CC0; `sharvard` CC-BY-3.0; `mls_10246` CC-BY-4.0; `carlfm` dominio público | No en catálogo M1; obligaciones de atribución por voz |

**Lista explícita de activos excluidos:** `expresso/`, `ears/`,
`unmute-prod-website/ex04_narration_longform_00001.wav` y cualquier fichero
`CC-BY-NC-4.0` o sin licencia compatible/consentimiento. Se excluyen también en tests
y benchmarks.

### 4.1. Matriz de datasets y corpus

| Dataset / corpus | Licencia | Uso previsto en Voxforge | Estado / observaciones |
|---|---|---|---|
| Mozilla Common Voice (es) | CC0 | Origen de voces permitidas (p. ej. el clip `common_voice_es_19762977` de `lola` si se obtiene de origen público) y corpus propio de evaluación | Permitido; conservar procedencia y versión; el audio de origen debe estar públicamente disponible |
| VCTK | CC-BY-4.0 | Voces de catálogo con atribución (`vctk/`) | Permitido con atribución |
| MLS (Multilingual LibriSpeech) | CC-BY-4.0 | Voces con atribución (p. ej. `mls_10246` en Piper, solo si se evalúa) | Permitido con atribución; no en catálogo M1 |
| Sharvard | CC-BY-3.0 | Voz `sharvard` de Piper (solo si se evalúa) | Permitido con atribución; no en catálogo M1 |
| LibriVox / Voice-Zero | CC0 | Voces de catálogo (`voice-zero/` y similares) con registro de procedencia | Permitido |
| Expresso (`kyutai/tts-voices/expresso/`) | **CC-BY-NC-4.0** | — | **EXCLUIDO** de catálogo, entrenamiento, tests y evaluación publicada |
| EARS (`kyutai/tts-voices/ears/`) | **CC-BY-NC-4.0** | — | **EXCLUIDO** igual que Expresso |
| Sets de Voxmancer | Según manifiestos internos; no verificados para TTS | — | **EXCLUIDOS como corpus TTS**: no se copian, publican, entrenan ni usan como set de evaluación TTS independiente; solo referencia auxiliar interna de M0 con sus propias reglas |

Cualquier otro dataset/corpus debe verificarse a nivel de fichero y licencia antes de
incorporarse; los audios y pesos nunca se commitean al repositorio.

## 5. Análisis jurídico de `CC-BY-4.0 + Prohibited use` y OpenRAIL-M

### 5.1. `cc-by-4.0` con cláusula adicional *Prohibited use*

Los repositorios Kyutai/InferenceKey declaran `cc-by-4.0` pero añaden una cláusula
*Prohibited use* (usos prohibidos) en la model card/licencia. Existe una tensión
jurídica:

- **CC-BY-4.0 §2(a)(5)(B)** (no additional restrictions) impide imponer términos
  legales o medidas tecnológicas adicionales que restrinjan los derechos concedidos
  por la licencia CC-BY-4.0.
- La **Open Source Definition §6** (No Discrimination Against Fields of Endeavor)
  rechaza licencias que impidan el uso en un campo de actividad concreto. Una
  cláusula de usos prohibidos no es una licencia de código abierto en ese sentido
  (aunque los pesos no son software, la expectativa de reutilización abierta se ve
  afectada).
- Consecuencia práctica: **no se debe afirmar que los pesos son "open source" sin
  reservas**. Para uso local por el propietario el riesgo es bajo/residual, pero
  cualquier redistribución, producto o uso comercial debe revisarse con criterio
  legal y respetar la cláusula *Prohibited use* si se considera aplicable.
- Decisión provisional: no redistribuir pesos en Git; documentar atribución y
  restricciones; no usar los pesos para finalidades incluidas en *Prohibited use*;
  elevar a **Q-001** la aceptación explícita por el propietario antes de cerrar M0 y
  antes de cualquier distribución en M7.

### 5.2. BigScience Open RAIL-M (`supertone-oss-archive/supertonic-2`)

Open RAIL-M permite uso con restricciones de comportamiento descritas en su
Attachment A y exige propagar las restricciones a downstream. No es una licencia OSI
open source ni Apache/MIT. Para Voxforge: no se usa en M1; si se evalúa como
alternativa, se revisa su licencia y se documenta en M3/M8 antes de distribuir.

## 6. Fronteras GPL-3.0 y licencias del host

- **`OHF-Voice/piper1-gpl` (GPL-3.0):** no se enlaza ni se distribuye con Voxforge
  sin aprobación explícita y sin asumir obligaciones copyleft del proyecto completo.
- **`espeak-ng` (GPL-3.0):** prohibido en proceso; cualquier uso (por ejemplo
  generación de audios sintéticos de evaluación) debe ser herramienta externa
  explícitamente autorizada y no redistribuir sus binarios ni derivados con Voxforge.
- **`ffmpeg`/`ffprobe` del host (GPL en Ubuntu 26.04, `--enable-gpl`):** se invoca
  solo como proceso externo del sistema; no se redistribuye ni se enlaza. Para M7
  (Docker/releases) se elige un build LGPL o se cumplen las obligaciones GPL.
- **`gtubolcev/linux-tts` (GPL-3.0):** no se incorpora.

## 7. Acceso a Hugging Face sin token frente a repos gated

- En el entorno M0 no había `HF_TOKEN` ni fichero `~/.cache/huggingface/token`.
- `kyutai/pocket-tts` es `gated: auto`: sin token devuelve `GatedRepoError 401`.
  Python y Rust caen al repo público `kyutai/pocket-tts-without-voice-cloning`
  (`gated: false`), que ofrece pesos equivalentes sin clonación de voz y embeddings
  `lola`.
- `inferencekey/pocket-tts-spanish-24l-castilian` es `gated: false` en la API HF y
  devuelve HTTP 200 público sin token, aunque la model card muestre un checkbox de
  `extra_gated_fields`; la sonda descargó y ejecutó sin token.
- `kyutai/tts-voices` es público (`gated: false`).
- Política Voxforge (Q-004): flujo por defecto sin token; el uso de token es
  opcional, explícito del operador y nunca se almacena en el repositorio.

## 8. Modelo de amenazas de privacidad y offline-first

| Activo | Amenaza | Control técnico / operativo |
|---|---|---|
| Texto del usuario | Fuga a logs, telemetría o terceros | `text_norm` y síntesis locales; no loguear textos; sin telemetría; sin llamadas salientes en runtime |
| Audio sintetizado | Retención involuntaria o publicación | Streaming directo cuando sea posible; temporales con TTL y borrado; nunca en Git; `data/`/`tmp/` en `.gitignore` |
| Audio/voz de referencia de clonación | Uso sin consentimiento o retención excesiva | Clonación desactivada por defecto; consentimiento firmado y `consent_id`; hash; borrado ante revocación; catálogo solo permitido |
| Secretos/API keys | Fuga en logs, ficheros o repo | Solo por entorno/fichero de secretos; Argon2id en reposo; comparación en tiempo constante; `.env*` denegado y en `.gitignore` |
| Servicio local | Exposición accidental en red | Bind `127.0.0.1` por defecto; auth obligatoria fuera de loopback (fail-closed); CORS con lista explícita |
| Modelos cacheados | Manipulación o uso de versión equivocada | Fijar revisiones/SHA-256; verificar hash antes de usar; invalidar estado KV por hash de pesos/config |
| Worker de inferencia | Cuelgue, OOM o proceso huérfano | Proceso separado con `PR_SET_PDEATHSIG`, puerto dinámico, timeout, `idle_timeout`, presupuesto de RAM y sustitución |
| Red saliente | Fuga silenciosa de metadatos | Descarga explícita y documentada; modo offline probado (Python en M0); Rust offline a verificar en M1; sin proxy no configurado |
| Licencias/voces | Distribución de material no permitido | Catálogo filtrado; exclusión `CC-BY-NC`; documentación de atribución; revisión legal Q-001 |

Controles adicionales: entornos aislados para referencia Python; sin `sudo`; sin
telemetría de proveedor; logs estructurados con IDs no personales; `/metrics` sin
textos ni rutas; validación de formatos y tamaños de entrada (texto y audio de
referencia).

## 9. Controles técnicos de consentimiento en clonación

1. **Puerta de consentimiento:** sin registro `active` con firma/aceptación,
   identidad, fecha, finalidad, alcance, caducidad y contacto de retirada, el módulo
   `voices` rechaza crear o usar la voz (`422 consent_required`).
2. **Trazabilidad:** se guarda `consent_id`, hash SHA-256 del audio de referencia,
   hash del `.safetensors` exportado, versión de modelo/config y timestamps; no se
   guarda el audio original más allá de la retención declarada.
3. **Retención y borrado:** plazos configurables por voz/consentimiento; al expirar
   o revocar se borra audio y estado, se invalida la LRU y se rechaza su uso. Se
   puede listar y borrar desde `/api/v1/voices` con auth `write`/`admin`.
4. **Minimización:** la clonación no está disponible en M1–M5; en M6 (si Q-007 lo
   aprueba) es opt-in, con aviso explícito y sin valores por defecto que envíen audio
   a terceros.
5. **Auditoría:** se registra el evento de consentimiento (sin audio ni texto) y se
   expone en métricas acotadas; los tests cubren rechazo sin consentimiento,
   expiración, revocación y borrado efectivo.
