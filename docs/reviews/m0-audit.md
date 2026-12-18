# Auditoría M0 y trazabilidad de remediación

**Hito:** M0 — Investigación, viabilidad, arquitectura y planificación.
**Tareas cubiertas:** M0-T4 (auditoría independiente), M0-T5 (remediación) y M0-T6
(re-verificación completada con `PASS`).
**Fecha:** 2026-12-18.
**Rama de trabajo:** `m0/research-architecture` (`main` intacto; sin `git push` ni
merge).
**Estado de M0:** **CERRADO Y APROBADO (2026-12-18; ver
[ADR 0004](../decisions/0004-m0-approval-and-m1-authorization.md)).** Auditado
(`M0-T6 PASS`), aceptado técnicamente por Orchestrator Neon y cerrado formalmente tras
la aprobación de `Q-001`..`Q-008` por Javier.

---

## 1. Auditoría independiente M0-T4 (Gemini 4 Carbon)

- **Auditor:** Gemini 4 Carbon (`gemini-4-carbon`, Antigravity).
- **Fecha:** 2026-12-18.
- **Alcance revisado:** `AGENTS.md`, `README.md`, `docs/**` (arquitectura, ADRs
  0001–0003, roadmap M0–M10, hitos M0/M1, validación, seguridad y licencias,
  investigación, preguntas abiertas y estado), `docs/benchmarks/m0/*.json`,
  `docs/benchmarks/m0/m0_probe_report.md` y `.opencode/opencode.jsonc`; contraste
  de solo lectura con `rust_src_main/` de la evidencia M0.
- **Veredicto:** **`PASS_WITH_MINOR_NOTES`**.
- **Severidad:** `CRITICAL: 0`, `HIGH: 0`, `MEDIUM: 3`, `LOW: 6` (9 hallazgos:
  `F-01`..`F-09`).

### 1.1. Hallazgos F-01..F-09

