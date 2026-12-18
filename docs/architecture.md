# Arquitectura (propuesta M0)

Estado: **M0 — propuesta para auditoría y aprobación**. No hay código de producción
todavía. Las decisiones aquí descritas se formalizan en
[decisions/0001-initial-architecture-and-scope.md](decisions/0001-initial-architecture-and-scope.md),
[decisions/0002-primary-tts-candidate-and-runtimes.md](decisions/0002-primary-tts-candidate-and-runtimes.md)
y [decisions/0003-openai-speech-contract.md](decisions/0003-openai-speech-contract.md).

## 1. Conductores y restricciones

| Conductor | Evidencia M0 | Implicación arquitectónica |
|---|---|---|
| CPU de consumo AMD Ryzen 7 7730U (8C/16T), AVX2 sin AVX-512 | `docs/benchmarks/m0/host_fingerprint.json` | El motor debe usar AVX2 y cuantización CPU; no se asume AVX-512, GPU ni AMX |
| RAM ~11,1 GiB compartida con el sistema | `ram_total_bytes = 11885113344`, `MemAvailable ~4,9 GB` en la captura | Presupuesto explícito por worker, un pool pequeño (1–2) y descarga por inactividad; suelo de `MemAvailable` ≥ 1 GiB |
| Local-first y offline-first | `docs/project_status.md`, `docs/benchmarks/m0/m0_probe_report.md` §4.4 | Sin red en el camino crítico tras cachear modelos; la descarga es explícita; sin telemetría |
| Calidad en castellano de España | Decisión de producto; M0 evidencia fallos en `S_TECH` | Evaluación dual (retro-transcripción + escucha humana); `text_norm` obligatorio; `distinción` `/θ/` vs `/s/` verificada por humanos |
| Baja TTFA con streaming y cancelación | Sonda Rust/Python; `server.rs` `AtomicBool` | Motor fuera de proceso con HTTP streaming; cancelación al desconectarse el cliente; no fabricar chunks falsos |
| Consentimiento y trazabilidad en clonación | Requisito legal/ético; `docs/security/licenses_and_privacy.md` | Clonación desactivada por defecto hasta M6; consentimiento verificable, retención y borrado |
| Observabilidad honesta | Patrón Voxmancer; RAPL no legible sin sudo | Métricas Prometheus con `*_available 0`; métricas ausentes `null` + `reason`, nunca 0 |
| Interoperabilidad con clientes OpenAI y Voxmancer | ADR 0005 de Voxmancer; `docs/research/voxmancer_analysis.md` | Endpoint `POST /v1/audio/speech` estricto; Voxmancer se usa como herramienta auxiliar de evaluación, no como dependencia runtime |

## 2. Vista de contexto

```mermaid
flowchart LR
    U["Cliente local (curl, SDK OpenAI)"]
    L["LiteLLM (proxy de pruebas/opcional)"]
    subgraph HOST["Host local Linux (sin nube)"]
        API["Voxforge API (FastAPI)"]
        NORM["text_norm (normalizador español)"]
        SYN["synthesis (cola y orquestación)"]
        VOICES["voices (catálogo y consentimiento)"]
        OBS["observability (Prometheus)"]
        ENG["engines (adaptadores Synthesizer)"]
        RUST["Worker Rust pocket-tts (Q8_0)"]
        PY["Worker Python pocket-tts (FP32)"]
        STORE["storage (SQLite + ficheros locales)"]
    end
    U --> API
    L --> API
    API --> NORM
    API --> SYN
    API --> VOICES
    API --> OBS
    SYN --> ENG
    ENG -->|"HTTP loopback /tts"| RUST
    ENG -.->|"solo referencia/export"| PY
    VOICES --> STORE
    API --> STORE
```

Todos los motores de inferencia son procesos **fuera** del proceso de la API. La API
nunca importa `torch`, `transformers`, `onnxruntime`, `torchao` ni `pocket_tts`.

## 3. Monolito modular Python 3.12

