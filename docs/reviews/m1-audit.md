# Auditoría M1 y trazabilidad de remediación

**Hito:** M1 — Prototipo CPU de síntesis castellana.
**Tareas cubiertas:** M1-T3a (revisión arquitectónica previa), M1-T3 (auditoría
independiente), M1-T4 (remediación de hallazgos LOW), M1-T5 (re-verificación
independiente `PASS`) y aprobación técnica condicionada de Orchestrator (Neon).
**Fecha:** 2026-12-18.
**Rama de trabajo:** `m1/cpu-prototype` (`main` intacto en
`a78f45546a4b4b4df2e49ad0c9cc976af7d09c87`; solo commits locales, sin `git push`,
merge, tags ni reescritura de historia).
**Estado de M1:** **CERRADO Y APROBADO (2026-12-18; ver
[ADR 0005](../decisions/0005-m1-approval-baseline-and-m2-authorization.md)).** La
re-verificación independiente **M1-T5** (`GLM 5.3 Flash`, `nan/glm5.3-flash`,
`variant: "high"`, sobre `3d9f2b1`) devolvió **`PASS`** (`5/5` remediaciones
`M1-F01`..`M1-F05` `VERIFIED`, `0` hallazgos abiertos, `0` regresiones),
Orchestrator (Neon) otorgó la aprobación técnica y el Product Owner (Javier) cerró
formalmente M1 resolviendo `M1-AC-10` (aprobación cualitativa) y `M1-AC-11`
(combinación B+C), estableciendo `M1-E01` como primera línea base reproducible y
autorizando el inicio inmediato de **M2** en `m2/text-norm-and-api`.

**Integridad de la evidencia `M1-E01`:** no se re-ejecutó el benchmark ni se alteraron
`results.jsonl`, `warmups.jsonl`, `fingerprint.json`, `quality_summary.json`, los 18
WAVs ni `blind_key.json` de `artifacts/m1/`. La hoja ciega
[`human_listening_sheet.md`](../benchmarks/m1/human_listening_sheet.md) permanece
intacta en estado `pendiente_escucha_humana`.

---

## 1. Revisión arquitectónica previa M1-T3a (Neon → DeepSeek)

- **Origen:** revisión arquitectónica de Orchestrator (Neon) y aplicación por DeepSeek
  V4 Flash (`nan/deepseek-v4-flash`, OpenCode / NaN) en los commits `7cc9ecb` y
  `fbf0f7b` sobre `m1/cpu-prototype`, antes de la auditoría independiente M1-T3.
- **Alcance:** cerrar riesgos de seguridad, integridad de artefactos, normalización de
  texto y metodología de scoring detectados tras M1-E01 sin re-ejecutar el benchmark
  ni tocar la evidencia medida.
- **Correcciones aplicadas:**
  - **SSRF por cabecera `Host`:** `voice_url_base` se deriva exclusivamente de
    loopback local y del puerto del servidor en scope, nunca de `Host`/`base_url`; el
    adaptador Rust valida `voice_url` con `validate_internal_voice_url`
    (`invalid_voice_url`) y rechaza hosts externos, traversal, query, fragment y
    credenciales.
  - **Fail-closed fuera de loopback:** `voxforge serve` rechaza hosts no loopback con
    código de salida `2` (sin autenticación completa en M1).
  - **Proxies ignorados:** todos los clientes HTTP internos del adaptador Rust usan
    `trust_env=False` para que `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY` no intercepten
    tráfico loopback.
  - **Integridad de artefactos:** copias siempre con `shutil.copyfile` (sin hardlink
    ni inodos compartidos con cachés) y descargas solo `https://` con corte al superar
    `size_bytes` del manifiesto.
  - **`text_norm` 0.1.1:** enteros `≥ 10⁹` leídos dígito a dígito sin excepción en la
    API HTTP y nueva regla `paths` para rutas POSIX (`/datos/Voxforge` →
    `barra datos barra vóxforch`) sin romper fechas, unidades ni URLs.
  - **Scoring dual no circular:** `quality_summary.json` y
    [`m1_report.md`](../benchmarks/m1/m1_report.md) regenerados desde la caché ASR de
    212 transcripciones con `orthographic` (principal no circular, frente a
    `raw_text`) y `spoken_canonical` (simétrica, `normalize_spanish` en ambos lados);
    la antigua `asymmetric_vs_spoken_ref` queda solo como diagnóstico legado.