| ID | Severidad | Área | Hallazgo | Corrección requerida |
|---|---|---|---|---|
| `F-01` | MEDIUM | Gestión de voz y arquitectura M1 | Con `--config hf://...` (`Origin::Custom`) para Castilian 24L, `rust_src_main/model.rs:242` y `defaults.rs:173` rechazan con `bail!` el nombre predefinido `"lola"`. `spanish_24l/embeddings/lola.safetensors` se precomputó con pesos base (reutilizarlo viola la invalidación por `model_weights_sha256`), el MP3 de `lola` en `defaults.rs:119` apunta al repo gated `kyutai/pocket-tts` (401 sin `HF_TOKEN`), `POST /tts` rechaza rutas locales en `voice_url` (`server.rs:192`) y `voice_wav` (`server.rs:206`) re-codifica Mimi (~2,1 s CPU) sin `voice_cache`; solo `--default-voice` (`main.rs:79`) acepta ruta local. | Precisar en `docs/architecture.md` (§4.1, §8.1–8.2), ADR 0001 y plan M1: (a) exportar específicamente el estado de la voz con `pocket-tts export-voice --config <castilian>` desde `alba-mackenna/casual.wav` CC-BY-4.0 o clip público CC0 de Common Voice `common_voice_es_19762977` si está disponible, nunca reutilizar el embedding del modelo base; (b) en M1 inyectar el `.safetensors` local con `--default-voice /ruta/local.safetensors` al arrancar `serve`, y para multi-voz en runtime servir los `.safetensors` locales por endpoint interno `http://127.0.0.1:...` en `voice_url` aprovechando `voice_cache`. |
| `F-02` | MEDIUM | Denylist técnica `.opencode/opencode.jsonc` | Respecto a `AGENTS.md` §6: los `allow` de `edit` sobre `/tmp/*` y `/tmp/**` no tenían `deny` explícito para `/tmp/voxforge-m0-probe/evidence/**` ni `deny` de `edit` para `/home/ai/Documentos/Voxmancer/**`; `"git reset --hard *"` no cubre `"git reset --hard"` sin argumentos; los patrones de `git push`/`checkout main`/`merge` no cubren flags previos (`git -C * push*`) y faltan `deny` para `git switch main*`, `git rebase*`, `pip install*`, `npm * -g*`, `cargo install*`. | Añadir `deny` explícitos de `edit` para `/tmp/voxforge-m0-probe/evidence/*`, `/tmp/voxforge-m0-probe/evidence/**` y `/home/ai/Documentos/Voxmancer/**` después de los allow de `/tmp`; añadir `deny` de shell para `git reset --hard`, `git -C * push*`, `git -C * merge*`, `git -C * checkout main*`, `git -C * reset --hard*`, `git switch main*`, `git rebase*`, `pip install*`, `npm * -g*`, `cargo install*`; JSONC válido y sin allow de `git push`. |
| `F-03` | MEDIUM | Streaming TTS y modos de fallo | (1) `server.rs:246` llama a `write_header_initial()` antes de sintetizar el primer frame PCM: medir TTFA como primer byte HTTP daría ~1 ms (cabecera WAV de 44 B con placeholder `0xFFFFFFFF` de `Unseekable`) y no el primer frame real (`byte > 44`); `X-Voxforge-TTFA-Ms` exige retener el flush de cabeceras HTTP hasta recibir el primer chunk PCM. (2) `mpsc::channel(64)` (~5,12 s a 80 ms/frame) puede bloquear `tx.blocking_send` ante lector lento manteniendo tomado `app.generation: Mutex<()>`. (3) Un fallo tras `200 OK` chunked no puede devolver el JSON de error de ADR 0003. | Precisar en `docs/architecture.md`, ADR 0003, `docs/validation.md` y `M1-AC-03`: (a) `ttfa_s` en WAV al primer byte PCM (`byte > 44`; `byte > 0` en `pcm`) y cabeceras retenidas hasta ese chunk; (b) timeout de escritura/drenaje en el proxy streaming hacia lectores lentos, cerrando upstream para activar `AtomicBool stop`, más nota de la cabecera WAV streaming `0xFFFFFFFF`; (c) cierre abrupto del stream chunked + incremento de métrica de error Prometheus si falla tras `200 OK`. |
| `F-04` | LOW | Conteo en prosa `S_TECH` | `docs/project_status.md:127`, `docs/architecture.md:234` y `docs/research/tts_candidates.md:78` decían «8 variantes», pero `voxmancer_probe.json` contiene 6 `S_CAST` y 6 `S_TECH`. | Sustituir «8 variantes» por «6 variantes» en los tres documentos. |
| `F-05` | LOW | Rango `internal_rtfx` ADR 0002 | ADR 0002 (`docs/decisions/0002-primary-tts-candidate-and-runtimes.md:20-21`) daba `1.15–1.19` para Castilian 24L Rust FP32, frente a `1.1737–1.1740` en `probe_results.json` y `m0_probe_report.md`. | Corregir a `~1.17` (`1.1737–1.1740`). |
| `F-06` | LOW | Hilos y presupuesto de RAM | `docs/architecture.md` no documentaba que `rust_src_main/main.rs:156-163` respeta `RAYON_NUM_THREADS` (default `4` vía `xn::set_num_threads(4)`) ni que Tokio levanta un reactor multi-hilo (~16 hilos en 8C/16T); el margen de `workers = 2` no era realista con `MemAvailable ~4,57 GiB` observado en `host_fingerprint.json`. | Documentar `RAYON_NUM_THREADS` y Tokio multi-hilo; precisar que `workers = 1` es el único valor seguro en uso mixto del host, reservando `workers = 2` solo para hosts dedicados con `MemAvailable >= 5 GiB` verificados. |
| `F-07` | LOW | Matriz de datasets | `docs/security/licenses_and_privacy.md` no tenía una subtabla dedicada de datasets/corpus de origen de voces y evaluación. | Añadir la subsección/tabla «Matriz de datasets y corpus»: Common Voice CC0, VCTK CC-BY-4.0, MLS CC-BY-4.0, Sharvard CC-BY-3.0, LibriVox/Voice-Zero CC0; exclusión de Expresso/EARS CC-BY-NC-4.0 y de los sets de Voxmancer como corpus TTS. |
| `F-08` | LOW | Erratas de ruta y sanitización UUID | `docs/validation.md:259` citaba `docs/benchmarks/m0/probe_report.md` (ruta inexistente) y `docs/validation.md:108` usaba `benchmarks/m1/...` sin prefijo `docs/`; `docs/benchmarks/m0/host_fingerprint.json` filtraba el UUID de partición raíz `root=UUID=<REDACTED>` en `turbostat_details`. | Corregir rutas a `docs/benchmarks/m0/m0_probe_report.md` y `docs/benchmarks/m1/...`; redactar a `root=UUID=<REDACTED>` sin alterar métricas y añadir `sanitization_note`. |
| `F-09` | LOW | `text_norm` y chunking | Faltaban casos límite explícitos para *golden tests* de español y su interacción con `MAX_TOKEN_PER_CHUNK = 50` (`defaults.rs:6`). | Incorporar en `docs/architecture.md` (sección `text_norm`) 4 grupos: apócope/concordancia de género y ordinales; números romanos y abreviaturas; versiones/IPs/rutas/negativos/rangos; expansión de longitud frente a 50 tokens coordinada con fronteras prosódicas. |

