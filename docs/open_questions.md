# Preguntas abiertas y decisiones pendientes

Estado: **M0 cerrado y aprobado (2026-12-18; ver
[ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md)).** Todas las preguntas
`Q-001`..`Q-008` han sido resueltas por el propietario (Javier) junto con 8 directivas
adicionales. Cada sección conserva el contexto, las opciones y consecuencias originales
para trazabilidad histórica, más la resolución aprobada al final.

## Resumen

| ID | Tema | Estado | Registro |
|---|---|---|---|
| Q-001 | Licencia de código Voxforge y aceptación de pesos `CC-BY-4.0 + Prohibited use` | Resuelta (2026-12-18) | ADR 0004, ADR 0001 |
| Q-002 | Idioma de documentación técnica vs README/código/API | Resuelta (2026-12-18) | ADR 0004, ADR 0001 |
| Q-003 | Motor y modelo por defecto de M1 | Resuelta (2026-12-18) | ADR 0004, ADR 0002 |
| Q-004 | Flujo operativo sin token HF vs descarga gated opcional | Resuelta (2026-12-18) | ADR 0004, ADR 0002 |
| Q-005 | Obligatoriedad de `text_norm` desde M1/M2 | Resuelta (2026-12-18) | ADR 0004, ADR 0001 |
| Q-006 | Política estricta del endpoint `POST /v1/audio/speech` | Resuelta (2026-12-18) | ADR 0004, ADR 0003 |
| Q-007 | Catálogo inicial de voces y clonación opt-in con consentimiento | Resuelta (2026-12-18) | ADR 0004, ADR 0001 |
| Q-008 | Aprobación de cierre de M0, autorización de M1 y política de commits locales | Resuelta (2026-12-18) | ADR 0004 |

---

## Q-001 — Licencia del código Voxforge y aceptación de pesos `CC-BY-4.0 + Prohibited use`

**Contexto.** Voxforge propone ser open source, pero los pesos que quiere usar
(`kyutai/pocket-tts-without-voice-cloning`, `kyutai/pocket-tts` e
`inferencekey/pocket-tts-spanish-24l-castilian`) declaran `cc-by-4.0` más una
cláusula adicional *Prohibited use*. Esa cláusula choca con CC-BY-4.0 §2(a)(5)(B)
(no additional restrictions) y con la Open Source Definition §6 (no discriminación
de campos de actividad), como se analiza en
[security/licenses_and_privacy.md](security/licenses_and_privacy.md) §5. Además, la
licencia del código propio de Voxforge aún no está decidida.

**Opciones.**

- **A (recomendada):** código de Voxforge bajo **Apache-2.0** (coherente con
  Voxmancer y con patentes explícitas), pesos nunca redistribuidos en el repositorio
  y aceptación explícita y documentada de las condiciones `CC-BY-4.0 + Prohibited use`
  de Kyutai/InferenceKey para uso local; atribución conservada; revisión legal antes
  de cualquier distribución/comercialización (M7). No se afirma que los pesos sean OSI
  open source.
- **B:** código bajo **MIT**, misma política de pesos que A. Más permisiva y simple,
  pero sin cláusula de patentes ni alineación con Voxmancer.
- **C:** usar solo pesos con licencia permisiva sin cláusula extra (p. ej.
  Apache-2.0 como Qwen3-TTS/Kokoro) y descartar Pocket TTS castilian. Evita la
  tensión legal pero pierde el candidato validado en CPU/castellano y retrasa M1/M3.
- **D:** aceptar los pesos y redistribuirlos; **descartada** por riesgo legal.

**Consecuencias.** A/B permiten avanzar con el candidato validado manteniendo los
pesos fuera de Git y con la restricción documentada; exigen aceptación explícita del
propietario y revisión legal en M7. B cambia obligaciones de patentes/atribución. C
elimina el riesgo de pesos pero invalida el plan M1 actual y obliga a reevaluar
modelos.

**Qué bloquea.** Cierre de M0 (condición de licencia), publicación de resultados si
se considera que incluyen derivados de pesos, y empaquetado/distribución en M7.
También afecta a Q-003 y Q-007.

**Recomendación fundamentada.** **A** para código (Apache-2.0) + no redistribuir
pesos + aceptación explícita del propietario de los términos de pesos (con registro
en ADR/estado). La evidencia M0 demuestra que el fine-tune castilian 24L es la única
vía verificada en CPU que cumple rendimiento y castellano; descartarlo por una
cláusula de pesos sin revisión legal sería prematuro, pero mantenerlo silenciado
sería peor. La decisión final es del propietario.