- **Resultado de la revisión:** correcciones integradas en `fbf0f7b`, que es la base
  auditada por M1-T3.

---

## 2. Auditoría independiente M1-T3 (GLM 5.3 Flash)

- **Auditor:** **GLM 5.3 Flash** (`nan/glm5.3-flash`, OpenCode / NaN), ejecutado con
  `variant: "xhigh"`.
- **Objeto auditado:** rama `m1/cpu-prototype` en `fbf0f7b` (incluye `7cc9ecb`).
- **Fecha:** 2026-12-18.
- **Veredicto:** **`PASS_WITH_MINOR_NOTES`**.
- **Severidad:** `CRITICAL: 0`, `HIGH: 0`, `MEDIUM: 0`, `LOW: 5`
  (`M1-F01`..`M1-F05`) e informativo `M1-F06 (INFO)`.
- **Comprobaciones cuantitativas verificadas por la auditoría:**
  - `205` tests unitarios/contrato en verde y `8` tests de integración reales en
    verde.
  - Reconciliación numérica del `100 %` entre el informe y los JSON/evidencias en
    ~40 métricas verificadas.
  - `P02_S_TECH` WER ortográfica `0,74` → `0,16` (`−78,4 %`); canónica `0,80` →
    `0,147` (`−81,6 %`).
  - Q8_0 vs FP32 ΔWER `0,0053`.
  - Perfil eco Spanish 6L Q8_0: `VmHWM` `631,32 MB` frente a RSS estable máximo
    `506,00 MB`; umbral `600 MB` sin cambios.

### 2.1. Hallazgos M1-F01..M1-F06

| ID | Severidad | Área | Hallazgo | Corrección requerida |
|---|---|---|---|---|
| `M1-F01` | LOW | Informe M1 §6 | El emparejamiento `spoken_reference` se mostraba como `12/12` sin precisar la versión del normalizador; bajo `0.1.1` es `11/12` por la expansión de ruta POSIX en `P07_TECH_NET_VER`. | Precisar que es `12/12` bajo el normalizador `0.1` (con el que se generaron los WAVs de `M1-E01` y la hoja de escucha ciega) y `11/12` bajo `0.1.1` únicamente por la regla `paths` (`/datos/Voxforge` → `barra datos barra vóxforch`). |
| `M1-F02` | LOW | `text_norm` / URLs | `normalize_spanish("ve a https://example.com/ruta/x")` producía `"ve a hache te te pe ese: //example. com/ruta/x"` por colisión con diccionario/versiones/espaciado. | Añadir protección explícita de URLs `https?://[^\s]+` antes de las reglas que las fragmentan, preservarlas intactas y cubrirlas con golden tests junto a rutas POSIX, fechas y siglas. |
| `M1-F03` | LOW | Informe M1 §4 | El conteo de ficheros de `git ls-files` (`65`) aparecía sin marca temporal y podía derivar con commits posteriores. | Etiquetar el conteo como instantánea del cierre del run `M1-E01` (`archivos rastreados al cierre del run M1-E01=65; binarios=[]; rutas ignoradas rastreadas=[]`). |
| `M1-F04` | LOW | Gobernanza / referencias | `AGENTS.md` no registraba la directiva del propietario de usar GLM 5.3 Flash para validación y auditoría independiente habitual; las referencias al auditor de `M1-T3` citaban aún a Gemini 4 Carbon. | Añadir GLM 5.3 Flash (`nan/glm5.3-flash`) y la directiva del propietario en `AGENTS.md` §2; actualizar referencias en el informe, el plan M1 y `docs/project_status.md` reflejando que `M1-T3` fue de GLM 5.3 Flash (`variant: "xhigh"`) y `M1-T5` también le corresponde, con aprobación final de Neon. |
| `M1-F05` | LOW | API / IPv6 loopback | `voice_url_base` siempre construía `http://127.0.0.1:<puerto>` aunque el servidor estuviera ligado a IPv6 loopback `::1`. | Construir `http://[::1]:<puerto>` cuando el host ligado sea IPv6 loopback (scope o `cfg.host`) manteniendo la prohibición de derivar host de `request.base_url`/`Host`; confirmar que `validate_internal_voice_url` acepta `http://[::1]:<puerto>/internal/voices/<name>.safetensors` y añadir tests con y sin cabecera maliciosa `Host: evil.attacker.com:9999`. |
| `M1-F06` | INFO | Evidencias / estado | Observación informativa sin acción requerida: la reconciliación numérica del informe frente a JSON/evidencias es coherente y `M1-AC-10`/`M1-AC-11` se reportan honestamente como pendientes/no cumplidos sin ocultar el `VmHWM` de 6L. | Sin acción; mantener la trazabilidad y no declarar M1 cerrado hasta `M1-T5`, escucha humana y aprobación. |

