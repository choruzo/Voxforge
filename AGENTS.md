# AGENTS.md — Reglas de trabajo de Voxforge

Este documento define cómo trabajan los agentes (humanos o IA) en Voxforge. Si una
instrucción puntual del propietario entra en conflicto con este documento, prevalece
la del propietario, pero debe quedar registrada y este documento debe actualizarse.

**Estado del proyecto:** **M0 CERRADO Y APROBADO ([ADR 0004](docs/decisions/0004-m0-approval-and-m1-authorization.md));
M1 CERRADO Y APROBADO ([ADR 0005](docs/decisions/0005-m1-approval-baseline-and-m2-authorization.md),
2026-12-18; `M1-T5 PASS` por GLM 5.3 Flash, línea base `M1-E01`); M2 EN CURSO en
la rama `m2/text-norm-and-api`.** Ciclo autónomo autorizado dentro de los hitos del
roadmap aprobado con mantenimiento estricto de las reglas de seguridad, licencias,
evidencias y restricciones Git.

## 1. Principios no negociables

1. **Privacidad y local-first por defecto.** La síntesis, la normalización de texto y
   la gestión de voces ocurren en el host. Ningún texto, audio, voz ni metadato se
   envía a servicios externos sin acción explícita, configurable y documentada. El
   único tráfico saliente permitido por defecto es la descarga explícita de modelos
   desde repositorios versionados; después debe poder operarse sin red.
2. **Evidencia antes que afirmaciones.** No se marca nada como completado, soportado
   o cerrado sin una prueba reproducible: test, medición con fingerprint o fuente
   primaria citada. Las capacidades se etiquetan como `confirmado`, `experimental`,
   `pendiente` o `no soportado`.
3. **Cero cifras inventadas.** Nunca se inventan benchmarks, RTF, RTFx, TTFA, WER,
   latencias, RSS ni tamaños. Las cifras propias existen solo si están en
   `docs/benchmarks/` o en el histórico de mediciones. Las de terceros se citan con
   fuente, versión y hardware y no se mezclan con las propias.
4. **Alcance cerrado.** No se escribe código de producción ni se abre M1 hasta que
   M0 esté auditado y aprobado. Cada hito respeta las exclusiones de su plan
   ([docs/roadmap.md](docs/roadmap.md)).
5. **Consentimiento obligatorio en clonación de voces.** Cualquier flujo de clonación
   exige consentimiento explícito, verificable y trazable de la persona cuya voz se
   usa, con finalidad, retención y borrado. La clonación permanece desactivada por
   defecto hasta decisión en Q-007.
6. **Sin cambios destructivos silenciosos.** No se borran ficheros, ramas, ramas
   remotas ni datos ajenos sin investigarlos y documentarlo. `/home/ai/Documentos/Voxmancer`
   es SOLO LECTURA y nunca debe modificarse.

## 2. Roles y agentes verificados (2026-12-18)

Los identificadores siguientes son los observados en el entorno local; no se
registran credenciales ni tokens.

| Rol | Nombre | Driver | Identificador exacto |
|---|---|---|---|
| Orquestación y aprobación | Orchestrator (Neon) | Antigravity | `gemini-4-neon` (alias `antigravity-default`; también existe la entrada `gemini-pro-orchestrator-neon` «Orchestrator (Neon)») |
| Investigación y auditoría técnica | Gemini 4 Hydrogen | Antigravity | `gemini-4-hydrogen` |
| Auditoría independiente M0-T4 | Gemini 4 Carbon | Antigravity | `gemini-4-carbon` |
| Implementación M0-T3 / M0-T5 | DeepSeek V4 Flash | OpenCode / NaN | `nan/deepseek-v4-flash` |
| Validación y auditoría independiente habitual | GLM 5.3 Flash | OpenCode / NaN | `nan/glm5.3-flash` |