**Resuelta (2026-12-18):** Aprobada **Apache-2.0** (`LICENSE`) para el código propio
de Voxforge, con separación estricta entre código, dependencias, pesos, voces y
artefactos derivados, sin redistribuir pesos ni voces, documentando condiciones de uso
y exigiendo una revisión de licencias obligatoria antes de cualquier distribución
pública o explotación comercial. Ver [ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).

---

## Q-002 — Idioma de documentación técnica vs README/código/API

**Contexto.** La tarea y la documentación interna están en español; el proyecto
puede abrirse a contribuidores internacionales y el README actual está en inglés. Hay
que fijar la convención para no mezclar idiomas en cada artefacto.

**Opciones.**

- **A (recomendada):** documentación interna (`docs/`, `AGENTS.md`) en **español**;
  README público, código, nombres de ficheros, identificadores, logs y mensajes de
  API en **inglés**.
- **B:** todo en inglés.
- **C:** todo en español.

**Consecuencias.** A mantiene la velocidad de escritura y precisión para el
propietario hispanohablante y conserva un escaparate público internacional; si el
proyecto crece, se traducen selectivamente README/architecture/validation. B y C
uniformizan pero añaden fricción en un lado (documentación técnica o comunidad
externa).

**Qué bloquea.** Convención documental y de mensajes de error en M1/M2; no bloquea
la investigación M0.

**Recomendación fundamentada.** **A**, ya aplicada provisionalmente en este
repositorio y coherente con Voxmancer (`docs/open_questions.md` Q-01 de Voxmancer).
Se documenta como convención explícita y se revisa si aparece contribución
internacional sostenida.

**Resuelta (2026-12-18):** Aprobada la política de idiomas propuesta (documentación
interna en español; README público, código, identificadores, logs y API en inglés).
Ver [ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).

---

## Q-003 — Motor y modelo por defecto de M1 basado en datos reales M0

**Contexto.** La sonda M0 ejecutó Python `pocket-tts 4.0.1` (FP32 y torchao INT8) y
el binario Rust oficial (`--quantize` Q8_0 y FP32) sobre 6L `spanish`, 24L
`spanish_24l` y el fine-tune castilian 24L. Datos corregidos clave (Ryzen 7 7730U,
frases `S_CAST`/`S_TECH`, `n=1`, sondas desechables):

- Rust castilian 24L Q8_0: `internal_rtfx 2.69–2.92`, RSS pico ~1,75 GB.
- Rust 6L base Q8_0: `internal_rtfx 6.51–7.12`, RSS pico ~441 MB.
- Rust 24L base Q8_0: `internal_rtfx ~2,96`, RSS pico ~1,10 GB.
- Python castilian 24L FP32: `internal_rtfx 0.87–0.90`, RSS ~2,91–2,93 GB.
- Python `torchao` INT8: regresión ~3× frente a FP32, sin ahorro de RSS pico.
- Sin GGUF/ONNX precompilado para castilian; sin prueba de `serve`/offline en M0.

**Opciones.**

- **A (recomendada):** motor **Rust oficial `pocket-tts serve --quantize`** (Q8_0)
  con **Castilian 24L** como default candidato M1, perfil `eco` 6L Q8_0 para equipos
  con poca RAM, y Python FP32 (`tokenizers<1`) solo como referencia/exportación/
  diagnóstico. Validar `serve`, streaming, cancelación y offline en M1 antes de
  congelar el default.
- **B:** default 24L base `spanish_24l` con Rust Q8_0 (más ligero/rápido que
  castilian, sin depender del fine-tune pero sin su orientación castellana).
- **C:** default 6L base Q8_0 (máximo rendimiento/memoria, menor calidad esperada).
- **D:** Python FP32 como default; **descartada** por ser más lento que tiempo real en
  24L castilian y consumir ~2,9 GB.

**Consecuencias.** A maximiza viabilidad CPU y castellano con < 2 GB por worker 24L;
exige fijar SHA del binario/config/pesos y validar el servidor Rust real en M1. B/C
son planes de contingencia si Q-001 bloquea castilian o si M1 mide problemas en
Rust. D haría el MVP inviable en el host objetivo.

**Qué bloquea.** Inicio de M1, perfil por defecto, presupuesto de memoria y plan de
benchmark.

