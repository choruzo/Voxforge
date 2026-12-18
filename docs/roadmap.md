# Roadmap M0–M10

Estado: **M0 cerrado (`ADR 0004`) y M1 cerrado y aprobado (`ADR 0005`, 2026-12-18);
M2 autorizado y en curso en `m2/text-norm-and-api`.** Los hitos se cierran con
evidencias, no con fechas. Un hito no se abre hasta que el anterior está auditado y
aprobado. Cada hito incluye las 10 secciones obligatorias de la Constitución §7:
Objetivo, Alcance, Exclusiones, Dependencias, Entregables, Criterios de aceptación
verificables, Plan de pruebas, Riesgos, Evidencias requeridas y Condiciones de cierre.

| Hito | Tema | Estado / Salida principal |
|---|---|---|
| **M0** | Investigación, viabilidad, arquitectura y planificación | **Cerrado y aprobado (`ADR 0004`)**: documentación viva, sondas exploratorias, ADRs, Q-001..Q-008 |
| **M1** | Prototipo CPU de síntesis castellana | **Cerrado y aprobado (`ADR 0005`)**: Rust Q8_0 vs FP32, línea base `M1-E01`, `M1-T5 PASS` (GLM 5.3 Flash), PO `M1-AC-10`/`AC-11` |
| **M2** | `text_norm` v1, backend modular y contrato OpenAI/LiteLLM | **En curso (`m2/text-norm-and-api`)**: `text_norm` v1 (16 categorías), corpus dev/eval 10 dominios, `/v1/audio/speech` + SDK/LiteLLM, `jobs`/`storage`/`auth` |
| M3 | Cuantización alternativa (GGUF/ONNX) y optimización de memoria (`≤ 600 MB` eco) | GGUF precuantizados, cuantización offline, `mmap`, Q4/Q5/Q6/Q8, precisiones mixtas, reducción copias/RAM frente a `M1-E01` |
| M4 | Observabilidad, rendimiento y perfiles CPU | `/metrics`, dashboard, perfiles, concurrencia, soak, energía `null` |
| M5 | Interfaz web local y reproducción streaming | UI local de texto/voz/streaming con cancelación y accesibilidad |
| M6 | Catálogo ampliado y clonación consentida opt-in | Consentimiento, trazabilidad, retención y borrado de voces |
| M7 | Distribución y empaquetado | Docker/nativo, CI, cumplimiento de licencias, release candidate |
| M8 | Evaluación amplia de calidad y regresión | Corpus es-ES, escucha humana, MOS/ABX, distinción `/θ/` vs `/s/` |
| M9 | Interoperabilidad y ecosistema | LiteLLM/SDK OpenAI, integración con Voxmancer, API de lotes/extensiones |
| M10 | Estabilización 1.0 y mantenimiento | Candidato 1.0, auditoría de seguridad, documentación congelada |

---

## M0 — Investigación, viabilidad, arquitectura y planificación (CERRADO)

> **Estado: Cerrado y aprobado (2026-12-18; ver [ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md)).**
> Resultados M0 etiquetados como exploratorios (no benchmarks definitivos).

### 1. Objetivo
Reducir la incertidumbre técnica, legal y de producto antes de escribir código:
demostrar viabilidad en CPU del host objetivo, auditar Voxmancer, fijar arquitectura,
licencias, protocolo de validación, roadmap y preguntas abiertas.

### 2. Alcance
Sondas desechables Python/Rust/Voxmancer, análisis de runtimes y cuantización,
análisis de Voxmancer, matrices de licencias/voces, arquitectura propuesta, ADRs
0001–0003, protocolo de validación, roadmap M0–M10, hitos M0/M1, Q-001..Q-008,
evidencias sanitizadas y documentación viva.

### 3. Exclusiones
Código de producción en `src/`, prototipo funcional, UI, Docker, releases,
entrenamiento/fine-tuning, descarga de datasets masivos, binarios en Git,
modificación de Voxmancer, `git push`/merge/`main`, `sudo`.

### 4. Dependencias
`/tmp/voxforge-m0-probe/evidence/` (sondas M0-T1), auditoría M0-T2 de Gemini 4
Hydrogen, `/home/ai/Documentos/Voxmancer` (solo lectura), evidencia disponible en el
host (Ryzen 7 7730U, ~11 GiB, AVX2, sin token HF), revisión M0-T4 de Gemini 4
Carbon y aprobación del Orchestrator Neon.

### 5. Entregables
`.gitignore`, `.opencode/opencode.jsonc`, `AGENTS.md`, `README.md`,
`docs/project_status.md`, `docs/architecture.md`, `docs/research/*.md`,
`docs/security/licenses_and_privacy.md`, `docs/validation.md`,
`docs/decisions/0001..0003`, `docs/open_questions.md`, `docs/roadmap.md`,
`docs/milestones/m0-research-and-architecture.md`,
`docs/milestones/m1-cpu-prototype-plan.md`,
`docs/benchmarks/m0/{host_fingerprint,probe_results,runtime_compat,voxmancer_probe}.json`,
`docs/benchmarks/m0/m0_probe_report.md`, `docs/reviews/`.

### 6. Criterios de aceptación verificables
- M0-AC-01: toda capacidad está etiquetada (`confirmado`/`experimental`/`pendiente`/
  `no soportado`) con fuente primaria.
