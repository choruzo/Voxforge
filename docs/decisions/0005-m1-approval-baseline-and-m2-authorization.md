# ADR 0005 — Aprobación formal de M1, línea base reproducible M1-E01 y autorización de M2

- **Estado:** Aceptado
- **Fecha:** 2026-12-18
- **Decisores:** propietario del proyecto / Product Owner (Javier) y Orchestrator (Neon)
- **Relacionado:** [ADR 0001](0001-initial-architecture-and-scope.md),
  [ADR 0002](0002-primary-tts-candidate-and-runtimes.md),
  [ADR 0003](0003-openai-speech-contract.md),
  [ADR 0004](0004-m0-approval-and-m1-authorization.md),
  [`docs/reviews/m1-audit.md`](../reviews/m1-audit.md),
  [`docs/benchmarks/m1/m1_report.md`](../benchmarks/m1/m1_report.md),
  [`docs/milestones/m1-closure-report.md`](../milestones/m1-closure-report.md),
  [`docs/roadmap.md`](../roadmap.md)

## Contexto

M1 («Prototipo CPU de síntesis castellana») completó su implementación base (`M1-T1`),
los tests de integración reales y el protocolo reproducible `M1-E01` (`M1-T2`), la
revisión de seguridad, integridad de artefactos y scoring dual no circular (`M1-T3a`),
la auditoría independiente por **GLM 5.3 Flash** (`M1-T3`, veredicto
`PASS_WITH_MINOR_NOTES`, `0` hallazgos `CRITICAL`/`HIGH`/`MEDIUM`, `5` `LOW`), la
remediación (`M1-T4`) y la re-verificación independiente (`M1-T5`, **`PASS`**, `0`
hallazgos abiertos, `0` regresiones), obteniendo la aprobación técnica condicionada de
Orchestrator (Neon) en `968739c`.

El 2026-12-18, el Product Owner (Javier) revisó y aceptó los resultados experimentales
y el veredicto `PASS` de `M1-T5`, resolvió las dos puertas abiertas (`M1-AC-10` y
`M1-AC-11`), autorizó el cierre formal de M1 con preservación de la línea base
reproducible `M1-E01`, y autorizó el inicio inmediato y la ejecución autónoma de M2 y
los hitos siguientes bajo criterios explícitos de gobierno y escalado.

## Decisión

### 1. Resolución de puertas pendientes de M1

1. **`M1-AC-10` — Evaluación auditiva humana:**
   - **Resolución:** cierre de `M1-AC-10` mediante **aprobación cualitativa del
     Product Owner** tras escuchar las muestras de audio proporcionadas y considerar
     satisfactoria la calidad de generación para el estado actual del proyecto.
   - **Prohibición de datos inventados:** queda terminantemente prohibido inventar o
     rellenar puntuaciones individuales, resultados MOS ni preferencias entre muestras
     que no hayan sido proporcionadas explícitamente.
   - **Preservación de evidencias:** las 18 muestras ciegas
     (`artifacts/m1/listening_pack/SAMPLE_01.wav`..`SAMPLE_18.wav`), la hoja de
     evaluación ([`docs/benchmarks/m1/human_listening_sheet.md`](../benchmarks/m1/human_listening_sheet.md))
     y la clave de correspondencia (`artifacts/m1/listening_pack/blind_key.json`) se
     conservan íntegras como evidencias experimentales.
   - **Condición futura obligatoria:** esta aprobación cualitativa no exime de
     realizar nuevas evaluaciones auditivas humanas cuando se introduzcan
     modificaciones significativas en modelos, cuantizaciones, normalización o
     runtime de inferencia (incluido `text_norm` v1 en M2 y las optimizaciones de M3).

2. **`M1-AC-11` — Presupuesto de memoria del perfil Eco (`Spanish 6L Q8_0`, combinación B + C):**
   - **Preservación del criterio original y desviación observada:** se conserva
     documentado explícitamente el criterio original de `M1-AC-11` (`≤ 600 MB`), la
     desviación observada (`VmHWM` pico durante la carga `631,32 MB` en `M1-E01`), el
     RSS estable máximo medido (`506,00 MB`) y su justificación técnica (pico
     transitorio de memoria generado por la cuantización FP32 → Q8_0 en el arranque
     del binario Rust `3.3.0`).
   - **Límites aprobados:**
     - Límite provisional de `VmHWM` durante el arranque: **`≤ 700 MB`**.
     - Límite de RSS estable: **`≤ 600 MB`** (cumplido en `M1-E01` con `506,00 MB`).
     - Objetivo de optimización para **M3**: **`VmHWM ≤ 600 MB`**, siempre que
       resulte técnicamente viable sin regresiones significativas de calidad o
       rendimiento.
   - La aceptación provisional del pico transitorio **no** implica renunciar al objetivo
     de reducción de memoria, y **no** se relaja ningún otro criterio de aceptación sin
     autorización explícita.