**Recomendación fundamentada.** **A**, condicionada a Q-001 y a los resultados de
M1 (`serve` real, cancelación, offline, 5 repeticiones, escucha humana). La
diferencia de rendimiento Rust Q8_0 (~2,7–2,9× tiempo real) frente a Python FP32
(~0,9×) y el RSS (~1,75 GB vs ~2,9 GB) es lo bastante grande para decidir la
dirección; el perfil `eco` 6L Q8_0 (~441 MB, >6×) cubre memoria limitada.

**Resuelta (2026-12-18):** Aprobado **Rust** como runtime principal de M1, con
**Castilian 24L Q8_0** como candidato por defecto y **Spanish 6L Q8_0** como perfil
`eco`, manteniendo **Python FP32** exclusivamente como referencia experimental y
herramienta auxiliar. La selección definitiva de backend y cuantización deberá quedar
respaldada por los resultados de M2/M3 (y en M1 se comparará calidad acústica FP32
vs Q8_0). Ver [ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).

---

## Q-004 — Flujo operativo por defecto sin token HF frente a descarga gated opcional

**Contexto.** En M0 no había token HF. `kyutai/pocket-tts` es `gated: auto` y
devuelve 401; Python y Rust caen a `kyutai/pocket-tts-without-voice-cloning`
(`gated: false`). `inferencekey/pocket-tts-spanish-24l-castilian` es
`gated: false`/HTTP 200 público pese al checkbox de la card y descarga/ejecuta sin
token. `kyutai/tts-voices` es público.

**Opciones.**

- **A (recomendada):** flujo por defecto **sin token**: descargar explícitamente
  `inferencekey/pocket-tts-spanish-24l-castilian` +
  `kyutai/pocket-tts-without-voice-cloning` (tokenizer, embeddings `lola`) +
  `kyutai/tts-voices` filtrado por licencia; ofrecer descarga opcional de
  `kyutai/pocket-tts` gated solo si el usuario configura `HF_TOKEN` y lo pide. La
  instalación offline usa caché local previamente poblada.
- **B:** exigir `kyutai/pocket-tts` gated y token HF siempre. Problema: onboarding
  bloqueado sin cuenta/token y fallback innecesario.
- **C:** empaquetar pesos en el repo/release. Descartado por tamaño (1,34 GB solo el
  fine-tune), `.gitignore` y licencias (Q-001).

**Consecuencias.** A da onboarding sin fricción y respeta privacidad (sin token
obligatorio); exige documentar revisiones/SHA-256 y aceptar que `kyutai/pocket-tts`
es opcional. B añade control de acceso upstream pero rompe el flujo sin token. C
facilita instalación offline total pero aumenta tamaño/riesgo legal.

**Qué bloquea.** Instrucciones de descarga/onboarding de M1, script de caché de
modelos y pruebas offline.

**Recomendación fundamentada.** **A**: es el flujo empíricamente verificado en M0
sin token; mantener `HF_TOKEN` como opción explícita del operador (nunca guardado en
Git) y documentar claramente que el modelo gated se intenta primero en Rust/Python y
cae al público.

**Resuelta (2026-12-18):** Aprobado el funcionamiento sin `HF_TOKEN` por defecto, con
descargas explícitas, verificables por SHA-256 y reproducibles, y operación
completamente offline una vez instalados los artefactos. Ver
[ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).

---

## Q-005 — Incorporación obligatoria de normalización de texto español (`text_norm`) desde M1/M2

**Contexto.** En M0, `S_CAST` obtuvo WER `0.00` en Voxmancer/CrispASR+Cohere Nano en
las variantes medidas, mientras `S_TECH` —con `422`, `0,35`, `7730U`, `HTTP`, `RTF`,
`CPU`, `JSON`, `Ryzen`, `Docker`— sufrió WER `0.60–0.85` y CER `0.67–0.77`, con
alucinaciones fonéticas (`"vano visa visa"`, `"hijón"`). La causa no está aislada
entre TTS y ASR, pero el texto crudo produce resultados insatisfactorios en
frases técnicas. Existe el riesgo de que el ASR también contribuya al fallo.

**Opciones.**

- **A (recomendada):** `text_norm` es módulo de primera clase y **obligatorio**:
  prototipo funcional en M1 (números, decimales, horas, siglas IT principales,
  glosario mínimo, preservación de puntuación/prosodia) y versión completa en M2/M3
  con tests, trazabilidad y evaluación dual antes/después; extensible para vocablo
  IT y *code-switching*.
- **B:** mover `text_norm` a un hito posterior (M3/M4), enviando texto crudo en M1.
  Riesgo: M1 mediría mal la calidad real y el fallo técnico quedaría sin atacar.