### 2.2. Tabla independiente de criterios M1-AC-01..M1-AC-12

Valores verificados por M1-T3 sobre `fbf0f7b` (la evidencia `M1-E01` no se modificó).

| ID | Criterio | Evidencia verificada | Veredicto M1-T3 |
|---|---|---|---|
| `M1-AC-01` | Motor Rust fuera de proceso en loopback; API sin imports de motores | `imports_ok=True`, `offenders=[]`; `process_kind=resident_server`, `loopback_only=True`; test de imports AST/`sys.modules` en verde. | PASS automático |
| `M1-AC-02` | Carga sin token con hashes fijados y voz Castilian específica | `binary_sha256_match=True`, `castilian_weights_match=True`, `spanish_weights_match=True`, `voice_manifest_matches_model_config_source_state=True`, `voice_state_exported_specifically_for_castilian=True`; `repo_hygiene=True` (instantánea del run: 65 ficheros rastreados, 0 binarios). | PASS automático |
| `M1-AC-03` | Streaming real, TTFA al primer PCM, cabeceras y backpressure | `streaming_api.ok=True` (165 muestras; primer chunk antes de completar y cabeceras coherentes al 100 %; delta máx cabecera-cliente `0.010739 s`), `pcm_streaming.ok=True`, `slow_reader.ok=True` (timeout `21.6037 s`, drain 0,5 s, métrica +1, siguiente petición OK, mismo PID); `P01_S_CAST` p50 TTFA `0.238960 s` ≤ 2,0 s. | PASS automático |
| `M1-AC-04` | Cancelación por desconexión y cero procesos huérfanos | Latencia de cancelación `0.032032 s` ≤ 500 ms; `active_requests_cleared=True`; siguiente petición `200`; `worker_pid_unchanged=True`; huérfanos `[]`. | PASS automático |
| `M1-AC-05` | `text_norm` desacoplado, reglas y diccionarios; golden tests | `spoken_reference` `12/12` bajo normalizador `0.1`; diccionario configurable `tools/bench/m1_custom_dictionary.json`; `205` tests unitarios/contrato en verde (incluidos golden de `text_norm`). | PASS automático |
| `M1-AC-06` | Mejora medible en `S_TECH` con ASR auxiliar | `P02_S_TECH` ortográfica `0,74` → `0,16` (reducción `−78,4 %`); canónica `0,80` → `0,147` (reducción `−81,6 %`); umbral auxiliar ≤0,30 y reducción ≥50 % cumplido en ambas métricas limpias; confirmación humana pendiente (`M1-AC-10`). | PASS auxiliar (confirmación humana pendiente) |
| `M1-AC-07` | CLI y servicio mínimos; WAV 24 kHz mono s16le con RMS no nulo | `cli.ok=True` (rc 0, WAV válido), `pcm_streaming.ok=True`, `233` WAVs validados, todos 24 kHz mono s16le con RMS no nulo. | PASS automático |
| `M1-AC-08` | Benchmark reproducible con manifiesto, fingerprint, 5 reps, frío/caliente, energía null | `warmups=3`, `repetitions=5`, `seed=1234`, `bootstrap_seed=20261218`, `bootstrap_resamples=1000`; 212 filas medidas y 21 calentamientos aparte; `errors=0`; `energy_j=null` con `energy_reason=no_permission`. | PASS automático |
| `M1-AC-09` | Funcionamiento offline verificado con red bloqueada/`HF_HUB_OFFLINE=1` | `offline.ok=True`; `strace_available=True`; `external_connect_attempts=[]`; `HF_HUB_OFFLINE=1`; proxy inválido `http://127.0.0.1:9`. | PASS automático |
| `M1-AC-10` | Evaluación dual completa: ASR + escucha humana (FP32 vs Q8_0, distinción θ/s) | ASR auxiliar sobre 212 muestras desde caché (212 `cache_hits`); pack ciego de 18 muestras y 9 pares; hoja en `pendiente_escucha_humana`; sin puntuaciones humanas inventadas. | PENDIENTE (`pendiente_escucha_humana`) |
| `M1-AC-11` | Presupuesto de recursos: RSS 24L ≤2 GB, 6L ≤600 MB, API <200 MB, MemAvailable ≥1 GiB | 24L Q8 peak `1748,31 MB` ≤ 2048 MB; API RSS máx `83,21 MB` < 200 MB; `MemAvailable` mín `2821,4 MB` ≥ 1024 MB; **6L Q8 `VmHWM` `631,32 MB` > 600 MB** (RSS estable máximo `506,00 MB`, pico transitorio de cuantización al arranque). Umbral `600 MB` sin cambios. | NO CUMPLE con `VmHWM` (documentado; decisión del propietario pendiente) |
| `M1-AC-12` | Documentación, evidencias, higiene y revisión QA/auditoría independiente | Informe generado desde JSON, fingerprint, resultados, hoja humana, scripts, `205` unit/contrato y `8` integración en verde, `git ls-files` sin binarios/un UUID raíz y reconciliación del `100 %` en ~40 métricas. M1-T3 `PASS_WITH_MINOR_NOTES`; 5 LOW remediados en M1-T4; re-verificación M1-T5 pendiente. | PARCIAL — `pendiente_reverificación_M1-T5` y aprobación |

