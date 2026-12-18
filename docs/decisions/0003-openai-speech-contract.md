# ADR 0003 — Contrato estricto de `POST /v1/audio/speech`

- **Estado:** Aceptado (2026-12-18; ver ADR 0004)
- **Fecha:** 2026-12-18
- **Decisores:** propietario del proyecto (Javier) y Orchestrator (Neon); auditoría M0-T4/M0-T6 por Gemini 4 Carbon
- **Relacionado:** `docs/architecture.md` §9, `docs/open_questions.md` (Q-006),
  `docs/validation.md`, ADR 0004, [ADR 0005](0005-m1-approval-baseline-and-m2-authorization.md); patrón de `docs/adr/0005-openai-compatibility.md` de Voxmancer

## Contexto

Voxforge quiere ser usable desde clientes que hablan la API OpenAI de síntesis de voz
y desde LiteLLM. El motor real no soporta todo lo que la API pública de OpenAI
ofrece (por ejemplo `speed` distinto de 1, `instructions`, múltiples formatos de
salida, u otras opciones de modelo). Aceptar parámetros y ignorarlos en silencio
haría creer al cliente que se aplicaron. Voxmancer ya resolvió el mismo problema para
transcripción con HTTP 422 y pruebas de contrato; Voxforge adopta el mismo criterio.

## Decisión

1. **Ruta:** `POST /v1/audio/speech` (JSON). Respuesta de éxito: cuerpo de audio en
   streaming chunked con `Content-Type` `audio/wav` (por defecto) o `audio/pcm`.
2. **Tabla normativa por parámetro:**

| Parámetro | Valor | Comportamiento |
|---|---|---|
| `model` | requerido; alias/ID documentado del catálogo | Aceptado si existe; desconocido → `404 model_not_found` documentado (o 422 si el cliente usa alias no soportado, según se fije en OpenAPI; nunca se sustituye en silencio) |
| `input` | requerido, texto no vacío | Aceptado tras `text_norm`; vacío → 422 `invalid_input`; longitud > límite configurado → 413/422 documentado |
| `voice` | requerido; ID del catálogo permitido | Aceptado si existe y está habilitada; desconocida o no permitida → 422 `unsupported_voice` |
| `response_format` | `wav` (defecto) o `pcm` | Aceptado; `mp3`, `opus`, `aac`, `flac`, otros → **422** `unsupported_response_format` salvo codificador compatible configurado y documentado |
| `speed` | ausente o `1.0` | Aceptado (no-op documentado en advertencia si aplica); cualquier otro valor → **422** `unsupported_parameter` |
| `instructions` | vacío / ausente | Aceptado como no-op; no vacío → **422** `unsupported_parameter` |
| `stream_format` | ausente o `audio` | Aceptado; otro valor → **422** `unsupported_parameter` |
| Campos desconocidos | — | **422** `unsupported_parameter` con `param` identificado |
| `language` (extensión futura) | `es-ES` | Si se expone, solo `es-ES`; otro → **422** `unsupported_language` |

3. **Normalización de texto:** por defecto `input` pasa por `text_norm` antes de
   enviarse al motor; se documenta que `input` es texto de usuario y que el texto
   normalizado no se registra en logs. Extensión explícita futura
   `x_voxforge_normalize=false` para diagnóstico, documentada en OpenAPI (no forma
   parte del contrato OpenAI).
4. **Advertencias:** cuando se acepte un valor equivalente al default (p. ej.
   `speed=1.0` o `instructions=""`), la respuesta puede incluir cabeceras de
   advertencia o un campo en la API extendida; las advertencias **no** sustituyen a un
   422 cuando la petición pide algo que no se puede cumplir.
5. **Errores:** cuerpo JSON con forma OpenAI
   `{"error": {"message": "...", "type": "...", "param": "...", "code": "..."}}`.
   Códigos estables: `unsupported_parameter`, `unsupported_response_format`,
   `unsupported_voice`, `unsupported_language`, `invalid_input`, `engine_unavailable`,
   `engine_timeout`, `overloaded`, `internal_error`. Sin stack traces.
   Se usa **422** para parámetros no soportados (diferencia documentada respecto a
   OpenAI, que a menudo usa 400) y 503/504 para indisponibilidad/timeout del motor.
   Si el fallo o timeout ocurre a mitad de generación después de enviar `200 OK`
   chunked, ya no se puede devolver este cuerpo JSON: la API cierra abruptamente el
   stream chunked e incrementa la métrica de error Prometheus
   (`voxforge_engine_errors_total{code}`).