- M0-AC-02: `probe_results.json` Rust coincide 1:1 con todos los stderr (multi-chunk
  y campos corregidos) y con el informe.
- M0-AC-03: JSON/JSONC válidos; enlaces relativos válidos; sin binarios/secretos en
  Git.
- M0-AC-04: Q-001..Q-008 documentadas con contexto, opciones, consecuencias, qué
  bloquea y recomendación.
- M0-AC-05: roadmap M0–M10 con las 10 secciones obligatorias en cada hito.
- M0-AC-06: M1 tiene AC ejecutables alineados con Rust `--quantize`, `text_norm`,
  CLI/servicio mínimo, benchmark y retro-transcripción Voxmancer.
- M0-AC-07: auditoría independiente M0-T4 documentada en `docs/reviews/m0-audit.md`
  y aprobación de Neon.

### 7. Plan de pruebas
Reproducir el re-parseo Rust; validar JSON/JSONC; comprobar enlaces Markdown;
`git ls-files` sin binarios/secretos; verificar 10 secciones por hito; revisión
cruzada de cifras contra stderr; auditoría independiente M0-T4 sobre todos los
documentos.

### 8. Riesgos
Evidencia M0 con `n=1` y dos frases; causa de `S_TECH` no aislada entre TTS y ASR;
licencia de pesos `CC-BY-4.0 + Prohibited use` (Q-001); Rust no probado por HTTP ni
offline; RAPL no disponible sin sudo; riesgo de sobrerrepresentar sondas como
benchmarks.

### 9. Evidencias requeridas
JSONs M0 copiados y sanitizados, `m0_probe_report.md`, comandos ejecutados, hashes de
pesos/binario, resultado de validaciones automáticas, `docs/reviews/m0-audit.md` y
registro de aprobación en `docs/project_status.md`.

### 10. Condiciones de cierre
M0-T4 y re-verificación M0-T6 sin bloqueos críticos, Q-001..Q-008 resueltas o
explícitamente diferidas con decisión del propietario (al menos Q-001..Q-005),
aprobación escrita de Neon y estado actualizado. **M0 no se declara cerrado por el
implementador.**

---

## M1 — Prototipo CPU de síntesis castellana (CERRADO)

> **Estado: Cerrado y aprobado (2026-12-18; ver [ADR 0005](decisions/0005-m1-approval-baseline-and-m2-authorization.md) e [informe de cierre M1](milestones/m1-closure-report.md)).**
> Re-verificación independiente `M1-T5` (GLM 5.3 Flash): **`PASS`**; `M1-AC-10` cerrado por aprobación cualitativa del Product Owner (sin puntuaciones inventadas); `M1-AC-11` cerrado con resolución B+C (`VmHWM` arranque `≤ 700 MB`, RSS estable `≤ 600 MB`, objetivo M3 `≤ 600 MB`). Línea base reproducible oficial: `M1-E01` ([m1_report.md](benchmarks/m1/m1_report.md)).

### 1. Objetivo
Demostrar con mediciones propias que Voxforge puede sintetizar español peninsular de
calidad en CPU con streaming, cancelación y `text_norm` prototipo, usando el motor
Rust Pocket TTS Q8_0 y evaluación dual.

### 2. Alcance
Worker Rust `pocket-tts serve --quantize` fuera de proceso; adaptador `Synthesizer`
mínimo; CLI y servicio local mínimo (`/health`, `/ready`, `/v1/audio/speech` básico);
prototipo `text_norm` para números/decimales/horas/siglas IT/glosario mínimo;
benchmark reproducible con fingerprint; retro-transcripción Voxmancer y checklist de
escucha humana; verificación offline y de cancelación.

### 3. Exclusiones
UI web, base de datos de jobs productiva, clonación opt-in, GGUF/ONNX castilian,
Docker/release, autenticación completa multi-clave, escalado multiusuario, entrenamiento
de modelos, GPU.

### 4. Dependencias
M0 aprobado; Q-001, Q-003, Q-004, Q-005 resueltas; binario Rust fijado por SHA-256;
config/pesos castilian (o alternativa aprobada) descargados explícitamente; voz `lola`
o alba según decisión; CrispASR 0.8.57 + Cohere Nano Q4_K locales de solo lectura para
retro-transcripción; host de referencia.

### 5. Entregables
Código mínimo en `src/voxforge/` (`engines/rust_pocket.py`, `text_norm/`, `synthesis/`,
`api/` mínimo, `config.py`); tests unitarios/contrato; scripts de benchmark y
fingerprint; `docs/benchmarks/m1/*` (JSON/JSONL + informe); checklist de escucha
humana; informe de cierre/planificación M2 y actualización de `docs/project_status.md`.

### 6. Criterios de aceptación verificables
M1-AC-01..AC-12 definidos en
[milestones/m1-cpu-prototype-plan.md](milestones/m1-cpu-prototype-plan.md) §6:
motor fuera de proceso sin imports prohibidos, carga sin token HF, streaming y TTFA
medidos, cancelación por desconexión, `text_norm` prototipo con mejora medida,
CLI/servicio mínimo, benchmark reproducible con fingerprint, offline verificado,
evaluación dual con escucha humana, calidad de 5 frases, presupuesto de RSS y
documentación/evidencias completas.