### 1.2. Resumen del checklist A–D

| Bloque | Tema | Resultado M0-T4 | Hallazgos asociados |
|---|---|---|---|
| A | Integridad documental y del repositorio (JSON/JSONC, enlaces, Git sin binarios/secretos, estado e hitos, 10 secciones del roadmap) | PASS con notas menores | `F-08` (rutas y UUID), coherencia de estado |
| B | Coherencia numérica y trazabilidad con evidencias M0 (Markdown vs JSON/informe/stderr, conteos de variantes, parser Rust multi-chunk) | PASS con notas menores | `F-04` (conteo de variantes), `F-05` (rango RTFx FP32) |
| C | Arquitectura, contrato OpenAI y plan M1 (voz/KV-cache, streaming/TTFA/backpressure, recursos, `text_norm`, AC M1) | PASS con notas menores | `F-01`, `F-03`, `F-06`, `F-09` |
| D | Licencias, seguridad, privacidad y política de agentes (exclusión CC-BY-NC, fronteras GPL, datasets, denylist, sanitización) | PASS con notas menores | `F-02`, `F-07`, `F-08` |

### 1.3. Comprobaciones ejecutadas por Carbon

- Validación de todos los JSON del repositorio y del JSONC de `.opencode/opencode.jsonc`
  (con eliminación de comentarios).
- Verificación de enlaces Markdown relativos en `README.md`, `AGENTS.md` y `docs/**`.
- Revisión de `git ls-files` sin binarios de audio/pesos, `.env` ni secretos.
- Contraste de cifras en Markdown (estado, arquitectura, investigación, ADR 0002,
  informe M0) contra `probe_results.json`, `voxmancer_probe.json`,
  `host_fingerprint.json` y `m0_probe_report.md`, incluido el conteo de 6 variantes
  `S_CAST`/`S_TECH` y el rango `1.1737–1.1740`.
- Verificación del re-parseo Rust multi-chunk y de campos `internal_audio_ms_total`,
  `internal_gen_ms_total`, `internal_rtf`, `internal_rtfx`, `peak_rss_mb` frente a
  los stderr de referencia.
- Comprobación de las 10 secciones obligatorias en cada hito M0–M10 del roadmap.
- Inspección en solo lectura de `rust_src_main/` (`server.rs`, `model.rs`,
  `defaults.rs`, `main.rs`) contra `docs/architecture.md` y ADRs; sin escribir en
  `/home/ai/Documentos/Voxmancer` ni en `/tmp/voxforge-m0-probe/evidence/`.