### 2.3. Comprobaciones ejecutadas por GLM 5.3 Flash

- Inspección de `src/voxforge` (API, adaptador Rust, `text_norm`, artefactos, CLI),
  tests unitarios/contrato e integración real, `tools/bench/*` y documentos vivos.
- Reconciliación numérica del informe M1 frente a `fingerprint.json`, `summary.json`,
  `quality_summary.json` y `results.jsonl`/`warmups.jsonl` (100 % en ~40 métricas),
  incluyendo `P02_S_TECH`, Q8_0 vs FP32 y presupuesto de recursos.
- Verificación de integridad de `M1-E01`: sin regeneración de WAVs ni cambios en
  `fingerprint.json`, `results.jsonl`, `warmups.jsonl`, `quality_summary.json`,
  `blind_key.json` o `human_listening_sheet.md`.
- Revisión de la denylist de Git, ausencia de binarios/secretos y estado abierto de M1
  sin autoconcesión de cierre.

---

## 3. Trazabilidad de la remediación M1-T4 (DeepSeek V4 Flash)

- **Implementador:** DeepSeek V4 Flash (`nan/deepseek-v4-flash`, OpenCode / NaN).
- **Fecha:** 2026-12-18.
- **Modo:** trabajo directo sin subagentes; solo commits locales pequeños en inglés
  imperativo en `m1/cpu-prototype`; sin tocar `main`, sin `git push`, merge, tags,
  `reset --hard`, `rebase` ni `sudo`.