```mermaid
flowchart TB
    subgraph MONO["Monolito modular Python 3.12"]
        API["api: routers, schemas, auth, SSE/streaming"]
        SYN["synthesis: casos de uso y admisión"]
        TN["text_norm: normalización de texto español"]
        VO["voices: catálogo, consentimiento, estado KV"]
        EN["engines: Synthesizer, adaptadores, registro"]
        JOBS["jobs: cola persistente, estados, cancelación"]
        ST["storage: SQLite/WAL, artefactos, retención"]
        OBS["observability: métricas, logs, health"]
    end
    API --> SYN
    SYN --> TN
    SYN --> JOBS
    SYN --> VO
    JOBS --> EN
    JOBS --> ST
    API --> ST
    VO --> ST
    API --> OBS
    JOBS --> OBS
    EN --> OBS
```

| Módulo | Responsabilidad | No debe hacer |
|---|---|---|
| `api` | Validación de peticiones, auth por API key, serialización, `/v1/audio/speech`, `/api/v1/*`, `/metrics`, OpenAPI | Inferencia, `ffmpeg`, SQL directo, lógica de negocio |
| `synthesis` | Caso de uso de síntesis, preflight de texto/idioma/voz, admisión, presupuesto de concurrencia, streaming hacia el cliente | Conocer el binario concreto del motor |
| `text_norm` | Normalización de texto español (números, decimales, fechas, horas, moneda, siglas, glosario IT, *code-switching*, puntuación `¿¡`) con trazabilidad y sin perder prosodia | Llamar al motor o tocar red |
| `voices` | Catálogo de voces permitidas, metadatos de licencia, consentimiento, export/recarga de estado `.safetensors`, LRU e invalidación | Servir voces `CC-BY-NC` o sin consentimiento |
| `engines` | Protocolo `Synthesizer`, registro, adaptadores HTTP/CLI, capacidades declaradas, mapeo de errores | Decidir reglas de negocio de jobs; contener `if engine == ...` fuera del adaptador |
| `jobs` | Máquina de estados, cola persistente, cancelación, timeouts, reintentos acotados, presupuesto de workers | Conocer detalles del motor fuera del adaptador |
| `storage` | Repositorios SQLite, artefactos de audio temporales, TTL/retención, borrado seguro | Reglas de negocio |
| `observability` | Métricas Prometheus, logs estructurados sin datos de usuario, `/health`, `/ready` | Etiquetar con textos, rutas o IDs personales |

Regla de dependencias: `api → synthesis → text_norm/voices/jobs → engines/storage`;
`engines` no importa `jobs` ni `api`; `observability` es transversal.

### 3.1. Estructura propuesta para M1/M2

```text
src/voxforge/
  api/            # routers, schemas, auth, streaming
  synthesis/      # servicio de síntesis, admisión, presupuesto
  text_norm/      # reglas es-ES, glosario IT, code-switching
  voices/         # catálogo, consentimiento, estado KV
  engines/        # base.py, registry.py, rust_pocket.py, python_ref.py
  jobs/           # cola SQLite, worker, cancelación
  storage/        # db, repositorios, artefactos, retención
  observability/  # métricas, logging, health
  config.py
tests/
  unit/ contract/ integration/ fixtures/
tools/
  bench/          # arnés de validation.md
  reference/      # scripts Python solo referencia/export
docs/
```

En M1 solo se implementa el mínimo para validar el prototipo CPU (ver
[milestones/m1-cpu-prototype-plan.md](milestones/m1-cpu-prototype-plan.md)); el
monolito completo con cola y almacenamiento pertenece a M2.

## 4. Motores fuera de proceso

### 4.1. Candidato principal M1: Rust `pocket-tts serve --quantize`

- Binario oficial de `kyutai-labs/pocket-tts` (release v4.0.1; el asset descargado se
  identifica como `pocket-tts 3.3.0` y se fija por SHA-256).
- Se arranca como proceso hijo en `127.0.0.1` con puerto dinámico, entorno reducido y
  dependencia de vida del proceso padre (`PR_SET_PDEATHSIG` en Linux, patrón de
  Voxmancer ADR 0028).
- Se invoca con `--quantize` (Q8_0, `xn::quantized::Q80F32`) y configuración del
  fine-tune castilian 24L (`hf://inferencekey/pocket-tts-spanish-24l-castilian/config.yaml`)
  o del perfil `eco` 6L (`--language spanish --quantize`).