- Revisión de `.opencode/opencode.jsonc` frente a `AGENTS.md` §6 (huecos `F-02`).
- Revisión de matrices de licencias/voces/dependencias, exclusiones `CC-BY-NC`,
  fronteras GPL-3.0 y política de privacidad/offline.
- Comprobación de que M0 no se declara cerrado sin re-verificación ni aprobación.

---

## 2. Remediación M0-T5 (DeepSeek V4 Flash)

- **Implementador:** DeepSeek V4 Flash (`nan/deepseek-v4-flash`, OpenCode / NaN).
- **Fecha:** 2026-12-18.
- **Modo:** trabajo directo sin subagentes; solo rama `m0/research-architecture`;
  sin `git push`, merge, `sudo`, escritura en `main` ni código en `src/`.
- **Directiva registrada:** en `AGENTS.md` §2 se añadió la instrucción del propietario
  (2026-12-18) de usar `thought_level: "medium"` en Gemini 4 Carbon para auditorías
  documentales y re-verificaciones rutinarias (o delegar en Gemini 4 Hydrogen cuando
  proceda), reservando `high` para revisiones de alto riesgo o seguridad crítica.

### 2.1. Trazabilidad hallazgo → corrección

| Hallazgo | Archivos modificados | Cambio aplicado |
|---|---|---|
| `F-01` | `docs/architecture.md` (§4.1, §8.1–8.2, §9), `docs/decisions/0001-initial-architecture-and-scope.md`, `docs/milestones/m1-cpu-prototype-plan.md` | Documentada la exportación específica del `.safetensors` con `pocket-tts export-voice --config <castilian>` desde `alba-mackenna/casual.wav` (CC-BY-4.0) o clip público CC0 `common_voice_es_19762977`, sin reutilizar `spanish_24l`; inyección con `--default-voice /ruta/local.safetensors` al arrancar `serve` y selección multi-voz por endpoint interno `http://127.0.0.1:...` en `voice_url` con `voice_cache`; motivos de código/fuente (`model.rs:242`, `defaults.rs:119/173`, `server.rs:192/206`, `main.rs:79`); actualizados alcance/dependencias/AC/riesgos M1. |
| `F-02` | `.opencode/opencode.jsonc` | Añadidos `deny` de `edit` posteriores a los allow de `/tmp` para `/tmp/voxforge-m0-probe/evidence/*`, `/tmp/voxforge-m0-probe/evidence/**` y `/home/ai/Documentos/Voxmancer/**`; añadidos `deny` de shell para `git reset --hard`, `git -C * push*`, `git -C * merge*`, `git -C * checkout main*`, `git -C * reset --hard*`, `git switch main`, `git switch main*`, `git rebase`, `git rebase*`, `pip install*`, `npm * -g*`, `cargo install*`. Sin allow de `git push`; JSONC validado. |
| `F-03` | `docs/architecture.md` (§4.1, §9, §10), `docs/decisions/0003-openai-speech-contract.md`, `docs/validation.md` (§2, §3.1, §3.2), `docs/milestones/m1-cpu-prototype-plan.md` (`M1-AC-03`, pruebas, riesgos) | `ttfa_s` definido al primer byte PCM (`byte > 44` en WAV; `byte > 0` en `pcm`) y retención de cabeceras HTTP hasta ese chunk; nota de cabecera WAV streaming `0xFFFFFFFF`; timeout de escritura/drenaje hacia lector lento con cierre upstream para `AtomicBool stop` y liberación de `app.generation: Mutex<()>`; fallo intra-stream tras `200 OK` con cierre abrupto del stream chunked e incremento de `voxforge_engine_errors_total{code}`; escenario `slow-reader` y tests M1. |
| `F-04` | `docs/project_status.md`, `docs/architecture.md`, `docs/research/tts_candidates.md` | «8 variantes» → «6 variantes» en los tres documentos. |
| `F-05` | `docs/decisions/0002-primary-tts-candidate-and-runtimes.md` | `internal_rtfx` Castilian 24L Rust FP32 corregido a `~1.17` (`1.1737–1.1740`). |
| `F-06` | `docs/architecture.md` (§1, §6) | Documentados `RAYON_NUM_THREADS` (default `4` vía `xn::set_num_threads(4)`, `main.rs:156-163`) y runtime Tokio multi-hilo (~16 hilos en 8C/16T); `workers = 1` como único valor seguro en host mixto (`MemAvailable ~4,57 GiB`), `workers = 2` reservado a hosts dedicados con `MemAvailable >= 5 GiB` verificados. |
| `F-07` | `docs/security/licenses_and_privacy.md` (§4.1) | Añadida tabla «Matriz de datasets y corpus» con Common Voice CC0, VCTK CC-BY-4.0, MLS CC-BY-4.0, Sharvard CC-BY-3.0, LibriVox/Voice-Zero CC0 y exclusión explícita de Expresso/EARS CC-BY-NC-4.0 y de los sets de Voxmancer como corpus TTS. |
| `F-08` | `docs/validation.md`, `docs/benchmarks/m0/host_fingerprint.json` | Corregidas rutas a `docs/benchmarks/m0/m0_probe_report.md` y `docs/benchmarks/m1/...`; redactado `root=UUID=<REDACTED>` (2 ocurrencias) en `turbostat_details` sin alterar métricas y añadido `"sanitization_note": "Kernel cmdline root partition UUID redacted for repository hygiene."`. |
| `F-09` | `docs/architecture.md` (§7, item 8) | Añadidos los 4 grupos de casos límite para *golden tests* M1–M3: apócope/concordancia y ordinales; romanos y abreviaturas; versiones/IPs/rutas/negativos/rangos; expansión de longitud frente a `MAX_TOKEN_PER_CHUNK = 50` coordinada con fronteras prosódicas. |