Regla: el implementador no se autoconcede el cierre de ningún hito. En M1+, las
auditorías independientes y re-verificaciones habituales corresponden a **GLM 5.3
Flash** (`nan/glm5.3-flash`), la implementación principal a **DeepSeek V4 Flash**
(`nan/deepseek-v4-flash`), la dirección, arquitectura y aprobación técnica final a
**Orchestrator (Neon)**, y el cierre formal / decisiones estratégicas al propietario
(**Javier**). Cada hito ejecuta el ciclo completo `PLANIFICAR → DELEGAR →
IMPLEMENTAR → AUDITAR → REMEDIAR → REVERIFICAR → ACEPTAR → DOCUMENTAR` con las 12
secciones obligatorias y escalado `Q-XXX` al propietario en cambios estratégicos,
criterios de aceptación, evaluaciones humanas obligatorias, licencias, costes,
regresiones relevantes, publicaciones o bloqueos reales (`ADR 0005`). Los subagentes
solo se lanzan si la tarea lo autoriza; implementador y auditor se mantienen siempre
separados.

**Directiva de gestión de recursos del propietario (2026-12-18, histórica M0):**
*"Para auditorías documentales y re-verificaciones rutinarias en Gemini 4 Carbon usar
`thought_level: "medium"` (o delegar en Gemini 4 Hydrogen cuando proceda), reservando
`high` para revisiones de alto riesgo o seguridad crítica."*

**Directiva de validación y auditoría del propietario (2026-12-18):** *"Para validar
el trabajo y realizar auditorías independientes habituales usar `GLM 5.3 Flash`
(`nan/glm5.3-flash`) en OpenCode/NaN con el nivel de razonamiento adecuado
(`variant`), reservando los modelos de Google/Antigravity (`gemini-4-neon`,
`gemini-4-carbon`, `gemini-4-hydrogen`) para arquitectura, orquestación y tareas
complejas."*

## 3. Idiomas y documentación

- **Documentación interna (`docs/`, `AGENTS.md`): español** (aprobado en Q-002 /
  ADR 0004).
- **README público, código, nombres de ficheros, identificadores, logs y mensajes de
  API: inglés** (aprobado en Q-002 / ADR 0004).
- Cada decisión arquitectónica relevante se registra como ADR en
  [docs/decisions/](docs/decisions/) con estado `Propuesto`, `Aceptado`, `Rechazado` o
  `Reemplazado por ADR-XXXX`.
- `docs/project_status.md` es la fuente de verdad persistente para retomar el
  proyecto sin contexto conversacional. Se actualiza al cerrar/avanzar cada tarea.
- Las preguntas abiertas viven en [docs/open_questions.md](docs/open_questions.md) con
  identificadores estables `Q-001..Q-008`.
- Los enlaces Markdown relativos deben apuntar a ficheros reales del repositorio.

## 4. Reglas de código (cuando exista código, M1 en adelante)

- Monolito modular Python 3.12; `uv` para entornos locales; nunca `pip` global.
- Los motores de inferencia viven **fuera del proceso** de la API. La API nunca importa
  `torch`, `transformers`, `onnxruntime`, `torchao` ni el paquete `pocket_tts`.
- Toda integración con motor implementa el protocolo `Synthesizer` y declara sus
  capacidades. Prohibido `if engine == ...` fuera de la capa de adaptadores.
- La Normalización de Texto Español (`text_norm`) es un módulo de primera clase, no
  un parche opcional: los resultados de M0 (`S_TECH` WER 0.60–0.85 frente a `S_CAST`
  WER 0.00) obligan a tratarla desde M1/M2 (Q-005).
- Configuración por entorno con prefijo `VOXFORGE_`, validada con Pydantic Settings al
  arrancar. Secretos solo por entorno; nunca en el repo ni en ficheros versionados.
- Dependencias nuevas: justificar problema, licencia, tamaño y mantenimiento. Licencias
  GPL/AGPL prohibidas en el runtime sin aprobación explícita (ver
  [docs/security/licenses_and_privacy.md](docs/security/licenses_and_privacy.md)).
- Formatos de audio y límites se validan de verdad (cabecera, duración, frecuencia,
  canales, energía no nula).
- Tests: `pytest`; los tests que necesitan modelos reales se marcan `@pytest.mark.integration`
  y no se ejecutan por defecto en CI.