### 7. Plan de pruebas
Tests unitarios (`text_norm`, capacidades, config, imports); tests de contrato con
motor falso y con worker Rust real; tests de integración con modelo real marcados;
benchmark 5 repeticiones × frases en frío/caliente; test cancelación por desconexión;
prueba offline con red bloqueada; validación WAV (`ffprobe`, RMS no nulo, 24 kHz mono);
retro-transcripción Voxmancer y escucha humana ciega cuando aplique.

### 8. Riesgos
El servidor Rust no se probó en M0 por HTTP/offline; `AtomicBool` puede no detener a
tiempo; variabilidad térmica/`powersave`; `text_norm` puede introducir errores
lingüísticos; el WER auxiliar puede confundir TTS con ASR; licencias de pesos/voces;
RSS en concurrencia en 11 GiB.

### 9. Evidencias requeridas
`results.jsonl` + `summary.json` + `fingerprint.json` de M1; WAV fuera de Git con
SHA-256; logs de cancelación/offline; salida de tests; transcripciones WER/CER
auxiliares por clip; formularios de escucha humana; `docs/benchmarks/m1/*.md`;
revisión adversarial/QA y aprobación.

### 10. Condiciones de cierre
Todos los AC obligatorios M1-AC-01..AC-12 verificados con evidencia, sin secretos ni
binarios en Git, presupuesto de memoria respetado/resuelto (`ADR 0005`), auditoría y
re-verificación independiente (`GLM 5.3 Flash`, `M1-T5 PASS`), aprobación técnica de
Neon y cierre formal del Product Owner ([m1-closure-report.md](milestones/m1-closure-report.md)).

---

## M2 — Normalización v1, backend modular y contrato OpenAI (EN CURSO)

> **Estado: Autorizado y en curso en `m2/text-norm-and-api` (2026-12-18; ver [ADR 0005](decisions/0005-m1-approval-baseline-and-m2-authorization.md)).**

### 1. Objetivo
Construir y consolidar la normalización de texto español v1 como componente
independiente de primera clase y el backend local completo de Voxforge: monolito
modular con cola persistente, almacenamiento TTL, autenticación Argon2id, contrato
estricto `POST /v1/audio/speech` verificado con OpenAI SDK y LiteLLM, y preservación
de la línea base `M1-E01`, sin UI ni distribución.

### 2. Alcance
Módulos `api`, `synthesis`, `text_norm` v1 (16 categorías mínimas: cardinales, ordinales,
decimales/miles, porcentajes, fechas, horas, monedas, unidades, IPv4/IPv6, versiones,
alfanuméricos, siglas/acrónimos, terminología IT, nombres comerciales/hardware,
bilingüe es-en, puntuación/pausas, diccionarios por capas personalizables, abreviaturas
contextuales, casos ambiguos seguros, cero LLMs/red), `voices` (catálogo sin
clonación), `engines`, `jobs` (SQLite/WAL + migraciones), `storage` (TTL y límites),
`auth` (API key Argon2id con scopes `read`/`write`/`admin`, loopback sin auth /
no-loopback fail-closed), `observability`; `/health`, `/ready`, `/metrics`,
`/v1/models`, `/api/v1/*`; corpus `dev` y `eval` separados en 10 dominios + evaluación
no circular con Voxmancer + latencia/RSS de `text_norm`; tests reales con cliente
`openai` y LiteLLM; `openapi.json` y guía de integración; pack de escucha ciega para
escalado humano posterior.

### 3. Exclusiones
UI web (M5), clonación de voces (M6), GGUF/ONNX (M3), Docker/release (M7),
multiusuario/OIDC, Kubernetes, Redis/Celery, formatos MP3/OPUS (salvo ADR posterior),
almacenamiento en la nube.

### 4. Dependencias
M1 cerrado (`ADR 0005`); Q-005/Q-006 resueltas; línea base `M1-E01` preservada;
CrispASR + Cohere Nano Q4_K locales de solo lectura; dependencias del stack (FastAPI,
Uvicorn, Pydantic, `argon2-cffi`, `httpx`, `prometheus-client`, `openai`, `litellm`
en verificación) con licencias revisadas; motor adaptador Rust de M1.

### 5. Entregables
Código y tests en `src/voxforge/` y `tests/`; migraciones SQLite/WAL;
`docs/api/openapi.json`; guía de integración `openai`/LiteLLM; corpus `dev`/`eval` en
10 dominios y scripts `bench_text_norm`/`run_m2`/`score_m2`/`report_m2`; benchmark y
evaluación no circular frente a `M1-E01` en `docs/benchmarks/m2/*`; hoja ciega y pack
de audio en `artifacts/m2/listening_pack/`; auditoría en `docs/reviews/m2-audit.md`;
`docs/project_status.md` actualizado.

### 6. Criterios de aceptación verificables
- `text_norm` v1 independiente, determinista, cero LLMs/red, cubriendo las 16
  categorías y diccionarios por capas sin modificar el motor.
- Corpus `dev`/`eval` separados en 10 dominios; evaluación `OFF` vs `ON` no circular
  (WER/CER con Voxmancer + validaciones lingüísticas/acústicas + latencia/RSS).