### 2.2. Otros cambios M0-T5

- `AGENTS.md`: estado actualizado (M0-T4 completada, M0-T5 aplicada, M0-T6 y aprobación
  pendientes) y directiva de recursos del propietario registrada en §2.
- `docs/project_status.md`: M0-T4/M0-T5/M0-T6 en la tabla de tareas, B-01 y próximos
  pasos actualizados, mapa de documentación con `docs/reviews/m0-audit.md`.
- `docs/milestones/m0-research-and-architecture.md`: estado, dependencias,
  entregables, M0-AC-07, plan de pruebas y evidencias actualizados.
- `README.md`: estado público y enlace a `docs/reviews/m0-audit.md`.
- `docs/reviews/.gitkeep`: eliminado (`git rm`); el directorio queda representado por
  `docs/reviews/m0-audit.md`.

### 2.3. Verificaciones automáticas M0-T5

Se re-ejecutaron tras las ediciones:

- **JSON/JSONC:** 10 ficheros JSON y `.opencode/opencode.jsonc` válidos (comentarios
  `//` eliminados respetando cadenas); todas las reglas `deny` requeridas presentes
  y ninguna regla `allow` para `git push`.
- **Enlaces Markdown:** 83 enlaces relativos en 18 ficheros Markdown
  (`README.md`, `AGENTS.md`, `docs/**/*.md`): 100 % resuelven a ficheros existentes
  dentro del repositorio.
- **Git:** `git ls-files` sin `.wav`, `.mp3`, `.flac`, `.pcm`, `.safetensors`,
  `.onnx`, `.gguf`, `.pt`, `.env` ni secretos; `docs/reviews/.gitkeep` eliminado.