- **Integridad:** `M1-E01` no se re-ejecutó; `results.jsonl`, `warmups.jsonl`,
  `fingerprint.json`, `quality_summary.json`, los 18 WAVs y `blind_key.json` quedaron
  intactos. `M1-AC-10` sigue `pendiente_escucha_humana` y `M1-AC-11` mantiene el
  umbral `600 MB` sin cambios.

| Hallazgo | Archivos modificados | Cambio aplicado y prueba |
|---|---|---|
| `M1-F01` | `tools/bench/report_m1.py`, `docs/benchmarks/m1/m1_report.md` | Nota de trazabilidad exacta en §6: `12/12` bajo normalizador `0.1` (WAVs de `M1-E01` y hoja ciega) y `11/12` bajo `0.1.1` únicamente por la expansión de `/datos/Voxforge` en `P07_TECH_NET_VER` mediante la regla `paths`; informe regenerado desde JSON sin tocar la evidencia del run. Verificado además que solo `P07_TECH_NET_VER` difiere al normalizar el corpus con `0.1.1` (`11/12`). |
| `M1-F02` | `src/voxforge/text_norm/rules.py`, `tests/unit/test_text_norm.py` | `URL_RE = https?://[^\s]+` protege URLs con marcadores temporales privados justo después de normalizar espacios y antes de abreviaturas/diccionario/rutas/versiones/espaciado; se restauran intactas al final. Golden tests nuevos: `https://example.com/ruta/x`, `http://localhost:8000/health`, URL junto a fecha/sigla/ruta POSIX y URL con puerto/query/fecha; test de trazabilidad (`urls` en `applied_rules`, sin `paths`). Los 205 tests previos siguen pasando y se añaden los nuevos casos. |
| `M1-F03` | `tools/bench/report_m1.py`, `docs/benchmarks/m1/m1_report.md` | Fila de higiene de repositorio en §4 etiquetada como instantánea del cierre del run: `archivos rastreados al cierre del run M1-E01=65; binarios=[]; rutas ignoradas rastreadas=[]`. |
| `M1-F04` | `AGENTS.md`, `tools/bench/report_m1.py`, `docs/benchmarks/m1/m1_report.md`, `docs/milestones/m1-cpu-prototype-plan.md`, `docs/project_status.md`, `docs/reviews/m1-audit.md` | `AGENTS.md` §2 añade la fila de GLM 5.3 Flash (`nan/glm5.3-flash`, OpenCode / NaN), la directiva vigente del propietario (2026-12-18) y conserva la directiva histórica M0 de Gemini 4 Carbon. Informe, plan y estado reflejan que `M1-T3` fue ejecutada por GLM 5.3 Flash (`variant: "xhigh"`) con `PASS_WITH_MINOR_NOTES` (`0 CRITICAL/HIGH/MEDIUM`, `5 LOW` remediados en `M1-T4`) y que `M1-T5` corresponde a GLM 5.3 Flash, con aprobación técnica final de Orchestrator (Neon). |
| `M1-F05` | `src/voxforge/api/app.py`, `tests/contract/test_speech_api.py`, `tests/contract/test_rust_pocket_contract.py` | `voice_url_base` construye `http://[::1]:<puerto>` si el host del servidor en scope o `cfg.host` es `::1`, y `http://127.0.0.1:<puerto>` en IPv4 loopback, sin usar nunca `Host`/`base_url`. Tests de API con uvicorn ligado a `::1` y voz no por defecto, con y sin cabecera `Host: evil.attacker.com:9999`, verificando que el motor recibe `voice_url=http://[::1]:<puerto>/internal/voices/roberto.safetensors`. Tests de contrato confirman que `validate_internal_voice_url` acepta `http://[::1]:<puerto>/internal/voices/a.safetensors` y sigue rechazando hosts externos (incluido IPv6 no loopback), traversal, query, fragment y credenciales. |

**Nota de ubicación de tests:** los tests de API y contrato del adaptador Rust viven
en `tests/contract/test_speech_api.py` y `tests/contract/test_rust_pocket_contract.py`
en este repositorio (la estructura real separa `tests/unit/` y `tests/contract/`).