- API `/v1/audio/speech` + `/v1/models` cumple ADR 0003/0005 con 422/4xx exactos, sin
  ignorar parámetros ni declarar compatibilidad total falsa; tests con SDK `openai` y
  LiteLLM real.
- `src/voxforge` no importa motores (test de imports).
- `jobs` SQLite/WAL sobrevive reinicio y cancela; `storage` limpia temporales por TTL.
- Auth Argon2id fuera del event loop; scopes 401/403; loopback sin auth permitido;
  bind no loopback sin auth fail-closed; sin secretos/texto/audio en logs.
- No regresión verificada frente a línea base `M1-E01`; pack ciego listo; auditoría
  y re-verificación por `GLM 5.3 Flash` (`PASS`) y `ruff`/`mypy --strict`/`pytest` en
  verde.

### 7. Plan de pruebas
Tests unitarios, golden y adversariales de `text_norm` v1; evaluación no circular en
`eval` con Voxmancer + latencia/RSS; contrato con SDK `openai` y LiteLLM real;
persistencia/recuperación SQLite `jobs`; retención `storage`; auth/scopes; tests reales
con worker Rust; comparativa de no regresión frente a `M1-E01` con fingerprint.

### 8. Riesgos
Crecimiento de alcance del monolito; SQLite y concurrencia de escritura; fugas de
temporales; errores de contrato OpenAI si se añaden extensiones opacas; latencia
añadida por la cola; incompatibilidades de LiteLLM; `text_norm` incompleto.

### 9. Evidencias requeridas
Resultados de `pytest`, `ruff`, `mypy`; `openapi.json`; salida de tests de contrato
OpenAI/LiteLLM; benchmark API con fingerprint; logs/verificación de no fuga de
secretos/datos; `docs/project_status.md` actualizado.

### 10. Condiciones de cierre
AC verificados, contrato estable documentado, evaluación de `text_norm` v1 verificada
sin regresión respecto a `M1-E01`, sin GPL en runtime, sin secretos ni binarios en Git,
auditoría independiente + re-verificación `GLM 5.3 Flash` (`PASS`) y aprobación de
Neon (escalando evaluación humana al PO cuando proceda por cambios en `text_norm`).

---

## M3 — Cuantización alternativa (GGUF/ONNX) y optimización de memoria

### 1. Objetivo
Evaluar rutas de cuantización alternativas (GGUF/ONNX) y ejecutar la investigación de
optimización de consumo de memoria para intentar reducir `VmHWM` en arranque por
debajo de `600 MB` en el perfil Eco `Spanish 6L` (`M1-AC-11`, ADR 0005) sin
regresiones significativas de calidad ni latencia frente a la línea base `M1-E01`.

### 2. Alcance
Agenda obligatoria heredada de `ADR 0004` y `ADR 0005`:
- Investigación de **pesos GGUF precuantizados** (`ServeurpersoCom/pockettts.cpp`,
  `Serveurperso/pocket-tts-GGUF` o conversión reproducible de Castilian 24L / Spanish 6L).
- Evaluación de **cuantización offline** previa al arranque del worker.
- **Eliminación o reducción de copias temporales** de pesos durante la carga.
- Carga mediante **`mmap`**, cuando resulte compatible con el runtime/cuantización.
- Comparativa experimental de cuantizaciones **`Q4`, `Q5`, `Q6` y `Q8`**.
- Evaluación de **precisiones mixtas** por componente o capa (flow/embeddings/decoder).
- **Optimización del consumo de RAM en arranque (`VmHWM`) e inferencia sostenida**
  con objetivo `VmHWM ≤ 600 MB` en perfil Eco (`Spanish 6L`).
- Exportación ONNX/sherpa-onnx si procede; evolución de diccionario/casos de `text_norm`
  v1.x detectados tras M2.

### 3. Exclusiones
Entrenamiento fine-tuning propio (salvo decisión futura), GPU, UI, clonación M6,
distribución M7, redistribución de pesos GGUF/ONNX sin revisión legal.

### 4. Dependencias
M2 cerrado; Q-003/Q-005; `ServeurpersoCom/pockettts.cpp` (MIT),
`Serveurperso/pocket-tts-GGUF` (CC-BY-4.0), `0xShug0/audio.cpp`,
`k2-fsa/sherpa-onnx`, tokenizer `tokenizer.model` de `spanish_24l`; script de
conversión y QA de calidad.

### 5. Entregables
Informe técnico de conversión (éxito/fallo con causa y hash); si hay artefacto
castilian GGUF/ONNX, benchmark comparativo frente a Rust Q8_0/Safetensors con
calidad dual; código de adaptador opcional detrás de `Synthesizer`; `text_norm` v1
+ golden tests + documentación de reglas y glosario.

### 6. Criterios de aceptación verificables
- Informe reproducible de conversión y optimización de memoria (GGUF precuantizados,
  cuantización offline, copias temporales, `mmap`, Q4/Q5/Q6/Q8, precisiones mixtas,
  RAM en arranque/inferencia) con comandos, hashes y comparación frente a `M1-E01`.
- Objetivo de memoria para perfil Eco: verificar experimentalmente si `VmHWM ≤ 600 MB`
  resulta viable sin regresiones significativas frente a `M1-E01` (`631,32 MB`
  `VmHWM` / `506,00 MB` estable).