- Endpoints usados: `GET /health`, `POST /tts` (multipart/urlencoded `text`,
  `voice_url`/`voice_wav`) con respuesta WAV en streaming. La API añade su propio
  contrato OpenAI y validación encima; no expone el `/tts` del worker directamente.
- Cancelación: si el cliente HTTP de Voxforge cierra la conexión, se cierra la
  conexión al worker y `server.rs` activa el `AtomicBool` de parada; adicionalmente
  Voxforge puede terminar el proceso worker si excede timeout. Debe medirse el tiempo
  real de parada en M1.
- Workers residentes bajo demanda con `idle_timeout` (300 s por defecto, configurable)
  y descarga ordenada al apagar; una generación simultánea por worker
  (`App.generation: Mutex<()>` en el servidor Rust).

### 4.2. Python `pocket-tts` FP32: solo referencia/exportación/diagnóstico

- Entorno aislado con Python 3.12 y `tokenizers<1` (probado con `0.23.3`;
  `1.0.0` rompe `pocket-tts 4.0.1`).
- Uso: `export-voice` de estados de voz, comparaciones de calidad FP32, diagnóstico de
  tokenizer, generación de referencias de evaluación. No es el motor de producción
  por su rendimiento (RTFx 0,87–0,90 en 24L castilian en este host) y por arrastrar
  PyTorch.
- `torchao` INT8 en Python no se usa por defecto: medido ~3× más lento que FP32 en
  este CPU sin Triton.

### 4.3. Alternativas y cuándo se evalúan

- GGUF de `ServeurpersoCom/pockettts.cpp` + `Serveurperso/pocket-tts-GGUF`: existe
  para `spanish_24l` oficial, no para castilian; pista de M3.
- ONNX/Sherpa-ONNX: motor agnóstico de capas pero sin paquete castilian y con
  trabajo pendiente de BOS/tokenizer; no bloquea M1.
- Piper/Kokoro/Qwen3-TTS/Supertonic/Chatterbox: evaluación comparativa en M3/M8 según
  [research/tts_candidates.md](research/tts_candidates.md); nada de esto entra en M1.

## 5. Protocolo `Synthesizer` y capacidades declaradas

```python
class Synthesizer(Protocol):
    id: str                       # "rust-pocket-castilian24-q8", "rust-pocket-es6-q8"
    capabilities: Capabilities

    async def health(self) -> EngineHealth: ...
    async def synthesize_stream(
        self,
        req: SynthesisRequest,
        ctx: SynthContext,
    ) -> AsyncIterator[AudioChunk]: ...
    async def cancel(self, request_id: str) -> None: ...
```

Capacidades obligatorias (declaradas en configuración versionada y validadas en
`/ready`, nunca inferidas por introspección):

| Campo | Ejemplo | Uso |
|---|---|---|
| `supports_streaming` | `true` | Honestidad del contrato y del endpoint |
| `supports_voice_cloning` | `false` (catálogo) / `true` (referencia) | Validar voces solicitadas |
| `supports_quantization` | `true` (Q8_0) | Separar variantes de calidad/rendimiento |
| `sample_rate` | `24000` | Validar y describir la salida |
| `max_concurrency_per_worker` | `1` | Admisión y presupuesto de RAM |
| `supports_cancel` | `true` | Aceptar cancelación por desconexión o `cancel()` |
| `supported_languages` | `["es-ES"]` | Rechazar otros idiomas con 422 |
| `models` | `["castilian-24l-q8", "es-6l-q8"]` | Validar `model` del contrato |
| `device` | `"cpu"` | Métricas y perfil |

No se permite `if engine == "rust"` fuera de `engines/`. Los errores del motor se
mapean a códigos estables (`engine_unavailable` 503, `engine_timeout` 504,
`unsupported_parameter` 422, `cancelled` 409/499 lógico, `internal_error` 500).

## 6. Concurrencia, memoria y perfiles en host de ~11 GiB

Presupuesto medido en M0 (sonda desechable, `docs/benchmarks/m0/`):