---

## 4. Re-verificación independiente M1-T5 y aprobación técnica condicionada

- **Auditor:** **GLM 5.3 Flash** (`nan/glm5.3-flash`, OpenCode / NaN,
  `variant: "high"`, modo solo lectura estricto, sin subagentes).
- **Objeto verificado:** rama `m1/cpu-prototype`, rango `fbf0f7b..3d9f2b1`
  (4 commits: `0bb36db`, `d71953e`, `92984f0`, `3d9f2b1`).
- **Fecha:** 2026-12-18.
- **Veredicto M1-T5:** **`PASS`** (`0` hallazgos abiertos; `5/5` remediaciones
  `M1-F01`..`M1-F05` `VERIFIED`; `m1-audit.md`, integridad `M1-E01` y
  regresiones/higiene `VERIFIED`).

| Ítem | Estado M1-T5 | Evidencia verificada por GLM 5.3 Flash |
|---|---|---|
| `M1-F01` (`12/12` vs `11/12`) | `VERIFIED` | [`m1_report.md`](../benchmarks/m1/m1_report.md) §6 y [`report_m1.py`](../../tools/bench/report_m1.py) precisan `12/12` bajo `0.1` (`M1-E01` WAVs y hoja ciega) frente a `11/12` bajo `0.1.1` únicamente por `P07_TECH_NET_VER` / regla `paths`. |
| `M1-F02` (URLs en `text_norm`) | `VERIFIED` | [`rules.py`](../../src/voxforge/text_norm/rules.py) preserva `URL_RE = https?://[^\s]+` intactas con puertos, query, fragment y mayúsculas sin afectar fechas, unidades SI, rutas POSIX ni siglas; tests nuevos en [`test_text_norm.py`](../../tests/unit/test_text_norm.py). |
| `M1-F03` (instantánea §4) | `VERIFIED` | `m1_report.md` §4 etiqueta `archivos rastreados al cierre del run M1-E01=65; binarios=[]; rutas ignoradas rastreadas=[]`. |
| `M1-F04` (gobernanza) | `VERIFIED` | [`AGENTS.md`](../../AGENTS.md) §2 registra GLM 5.3 Flash (`nan/glm5.3-flash`) y la directiva 2026-12-18 (conservando el histórico M0); informe, plan M1 y estado mantienen M1 abierto y alineado. |
| `m1-audit.md` | `VERIFIED` | Registro íntegro de `M1-T3a`, `M1-T3` (`PASS_WITH_MINOR_NOTES`), `M1-T4` y bloque reservado intacto antes de cerrarse `M1-T5`. |
| `M1-F05` (IPv6 loopback) | `VERIFIED` | [`app.py`](../../src/voxforge/api/app.py) deriva `http://[::1]:<puerto>` desde scope/`cfg.host` sin leer `Host`; [`rust_pocket.py`](../../src/voxforge/engines/rust_pocket.py) acepta `[::1]` y rechaza hosts externos, traversal, credenciales, query, fragment, HTTPS y subrutas; tests en [`test_speech_api.py`](../../tests/contract/test_speech_api.py) y [`test_rust_pocket_contract.py`](../../tests/contract/test_rust_pocket_contract.py). |
| Integridad `M1-E01` | `VERIFIED` | `git diff fbf0f7b..3d9f2b1 -- docs/benchmarks/m1/M1-E01/ docs/benchmarks/m1/human_listening_sheet.md` vacío; `M1-AC-10` en `pendiente_escucha_humana` y `M1-AC-11` con umbral `600 MB` sin cambios. |
| Regresiones / higiene | `VERIFIED` | `pytest -m "not integration" -q`: **224 passed** (`224/232` recogidos, `8` integración deseleccionados); `ruff check` + `ruff format --check` (`40` ficheros); `mypy src/voxforge` (`21` ficheros, 0 errores); `0` enlaces rotos; JSON/JSONC válidos; `0` UUID raíz; `0` binarios en `82` ficheros rastreados; `main` intacto en `a78f45546a4b4b4df2e49ad0c9cc976af7d09c87`; `git status` limpio. |