- Cualquier artefacto/cuantización candidata debe validar no inferioridad de calidad
  (Voxmancer + escucha humana obligatoria ante cambio de modelo/cuantización) y sin
  regresiones de licencia.
- Sin binarios en Git; licencias revisadas.

### 7. Plan de pruebas
Conversión/carga y ejecución real con `ffprobe`/RMS y medición continua de `/proc`
(`VmHWM`/`VmRSS` arranque e inferencia); benchmark `5` repeticiones con fingerprint y
comparación estadística contra `M1-E01`; evaluación dual con Voxmancer y escucha humana
obligatoria sobre variantes candidatas (Q4/Q5/Q6/Q8, mixtas, `mmap`/GGUF); test de
import aislado del adaptador.

### 8. Riesgos
Convertir el fine-tune puede no ser mecánicamente trivial (24 capas, BOS, tokenizer,
layout); GGUF Q4_K_M puede degradar calidad; tiempos de conversión largos; licencia
`other`/`cc-by` de artefactos; reglas de `text_norm` sesgadas o incompletas.

### 9. Evidencias requeridas
Scripts y manifiestos de conversión, hashes de entrada/salida, logs, benchmarks
JSON/JSONL + fingerprint, golden tests de `text_norm`, formularios de escucha humana,
informe `docs/benchmarks/m3/*.md`, actualización de estado.

### 10. Condiciones de cierre
Informe de viabilidad GGUF/ONNX concluyente con evidencias, `text_norm` v1 aprobado
por tests y escucha humana, licencias revisadas y aprobación tras auditoría.

---

## M4 — Observabilidad, rendimiento y perfiles CPU

### 1. Objetivo
Medir y hacer observable el servicio en condiciones reales: perfiles CPU,
concurrencia, soak, energía con semántica `null`+reason, dashboard y métricas
Prometheus/Grafana.

### 2. Alcance
Métricas `voxforge_*` completas, `/api/v1/system`, dashboards Grafana/Prometheus;
perfiles `castilian24-q8`, `eco-6l-q8`, `benchmark`; pruebas de concurrencia 1/2 y
(con presupuesto) 4; soak ≥ 2 h; medición de RSS API/worker, CPU %, hilos reales,
TTFA p95, cancelaciones; energía como `null`/`available 0` en este host.

### 3. Exclusiones
Hardware GPU, tuning de kernel/gobernador, servicios externos de telemetría,
regresiones de calidad no medidas, clonación M6.

### 4. Dependencias
M2/M3; `prometheus-client`; métricas de M2; protocolo de validación; host de
referencia sin `sudo` (RAPL no legible); presupuesto de RAM aprobado.

### 5. Entregables
Instrumentación de métricas y logs; `deploy/prometheus/prometheus.yml` y dashboard
`deploy/grafana/` (si se incluye); `docs/profiles.md` con perfiles medidos; informes
de concurrencia y soak; `docs/benchmarks/m4/*` + fingerprint; ajustes de rendimiento
justificados con mediciones.

### 6. Criterios de aceptación verificables
- `/metrics` expone métricas definidas, sin etiquetas sensibles; `*_available 0`
  cuando no hay dato; `/api/v1/system` reporta disponibilidad y motivos.
- Perfiles documentados con mediciones propias (RSS, RTFx, TTFA, hilos reales,
  `weighted_rtf`) y presupuesto de `MemAvailable` ≥ 1 GiB.
- Soak ≥ 2 h sin fugas monótonas no explicadas, sin procesos huérfanos ni errores
  no registrados; derivada RSS reportada.
- Benchmark de concurrencia con p95 y errores; degradación documentada.
- Energía ausente reportada como `null` + `no_permission`, nunca 0.

### 7. Plan de pruebas
Tests de métricas con motor falso; scrape Prometheus; prueba de concurrencia;
soak; pruebas de cancelación/timeout bajo carga; validación de dashboards y alertas
básicas; comparación de perfiles con bootstrap; verificación de que no hay datos de
usuario en métricas/logs.

### 8. Riesgos
Contención de CPU/`powersave` distorsiona mediciones; memoria insuficiente con 2
workers 24L; falsos positivos de fugas por escalones de caché; dashboards que
expongan etiquetas sensibles; confundir métricas internas con pared.

### 9. Evidencias requeridas
JSONL/summary/fingerprint de concurrencia y soak, capturas/JSON del dashboard, salida
de `/metrics`, documentación de perfiles, resultados de tests y revisión.

### 10. Condiciones de cierre
Perfiles y presupuestos aprobados, soak sin regresiones no explicadas, observabilidad
verificada, documentación actualizada y aprobación de Neon.

---

## M5 — Interfaz web local y reproducción streaming

### 1. Objetivo
Ofrecer una interfaz web local para introducir texto, elegir voz y reproducir audio
en streaming con cancelación, accesible y sin dependencias de CDN.

### 2. Alcance
SPA local servida por la API o proxy; formulario de texto, selector de voces del
catálogo permitido, controles de reproducción/descarga WAV/PCM, streaming de audio y
botón de cancelar; visualización de errores de contrato; accesibilidad básica;
tests de UI/E2E y build reproducible.

