# Informe final de cierre M1 — Prototipo CPU de síntesis castellana

- **Estado:** **CERRADO Y APROBADO (2026-12-18; ver [ADR 0005](../decisions/0005-m1-approval-baseline-and-m2-authorization.md))**
- **Rama de ejecución y cierre:** `m1/cpu-prototype` (derivada de M0 `3012dd0`; `main` intacto en `a78f45546a4b4b4df2e49ad0c9cc976af7d09c87`)
- **Experimento reproducible de referencia:** `M1-E01` (`run_id` `2026-12-18T13-43-40Z`)
- **Auditoría independiente:** **GLM 5.3 Flash** (`nan/glm5.3-flash`, `M1-T3 PASS_WITH_MINOR_NOTES`, `M1-T5 PASS` sobre `3d9f2b1`)
- **Aprobación técnica y formal:** Orchestrator (Neon) y Product Owner (Javier), 2026-12-18

---

## 1. Resumen ejecutivo

El hito **M1** ha demostrado con código auditable, pruebas de integración reales y mediciones reproducibles en CPU (`M1-E01`) que Voxforge sintetiza castellano peninsular por encima de tiempo real (`2,89x` interno y `wall_rtf` `0,3435` en Castilian 24L Q8_0), completamente offline tras la instalación por SHA-256 sin `HF_TOKEN`, con motor Rust fuera de proceso en loopback, streaming real al primer byte PCM (`ttfa_s` mediana `0,261 s`), timeout de drenaje ante lectores lentos, cancelación en `0,032 s` con cero procesos huérfanos, y una reducción medida de WER en texto técnico (`P02_S_TECH`) del `78,4 %` ortográfico (`0,7400 → 0,1600`) mediante `text_norm` desacoplado.

---

## 2. Estado final de criterios de aceptación (`M1-AC-01`..`M1-AC-12`)