| Perfil | Motor | Modelo | Quant | RSS pico por worker | `max_concurrency`/worker | Workers candidatos |
|---|---|---|---:|---:|---:|---:|
| `castilian24-q8` | Rust | Castilian 24L | Q8_0 | ~1,75 GB (`1752.57 MB`) | 1 | 1 (defecto seguro) o 2 con margen (~3,5 GB + API + SO) |
| `castilian24-fp32` | Rust | Castilian 24L | FP32 | ~2,58 GB (`2583.43 MB`) | 1 | Solo diagnóstico, no recomendado |
| `eco-6l-q8` | Rust | `spanish` 6L | Q8_0 | ~441 MB (`441.33 MB`) | 1 | 1–2 en máquinas pequeñas; RTFx interno 6,5–7,1 |
| `python-ref` | Python | Castilian 24L | FP32 | ~2,93 GB (`2934.63 MB`) | 1 | Solo referencia/exportación |

Reglas:

- El proceso de la API debe permanecer ligero (objetivo < 200 MB RSS) y nunca cargar
  pesos en su proceso.
- Suelo operativo: si `MemAvailable` cae por debajo de 1 GiB, no se admiten nuevos
  trabajos; se registra el motivo y se responde `503 engine_unavailable`/`overloaded`.
- Hilos: el servidor Rust no expone un flag de hilos de `torch`; el número real de
  hilos del worker se mide en M1 (`/proc/<pid>/task`), no se asume.
- La cola serializa por plaza de worker (`max_concurrency_per_worker=1` en el
  servidor Rust por el `Mutex` de generación). Dos peticiones simultáneas requieren
  dos plazas/workers o esperan en cola; medir en M1/M4.
- Cancelación: al desconectarse el cliente se propaga el cierre al worker; el
  `AtomicBool` de `server.rs` corta la generación. Si el worker no responde en el
  timeout de cancelación, se mata y se sustituye por una copia nueva (patrón
  Voxmancer ADR 0028).
- Los perfiles son configuración explícita, no autoajuste oculto (inspirado en
  `docs/profiles.md` y ADR 0013 de Voxmancer).

## 7. Normalización de Texto Español (`text_norm`)

Módulo crítico de primera clase, **no opcional**. Justificación empírica M0-T1: en la
retro-transcripción auxiliar con Voxmancer/CrispASR+Cohere Nano, `S_CAST` (frase
cotidiana con puntuación correcta) dio WER `0.00` en las 6 variantes medidas, mientras
`S_TECH` (con `422`, `0,35`, `HTTP`, `RTF`, `CPU`, `JSON`, `Ryzen 7 7730U`, `Docker`)
dio WER `0.60–0.85` y CER `0.6667–0.7733` en 8 variantes. La causa exacta no está
aislada sin escucha humana, pero el texto crudo no basta para un TTS técnico fiable.

Alcance de `text_norm`:

1. **Números y decimales:** `422` → «cuatrocientos veintidós»; `0,35` → «cero coma
   treinta y cinco» (coma decimal española); separadores de miles; ordinales.
2. **Fechas y horas:** `18/12/2026` → «dieciocho de diciembre de dos mil
   veintiséis»; `14:30` → «las dos y media» o «catorce treinta» según contexto;
   mañana/tarde/noche configurables; siglos y años.
3. **Moneda y unidades:** `12,50 €` → «doce euros con cincuenta céntimos»;
   `€/$/%`, unidades SI y magnitud (`MB`, `GB`, `ms`, `Hz`, `°C`).
4. **Siglas y acrónimos:** `HTTP`, `RTF`, `CPU`, `JSON`, `API`, `GPU`, `RAM`, `URL`,
   `SSD`, `LLM`, `TTS`, `ASR`, `FFmpeg`, `Docker`, `Ryzen`, `Linux`, `JSON`, `YAML`.
   Estrategia: deletreo en español cuando corresponda (`HTTP` → «hache te te pe» o
   «erre te efe» según acordado), pronunciación lexicalizada documentada, o expansión
   a forma hablada; tabla revisable y testeada, con opción `acronym_mode`.
5. **Glosario IT y *code-switching* es/en:** préstamos integrados (`docker`,
   `modelo`, `token`, `streaming`, `benchmark`) con pronunciación española o inglesa
   configurable por término; se preserva el término en la salida de depuración pero se
   envía transliterado/expandido al motor según el glosario. `Ryzen 7 7730U` se
   resuelve como «Raizen siete, setenta y siete treinta uve» o forma acordada; no se
   inventan pronunciaciones sin validación humana.