### 3. Exclusiones
Clonación de voz (M6), autenticación multiusuario/OIDC, edición avanzada de audio,
subida de micrófono/VAD, distribución Docker (M7), analítica/telemetría.

### 4. Dependencias
M2 (API estable), M4 (observabilidad); Q-007 definido; stack frontend decidido con
licencias compatibles (p. ej. React/TypeScript/Vite u equivalente); Node LTS local.

### 5. Entregables
Código de UI (`web/`), build estático integrado, tests unitarios/E2E, documentación
de uso, capturas verificadas, informe de rendimiento percibido (TTFA visible) y
actualización de `docs/project_status.md`.

### 6. Criterios de aceptación verificables
- Flujo completo texto → voz → streaming → cancelación funciona en loopback con motor
  real y con motor falso en tests.
- Sin CDN ni recursos remotos; sin secretos en el bundle; CSP/CORS explícitos.
- Errores 422/503/504 se muestran de forma comprensible y no se silencian.
- `npm run build`, tests unitarios y E2E en verde; accesibilidad básica verificada.
- La cancelación en UI detiene la petición y libera el worker.

### 7. Plan de pruebas
Tests unitarios de componentes; E2E en navegador local (Playwright o equivalente) con
motor falso y real; prueba de cancelación/desconexión; prueba de error 422; revisión
de accesibilidad y de red (sin terceros).

### 8. Riesgos
Dependencia de librerías frontend o CDN; CORS/CSRF accidental; latencia percibida si
el streaming se bufferiza en el cliente; crecimiento de alcance UI antes de M2.

### 9. Evidencias requeridas
Informe de build/tests, capturas verificadas, red de navegador sin peticiones
externas, prueba de cancelación, documentación y estado.

### 10. Condiciones de cierre
Flujo E2E y cancelación verificados, accesibilidad y seguridad revisadas, sin recursos
externos y aprobación tras auditoría.

---

## M6 — Catálogo ampliado y clonación consentida opt-in

### 1. Objetivo
Ampliar el catálogo de voces permitidas y habilitar, de forma opt-in y auditable, la
clonación de voces con consentimiento explícito, trazabilidad, retención y borrado.

### 2. Alcance
Catálogo con licencias y atribución por voz (exclusión estricta CC-BY-NC); API/UI de
consentimiento (identidad, finalidad, alcance, caducidad, retirada); importación de
audio de referencia con validación; export/recarga `.safetensors` con límites; LRU y
presupuesto; revocación/borrado; pruebas de similitud de voz con consentimiento.

### 3. Exclusiones
Voces `expresso/`, `ears/`, `ex04_narration_longform_00001.wav` y cualquier NC;
clonación sin consentimiento; publicación de audios privados; redistribución de pesos
(M7); clonación por defecto (sigue siendo opt-in).

### 4. Dependencias
M5; Q-001/Q-007 resueltas; política de retención; almacenamiento de consentimiento;
motor soporta `voice_wav`/`export-voice`; revisión legal de voces y embeddings.

### 5. Entregables
Código y migraciones de consentimiento/catálogo; endpoints `/api/v1/voices` y
consentimiento; UI opt-in con avisos; documentación legal/operativa; tests de
exclusión de voces NC; informe de evaluación de similitud; actualización de estado.

### 6. Criterios de aceptación verificables
- Sin consentimiento `active` no se crea ni usa voz (`422 consent_required`).
- Revocación/caducidad borra audio/estado y rechaza uso; listado/borrado auditables.
- Catálogo bloquea `CC-BY-NC` y ficheros mixtos sin filtrar (tests explícitos con
  `expresso`, `ears`, `unmute...ex04`).
- Estado `.safetensors` invalidado por hash de modelo/pesos/config; LRU acotada.
- Evaluación de similitud con ≥3 oyentes y consentimiento, documentada; sin datos
  personales en logs.
- Flujo de clonación desactivado por defecto y activable solo opt-in.

### 7. Plan de pruebas
Tests unitarios/contrato de consentimiento, retención y borrado; tests de catálogo y
exclusión NC; integración con motor real para export/reload; prueba de cambio de
modelo invalida estado; evaluación ABX/MOS con consentimiento; revisión de seguridad
y privacidad.

### 8. Riesgos
Consentimiento falsificado o revocación incompleta; retención de audio de referencia;
confusión entre embeddings `cc-by-4.0 + Prohibited use` y audio CC0 de `lola`;
evaluación subjetiva sesgada; coste de clonación en cold start (`voice_state_time_s`).

### 9. Evidencias requeridas
Tests de consentimiento/exclusión/borrado, capturas de flujo opt-in, hashes de
audios/estados fuera de Git, informes de evaluación de similitud, revisión legal,
`docs/project_status.md`.

### 10. Condiciones de cierre
Controles de consentimiento y licencias verificados, exclusión NC demostrada,
evaluación de similitud y privacidad revisadas, aprobación de Neon.

---

## M7 — Distribución y empaquetado

### 1. Objetivo
Empaquetar Voxforge para despliegue local reproducible (Docker/Compose y/o nativo),
con CI, verificación de licencias y un release candidate sin binarios GPL
redistribuidos indebidamente.

### 2. Alcance
Dockerfile/Compose con límites de CPU/RAM, usuario no root, loopback, volúmenes de
modelos; instalador nativo si se decide; CI de lint/tests/benchmarks falsos; ingesta
de modelos con hashes; inventario de licencias y avisos; SBOM/release notes;
etiquetado versión 0.x/1.0-candidate.