| ID | Criterio | Evidencia verificada | Estado final |
|---|---|---|---|
| `M1-AC-01` | Motor Rust fuera de proceso en loopback; API sin imports de motores | `imports_ok=True`; `process_kind=resident_server`; `0` matches `torch`/`transformers`/`onnxruntime`/`torchao`/`pocket_tts` en `src/voxforge` | **Cerrado (verificado)** |
| `M1-AC-02` | Carga sin `HF_TOKEN` con SHA-256 fijados y voz Castilian específica (F-01) | 4 manifiestos JSON; `verify_file` fail-closed; copias aisladas sin `os.link`; `alba_castilian24l.safetensors` exportado con `castilian-24l` | **Cerrado (verificado)** |
| `M1-AC-03` | Streaming real, TTFA al primer PCM, retención de cabeceras, contrato 422 y backpressure | 165 muestras WAV + PCM streaming; TTFA `P01_S_CAST` `0,239 s` (`≤ 2,0 s`); `slow-reader` drain timeout libera worker; SSRF `Host` + IPv6 `[::1]` mitigados | **Cerrado (verificado)** |
| `M1-AC-04` | Cancelación por desconexión y cero procesos huérfanos | Latencia medida `0,0320 s` (`≤ 500 ms`); siguiente petición `200`; mismo PID; `huérfanos=[]` | **Cerrado (verificado)** |
| `M1-AC-05` | `text_norm` desacoplado, reglas `es-ES`, diccionarios y golden tests | Desacoplado (`test_imports.py`), diccionarios JSON/YAML, `12/12` bajo `0.1` (`M1-E01`) y `11/12` + rutas POSIX/URLs/enteros `≥ 10⁹` en `0.1.1` | **Cerrado (verificado)** |
| `M1-AC-06` | Mejora medible en `S_TECH` con ASR auxiliar (sin circularidad) | `P02_S_TECH`: WER ortográfica `0,7400 → 0,1600` (`−78,4 %`); canónica simétrica `0,8000 → 0,1474` (`−81,6 %`) | **Cerrado (verificado)** |
| `M1-AC-07` | CLI y servicio mínimos; WAV 24 kHz mono s16le con RMS no nulo | `voxforge synth` (`rc=0`), PCM streaming válido, `233/233` WAVs validados con `ffprobe`/`volumedetect` | **Cerrado (verificado)** |
| `M1-AC-08` | Benchmark reproducible (`3` warmups, `5` reps, frío/caliente, dispersión, energía `null`) | `M1-E01`: `212` medidas + `21` warmups, seed `1234`, IC95 bootstrap seed `20261218`, `0` errores, `energy_j=null` (`no_permission`) | **Cerrado (verificado)** |
| `M1-AC-09` | Funcionamiento offline verificado y `trust_env=False` | `strace` con `HF_HUB_OFFLINE=1` y proxies inválidos: `0` `connect()` externos; `serve` fail-closed fuera de loopback | **Cerrado (verificado)** |
| `M1-AC-10` | Evaluación dual: ASR auxiliar + escucha humana (incl. FP32 vs Q8_0 y `/θ/` vs `/s/`) | ASR en `212` muestras; **Q8_0 vs FP32** ΔWER `0,0053`, `0` clips/silencios. **Cierre por aprobación cualitativa del Product Owner** tras escuchar las muestras (`18` WAV ciegos, hoja y `blind_key.json` conservados intactos; cero puntuaciones/MOS inventados; nuevas escuchas obligatorias ante cambios futuros) | **Cerrado (aprobación cualitativa PO)** |
| `M1-AC-11` | Presupuesto de memoria (`24L ≤ 2 GB`, `6L ≤ 600 MB`, `API < 200 MB`, `MemAvailable ≥ 1 GiB`) | `24L Q8` `1748,31 MB ≤ 2048 MB`; `API` `83,21 MB < 200 MB`; `MemAvailable` mín `2821,4 MB ≥ 1024 MB`. **Desviación 6L documentada:** criterio original `≤ 600 MB`; observado `VmHWM` pico de arranque `631,32 MB` (cuantización FP32→Q8_0 en carga) frente a RSS estable máx. `506,00 MB`. **Resolución PO (B+C):** límite provisional arranque `VmHWM ≤ 700 MB`, RSS estable `≤ 600 MB`, y objetivo M3 `VmHWM ≤ 600 MB` + 7 ejes de investigación en M3 | **Cerrado (resolución PO B+C)** |
| `M1-AC-12` | Documentación, evidencias, higiene y auditoría independiente | `224` unit/contrato (`M1-T5`) + `8` integración (`M1-T4`), `ruff`, `mypy --strict`, `100 %` reconciliación numérica, `0` enlaces rotos, `0` binarios/UUID, `M1-T5 PASS` + Neon + Javier | **Cerrado (verificado)** |

---

## 3. Línea base reproducible oficial `M1-E01`

Host de referencia: `antares-monitor`, AMD Ryzen 7 7730U (8C/16T, AVX2, sin AVX-512), RAM total `11885113344 B` (~11,1 GiB), Ubuntu 26.04.1 LTS (`7.0.0-48-generic`), gobernador `powersave`. Referencia experimental reproducible en este entorno (no afirmación universal multi-hardware).

| Modelo / perfil | `n` | `internal_rtf` mediana (`RTFx`) | `wall_rtf` mediana | TTFA mediana (`p95`) | `VmHWM` pico | RSS estable máx. |
|---|---:|---:|---:|---:|---:|---:|
| Castilian 24L Q8_0 (`rust`, 4 hilos) | 60 | `0,3455` (`2,89x`) | `0,3435` | `261 ms` (`419 ms`) | `1748,3 MB` | `675,7 MB` |
| Castilian 24L FP32 (`rust`, 4 hilos) | 30 | `0,8559` (`1,17x`) | `0,8477` | `337 ms` (`500 ms`) | `2579,1 MB` | `1695,1 MB` |
| Spanish 6L Q8_0 (`rust`, 4 hilos) | 30 | `0,1473` (`6,79x`) | `0,1488` | `95 ms` (`135 ms`) | `631,3 MB` | `506,0 MB` |
| Python FP32 (`venv` M0, 1 hilo, aux. Q-003) | 6 | `null` (`not_supported`) | `1,1463` | `784 ms` | `2933,6 MB` | `1814,3 MB` |