6. **Puntuación española `¿¡` y prosodia:** signos de apertura y cierre, comas,
   puntos, comillas, pausas y énfasis; el normalizador no elimina la puntuación que
   guía la prosodia del modelo (en castilian config `replace_characters` del repo
   elimina `¿¡`/comillas para el motor; Voxforge debe estudiar si eso degrada
   entonación y documentarlo en M1/M2).
7. **Trazabilidad:** salida con texto original, texto normalizado, reglas aplicadas,
   diccionario/glosario y versión; opción `normalize=false` para diagnóstico; tests
   unitarios con golden files; nunca `eval` ni red.

API lógica: `normalize(text, lang="es-ES", mode="default", glossary=...) -> NormResult`
con `text_normalized`, `applied_rules`, `warnings` y `normalizer_version`. En M1 se
prototipa un subconjunto (números, decimales, horas, siglas principales, glosario IT
mínimo) y se mide la mejora con la evaluación dual; M2 lo endurece.

## 8. Catálogo de voces, KV-cache y clonación consentida

### 8.1. Catálogo inicial (propuesto en Q-007)

- Voz por defecto: **`lola`**. Origen del audio: `common_voice_es_19762977-enhanced-v2.mp3`
  (Common Voice, **CC0**). Embeddings precomputados en
  `kyutai/pocket-tts-without-voice-cloning`:
  `languages/spanish/embeddings/lola.safetensors` (5.457.720 B) y
  `languages/spanish_24l/embeddings/lola.safetensors` (21.831.000 B), bajo la
  licencia del repo `cc-by-4.0` + *Prohibited use*.
- Voces adicionales solo si su licencia lo permite y están registradas con
  procedencia: `voice-donations/` (CC0), `voice-zero/` (CC0), `alba-mackenna/`
  (CC-BY-4.0), `vctk/` (CC-BY-4.0), `cml-tts/fr/` (CC-BY-4.0, francés).
- **Excluidas** de catálogo, tests y evaluación: `expresso/`, `ears/`
  (CC-BY-NC-4.0), `unmute-prod-website/` en bloque (mixto; incluye
  `ex04_narration_longform_00001.wav` CC-BY-NC-4.0; requiere filtrado fichero a
  fichero) y cualquier voz sin licencia compatible o sin consentimiento.
- Piper `es_ES` no entra en el catálogo M1; si se evaluara: `davefx` (CC0),
  `mls_10246` (CC-BY-4.0), `carlfm` (dominio público), `sharvard` (CC-BY-3.0).

### 8.2. Estado KV-cache de voz (`.safetensors`)

- `export-voice` produce un fichero de `24.976.728` B (~24,98 MB) por voz; la recarga
  medida fue de `1,3 ms` (`0.0013 s`) con claves/formas iguales y
  `max_abs_diff = 0.0`.
- Clave de caché: `voice_id + model_id + model_weights_sha256 + config_sha256 +
  engine_version + voice_format_version`. Si cambia cualquiera de ellos, el estado se
  invalida y se regenera; nunca se reutiliza un estado con hash incompatible.
- LRU acotada en RAM y en disco, con presupuesto de bytes configurable; por defecto
  una o dos voces activas en el worker Rust (`VOICE_CACHE_SIZE = 2` en `server.rs`)
  más los estados exportados en `storage`.
- Los `.safetensors` de voz no se commitean (`.gitignore`); son cachés derivadas.
- Borrado por expiración/retención o revocación de consentimiento: se elimina el
  estado en disco, la entrada de catálogo y se invalida la LRU; se registra evento sin
  datos personales.

### 8.3. Consentimiento y trazabilidad de clonación

- Desactivada por defecto en M1–M5; flujo opt-in en M6 (Q-007). En modo catálogo solo
  se ofrecen voces preexistentes permitidas.
- Para crear una voz clonada: audio de referencia con consentimiento explícito
  firmado/registrado (identidad de la persona, relación, fecha, finalidad, alcance,
  caducidad, derecho de retirada), hash SHA-256 del audio y del estado exportado,
  `consent_id` y estado (`active`/`revoked`/`expired`).
- Sin consentimiento válido no se exporta ni se sirve la voz. La retirada revoca y
  borra; los logs no contienen audio ni texto del consentimiento.