### 2. Agenda obligatoria de investigación en M3 (memoria y cuantización)

Se incorpora formalmente al alcance y verificación de M3 ([`docs/roadmap.md`](../roadmap.md))
la investigación y evaluación experimental comparada contra la línea base M1-E01 de:

1. Pesos **GGUF precuantizados** (incluida viabilidad para Castilian 24L y Spanish 6L).
2. **Cuantización offline** previa a la carga en runtime.
3. **Eliminación o reducción de copias temporales** de pesos durante la carga.
4. Carga mediante **`mmap`**, cuando resulte compatible con el runtime y la
   cuantización.
5. Cuantizaciones **`Q4`, `Q5`, `Q6` y `Q8`** (incluido análisis GGUF `Q8_0`/`Q4_K_M` ya
   previsto en ADR 0004).
6. **Precisiones mixtas** por componente o capa (p. ej. embeddings/flow vs decoder
   acústico).
7. **Optimización global del consumo de RAM** durante el arranque (`VmHWM ≤ 600 MB` en
   perfil eco) y durante la inferencia sostenida.

Toda optimización de M3 deberá validarse experimentalmente y compararse contra la
línea base `M1-E01`.

### 3. Línea base reproducible oficial `M1-E01`

Se establecen los resultados de `M1-E01` (`2026-12-18T13-43-40Z`) como la **primera
línea base reproducible de Voxforge** en el host de referencia (AMD Ryzen 7 7730U,
8C/16T, AVX2 sin AVX-512, ~11,1 GiB RAM, Ubuntu 26.04.1, gobernador `powersave`). Son
una referencia experimental reproducible y no afirmaciones universales de rendimiento en
cualquier plataforma. Se mantienen separadas las métricas internas de inferencia
(`internal_rtf`) y las mediciones extremo a extremo (`wall_rtf`, `ttfa_s`):

| Modelo / perfil | `wall_rtf` mediana | TTFA mediana (`p95`) | RSS pico (`VmHWM`) | RSS estable máx. | Nota / papel |
|---|---:|---:|---:|---:|---|
| Castilian 24L Q8_0 (`rust`) | `0,3435` | `261 ms` (`419 ms`) | `1748,3 MB` | `675,7 MB` | Candidato principal M1 (`internal_rtf` `0,3455` / `2,89x`) |
| Castilian 24L FP32 (`rust`) | `0,8477` | `337 ms` (`500 ms`) | `2579,1 MB` | `1695,1 MB` | Referencia comparativa de precisión (`internal_rtf` `0,8559` / `1,17x`) |
| Spanish 6L Q8_0 (`rust`) | `0,1488` | `95 ms` (`135 ms`) | `631,3 MB` | `506,0 MB` | Perfil eco (`internal_rtf` `0,1473` / `6,79x`) |
| Python FP32 (auxiliar Q-003) | `1,1463` | `784 ms` | `2933,6 MB` | `1814,3 MB` | Referencia experimental auxiliar (1 hilo Torch) |

Métricas adicionales fijadas en la línea base:
- Consumo máximo de memoria del proceso API/arnés: **`83,2 MB`** (`83,21 MB`).
- Inteligibilidad auxiliar (`CrispASR 0.8.57` + `Cohere Nano Q4_K`, no circular) en
  `P02_S_TECH`: WER ortográfica **`0,7400`** (`text_norm OFF`) → **`0,1600`**
  (`text_norm ON`, reducción `78,4 %`).
- Comparativa Q8_0 vs FP32 (6 frases core): `ΔWER` ortográfica `0,0053`, `0` clips y
  `0` silencios anómalos.
- Cualquier regresión significativa respecto a esta línea base deberá investigarse y
  justificarse antes de aceptar un hito futuro.

