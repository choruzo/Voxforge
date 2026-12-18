# ADR 0001 — Arquitectura inicial y alcance del MVP

- **Estado:** Aceptado (2026-12-18; ver ADR 0004)
- **Fecha:** 2026-12-18
- **Decisores:** propietario del proyecto (Javier) y Orchestrator (Neon); auditoría M0-T4/M0-T6 por Gemini 4 Carbon
- **Relacionado:** `docs/architecture.md`, `docs/roadmap.md`, `docs/open_questions.md`
  (Q-001, Q-005, Q-007), ADR 0002, ADR 0003, ADR 0004

## Contexto

Voxforge nace como proyecto hermano de Voxmancer para síntesis de voz local en
castellano de España sobre CPU de consumo (host de referencia: AMD Ryzen 7 7730U,
8C/16T, ~11,1 GiB RAM, AVX2 sin AVX-512, Ubuntu 26.04.1). M0 debe fijar la forma del
MVP antes de escribir código. La evidencia M0-T1 muestra que:

- El motor Rust oficial de Pocket TTS con Q8_0 y el fine-tune castilian 24L es la
  ruta viable en CPU (RTFx interno 2,69–2,92; RSS pico ~1,75 GB); Python FP32 queda
  por debajo de tiempo real.
- La frase técnica `S_TECH` sufrió WER 0,60–0,85 frente a 0,00 de `S_CAST`, lo que
  exige normalización de texto español como pieza estructural.
- La clonación usa estados `.safetensors` (~24,98 MB) con recarga en 1,3 ms y
  plantea requisitos de consentimiento y licencias.

## Decisión

1. **Forma:** monolito modular en Python 3.12 con módulos `api`, `synthesis`,
   `text_norm`, `voices`, `engines`, `jobs`, `storage`, `observability`.
   Sin microservicios ni cola distribuida en el MVP.
2. **Motores fuera de proceso:** la API nunca importa `torch`, `transformers`,
   `onnxruntime`, `torchao` ni `pocket_tts`. Los motores se consumen por HTTP en
   loopback o CLI en proceso separado. La inferencia primaria M1 es el binario Rust
   `pocket-tts serve --quantize` (ver ADR 0002).
3. **Interfaz adaptadora:** protocolo `Synthesizer` con capacidades declaradas y
   validadas en `/ready`; prohibido `if engine == ...` fuera de `engines/`.
4. **`text_norm` español es módulo de primera clase desacoplado del motor desde M1/M2**
   (Q-005): normaliza números, decimales, fechas, unidades, direcciones IP,
   versiones de software, siglas, acrónimos, glosario IT, textos bilingües es/en,
   puntuación española `¿¡` y **diccionarios de pronunciación configurables**,
   permitiendo evaluación y evolución independientes del motor de inferencia.
5. **Alcance del MVP (M1–M2):** síntesis de texto a WAV/PCM 24 kHz mono en CPU,
   streaming de chunks, cancelación por desconexión, voz del catálogo permitido
   (`alba-mackenna/casual.wav` CC-BY-4.0 o clip público CC0 de Common Voice
   `common_voice_es_19762977` si está disponible, con estado `.safetensors`
   específico para Castilian 24L; ver nota de voz), normalización de texto,
   `POST /v1/audio/speech` estricto, CLI mínima, servicio local con `/health`,
   `/ready`, `/metrics`, auth por API key, cola persistente en SQLite/WAL y retención
   de temporales.
6. **Fuera del MVP inicial:** clonación de voz (hasta M6 con consentimiento, Q-007),
   UI web (M5), GGUF/ONNX castilian (exploración M3), GPU (no requerida), diarización,
   VAD de micrófono, transcripción de ficheros, búsqueda, subtítulos, análisis LLM,
   Docker/release (M7).
7. **Idiomas:** documentación interna (`docs/`, `AGENTS.md`) en español; README
   público, código, identificadores, logs y mensajes de API en inglés (aprobado en
   Q-002 / ADR 0004).
8. **Licencia de código:** **Apache-2.0** para el código propio de Voxforge (`LICENSE`);
   separación estricta de pesos, voces y artefactos derivados, sin redistribución, y
   revisión legal obligatoria antes de distribución pública o explotación comercial
   (aprobado en Q-001 / ADR 0004).
9. **Gestión de voz en M1 (corrección F-01):** con el fine-tune Castilian 24L
   cargado vía `--config` (`Origin::Custom`), el worker Rust rechaza nombres
   predefinidos como `lola` (`model.rs:242`, `defaults.rs:173`) y el MP3 de `lola`
   apunta al repo gated `kyutai/pocket-tts` (401 sin token). Por tanto, el estado
   `.safetensors` de la voz seleccionada debe exportarse **específicamente** con
   `pocket-tts export-voice --config <castilian>` (nunca reutilizando el embedding
   precomputado del modelo base `spanish_24l`, cuyo hash de pesos es incompatible).
   En M1 ese `.safetensors` local se inyecta mediante
   `--default-voice /ruta/local.safetensors` al arrancar `serve`; para selección
   multi-voz en tiempo de ejecución la API sirve los `.safetensors` locales por un
   endpoint interno `http://127.0.0.1:...` pasado en `voice_url` (aprovechando
   `voice_cache` y evitando re-codificar el encoder Mimi con `voice_wav` en cada
   petición).

## Consecuencias

### Positivas

- Un stack pequeño, auditable y reproducible en el host objetivo.
- Aislamiento de fallos y dependencias: un OOM o crash del worker no tumba la API.
- `text_norm` y la evaluación dual atacan el fallo empírico dominante en español
  técnico antes de escalar funcionalidades.
- Reutiliza patrones ya probados y documentados de Voxmancer sin arrastrar su
  complejidad STT.

### Negativas / costes

- Hay que gestionar ciclo de vida de workers (arranque, puerto, `idle_timeout`,
  cancelación, sustitución ante cuelgue).
- La cola y la persistencia añaden código antes que una simple CLI.
- Sin GPU, la calidad/latencia futuras dependen de optimizaciones CPU/GGUF.
- Las licencias de pesos y voces requieren revisión legal y filtrado de catálogo.

### Neutras

- El frontend y el empaquetado pueden llegar sin cambiar el contrato interno.
- El motor subyacente es intercambiable si respeta `Synthesizer`.

## Alternativas consideradas

| Alternativa | Motivo de descarte provisional |
|---|---|
| Todo en un único proceso Python que importe `pocket_tts`/`torch` | Acopla dependencias, eleva RSS de la API, riesgo de crash/OOM global; Python FP32 es más lento que tiempo real en 24L |
| Microservicios desde el día 1 | Complejidad operativa sin necesidad en un solo host |
| Empezar por UI web | Sin API/motor validados se construye dos veces |
| Dejar `text_norm` para después | La evidencia M0 muestra degradación severa en texto técnico; sería deuda estructural |
| Adoptar GGUF/ONNX en M1 | No existe artefacto castilian y requiere conversión/parches no validados (M3) |
| Clonación de voz por defecto | Riesgo legal/ético; exigir consentimiento/trazabilidad y activar por defecto solo tras M6 |

## Verificación

- `docs/architecture.md` describe módulos, fronteras y protocolo `Synthesizer`.
- Ningún módulo de `src/voxforge` importa motores (test de imports en M1).
- `docs/roadmap.md` y `docs/milestones/m1-cpu-prototype-plan.md` no incluyen
  capacidades fuera del alcance marcadas como MVP.
- M0 no se cierra hasta auditoría M0-T4, re-verificación M0-T6 y aprobación registrada.