6. **Streaming, TTFA y cancelación:** la respuesta se envía conforme llegan chunks
   del worker; si el cliente desconecta, se cancela la generación. Cabeceras
   `X-Voxforge-Engine`, `X-Voxforge-Model`, `X-Voxforge-TTFA-Ms` (cuando esté
   disponible) sin datos personales. `ttfa_s` se mide al recibir el primer byte de
   muestra PCM (`byte > 44` en WAV —descontando la cabecera WAV de 44 B con
   placeholder `0xFFFFFFFF` que el worker emite antes de sintetizar— y `byte > 0` en
   `pcm`), y la API retiene el flush de cabeceras HTTP (incluida
   `X-Voxforge-TTFA-Ms`) hasta recibir del worker ese primer chunk PCM.
   El proxy streaming de la API aplica un timeout de escritura/drenaje hacia
   lectores lentos; al vencer, cierra la conexión upstream para disparar el
   `AtomicBool stop` del worker y evitar que `tx.blocking_send` (canal de 64 frames,
   ~5,12 s a 80 ms/frame) bloquee `app.generation: Mutex<()>`.
7. **LiteLLM y cliente oficial:** pruebas de contrato con el cliente oficial `openai`
   y un proxy LiteLLM local (`provider: openai`, `api_base` a Voxforge) contra un
   motor falso en loopback. Verificar que:
   - petición soportada devuelve audio válido;
   - cada fila de la tabla devuelve el código HTTP y `code` esperados;
   - LiteLLM no convierte un 422 en 200 ni reintenta de forma que oculte el error.
8. **API extendida separada:** `/api/v1/text/normalize`, `/api/v1/voices`,
   `/api/v1/status`, `/metrics` no forman parte del contrato OpenAI y se documentan
   aparte.

## Consecuencias

### Positivas

- Contrato verificable, sin capacidades simuladas.
- Compatibilidad real con clientes OpenAI/LiteLLM cuando piden solo lo soportado.
- Facilita pruebas deterministas sin modelos reales.

### Negativas

- Clientes que envíen `speed` distinto de 1 o formatos comprimidos recibirán 422 y
  deberán adaptarse o esperar hitos futuros.
- La desviación 422 frente a 400 debe documentarse en la guía de integración.
- Más tests de contrato y de OpenAPI.

### Neutras

- Los formatos comprimidos podrán añadirse con un codificador de licencia compatible
  y un ADR posterior.

## Alternativas consideradas

- **Ignorar parámetros no soportados en silencio:** rechazado; cambia la semántica y
  engaña al cliente.
- **Aceptar todo y simular `speed` troceando audio:** rechazado en v1 por riesgo de
  artefactos y sin validación; no se promete lo no medido.
- **Usar `ffmpeg` del host para transcodificar a MP3:** rechazado por defecto por la
  licencia GPL del build del host (ver `docs/security/licenses_and_privacy.md`).

## Verificación

- Tests de contrato por cada fila de la tabla (unidad + integración con motor falso).
- Test con cliente `openai` y con LiteLLM local.
- Test de streaming, TTFA al primer byte PCM (`byte > 44` en WAV / `byte > 0` en
  `pcm`), cancelación por desconexión, cliente lento (timeout de drenaje) y fallo
  intra-stream tras `200 OK` (cierre abrupto + métrica) con worker falso y con worker
  Rust real en M1.
- `openapi.json` documenta parámetros, códigos y esquema de error.
- `docs/architecture.md` y README reflejan las diferencias con OpenAI.

## Actualización tras cierre de M1 (ADR 0005, 2026-12-18)

M1 validó en código y tests de integración reales el contrato estricto HTTP 422, streaming con retención de cabeceras hasta el primer byte PCM (`byte > 44` en WAV / `byte > 0` en `pcm`), timeout de drenaje ante lector lento liberando el mutex del worker, cancelación (`0,032 s`), métricas Prometheus ante fallos tras `200 OK`, rechazo *fail-closed* de `serve` fuera de loopback sin autenticación y blindaje frente a SSRF por cabecera `Host` en IPv4 (`127.0.0.1`) e IPv6 (`[::1]`).

Con la apertura de **M2** ([ADR 0005](0005-m1-approval-baseline-and-m2-authorization.md)), el contrato `POST /v1/audio/speech` se consolida con: verificación real frente al SDK oficial de OpenAI y **LiteLLM** ejecutable en loopback, publicación de `openapi.json` y guía de integración que documente el subconjunto soportado, diferencias (p. ej. 422) y limitaciones sin declarar compatibilidad total falsa, integración con cola persistente SQLite/WAL, almacenamiento TTL y autenticación Argon2id con scopes.