## 5. Seguridad y licencias

- Escucha en `127.0.0.1` por defecto. Si se expone fuera de loopback, autenticación
  obligatoria y fail-closed (patrón Argon2id con scopes `read`/`write`/`admin` fuera
  del event loop, ADR 0008 de Voxmancer).
- No registrar textos de usuario, rutas de audio ni secretos en logs. Errores con
  códigos estables; nunca stack traces al cliente.
- No redistribuir binarios GPL-3.0 del host (`ffmpeg` con `--enable-gpl`) ni enlazar
  `espeak-ng` en proceso. `ffmpeg`/`ffprobe` del sistema solo se invocan como proceso
  externo.
- Revisar licencias de modelos, pesos, voces y datasets antes de descargar o
  redistribuir. Los pesos y audios nunca se commitean al repositorio (ver
  [.gitignore](.gitignore)).
- Voces `CC-BY-NC` (p. ej. `expresso/`, `ears/`, `ex04_narration_longform_00001.wav`)
  están excluidas del catálogo y de cualquier evaluación publicada.
- Los pesos `CC-BY-4.0` con cláusula adicional *Prohibited use* tienen una tensión
  legal abierta con la Open Source Definition §6; no se afirma que sean libres sin
  revisión legal (Q-001).

## 6. Git y operaciones prohibidas

Permitido **solo** previa autorización de la tarea:

- `git status`, `git diff`, `git log`, `git ls-files`.
- `git add` y `git commit` en la rama del hito activo (`m0/research-architecture` en
  M0; `m1/cpu-prototype` en M1; `m2/text-norm-and-api` en M2), en commits pequeños y
  auditables, mensajes en inglés imperativo.

Prohibido sin autorización explícita:

- Cualquier escritura en `main` (commits, merge, checkout para trabajar en ella).
- `git push`, `git merge`, `git reset --hard`, `git rebase` destructivo o reescritura
  de historia.
- `sudo`, instalaciones globales (`apt`, `dnf`, `pacman`, `pip` global, `npm -g`,
  `cargo install`), cambios de kernel, drivers, gobernadores o servicios del host.
- Commitear binarios (`.wav`, `.mp3`, `.flac`, `.pcm`, `.safetensors`, `.onnx`,
  `.gguf`, `.pt`), `.env`, secretos o ficheros grandes accidentales.
- Modificar `/home/ai/Documentos/Voxmancer` o `/tmp/voxforge-m0-probe/evidence/`
  (fuentes de solo lectura).
- Publicar audio, transcripciones, voces o datos personales.

`.opencode/opencode.jsonc` implementa técnicamente esta denylist; no sustituye a las
reglas de este documento.

## 7. Entorno y evidencias

- Entorno local de referencia: AMD Ryzen 7 7730U (8C/16T), ~11.1 GiB RAM,
  gobernador `powersave`, AVX2 sin AVX-512, Ubuntu 26.04.1, Python 3.12.16, Docker
  29.9.2, `ffmpeg`/`ffprobe` 8.0.1-3ubuntu2 (build `--enable-gpl`).
- Sin token de Hugging Face configurado: los pesos `gated` fallan con 401 y se usa el
  flujo público documentado en Q-004.
- Las sondas de M0 viven en `/tmp/voxforge-m0-probe/evidence/` (solo lectura) y sus
  copias sanitizadas en `docs/benchmarks/m0/`. Son sondas desechables, no benchmarks
  oficiales de M1.
- RAPL no es legible sin `sudo`; la energía se reporta como `null` con `reason`
  (`no_permission`), nunca como 0.

## 8. Checklist de entrega

Antes de entregar trabajo a revisión:

- [ ] El cambio está dentro del hito actual y no invade hitos posteriores.
- [ ] Toda afirmación técnica tiene evidencia o fuente primaria citada.
- [ ] Enlaces relativos válidos; JSON/JSONC válidos.
- [ ] Sin secretos, rutas de credenciales, audio, pesos ni binarios en Git.
- [ ] `docs/project_status.md` actualizado.
- [ ] No se declara un hito cerrado sin auditoría y aprobación registradas.
