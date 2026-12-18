# ADR 0002 — Candidato TTS principal y runtimes para CPU

- **Estado:** Aceptado (2026-12-18; ver ADR 0004)
- **Fecha:** 2026-12-18
- **Decisores:** propietario del proyecto (Javier) y Orchestrator (Neon); auditoría M0-T4/M0-T6 por Gemini 4 Carbon
- **Relacionado:** `docs/research/tts_candidates.md`,
  `docs/research/inference_and_quantization.md`,
  `docs/benchmarks/m0/m0_probe_report.md`, `docs/open_questions.md` (Q-001, Q-003,
  Q-004), ADR 0001, ADR 0004, [ADR 0005](0005-m1-approval-baseline-and-m2-authorization.md)

## Contexto

La sonda M0-T1 verificó en el host de referencia (Ryzen 7 7730U, AVX2, ~11,1 GiB
RAM, sin token HF):

- El binario Rust oficial de `kyutai-labs/pocket-tts` (release v4.0.1, asset
  identificado como 3.3.0) soporta `--language spanish_24l`, `--config hf://…`,
  tokenizer JSON y `--quantize`; los 12 casos terminaron con exit 0.
- Castilian 24L con Rust Q8_0 (`--quantize`): `internal_rtfx = 2.69–2.92`,
  `internal_rtf = 0.342–0.372`, RSS pico `~1.75 GB`; FP32: `internal_rtfx = ~1.17`
  (`1.1737–1.1740`), RSS `~2.58 GB`.
- 6L base `spanish` con Rust Q8_0: `internal_rtfx = 6.51–7.12`, RSS pico
  `~441 MB`.
- Python `pocket-tts 4.0.1` FP32 castilian 24L: `internal_rtfx = 0.87–0.90`
  (más lento que tiempo real), RSS pico `~2,91–2,93 GB`; con `torchao 0.18.0+cpu`
  INT8 la regresión es ~3×. `tokenizers 1.0.0` rompe el paquete; hay que fijar
  `tokenizers<1`.
- No existe GGUF ni ONNX precompilado del fine-tune castilian; `Serveurperso` tiene
  GGUF del `spanish_24l` oficial (Q8_0 379 MB, Q4_K_M 229 MB) y `sherpa-onnx` es
  agnóstico de capas pero requiere exportación propia + tokenizer SentencePiece +
  parche BOS.

## Decisión

1. **Candidato principal para M1: binario Rust oficial `pocket-tts` con
   `serve --quantize` (Q8_0) y configuración del fine-tune
   `inferencekey/pocket-tts-spanish-24l-castilian`**, fijado por SHA-256 del asset y
   por revisión/hash de pesos y config. Se ejecuta como proceso hijo fuera de la API,
   en loopback, con streaming `/tts` y cancelación por desconexión.
2. **Perfil `eco` opcional:** mismo binario Rust con `--language spanish --quantize`
   (6L base) para máquinas con poca RAM (~441 MB RSS, RTFx interno 6,5–7,1).
3. **Alternativa base si Q-001/Q-003 bloquean el fine-tune:** `spanish_24l` oficial
   con Rust Q8_0 (RTFx interno ~2,96, RSS ~1,10 GB).
4. **Python `pocket-tts` FP32 con `tokenizers<1` queda solo como referencia,
   exportación de estado de voz y diagnóstico**, nunca como motor runtime de la API ni
   como dependencia importada por ella. `torchao` INT8 en Python no se activa por
   defecto.