Indicadores complementarios preservados para control de regresión en M2+:
- RSS máximo del proceso API/arnés: **`83,2 MB`** (`83,21 MB`).
- `P02_S_TECH` WER ortográfica (`CrispASR` + `Cohere Nano Q4_K`, no circular): **`0,7400`** (`text_norm OFF`) → **`0,1600`** (`text_norm ON`).
- Comparativa acústica Q8_0 vs FP32 (`6` frases core): `ΔWER` ortográfica `0,0053`, `Δduración` mediana `0,0000 s`, `0` clips y `0` silencios anómalos.
- Energía CPU: `energy_j = null` (`no_permission`, RAPL inaccesible sin `sudo`).

---

## 4. Trazabilidad de ejecución, auditoría y conservación de evidencias

- **Cadena de auditoría completa:**
  1. `M1-T1` / `M1-T2` (DeepSeek V4 Flash): prototipo CPU, tests reales y run `M1-E01`.
  2. `M1-T3a` (revisión Neon → DeepSeek): correcciones de seguridad (SSRF `Host`, `serve` fail-closed, `trust_env=False`, aislamiento de copias + límite HTTPS/bytes), enteros `≥ 10⁹`, regla `paths` (`0.1.1`) y scoring dual no circular (`orthographic` / `spoken_canonical`).
  3. `M1-T3` (GLM 5.3 Flash, `variant: "xhigh"`): `PASS_WITH_MINOR_NOTES` (`0` críticos/altos/medios, `5` `LOW` `M1-F01`..`M1-F05`).
  4. `M1-T4` (DeepSeek V4 Flash): remediación de `M1-F01`..`M1-F05` y creación de [docs/reviews/m1-audit.md](../reviews/m1-audit.md).
  5. `M1-T5` (GLM 5.3 Flash, `variant: "high"`): **`PASS`** (`5/5` verificados, `0` abiertos, `0` regresiones).
  6. **Aprobación técnica condicionada (Neon)** y **cierre formal del Product Owner (Javier, 2026-12-18)** registrado en [ADR 0005](../decisions/0005-m1-approval-baseline-and-m2-authorization.md).
- **Integridad de evidencias originales:** permanecen sin alteración [`summary.json`](../benchmarks/m1/M1-E01/2026-12-18T13-43-40Z/summary.json), [`quality_summary.json`](../benchmarks/m1/M1-E01/2026-12-18T13-43-40Z/quality_summary.json), [`m1_report.md`](../benchmarks/m1/m1_report.md), [`human_listening_sheet.md`](../benchmarks/m1/human_listening_sheet.md), y los artefactos locales fuera de Git en `artifacts/m1/` (`E01/` y `listening_pack/` con `blind_key.json`).

---

## 5. Alcance trasladado a hitos siguientes

- **Inicio inmediato de M2 (`m2/text-norm-and-api`):** consolidación de `text_norm` v1 (16 categorías, diccionarios extensibles, corpus `dev`/`eval` en 10 dominios, evaluación no circular con latencia/RSS) y contrato OpenAI/LiteLLM, almacenamiento TTL, cola SQLite/WAL y auth Argon2id (ver [roadmap M2](../roadmap.md)).
- **Investigación obligatoria en M3:** optimización de memoria (`VmHWM ≤ 600 MB` en perfil eco 6L) y cuantización (GGUF precuantizados, cuantización offline, reducción de copias temporales, `mmap`, Q4/Q5/Q6/Q8, precisiones mixtas y RAM de arranque/inferencia) contrastadas experimentalmente frente a `M1-E01`.