### 3. Exclusiones
Publicación en PyPI/GHCR sin autorización; redistribución de pesos con cláusula
*Prohibited use* o GPL; firma/notarización no acordada; soporte Windows/macOS no
validado; GPU.

### 4. Dependencias
M2–M6 cerrados; Q-001 resuelta; decisión de licencia; builds de `ffmpeg` LGPL o
ausencia de `ffmpeg` en runtime; revisión de dependencias LGPL/BSD/MIT/Apache;
entorno de CI.

### 5. Entregables
`Dockerfile`, `compose.yaml`, scripts de instalación, CI, `THIRD_PARTY_NOTICES.md`,
matriz final de licencias, guía de despliegue, artefactos reproducibles y verificación
de hashes; informe de seguridad de contenedor.

### 6. Criterios de aceptación verificables
- Build reproducible o documentada; imagen no root, `read_only`/tmpfs/cap_drop,
  puerto loopback por defecto, auth obligatoria fuera de loopback.
- Instalación desde cero ejecuta un smoke test de síntesis y `/health`/`/ready`.
- Inventario de licencias completo; sin redistribuir `ffmpeg --enable-gpl`, pesos
  restringidos ni voces NC; avisos de atribución incluidos.
- Sin secretos en imagen/repo; hashes de modelos verificados antes de usar.
- CI en verde (tests, lint, tipado, contrato).

### 7. Plan de pruebas
Build e inspección de imagen; smoke test en host limpio; prueba con/sin red; test de
límites de memoria/CPU; escaneo de secretos/vulnerabilidades; verificación de
licencias/SBOM; prueba de reinstalación/actualización; validación de documentación.

### 8. Riesgos
Redistribución accidental GPL/licencias restrictivas; imagen demasiado grande o
pesada; diferencias host/contenedor en AVX2/hilos; fuga de secretos en build; falta
de reproducibilidad de wheels/dependencias.

### 9. Evidencias requeridas
Logs de build/CI, hashes de artefactos, smoke tests, escaneo de seguridad, matriz de
licencias final, guía verificada y aprobación.

### 10. Condiciones de cierre
Empaquetado reproducible probado, licencias y seguridad revisadas, sin GPL/NC
redistribuido y autorización explícita para publicar (si aplica).

---

## M8 — Evaluación amplia de calidad y regresión

### 1. Objetivo
Medir la calidad real en español peninsular con corpus representativo y escucha
humana, crear una línea base de regresión y comparar alternativas de modelo/runtime.

### 2. Alcance
Corpus es-ES con licencias y consentimiento (frases diarias, técnicas, números,
fechas, horas, siglas, IT, code-switching, textos largos); protocolo ciego; MOS/ABX y
taxonomía de defectos; distinción `/θ/` vs `/s/` evaluada por humanos; comparación
con alternativas de `docs/research/tts_candidates.md`; automatización de regresión
(WER auxiliar + métricas de audio + checklist).

### 3. Exclusiones
Voces/datasets NC o sin consentimiento; usar WER ASR como único juez; publicación de
audios privados; entrenamiento de modelos sin autorización; GPU.

### 4. Dependencias
M1/M3/M6; Q-005/Q-007; set de frases aprobado; oyentes humanos; Voxmancer/CrispASR
auxiliar y segundo ASR si está disponible; almacenamiento de muestras fuera de Git.

### 5. Entregables
Manifiesto y corpus/registro de hashes; guía de escucha y resultados crudos;
`docs/benchmarks/m8/*`; informe de calidad por dimensión y taxonomía; comparativa de
modelos con fuentes y hardware; suite de regresión ejecutable.

### 6. Criterios de aceptación verificables
- Corpus con licencia/consentimiento documentado y referencias validadas.
- Evaluación humana ciega con ≥3 oyentes para MOS/ABX/similitud y distinción;
  resultados con dispersión y metodología.
- `S_TECH` y set técnico muestran mejora medible con `text_norm` respecto al baseline
  M0/M1 (con IC o tamaño de efecto documentado).
- WER/CER auxiliares por clip con salvedades; ningún defecto atribuido solo por ASR.
- Comparativa de alternativas (si se ejecuta) con mismas condiciones, hardware y
  fingerprint; sin mezclar terceros.

### 7. Plan de pruebas
Ejecución ciega e intercalada A/B; doble pasada de subconjunto para fiabilidad
inter-oyente; prueba de distinción con lista de palabras `/θ/`/`/s/`; análisis
estadístico (IC, acuerdo entre oyentes); regresión automatizada con umbrales;
revisión de licencias de corpus.

### 8. Riesgos
Sesgo de oyentes o muestras pequeñas; fatiga/orden; confundir naturalidad con
familiaridad; licencias de corpus; variabilidad de ASR; sobreajustar `text_norm` al
set de test.

### 9. Evidencias requeridas
Manifiesto de corpus, formularios y resultados crudos de escucha, JSON de métricas,
informe de calidad, scripts de regresión, actualización de estado.

### 10. Condiciones de cierre
Línea base de calidad aprobada, defectos críticos identificados y planificados,
regresión automatizada en CI y aprobación tras revisión.