5. **GGUF/ONNX/castilian:** exploración en M3 (viabilidad GGUF Q8_0 y Q4_K_M para
   Castilian 24L sin comprometer prematuramente el runtime de producción); la selección
   definitiva de backend y cuantización queda respaldada por los resultados de M2/M3
   (Q-003 y directiva #6 de ADR 0004).
6. **Sin dependencia de token HF por defecto** (Q-004): descargas explícitas,
   verificables por SHA-256 y reproducibles usando
   `inferencekey/pocket-tts-spanish-24l-castilian` (`gated=false`) y
   `kyutai/pocket-tts-without-voice-cloning` (`gated=false`); tras instalar los
   artefactos, operación completamente offline. La descarga de `kyutai/pocket-tts`
   (`gated=auto`) queda opcional con token del usuario.
7. **Validación en M1:** medir `serve` real por HTTP (health, streaming, TTFA,
   cancelación al desconectar, parada de generación, RSS, hilos, offline) y ejecutar
   **pruebas comparativas de rendimiento y calidad acústica entre FP32 y Q8_0**
   (directiva #4 de ADR 0004) antes de consolidar el prototipo. Si el servidor Rust
   no conserva cancelación/estabilidad, se documenta y se activa el plan de
   contingencia (proceso por petición o adaptador que mate el worker) sin cambiar
   silenciosamente de modelo.

## Consecuencias

### Positivas

- Ruta verificada más rápida que tiempo real en el host objetivo con < 2 GB RSS pico.
- La API queda ligera y sin PyTorch/ONNX en su proceso.
- Perfil `eco` cubre equipos con poca memoria sin cambiar de arquitectura.
- Permite operar sin token HF y offline tras cachear.

### Negativas

- El asset Rust de la release v4.0.1 se identifica como 3.3.0; hay que fijar hash y
  vigilar discrepancias upstream.
- El servidor Rust no se probó en M0 por HTTP ni offline; quedan riesgos de
  streaming/cancelación/red que M1 debe cerrar.
- La clonación castilian depende de un audio de referencia (`alba-mackenna`) y de la
  licencia del fine-tune; si no se aprueba, se degrada a `spanish_24l`.
- El modelo castilian 24L pesa 1,34 GB y no está en Git; la primera descarga requiere
  red explícita.

### Neutras

- La interfaz `Synthesizer` permite añadir GGUF/ONNX/otros modelos más adelante.

## Alternativas consideradas

| Alternativa | Motivo de descarte provisional |
|---|---|
| Python `pocket-tts` como motor de producción | RTFx < 1 en 24L castilian; RSS ~2,9 GB; arrastra PyTorch y `tokenizers<1`; `torchao` regresivo |
| `torchao` INT8 en Python | Medido ~3× más lento que FP32 y sin ahorro de RSS pico |
| `spanish_24l` base con Rust Q8_0 | Más rápido y ligero que castilian, pero no es el fine-tune castellano; se mantiene como alternativa/eco de calidad |
| GGUF castilian en M1 | No existe artefacto; conversión no validada (M3) |
| sherpa-onnx / VolgaGerm en M1 | Requieren export 24L + tokenizer + parche BOS o cambiar exportador; sin paquete castilian |
| Piper/Kokoro/Qwen3-TTS como principal | Sin validación propia de español/castellano en M0; licencias/runtimes pendientes |

## Verificación

- M1 ejecuta el binario Rust real por HTTP y registra fingerprint, versión, SHA-256
  y resultados conforme a `docs/validation.md`.
- Test de imports: `src/voxforge` no importa `torch`, `onnxruntime`, `torchao` ni
  `pocket_tts`.
- El benchmark M1 mide el mismo modelo con Rust Q8_0 y Python FP32 de referencia y
  reporta ambos por separado.
- Cualquier cambio de default se registra en ADR y en `docs/project_status.md`.

## Actualización tras cierre de M1 (ADR 0005, 2026-12-18)

El experimento reproducible `M1-E01` confirmó en el host objetivo (Ryzen 7 7730U):
- **Castilian 24L Q8_0 (Rust):** `wall_rtf` mediana `0,3435` (`internal_rtf` `0,3455` / `2,89x`), TTFA mediana `261 ms` (`p95 419 ms`), pico RSS `1748,3 MB`.
- **Castilian 24L FP32 (Rust):** `wall_rtf` mediana `0,8477`, TTFA `337 ms`, pico RSS `2579,1 MB`; frente a Q8_0, `ΔWER` ortográfica `0,0053`, `0` clips y `0` silencios anómalos.
- **Spanish 6L Q8_0 (perfil Eco):** `wall_rtf` mediana `0,1488` (`6,79x`), TTFA `95 ms`, RSS estable máximo `506,0 MB` y `VmHWM` pico de cuantización en arranque `631,3 MB`.
- **Python FP32 (auxiliar Q-003):** `wall_rtf` `1,1463`, TTFA `784 ms`, pico RSS `2933,6 MB`.

Conforme al [ADR 0005](0005-m1-approval-baseline-and-m2-authorization.md), para el perfil Eco `Spanish 6L Q8_0` (`M1-AC-11`, combinación B+C) se fija un límite provisional de `VmHWM` al arranque de **`≤ 700 MB`** y RSS estable **`≤ 600 MB`**, manteniendo como objetivo de optimización en **M3** un `VmHWM ≤ 600 MB` mediante investigación experimental comparada frente a `M1-E01` de: pesos GGUF precuantizados, cuantización offline, eliminación/reducción de copias temporales en carga, carga por `mmap`, cuantizaciones Q4/Q5/Q6/Q8, precisiones mixtas por componente/capa y reducción de RAM en arranque e inferencia.