- **C:** confiar en el motor/TTS sin normalización. Contradice la evidencia M0.

**Consecuencias.** A añade trabajo lingüístico y tests (riesgo de reglas mal
calibradas que hay que validar con escucha humana) pero ataca el defecto más visible
y permite medir mejora real con `S_TECH` antes/después. B retrasa la solución y
deja M1 con una calidad aparentemente peor. C es inaceptable con la evidencia.

**Qué bloquea.** AC de M1 (prototipo) y contrato de M2; también la evaluación de
calidad (comparativa con/sin normalización) en M8.

**Recomendación fundamentada.** **A**: hacer obligatorio `text_norm` desde M1 con
alcance controlado y medir antes/después con la evaluación dual (CrispASR auxiliar
+ escucha humana). La causa del WER alto de `S_TECH` debe investigarse en M1 (no se
afirma que solo sea TTS), pero eso refuerza —no debilita— la necesidad de normalizar
el texto de entrada y de escuchar las muestras.

**Resuelta (2026-12-18):** Aprobada `text_norm` española como componente de primera
clase desacoplada del motor de inferencia para permitir evaluación y evolución
independientes; debe contemplar números, fechas, unidades, direcciones IP,
versiones de software, siglas, acrónimos, terminología informática, textos bilingües
y diccionarios de pronunciación configurables. Ver
[ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).

---

## Q-006 — Política estricta del endpoint OpenAI `POST /v1/audio/speech`

**Contexto.** Los clientes OpenAI/LiteLLM pueden enviar parámetros que el motor no
soporta (`speed≠1`, `instructions`, formatos comprimidos, campos extra). Voxmancer
resolvió un caso análogo con HTTP 422 y pruebas de contrato. Aceptar y ignorar en
silencio cambia la semántica de la petición.

**Opciones.**

- **A (recomendada):** contrato estricto con **HTTP 422** y códigos estables para todo
  parámetro no soportado (ADR 0003): `response_format` solo `wav`/`pcm` en v1,
  `speed` solo `1.0`, `instructions` vacío/no-op o 422 si no vacío, campos
  desconocidos 422, pruebas con cliente OpenAI y LiteLLM contra motor falso.
- **B:** ignorar parámetros no soportados silenciosamente; **descartada** por
  deshonesta y difícil de depurar.
- **C:** aceptar todo y simular (p. ej. `speed` remuestreando, MP3 con `ffmpeg` GPL);
  **descartada** en v1 por falta de validación, riesgo de artefactos y licencia GPL
  del `ffmpeg` del host.

**Consecuencias.** A produce errores claros y tests deterministas; algunos clientes
que envíen `speed` o MP3 recibirán 422 y deberán ajustarse. B rompe la confianza y
oculta capacidades. C promete calidad/formatos sin evidencia y arrastra GPL.

**Qué bloquea.** Contrato de API en M2 y pruebas de interoperabilidad M9; define el
esquema de error y OpenAPI.

**Recomendación fundamentada.** **A**, igual que el patrón probado en Voxmancer ADR
0005. Documentar las diferencias con OpenAI (422 vs 400) y ofrecer ampliaciones
futuras solo con ADR y evidencia (p. ej. codificador MP3 con licencia compatible).

**Resuelta (2026-12-18):** Aprobado el contrato estricto (HTTP 422 sin ignorar
silenciosamente parámetros no soportados), validando la interoperabilidad efectiva
con el SDK de OpenAI y LiteLLM. Ver
[ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).

---

## Q-007 — Catálogo inicial de voces y clonación opt-in con consentimiento/retención

**Contexto.** `kyutai/tts-voices` mezcla licencias: `voice-donations/` y
`voice-zero/` (CC0), `alba-mackenna/`, `vctk/`, `cml-tts/fr/` (CC-BY-4.0),
`unmute-prod-website/` (mixto con `ex04_narration_longform_00001.wav`
CC-BY-NC-4.0), y `expresso/`/`ears/` (CC-BY-NC-4.0, excluidas). La voz `lola` parte
de Common Voice `common_voice_es_19762977-enhanced-v2.mp3` (CC0) con embeddings en
`kyutai/pocket-tts-without-voice-cloning` bajo `cc-by-4.0 + Prohibited use`. El
fine-tune castilian clona por defecto `alba-mackenna/casual.wav` (CC-BY-4.0). La
clonación general de voces de usuario plantea consentimiento, retención y borrado.