- **Consistencia numérica M0:** `S_CAST` = 6 casos y `S_TECH` = 6 casos en
  `voxmancer_probe.json`; los 12 casos Rust de `probe_results.json` coinciden con
  sus filas de `m0_probe_report.md` (`internal_rtf`, `internal_rtfx`,
  `peak_rss_mb`); Castilian FP32 `internal_rtfx` = `1.1737`/`1.1740` y Q8_0 =
  `2.6866`/`2.9212`; ADR 0002 usa `~1.17` (`1.1737–1.1740`) y `2.69–2.92`.
- **Roadmap:** 11 hitos M0–M10 con las 10 secciones numeradas.
- **Sanitización:** 0 ocurrencias del UUID original en `host_fingerprint.json`;
  2 ocurrencias de `root=UUID=<REDACTED>` y `sanitization_note` presente.
- **Git final:** verificado `git status` limpio y `git log --oneline --stat
  main..HEAD` en la entrega de M0-T5 (commits locales en
  `m0/research-architecture`, sin tocar `main` ni hacer `git push`).

---

## 3. Re-verificación M0-T6 (Gemini 4 Carbon — `PASS`)

- **Estado:** **`PASS`** (`0` hallazgos abiertos; `9/9` remediaciones `F-01`..`F-09`
  verificadas).
- **Auditor:** Gemini 4 Carbon (`gemini-4-carbon`, Antigravity), ejecutado con
  `thought_level: "medium"` siguiendo la directiva de gestión de recursos del
  propietario (2026-12-18).
- **Fecha de ejecución:** 2026-12-18.
- **Rama y commits verificados:** `m0/research-architecture` en `b23cd7f` (commits
  `ccab307` y `b23cd7f` desde `af1fa5a`), con `main` intacto en
  `a78f45546a4b4b4df2e49ad0c9cc976af7d09c87`.
- **Veredicto M0-T6:** **`PASS`**.
- **Comprobaciones y resultado:**
  - `9/9` hallazgos `F-01`..`F-09`: **`VERIFIED`**.
  - Directiva de recursos del propietario registrada en `AGENTS.md` §2 y trazabilidad
    en `docs/reviews/m0-audit.md` (sin `docs/reviews/.gitkeep`): **`VERIFIED`**.
  - Cero regresiones: `5` ficheros JSON/JSONC válidos + precedencia denylist
    `.opencode/opencode.jsonc`, `83/83` enlaces Markdown relativos válidos en `18`
    ficheros, `2/2` diagramas Mermaid sintácticamente limpios, `11` hitos × `10`
    secciones (`110` subsecciones) en `docs/roadmap.md`, `24` ficheros limpios en
    `git ls-files`.
- **Nota menor no bloqueante:** M0-T6 observó que la descripción histórica de `F-08` en
  la tabla §1.1 de este archivo conservaba el literal antiguo del UUID de partición
  raíz; quedó redactado a `root=UUID=<REDACTED>` en este commit final de cierre técnico.

---

## 4. Aprobación técnica de Orchestrator (Neon) y cierre formal de M0

- **Fecha:** 2026-12-18.
- **Decisión técnica (Neon):** **Aceptación técnica de M0 concedida** tras inspección
  directa de las evidencias brutas de M0-T1, la auditoría de Voxmancer y licencias
  M0-T2, la corrección del parser multi-chunk de Rust en
  `docs/benchmarks/m0/probe_results.json`, la auditoría independiente M0-T4
  (`PASS_WITH_MINOR_NOTES`) y la re-verificación independiente M0-T6 (`PASS`).
- **Cierre formal y apertura de M1 (Javier, 2026-12-18):** El propietario aprobó
  `Q-001`..`Q-008` junto con 8 directivas adicionales en
  [ADR 0004](../decisions/0004-m0-approval-and-m1-authorization.md), declarando M0
  formalmente cerrado y autorizando el inicio inmediato de M1 en la rama
  `m1/cpu-prototype` (`main`, `push`, `merge`, tags y releases siguen restringidos).