- **Observaciones informativas no bloqueantes (GLM 5.3 Flash):**
  - El campo de metadatos `chunks` en `NormalizationResult` divide las URLs por los puntos (`"https://example."` / `"com/ruta/x"`), lo que no afecta a la síntesis porque [`service.py`](../../src/voxforge/synthesis/service.py) consume `normalized.normalized_text` (que preserva la URL íntegra).
  - Los marcadores temporales privados `\x00` + PUA usados al proteger URLs son aceptables para M1 (solo colisionarían si la entrada incluyera esos códigos privados).

### 4.1. Aprobación técnica condicionada — Orchestrator (Neon) (2026-12-18)

- **Resolución técnica:** todas las puertas técnicas, de seguridad, reproducibilidad y auditoría independiente de M1 (`M1-T1`..`M1-T5`) quedan **técnicamente aprobadas por Orchestrator (Neon)** sobre `m1/cpu-prototype` (`M1-AC-01`..`AC-09`, `M1-AC-12`, y verificación objetiva/ASR de `M1-AC-06` y FP32 vs Q8_0).
- **Condición abierta (`M1-AC-10`):** `pendiente_escucha_humana` — escucha ciega de `artifacts/m1/listening_pack/SAMPLE_01.wav`..`SAMPLE_18.wav` con hoja [`human_listening_sheet.md`](../benchmarks/m1/human_listening_sheet.md) intacta.
- **Condición abierta (`M1-AC-11`):** decisión del propietario sobre el perfil eco Spanish 6L Q8_0 (`VmHWM` pico transitorio de cuantización `631,32 MB` > `600 MB`, frente a RSS estable máximo `506,00 MB`; el resto del presupuesto —24L Q8 `1748,31 MB ≤ 2048 MB`, API `83,21 MB < 200 MB`, `MemAvailable` mín `2821,4 MB ≥ 1024 MB`— cumple).
- **Cierre formal de M1 y apertura de M2:** ejecutado por Javier el 2026-12-18 (ver §4.2 y [ADR 0005](../decisions/0005-m1-approval-baseline-and-m2-authorization.md)).

### 4.2. Cierre formal del Product Owner (Javier, 2026-12-18)

- **Aceptación general:** aceptados la aprobación técnica de M1, los resultados
  experimentales reproducibles `M1-E01` y el veredicto **`PASS`** de `M1-T5` (GLM 5.3
  Flash).
- **`M1-AC-10`:** cerrado mediante **aprobación cualitativa del Product Owner** tras
  escuchar las muestras proporcionadas; sin inventar puntuaciones individuales, MOS ni
  preferencias. Se conservan muestras, hoja ciega y `blind_key.json` como evidencias
  experimentales; nuevas evaluaciones auditivas serán obligatorias ante cambios
  significativos en modelos, cuantizaciones, normalización o runtime.
- **`M1-AC-11` (combinación B + C):** conservando el criterio original (`≤ 600 MB`), la
  desviación (`VmHWM` `631,32 MB` al cuantizar en carga frente a `506,00 MB` RSS
  estable), se fija límite provisional `VmHWM ≤ 700 MB` al arranque, RSS estable
  `≤ 600 MB` y objetivo de optimización en **M3** `VmHWM ≤ 600 MB` (investigando GGUF
  precuantizados, cuantización offline, reducción de copias temporales, `mmap`,
  cuantizaciones Q4/Q5/Q6/Q8, precisiones mixtas por capa/componente y consumo RAM en
  arranque e inferencia frente a `M1-E01`). No se relajan otros criterios.
- **Autorización de M2 y línea base:** M1 **CERRADO Y APROBADO**; rama
  `m2/text-norm-and-api` autorizada desde el estado aceptado de M1; `main`, `push`,
  `merge`, tags y releases restringidos.