### 4. Cierre formal de M1, inicio de M2 y marco operativo autónomo

- **Cierre de M1 y rama de M2:** se cierra formalmente M1 en `m1/cpu-prototype` y se
  autoriza crear la rama `m2/text-norm-and-api` a partir de su estado aceptado,
  conservando el historial. `main`, `git push`, `merge`, tags y releases permanecen
  restringidos hasta autorización explícita.
- **Ciclo obligatorio por hito:** `PLANIFICAR → DELEGAR → IMPLEMENTAR → AUDITAR →
  REMEDIAR → REVERIFICAR → ACEPTAR → DOCUMENTAR`, exigiendo para cada hito las 12
  secciones de control (alcance/exclusiones, dependencias, entregables, AC verificables,
  pruebas, evidencias originales, auditoría independiente, registro de hallazgos con
  severidad e IDs trazables, remediaciones, re-verificación, informe final y estado Git).
- **Reparto multiagente:** DeepSeek V4 Flash (`nan/deepseek-v4-flash`) como
  implementador principal; **GLM 5.3 Flash** (`nan/glm5.3-flash`) como auditor
  independiente y re-verificador habitual (`AGENTS.md`); Orchestrator (Neon) en
  dirección, planificación, resolución de discrepancias y aceptación técnica; Gemini 4
  Neon/Carbon/Hydrogen reservados para arquitectura, revisiones especializadas o apoyo
  cuando su especialización sea necesaria. Implementador y auditor siempre separados.
- **Autonomía y escalado (`Q-XXX`):** se autoriza continuar autónomamente por los hitos
  del roadmap aprobado mientras se cumplan íntegramente los AC, sin hallazgos
  bloqueantes ni degradación de seguridad/Git. Se escala al Product Owner mediante
  `Q-XXX` (con alternativas, consecuencias y recomendación) únicamente ante: decisiones
  estratégicas, cambios arquitectónicos irreversibles o significativos, modificación de
  criterios de aceptación, problemas de licencias, costes económicos, operaciones
  destructivas, evaluaciones humanas obligatorias, regresiones relevantes, publicaciones
  externas o bloqueos técnicos reales.
- **Directiva permanente CPU-first:** Voxforge es CPU-first (baja latencia, bajo consumo
  de RAM, naturalidad castellana, operación local/offline, instalación sencilla,
  reproducibilidad, estabilidad e interoperabilidad con Voxmancer y LiteLLM). La GPU solo
  podrá añadirse en el futuro como backend opcional, nunca como requisito base.

## Consecuencias

### Positivas

- M1 queda cerrado con trazabilidad completa (`M1-T1`..`M1-T5`, `PASS`), evidencias
  originales intactas y una línea base cuantitativa reproducible (`M1-E01`).
- M2 arranca de forma autónoma sobre `m2/text-norm-and-api` con alcance claro para
  `text_norm` v1, evaluación no circular y consolidación de API/SDK/LiteLLM/auth/jobs.
- M3 recibe un programa experimental concreto para reducir `VmHWM` por debajo de
  `600 MB`.

### Negativas / costes

- Exige mantener `M1-E01` intacto y ejecutar en cada hito comparativas explícitas de
  regresión de rendimiento, memoria y calidad frente a esta línea base.
- Las mejoras significativas de `text_norm` v1 en M2 requerirán una nueva evaluación
  auditiva humana antes de cerrar capacidades sensibles de calidad.

## Verificación

- Evidencias originales `docs/benchmarks/m1/M1-E01/*`,
  `docs/benchmarks/m1/m1_report.md`, `docs/benchmarks/m1/human_listening_sheet.md` y
  `artifacts/m1/listening_pack/` intactas y sin puntuaciones humanas inventadas.
- [Informe de cierre M1](../milestones/m1-closure-report.md),
  [auditoría M1](../reviews/m1-audit.md), ADRs `0002`–`0003`,
  [roadmap](../roadmap.md), [AGENTS.md](../../AGENTS.md), [README.md](../../README.md) y
  [estado del proyecto](../project_status.md) actualizados y enlazados sin roturas.
- Rama `m2/text-norm-and-api` creada desde el commit final aceptado de
  `m1/cpu-prototype`, con `main` intacto en `a78f45546a4b4b4df2e49ad0c9cc976af7d09c87`.