---

## M9 — Interoperabilidad y ecosistema

### 1. Objetivo
Validar la interoperabilidad real con clientes OpenAI/LiteLLM, SDKs y Voxmancer, y
ofrecer extensiones útiles (p. ej. lotes) sin degradar el contrato principal.

### 2. Alcance
Tests end-to-end con SDK oficial `openai` y LiteLLM; proxy de ejemplo; API de lotes o
largos textos con cancelación y cola; integración/auxilio con Voxmancer
(retro-transcripción reproducible); documentación de diferencias y guía de
migración; versionado de API.

### 3. Exclusiones
Pasarelas de terceros en runtime, telemetría, proveedores en la nube, funciones LLM,
traducción, multiusuario/OIDC, cambios de contrato incompatibles sin versión.

### 4. Dependencias
M2/M5/M8; Q-006; LiteLLM local de pruebas; Voxmancer local (solo lectura) o CLI
auxiliar; OpenAPI congelado.

### 5. Entregables
Suite de contrato ampliada; ejemplos de integración; documentación de API; endpoints
de lotes si se aprueban; informe de compatibilidad LiteLLM/SDK; integración de
evaluación auxiliar con Voxmancer; actualización de estado.

### 6. Criterios de aceptación verificables
- Cliente `openai` y LiteLLM local funcionan contra Voxforge con motor falso y real
  en peticiones soportadas; 422 se propaga sin convertirse en 200.
- OpenAPI/versionado documenta todos los campos y códigos; cambios compatibles.
- Lotes (si se implementan) respetan límites, cuota, cancelación y retención.
- Integración Voxmancer es reproducible por script y no modifica el repo hermano.
- Sin dependencias nuevas sin licencia revisada.

### 7. Plan de pruebas
Tests de contrato SDK/LiteLLM; pruebas de lotes/cancelación/reintentos; pruebas de
compatibilidad hacia atrás; prueba de integración con Voxmancer (solo lectura);
revisión de documentación y OpenAPI.

### 8. Riesgos
LiteLLM transforma errores o reintenta; clientes esperan formatos no soportados;
crecimiento de API; acoplamiento con Voxmancer en evaluación; límites de texto largo.

### 9. Evidencias requeridas
Logs y resultados de tests SDK/LiteLLM, ejemplos ejecutados, OpenAPI actualizado,
informe de compatibilidad, script de retro-transcripción y estado.

### 10. Condiciones de cierre
Compatibilidad verificada con evidencias, contrato estable/versionado, sin datos
sensibles en ejemplos y aprobación tras revisión.

---

## M10 — Estabilización 1.0 y mantenimiento

### 1. Objetivo
Congelar una versión 1.0 estable, segura y documentada de Voxforge, con mantenimiento
y auditoría final de seguridad/calidad/legal.

### 2. Alcance
Corrección de defectos críticos, revisión de seguridad (auth, streaming, workers,
consentimiento, dependencias), auditoría de licencias/SBOM final, verificación de
rendimiento y soak de release candidate, documentación congelada (README, guía,
arquitectura, ADRs), plan de mantenimiento y política de versiones.

### 3. Exclusiones
Nuevas capacidades grandes (GPU, nuevos modelos, clonación avanzada) sin ciclo de
hito propio; promesas de compatibilidad no probadas; cambios de licencia no
aprobados.

### 4. Dependencias
M0–M9 cerrados; Q-001..Q-008 resueltas; auditoría de seguridad adversaria; decisión
de licencia final; presupuesto de mantenimiento.

### 5. Entregables
Candidato 1.0 (código/documentación/artefactos), informe de auditoría de seguridad,
SBOM y avisos finales, informe de rendimiento/soak de RC, guía de usuario/admin,
política de mantenimiento y changelog.

### 6. Criterios de aceptación verificables
- Todos los AC de hitos previos cumplidos o excepciones explícitas aprobadas.
- Sin vulnerabilidades críticas/altas abiertas sin mitigación documentada; auth y
  consentimiento revisados.
- RC pasa suite completa, contrato OpenAI/LiteLLM, offline, soak y benchmark con
  fingerprint.
- Documentación enlazada y verificada; sin binarios/secretos en Git; licencias y
  atribuciones completas.
- Plan de mantenimiento y responsables definidos.

### 7. Plan de pruebas
Suite completa de tests/lint/tipado; auditoría de seguridad y dependencias;
benchmark de RC (frío/caliente/concurrencia/soak); prueba offline; verificación de
instalación/distribución; revisión de documentación/enlaces; prueba de actualización
desde versión anterior si existe.

### 8. Riesgos
Deuda acumulada de hitos anteriores; regresiones tardías; licencia de pesos no
resuelta; dependencia de un único modelo; falta de mantenimiento tras 1.0; cambios
upstream de Pocket TTS.

### 9. Evidencias requeridas
Informe de auditoría de seguridad, SBOM/licencias, resultados de suite completa,
benchmark/soak RC con fingerprint, changelog, documentación congelada y aprobación
final.

### 10. Condiciones de cierre
Auditoría final sin bloqueos críticos, excepciones aceptadas por el propietario,
artefacto 1.0 aprobado por Neon y publicación/distribución solo si el propietario lo
autoriza explícitamente.