**Opciones.**

- **A (recomendada):** catálogo inicial **estricto** con `lola` como voz por
  defecto y solo voces con licencia permitida y procedencia registrada (`voice-donations`,
  `voice-zero`, `alba-mackenna`, `vctk`, `cml-tts/fr` si aplica), **exclusión total**
  de `CC-BY-NC` (`expresso/`, `ears/`, `ex04_narration_longform_00001.wav` y cualquier
  fichero mixto sin filtrar). **Clonación desactivada por defecto en M1–M5**; se
  activa como opt-in en **M6** con consentimiento firmado/trazable, `consent_id`,
  hash de audio/estado, retención configurable y borrado/revocación verificables.
- **B:** activar clonación desde M1 con consentimiento. Aumenta riesgo legal/ético y
  complejidad antes de validar el motor; no recomendado.
- **C:** catálogo solo con `lola` y sin clonación nunca. Simple y seguro, pero
  elimina una capacidad diferenciadora y no responde a usuarios con voz propia.

**Consecuencias.** A protege legalmente y permite avanzar en M1 con `lola`/alba;
M6 añade flujos de consentimiento y auditoría. B adelanta funcionalidad con riesgo y
trabajo de UI/almacenamiento no validado. C reduce alcance y obliga a revisar el
roadmap si el propietario la quiere.

**Qué bloquea.** Catálogo M1 (voz por defecto y tests), consentimiento M6 y
evaluación de similitud de voz.

**Recomendación fundamentada.** **A**: coherente con la evidencia legal de
[security/licenses_and_privacy.md](security/licenses_and_privacy.md) y con los
principios de AGENTS.md. Excluir `expresso/`, `ears/` y el fichero NC de
`unmute-prod-website/` de forma explícita; la clonación opt-in en M6 tras validar
motor y flujo de consentimiento. La aceptación de pesos/embeddings `lola` depende de
Q-001.

**Resuelta (2026-12-18):** Aprobada la política de voces: mantener la clonación
desactivada por defecto y excluir voces con licencias incompatibles (`CC-BY-NC`).
Ver [ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).

---

## Q-008 — Aprobación de cierre de M0, autorización de M1 y política de commits locales

**Contexto.** M0-T1 (sondas), M0-T2 (auditoría Voxmancer/licencias), M0-T3
(documentación viva), M0-T4 (auditoría independiente de Gemini 4 Carbon,
`PASS_WITH_MINOR_NOTES`) y M0-T5 (remediación de F-01..F-09) están completadas en la
rama `m0/research-architecture`, pero falta la re-verificación M0-T6 (Gemini 4
Carbon, `thought_level: "medium"`) y la aprobación de Neon. El propietario prohibió
`git push`, merge y escritura en `main`; se autorizaron commits locales pequeños en
la rama del hito.

**Opciones.**

- **A (recomendada):** tras la re-verificación M0-T6 sin bloqueos críticos, el
  propietario resuelve Q-001..Q-007 (al menos Q-001..Q-005) y Neon aprueba el cierre
  de M0 y autoriza M1. Se mantienen commits locales en `m0/research-architecture`
  (y ramas `m1/...` en M1) sin merge/push a `main` hasta autorización explícita.
- **B:** declarar M0 cerrado sin auditoría/enmiendas. Contradice AGENTS.md y la
  Constitución §7/§8.
- **C:** permitir push/merge a `main` ahora. Prohibido actualmente; además no hay
  revisión independiente.

**Consecuencias.** A garantiza trazabilidad y control humano; la resolución de
preguntas puede requerir una ronda de cambios y nueva verificación (commits
adicionales en la rama). B/C violan el proceso y el mandato vigente.

**Qué bloquea.** Paso a M1, apertura de código de producción y cualquier
distribución posterior.

**Recomendación fundamentada.** **A**: cerrar M0 solo después de M0-T4, M0-T6 y las
decisiones del propietario; mantener la política de commits locales en ramas de
hito. M0-T3/M0-T5 **no** declaran M0 cerrado ni aceptado; esa decisión corresponde a
Neon.

**Resuelta (2026-12-18):** Autorizado el cierre formal de M0 y el inicio inmediato de
M1 en la rama `m1/cpu-prototype` creada desde el estado aceptado de M0. Se autorizan
commits locales en ramas de trabajo; `main`, `push`, `merge`, tags y releases
permanecen restringidos hasta autorización explícita. Ver
[ADR 0004](decisions/0004-m0-approval-and-m1-authorization.md).