- El operador debe poder listar y borrar sus voces (`/api/v1/voices`), con auth
  `write`/`admin`.

## 9. Contrato OpenAI `POST /v1/audio/speech`

Contrato estricto y honesto (ADR 0003 de Voxforge, patrón ADR 0005 de Voxmancer):

- `model` requerido; alias o ID documentado del catálogo (`castilian-24l-q8`,
  `es-6l-q8`, etc.); desconocido → error documentado.
- `input` requerido, texto no vacío, límite de longitud configurable (p. ej. por
  defecto 4096 caracteres, ampliable por chunks); longitud excedida → 422/413 según
  decisión documentada.
- `voice` requerido; debe existir en el catálogo permitido; voz no permitida → 422
  `unsupported_voice` / `voice_not_available`.
- `response_format`: v1 admite `wav` (PCM s16le 24 kHz mono en contenedor WAV) y
  `pcm`; `mp3`, `opus`, `aac`, `flac` devuelven **422** `unsupported_response_format`
  salvo que en el futuro se configure un codificador con licencia compatible (no se
  usa el `ffmpeg` GPL del host por defecto).
- `speed`: solo `1.0` (o ausente); otro valor → **422** `unsupported_parameter` hasta
  que exista control de velocidad validado.
- `instructions`, `stream_format`, campos desconocidos → **422**
  `unsupported_parameter` (no se ignoran en silencio).
- Salida: `audio/wav` (o `audio/pcm`) en streaming chunked; cabeceras de
  trazabilidad (p. ej. `X-Voxforge-Engine`, `X-Voxforge-Model`, `X-Voxforge-TTFA-Ms`
  si está disponible y sin datos sensibles).
- Errores con cuerpo `{"error": {"message", "type", "param", "code"}}`; código HTTP
  422 para parámetros no soportados, 400 para petición mal formada, 413/422 límites,
  503 motor no disponible, 504 timeout, 500 interno. Nunca stack traces.
- Integración LiteLLM: provider `openai` con `api_base` apuntando a Voxforge;
  tests de contrato con cliente oficial `openai` y proxy LiteLLM local contra un
  motor falso (sin modelos reales), verificando que los 422 no se convierten en 200.
- API extendida propia (`/api/v1/text/normalize`, `/api/v1/voices`, `/api/v1/status`)
  separada del contrato OpenAI.

## 10. Observabilidad y seguridad

- `/health` público (liveness), `/ready` con estado de worker/modelo/voces y motivo de
  no disponibilidad; `/metrics` Prometheus (con scope `read` si auth está activa).
- Métricas propuestas: `voxforge_requests_total{route,status}`, `voxforge_ttfa_seconds`,
  `voxforge_gen_seconds`, `voxforge_audio_seconds_total`, `voxforge_rtf`,
  `voxforge_rtfx`, `voxforge_queue_depth`, `voxforge_worker_rss_bytes`,
  `voxforge_api_rss_bytes`, `voxforge_cancellations_total{reason}`,
  `voxforge_engine_errors_total{code}`, `voxforge_metric_available{metric}`
  (`0` cuando no hay dato). Sin etiquetas con texto de usuario, rutas ni secretos.
- Auth por API key Argon2id con scopes `read`/`write`/`admin` fuera del event loop;
  loopback sin auth permitido; fuera de loopback fail-closed (no arranca sin auth).
- Retención de artefactos de audio temporal con TTL y borrado; no se registra el
  texto de usuario ni el audio en logs.
- Licencias, modelo de amenazas y controles: ver
  [security/licenses_and_privacy.md](security/licenses_and_privacy.md).

## 11. Relación con Voxmancer

Se reutilizan los patrones descritos en
[research/voxmancer_analysis.md](research/voxmancer_analysis.md): monolito modular,
motores fuera de proceso, `Transcriber` → `Synthesizer`, contrato OpenAI estricto,
protocolo de benchmark, perfiles CPU, auth Argon2id, observabilidad y documentación
viva. No se copian diarización, VAD/live WebSocket, búsqueda FTS5, exports SRT/VTT,
demuxing de vídeo ni análisis LLM. Se añaden streaming de audio de salida,
`text_norm`, catálogo/estado KV de voces con consentimiento y evaluación dual.
