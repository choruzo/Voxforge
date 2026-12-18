# ADR 0004 — Aprobación formal de M0 y autorización de M1

- **Estado:** Aceptado
- **Fecha:** 2026-12-18
- **Decisores:** propietario del proyecto (Javier) y Orchestrator (Neon)
- **Relacionado:** ADR 0001, ADR 0002, ADR 0003,
  [`docs/open_questions.md`](../open_questions.md) (`Q-001`..`Q-008`),
  [`docs/reviews/m0-audit.md`](../reviews/m0-audit.md)

## Contexto

M0 completó sus sondas exploratorias en CPU (`M0-T1`), auditoría de Voxmancer e
inventario separado de licencias (`M0-T2`), documentación viva inicial (`M0-T3`),
auditoría independiente por Gemini 4 Carbon (`M0-T4`, `PASS_WITH_MINOR_NOTES`),
remediación (`M0-T5` sobre `F-01`..`F-09`) y re-verificación independiente (`M0-T6`,
`PASS`). El 2026-12-18 el propietario revisó y aprobó `Q-001`..`Q-008` junto con 8
directivas adicionales, cerrando formalmente M0 y autorizando el inicio inmediato de M1.

## Decisión

### 1. Resoluciones aprobadas (`Q-001`..`Q-008`)

| ID | Decisión aprobada y condiciones |
|---|---|
| **`Q-001`** | **Licencia Apache-2.0** para el código propio de Voxforge. Separación estricta entre código, dependencias, pesos, voces y artefactos derivados. Prohibido redistribuir pesos ni voces. Documentar las condiciones de uso y realizar una **revisión de licencias obligatoria** antes de cualquier distribución pública o explotación comercial. |
| **`Q-002`** | Documentación interna (`docs/`, `AGENTS.md`) en **español**; `README.md` público, código, nombres de ficheros, identificadores, logs y mensajes de API en **inglés**. |
| **`Q-003`** | **Rust oficial** como runtime principal de M1, con **Castilian 24L Q8_0** como candidato por defecto y **Spanish 6L Q8_0** como perfil `eco`. Mantener **Python FP32** exclusivamente como referencia experimental y herramienta auxiliar. La selección definitiva del backend y cuantización queda supeditada a los resultados de M2/M3. |
| **`Q-004`** | Funcionamiento por defecto **sin `HF_TOKEN`**. Descargas de modelos explícitas, verificables por SHA-256 y reproducibles. Una vez instalados los artefactos, el funcionamiento debe ser **completamente offline**. |
| **`Q-005`** | Normalización de texto español (`text_norm`) como componente de primera clase **desacoplado del motor de inferencia** para permitir su evaluación y evolución independiente. Debe cubrir números, fechas, unidades, direcciones IP, versiones de software, siglas, acrónimos, terminología informática, textos bilingües y **diccionarios de pronunciación configurables**. |
| **`Q-006`** | Contrato estricto de la API (`POST /v1/audio/speech`). Nunca ignorar silenciosamente parámetros no soportados (HTTP 422). Validar interoperabilidad efectiva con el SDK oficial de OpenAI y LiteLLM. |
| **`Q-007`** | Mantener la **clonación de voces desactivada por defecto** y excluir voces cuyas licencias resulten incompatibles con los objetivos de distribución del proyecto (`CC-BY-NC`). |
| **`Q-008`** | **Cierre formal de M0 y autorización inmediata de M1.** Crear la rama de M1 (`m1/cpu-prototype`) a partir del estado aceptado de M0 conservando su historial. Se autorizan commits locales pequeños en ramas de trabajo. `main`, `git push`, `merge`, tags y releases permanecen restringidos hasta autorización explícita. |

### 2. Directivas adicionales del propietario (2026-12-18)

1. Considerar todos los resultados de M0 **exploratorios**; no utilizarlos todavía como benchmarks definitivos.
2. Mantener diferenciadas la **velocidad interna de inferencia**, el **RTF extremo a extremo** y el **TTFA** (tiempo hasta el primer fragmento de audio).
3. Diseñar durante M1 un **protocolo reproducible** con calentamiento, repeticiones, semillas, configuración de hilos y mediciones de dispersión.
4. Incorporar **pruebas comparativas de calidad entre FP32 y Q8_0** (una mejora de rendimiento no implica automáticamente ausencia de regresiones acústicas).
5. Conservar la interoperabilidad con **Voxmancer** para evaluar inteligibilidad mediante retro-transcripción, sin utilizar WER/CER como sustituto de la evaluación auditiva humana.
6. Evaluar posteriormente la viabilidad de **GGUF Q8_0 y Q4_K_M** para Castilian 24L (M3) sin comprometer prematuramente el runtime de producción.
7. Mantener el **reparto de responsabilidades multiagente** establecido en M0 (Neon para arquitectura y decisiones complejas, Carbon para auditorías independientes, DeepSeek para implementación, Hydrogen para tareas auxiliares).
8. Continuar **autónomamente** con los hitos autorizados, respetando criterios de aceptación y escalando únicamente decisiones estratégicas o bloqueos reales.

## Consecuencias

### Positivas

- M0 queda formalmente cerrado con evidencia reproducible, auditoría independiente `PASS` y trazabilidad completa.
- M1 arranca con alcance acotado, contratos verificables y criterios de calidad explícitos (incluida comparación acústica FP32 vs Q8_0).
- `text_norm` evoluciona de forma desacoplada con diccionarios configurables.

### Negativas / costes

- Exige mantener `FP32` como punto de comparación acústica junto a `Q8_0` en M1.
- Mantiene `main`, `push`, `merge` y distribución bloqueados hasta aprobación posterior y revisión legal (Q-001).

## Verificación

- `LICENSE` Apache-2.0 presente en la raíz del repositorio.
- ADRs 0001, 0002 y 0003 en estado `Aceptado`.
- `docs/open_questions.md`, `docs/project_status.md`, `docs/roadmap.md` y `docs/milestones/m0-research-and-architecture.md` reflejan el cierre de M0 y la apertura de M1.
- Rama `m1/cpu-prototype` creada desde el estado final aceptado de `m0/research-architecture`.
