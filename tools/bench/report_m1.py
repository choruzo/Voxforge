#!/usr/bin/env python3
"""Generate docs/benchmarks/m1/m1_report.md strictly from measured JSON files."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from m1_common import ROOT


def fmt(value: Any, digits: int = 3, suffix: str = "") -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "sí" if value else "no"
    if isinstance(value, int):
        return f"{value}{suffix}"
    if isinstance(value, float):
        return f"{value:.{digits}f}{suffix}"
    return str(value)


def fmt_ci(ci: list[float] | None, digits: int = 3) -> str:
    if not ci:
        return "null"
    return f"[{ci[0]:.{digits}f}, {ci[1]:.{digits}f}]"


def fmt_seconds(value: Any, digits: int = 3) -> str:
    return fmt(value, digits, " s")


def md_escape(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return lines


def latest_run_dir(output_root: Path) -> Path:
    candidates = [
        path
        for path in sorted(output_root.iterdir())
        if path.is_dir()
        and (path / "fingerprint.json").exists()
        and (path / "summary.json").exists()
        and (path / "quality_summary.json").exists()
    ]
    if not candidates:
        raise SystemExit(f"no scored benchmark run found under {output_root}")
    return candidates[-1]


def metric(summary: dict[str, Any], system: str, name: str, stat: str = "median") -> Any:
    return summary["systems"].get(system, {}).get("metrics", {}).get(name, {}).get(stat)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the M1 report from JSON.")
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=ROOT / "docs" / "benchmarks" / "m1" / "M1-E01",
    )
    parser.add_argument(
        "--report-path",
        type=Path,
        default=ROOT / "docs" / "benchmarks" / "m1" / "m1_report.md",
    )
    args = parser.parse_args(argv)
    output_root = args.output_root.resolve()
    run_dir = args.run_dir.resolve() if args.run_dir else latest_run_dir(output_root)
    run_id = run_dir.name
    fingerprint = json.loads((run_dir / "fingerprint.json").read_text(encoding="utf-8"))
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    quality = json.loads((run_dir / "quality_summary.json").read_text(encoding="utf-8"))
    verification = summary["verification"]
    print(
        f"[report] generating {args.report_path.relative_to(ROOT)} from {run_dir.name}",
        flush=True,
    )

    host = fingerprint["host"]
    lines: list[str] = [
        "# Informe M1 — Prototipo CPU de síntesis castellana (M1-E01)",
        "",
        f"- **Run:** `{run_id}`",
        f"- **Generado automáticamente:** `{datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}` "
        "desde `fingerprint.json`, `summary.json` y `quality_summary.json` "
        "(sin cifras escritas a mano).",
        "- **Estado del hito:** **M1 ABIERTO** — correcciones `M1-T3a` aplicadas; "
        "auditoría independiente `M1-T3` por GLM 5.3 Flash (`nan/glm5.3-flash`, "
        '`variant: "xhigh"`) con veredicto `PASS_WITH_MINOR_NOTES` (0 CRITICAL/HIGH/MEDIUM, '
        "5 LOW remediados en `M1-T4`); pendientes evaluación auditiva humana "
        "(`M1-AC-10`), re-verificación independiente `M1-T5` (GLM 5.3 Flash), decisión "
        "del propietario sobre `M1-AC-11` y aprobación final de Orchestrator (Neon); "
        "el implementador no concede el cierre.",
        "",
        "## 1. Huella de entorno y reproducibilidad",
        "",
    ]
    lines.extend(
        table(
            ["Campo", "Valor"],
            [
                ["Host", md_escape(host.get("hostname"))],
                ["OS / kernel", f"{md_escape(host.get('os'))} / `{host.get('kernel')}`"],
                ["CPU", md_escape(host.get("cpu"))],
                [
                    "Núcleos / hilos lógicos",
                    f"{host.get('cores')} / {host.get('threads')}",
                ],
                ["RAM total", f"{fmt(host.get('ram_total_bytes'), 0)} B"],
                ["Gobernador", md_escape(host.get("governor"))],
                [
                    "Flags AVX2 / AVX-512",
                    f"{'avx2' in host.get('cpu_flags', [])} / {host.get('avx512')}",
                ],
                [
                    "loadavg inicio / fin",
                    f"{host.get('loadavg_start')} / {host.get('loadavg_end')}",
                ],
                [
                    "Energía RAPL",
                    f"disponible={fingerprint['energy'].get('rapl_available')}; "
                    f"energy_j={fingerprint['energy'].get('energy_j')} "
                    f"({fingerprint['energy'].get('energy_reason')})",
                ],
                [
                    "kernel cmdline sanitizado",
                    "UUID raíz redactado (`root=UUID=<REDACTED>`)"
                    if "root=UUID=<REDACTED>" in str(host.get("kernel_cmdline"))
                    else "sin UUID raíz en cmdline registrada",
                ],
            ],
        )
    )
    lines.extend(["", "### Motor, modelos y artefactos", ""])
    lines.extend(
        table(
            ["Artefacto", "Versión / SHA-256 / comprobación", "Estado"],
            [
                [
                    "Binario Rust `pocket-tts`",
                    f"`{fingerprint['engine'].get('version_output')}`; "
                    f"`{fingerprint['engine'].get('binary_sha256')}`; "
                    f"flags Q8_0 `{fingerprint['engine'].get('flags')}` / "
                    f"FP32 `{fingerprint['engine'].get('flags_fp32')}`",
                    "coincide" if fingerprint["engine"].get("binary_match") else "NO coincide",
                ],
                [
                    "Castilian 24L (model.safetensors)",
                    f"repo `{fingerprint['models']['castilian-24l'].get('repo')}`; "
                    f"`{fingerprint['models']['castilian-24l'].get('sha256')}`; "
                    f"{fingerprint['models']['castilian-24l'].get('size_bytes')} B; "
                    f"licencia `{fingerprint['models']['castilian-24l'].get('license')}`",
                    "coincide"
                    if fingerprint["models"]["castilian-24l"].get("sha256_match")
                    else "NO coincide",
                ],
                [
                    "Spanish 6L (model.safetensors)",
                    f"repo `{fingerprint['models']['spanish-6l'].get('repo')}`; "
                    f"`{fingerprint['models']['spanish-6l'].get('sha256')}`; "
                    f"{fingerprint['models']['spanish-6l'].get('size_bytes')} B",
                    "coincide"
                    if fingerprint["models"]["spanish-6l"].get("sha256_match")
                    else "NO coincide",
                ],
                [
                    "Tokenizer",
                    f"`{fingerprint['tokenizer'].get('repo')}` / "
                    f"`{fingerprint['tokenizer'].get('file')}`; "
                    f"`{fingerprint['tokenizer'].get('sha256')}`",
                    fingerprint["tokenizer"].get("sha256")
                    == fingerprint["tokenizer"].get("expected_sha256"),
                ],
                [
                    "Estado de voz Alba Castilian 24L",
                    f"`{fingerprint['voice'].get('voice_state_sha256')}`; "
                    f"voice manifest `{fingerprint['voice'].get('voice_manifest_sha256')}`; "
                    f"pesos={fingerprint['voice'].get('model_weights_match')}, "
                    f"config={fingerprint['voice'].get('config_match')}, "
                    f"audio fuente={fingerprint['voice'].get('source_audio_match')}, "
                    f"estado={fingerprint['voice'].get('voice_state_manifest_match')}",
                    "compatible"
                    if fingerprint["artifacts_verification"].get(
                        "voice_state_exported_specifically_for_castilian"
                    )
                    else "revisar",
                ],
                [
                    "Runtime Python API",
                    f"Python `{fingerprint['runtime'].get('python')}`; "
                    f"torch={fingerprint['runtime'].get('torch')}, "
                    f"onnxruntime={fingerprint['runtime'].get('onnxruntime')}, "
                    f"torchao={fingerprint['runtime'].get('torchao')}, "
                    f"pocket_tts={fingerprint['runtime'].get('pocket_tts')}",
                    "sin motores en proceso",
                ],
                [
                    "Herramientas externas",
                    f"ffmpeg `{fingerprint['runtime'].get('ffmpeg')}`; "
                    f"strace `{fingerprint['runtime'].get('strace')}`; "
                    f"CrispASR `{fingerprint['tools'].get('crispasr', {}).get('version')}` "
                    f"(`{fingerprint['tools'].get('crispasr', {}).get('sha256')}`); "
                    "Cohere Nano Q4_K "
                    f"`{fingerprint['tools'].get('cohere_nano_q4_k', {}).get('sha256')}`",
                    "solo lectura"
                    if fingerprint["tools"].get("crispasr", {}).get("read_only")
                    else "revisar",
                ],
                [
                    "Corpus y diccionario",
                    f"`{fingerprint['tools'].get('phrases_m1_sha256')}`; "
                    f"diccionario `{fingerprint['tools'].get('custom_dictionary_sha256')}`; "
                    f"normalizer `{fingerprint['tools'].get('normalizer_version')}`",
                    "fijados por SHA-256",
                ],
            ],
        )
    )

    protocol = fingerprint["protocol"]
    lines.extend(
        [
            "",
            "## 2. Protocolo y metodología",
            "",
            f"- Semilla de generación `{protocol.get('seed')}`; bootstrap con "
            f"`{protocol.get('bootstrap_resamples')}` remuestreos, semilla "
            f"`{protocol.get('bootstrap_seed')}`; `{protocol.get('warmups')}` calentamientos "
            "registrados aparte en `warmups.jsonl` y excluidos de los estadísticos; "
            f"`{protocol.get('repetitions')}` repeticiones medidas por caso en régimen `warm`.",
            f"- Filas medidas: `{summary['counts'].get('measured_rows')}`; filas de calentamiento: "
            f"`{summary['counts'].get('warmup_rows')}`; errores: "
            f"`{summary['counts'].get('errors')}`; duración total del run "
            f"`{fmt_seconds(summary.get('elapsed_s'), 1)}`.",
            "- Métricas separadas explícitamente: `internal_rtf`/`internal_rtfx` (líneas "
            "`Generated:` de stderr del motor Rust, sin carga), `wall_rtf`/`wall_rtfx` "
            "(extremo a extremo vía HTTP API/servicio, incluyendo `text_norm`) y `ttfa_s` "
            "(primer byte PCM real: `byte > 44` en WAV, `byte > 0` en PCM).",
            "- La configuración `rust-castilian24l-q8-raw` ejecuta `text_norm=OFF` a través de "
            "`SynthesisService` (transporte sin uvicorn; diagnóstico A/B pareado); el resto "
            "de configuraciones usan la API HTTP real `/v1/audio/speech`.",
            "- El arranque frío se etiqueta `cold_uncontrolled`: no se vació la caché del SO; "
            "`load_time_s` y `voice_state_time_s` se midieron con timestamps `strace openat` "
            "sobre procesos nuevos (ver columna de método en `results.jsonl`).",
            "- `voice_state_time_s` en workers residentes (`warm`) es `null` con "
            "`voice_state_time_reason = not_separated_in_serve` porque el servidor Rust no "
            "separa esa fase en ejecución caliente; nunca se estimó.",
            "- La referencia Python FP32 (entorno de solo lectura de M0) es una **referencia "
            "experimental auxiliar (Q-003)** y no un candidato de runtime.",
            "- Energía: todos los resultados llevan `energy_j: null` y "
            "`energy_reason: no_permission` (RAPL no legible sin `sudo`).",
            "",
        ]
    )

    lines.extend(
        [
            "## 3. Rendimiento",
            "",
            "### 3.1. Agregados por sistema",
            "",
        ]
    )
    aggregate_rows: list[list[str]] = []
    for system, data in sorted(summary["systems"].items()):
        if data.get("reference_only"):
            continue
        metrics = data["metrics"]
        aggregate_rows.append(
            [
                f"`{system}`",
                str(data["n_ok"]),
                f"{data['model']} / {data['quant']}",
                f"{data.get('rayon_num_threads')} / {data.get('threads_measured')}",
                fmt(metrics["internal_rtf"]["median"], 4),
                fmt(metrics["internal_rtfx"]["median"], 2),
                fmt(metrics["wall_rtf"]["median"], 4),
                fmt(metrics["wall_rtf"]["iqr"], 4),
                fmt_ci(metrics["wall_rtf"]["bootstrap_ci95"], 4),
                fmt(metrics["ttfa_s"]["median"], 3),
                fmt(metrics["ttfa_s"]["p95"], 3),
                fmt(data.get("weighted_rtf"), 4),
                fmt(data.get("weighted_internal_rtf"), 4),
                fmt(metrics["peak_rss_mb"]["max"], 1),
                fmt(metrics["rss_steady_mb"]["max"], 1),
                fmt(metrics["mem_available_mb"]["min"], 1),
                str(data["n_errors"]),
            ]
        )
    lines.extend(
        table(
            [
                "Sistema",
                "n",
                "Modelo / quant",
                "Rayon / hilos reales",
                "internal_rtf mediana",
                "internal_rtfx mediana",
                "wall_rtf mediana",
                "wall_rtf IQR",
                "wall_rtf bootstrap IC95",
                "ttfa_s mediana",
                "ttfa_s p95",
                "weighted_rtf",
                "weighted_internal_rtf",
                "peak RSS MB (máx)",
                "RSS steady MB (máx)",
                "MemAvailable MB (mín)",
                "errores",
            ],
            aggregate_rows,
        )
    )
    lines.append("")
    lines.append(
        "Nota: `weighted_rtf = Σ gen_time_s / Σ audio_duration_s`; la media aritmética y "
        "demás estadísticos están en `summary.json`. `internal_rtf` y `wall_rtf` no se "
        "mezclan; `ttfa_s` se reporta aparte."
    )
    lines.append("")

    lines.extend(["### 3.2. Detalle por sistema y frase", ""])
    for system in (
        "rust-castilian24l-q8",
        "rust-castilian24l-q8-raw",
        "rust-castilian24l-fp32",
        "rust-spanish6l-q8",
    ):
        data = summary["systems"].get(system)
        if not data:
            continue
        lines.extend(
            [
                f"#### `{system}`",
                "",
            ]
        )
        phrase_rows: list[list[str]] = []
        for phrase_id, phrase_stats in sorted(data["per_phrase"].items()):
            phrase_rows.append(
                [
                    f"`{phrase_id}`",
                    str(phrase_stats["n"]),
                    fmt(phrase_stats["wall_rtf"]["median"], 4),
                    fmt(phrase_stats["wall_rtf"]["iqr"], 4),
                    fmt(phrase_stats["internal_rtf"]["median"], 4),
                    fmt(phrase_stats["internal_rtfx"]["median"], 2),
                    fmt(phrase_stats["ttfa_s"]["median"], 3),
                    fmt(phrase_stats["ttfa_s"]["p95"], 3),
                    fmt(phrase_stats["weighted_rtf"], 4),
                    fmt(phrase_stats["audio_duration_s"]["median"], 2),
                ]
            )
        lines.extend(
            table(
                [
                    "Frase",
                    "n",
                    "wall_rtf mediana",
                    "wall_rtf IQR",
                    "internal_rtf mediana",
                    "internal_rtfx mediana",
                    "ttfa_s mediana",
                    "ttfa_s p95",
                    "weighted_rtf",
                    "duración audio s",
                ],
                phrase_rows,
            )
        )
        lines.append("")

    lines.extend(["### 3.3. Barrido de hilos (`RAYON_NUM_THREADS` 1/2/4, subset core)", ""])
    thread_rows: list[list[str]] = []
    for threads in (1, 2, 4):
        system = f"rust-castilian24l-q8-t{threads}"
        data = summary["systems"].get(system)
        if not data:
            continue
        metrics = data["metrics"]
        per_phrase = data["per_phrase"]
        thread_rows.append(
            [
                f"`{system}`",
                str(threads),
                str(data.get("threads_measured")),
                fmt(metrics["internal_rtf"]["median"], 4),
                fmt(metrics["internal_rtfx"]["median"], 2),
                fmt(metrics["wall_rtf"]["median"], 4),
                fmt(data.get("weighted_rtf"), 4),
                fmt(metrics["ttfa_s"]["median"], 3),
                fmt(metrics["peak_rss_mb"]["max"], 1),
                ", ".join(
                    f"{pid}:{fmt(stats['wall_rtf']['median'], 3)}"
                    for pid, stats in sorted(per_phrase.items())
                ),
            ]
        )
    lines.extend(
        table(
            [
                "Sistema",
                "RAYON_NUM_THREADS config",
                "hilos reales medidos",
                "internal_rtf mediana",
                "internal_rtfx mediana",
                "wall_rtf mediana",
                "weighted_rtf",
                "ttfa_s mediana",
                "peak RSS MB",
                "wall_rtf mediana por frase",
            ],
            thread_rows,
        )
    )
    lines.append("")

    lines.extend(["### 3.4. Arranque frío (`cold_uncontrolled`, 3 arranques por modelo)", ""])
    cold_rows: list[list[str]] = []
    for system, data in sorted(summary.get("cold_start", {}).items()):
        cold_rows.append(
            [
                f"`{system}`",
                str(data["n_ok"]),
                fmt(data["load_time_s"]["median"], 4),
                fmt(data["load_time_s"]["p95"], 4),
                fmt(data["voice_state_time_s"]["median"], 4),
                fmt(data["ttfa_s"]["median"], 4),
                fmt(data["ttfa_s"]["p95"], 4),
                fmt(data["wall_rtf"]["median"], 4),
                fmt(data["gen_time_s"]["median"], 4),
            ]
        )
    lines.extend(
        table(
            [
                "Sistema",
                "n",
                "load_time_s mediana",
                "load_time_s p95",
                "voice_state_time_s mediana",
                "primer ttfa_s mediana",
                "primer ttfa_s p95",
                "primer wall_rtf mediana",
                "primer gen_time_s mediana",
            ],
            cold_rows,
        )
    )
    lines.append("")

    lines.extend(["### 3.5. Referencia auxiliar Python FP32 (Q-003, experimental)", ""])
    python_rows: list[list[str]] = []
    python_ref = summary.get("auxiliary_reference", {}).get("python_fp32", {})
    python_system_stats = summary["systems"].get("python-castilian24l-fp32-aux", {})
    for row in python_ref.get("rows", []):
        python_rows.append(
            [
                f"`{row['phrase_id']}`",
                str(row.get("repeat_index")),
                fmt(row.get("load_time_s"), 4),
                fmt(row.get("voice_state_time_s"), 4),
                fmt(row.get("ttfa_s"), 4),
                fmt(row.get("wall_rtf"), 4),
                fmt(row.get("peak_rss_mb"), 1),
                fmt(row.get("rss_steady_mb"), 1),
                str(row.get("torch_num_threads")),
                fmt(row.get("internal_rtf"), 4),
            ]
        )
    if python_rows:
        lines.extend(
            table(
                [
                    "Frase",
                    "rep",
                    "load_time_s",
                    "voice_state_time_s",
                    "ttfa_s",
                    "wall_rtf",
                    "peak RSS MB",
                    "RSS steady MB",
                    "torch threads",
                    "internal_rtf",
                ],
                python_rows,
            )
        )
    else:
        lines.append("No disponible en este run.")
    if python_system_stats:
        lines.append("")
        lines.append(
            f"Agregado Python FP32 (n={python_system_stats.get('n_ok')}): "
            f"wall_rtf mediana {fmt(python_system_stats['metrics']['wall_rtf']['median'], 4)}, "
            f"ttfa_s mediana {fmt(python_system_stats['metrics']['ttfa_s']['median'], 4)}, "
            f"peak RSS MB {fmt(python_system_stats['metrics']['peak_rss_mb']['max'], 1)}. "
            "`internal_rtf` es `null` con motivo `not_supported` (no expone líneas "
            "`Generated:`)."
        )
    lines.append("")

    q8_peak = metric(summary, "rust-castilian24l-q8", "peak_rss_mb", "max")
    eco_peak = metric(summary, "rust-spanish6l-q8", "peak_rss_mb", "max")
    eco_steady = metric(summary, "rust-spanish6l-q8", "rss_steady_mb", "max")
    api_rss_max = max(
        (
            data["metrics"]["api_rss_mb"]["max"]
            for data in summary["systems"].values()
            if data["metrics"]["api_rss_mb"]["max"] is not None
        ),
        default=None,
    )
    mem_available_min = min(
        (
            data["metrics"]["mem_available_mb"]["min"]
            for data in summary["systems"].values()
            if data["metrics"]["mem_available_mb"]["min"] is not None
        ),
        default=None,
    )
    q8_ok = q8_peak is not None and q8_peak <= 2048
    eco_ok = eco_peak is not None and eco_peak <= 600
    api_ok = api_rss_max is not None and api_rss_max < 200
    mem_ok = mem_available_min is not None and mem_available_min >= 1024
    lines.extend(
        [
            "### 3.6. Presupuesto de recursos observado (M1-AC-11)",
            "",
            f"- Pico RSS worker Castilian 24L Q8_0: `{fmt(q8_peak, 2)} MB` "
            f"(objetivo ≤ 2048 MB): `{'cumple' if q8_ok else 'no cumple'}`.",
            f"- Pico RSS perfil eco Spanish 6L Q8_0 (`VmHWM`): `{fmt(eco_peak, 2)} MB` "
            f"(objetivo ≤ 600 MB): `{'cumple' if eco_ok else 'no cumple'}`; RSS estable "
            f"máximo en `spanish-6l` (`VmRSS`): `{fmt(eco_steady, 2)} MB`.",
            f"- RSS máximo del proceso API/arnés: `{fmt(api_rss_max, 2)} MB` "
            f"(objetivo < 200 MB): `{'cumple' if api_ok else 'no cumple'}`.",
            f"- `MemAvailable` mínimo muestreado: `{fmt(mem_available_min, 2)} MB` "
            f"(suelo ≥ 1024 MB): `{'cumple' if mem_ok else 'no cumple'}`.",
            "",
            "Nota `M1-AC-11`: el umbral de `600 MB` no se modifica. El `VmHWM` de "
            f"`{fmt(eco_peak, 2)} MB` incluye el pico transitorio de cuantización al arranque "
            f"del worker; el RSS estable medido en `spanish-6l` es `{fmt(eco_steady, 2)} MB`. "
            "El criterio se reporta honestamente con el `VmHWM` tal como exige el protocolo.",
            "",
        ]
    )

    lines.extend(["## 4. Verificación de runtime y offline", ""])
    streaming = verification.get("streaming_api", {})
    pcm = verification.get("pcm_streaming", {})
    cli = verification.get("cli", {})
    cancel = verification.get("cancel", {})
    slow = verification.get("slow_reader", {})
    offline = verification.get("offline", {})
    wav_validation = verification.get("wav_validation", {})
    lines.extend(
        table(
            ["Prueba", "Resultado observado", "Estado"],
            [
                [
                    "Streaming API WAV + cabeceras",
                    f"muestras={streaming.get('samples')}; primer chunk antes de completar="
                    f"{streaming.get('all_first_chunk_before_completion')}; cabecera WAV "
                    f"streaming coherente={streaming.get('all_wav_streaming_headers_coherent')}; "
                    f"`X-Voxforge-TTFA-Ms` presente={streaming.get('all_ttfa_headers_present')}; "
                    f"delta máx cabecera-cliente="
                    f"{fmt(streaming.get('max_abs_ttfa_header_delta_s'), 4)} s",
                    "verde" if streaming.get("ok") else "revisar",
                ],
                [
                    "Streaming PCM (`byte > 0`)",
                    f"ttfa_s={fmt(pcm.get('ttfa_s'), 4)}; gen_time_s="
                    f"{fmt(pcm.get('gen_time_s'), 4)}; bytes={pcm.get('pcm_bytes')}; "
                    f"content-type=`{pcm.get('content_type')}`; "
                    f"mean/max={fmt(pcm.get('mean_volume_db'), 2)}/"
                    f"{fmt(pcm.get('max_volume_db'), 2)} dB",
                    "verde" if pcm.get("ok") else "revisar",
                ],
                [
                    "CLI `voxforge synth` real",
                    f"rc={cli.get('returncode')}; duración={fmt_seconds(cli.get('duration_s'))}; "
                    f"mean/max={fmt(cli.get('mean_volume_db'), 2)}/"
                    f"{fmt(cli.get('max_volume_db'), 2)} dB; engine=`{cli.get('engine')}`",
                    "verde" if cli.get("ok") else "revisar",
                ],
                [
                    "Cancelación por desconexión",
                    "latencia hasta liberar generación="
                    f"{fmt_seconds(cancel.get('cancel_latency_s'), 4)}; "
                    f"active_requests=0={cancel.get('active_requests_cleared')}; "
                    f"siguiente petición={cancel.get('follow_up_ok')} "
                    f"({fmt_seconds(cancel.get('follow_up_elapsed_s'), 3)}); "
                    f"mismo PID worker={cancel.get('worker_pid_unchanged')}",
                    "verde" if cancel.get("ok") else "revisar",
                ],
                [
                    "Backpressure lector lento (timeout de drenaje)",
                    f"timeout observado={slow.get('timeout_observed')} en "
                    f"{fmt_seconds(slow.get('timeout_latency_s'), 2)}; métrica de error +"
                    f"{fmt(slow.get('engine_timeout_metric_delta'), 0)}; siguiente petición="
                    f"{slow.get('follow_up_ok')} "
                    f"({fmt_seconds(slow.get('follow_up_elapsed_s'), 3)}); "
                    f"mismo PID worker={slow.get('worker_pid_unchanged')}",
                    "verde" if slow.get("ok") else "revisar",
                ],
                [
                    "Offline estricto + strace",
                    f"strace_disponible={offline.get('strace_available')}; líneas connect totales="
                    f"{offline.get('connect_lines_total')}; connects externos="
                    f"{len(offline.get('external_connect_attempts') or [])}; loopback="
                    f"{offline.get('loopback_connect_targets')}; "
                    f"HF_HUB_OFFLINE=1 y proxies inválidos="
                    f"{offline.get('env', {}).get('HTTP_PROXY')}",
                    "verde" if offline.get("ok") else "revisar",
                ],
                [
                    "Validación de todos los WAV guardados",
                    f"total={wav_validation.get('total_wavs')}; todos válidos="
                    f"{wav_validation.get('all_valid')}; 24 kHz mono s16le="
                    f"{wav_validation.get('all_24khz_mono_s16le')}; RMS no nulo="
                    f"{wav_validation.get('all_rms_nonzero')}; mean_volume dB rango "
                    f"[{fmt(wav_validation.get('mean_volume_db_min'), 2)}, "
                    f"{fmt(wav_validation.get('mean_volume_db_max'), 2)}]",
                    "verde" if wav_validation.get("all_valid") else "revisar",
                ],
                [
                    "Procesos huérfanos y limpieza",
                    f"huérfanos tras el run={verification.get('orphan_processes_after_run')}",
                    "verde" if verification.get("orphans", {}).get("ok") else "revisar",
                ],
                [
                    "Imports prohibidos en `src/voxforge`",
                    f"ofensores={verification.get('imports', {}).get('offenders')}",
                    "verde" if verification.get("imports", {}).get("ok") else "revisar",
                ],
                [
                    "Higiene de repositorio (`git ls-files`)",
                    "archivos rastreados al cierre del run M1-E01="
                    f"{verification.get('repo_hygiene', {}).get('tracked_files')}; "
                    f"binarios={verification.get('repo_hygiene', {}).get('tracked_binaries')}; "
                    f"rutas ignoradas rastreadas="
                    f"{verification.get('repo_hygiene', {}).get('tracked_ignored_dirs')}",
                    "verde" if verification.get("repo_hygiene", {}).get("ok") else "revisar",
                ],
            ],
        )
    )
    lines.append("")

    methodology = quality.get("methodology", {})
    lines.extend(["## 5. Evaluación de calidad automática y acústica", ""])
    lines.extend(
        [
            "- **Estado de escucha humana:** "
            f"`{quality.get('human_listening', {}).get('status')}`. "
            "No se han inventado ni rellenado puntuaciones; la retro-transcripción es auxiliar.",
            f"- **ASR auxiliar:** `{quality['asr'].get('tool')}` + "
            f"`{quality['asr'].get('model')}`; muestras transcritas="
            f"{quality['asr'].get('samples_transcribed')}; ejecuciones CrispASR únicas="
            f"{quality['asr'].get('unique_wavs_processed_with_crispasr')}; caché="
            f"{quality['asr'].get('cache_hits')}; no disponibles="
            f"{quality['asr'].get('asr_unavailable_samples')}.",
            f"- **Salvedad:** {quality['asr'].get('caveat')}",
            f"- **Métrica principal no circular (`orthographic`):** "
            f"{methodology.get('orthographic')}",
            f"- **Métrica complementaria simétrica (`spoken_canonical`):** "
            f"{methodology.get('spoken_canonical')} "
            f"(normalizer `{methodology.get('spoken_canonical_normalizer_version')}`).",
            f"- **Diagnóstico legado (`asymmetric_vs_spoken_ref`):** "
            f"{methodology.get('asymmetric_vs_spoken_ref')}",
            f"- **Trazabilidad de normalizer:** {methodology.get('normalizer_version_note')}",
            "",
            "### 5.1. WER/CER auxiliares por sistema (métricas limpias)",
            "",
        ]
    )
    wer_rows: list[list[str]] = []
    for system, data in sorted(quality["systems"].items()):
        orth = data.get("orthographic", {})
        canonical = data.get("spoken_canonical", {})
        wer_rows.append(
            [
                f"`{system}`",
                str(data.get("n_ok")),
                fmt(orth.get("corpus_wer"), 4),
                fmt(orth.get("corpus_cer"), 4),
                fmt(orth.get("macro_wer"), 4),
                fmt(canonical.get("corpus_wer"), 4),
                fmt(canonical.get("corpus_cer"), 4),
                fmt(canonical.get("median_wer"), 4),
                fmt(canonical.get("exact_match_rate"), 4),
            ]
        )
    lines.extend(
        table(
            [
                "Sistema",
                "n",
                "WER corpus ortográfica",
                "CER corpus ortográfica",
                "WER macro ortográfica",
                "WER corpus canónica",
                "CER corpus canónica",
                "WER mediana canónica",
                "coincidencia exacta canónica",
            ],
            wer_rows,
        )
    )
    lines.append("")
    lines.append(
        "Detección: minúsculas, NFD sin tildes, puntuación a espacios y colapso de espacios; "
        "WER sobre tokens y CER sobre caracteres sin espacios. `orthographic` compara la "
        "transcripción frente a `raw_text` sin usar `text_norm` en el scoring; "
        "`spoken_canonical` normaliza ambos lados con `normalize_spanish` y el diccionario "
        "configurable. El diagnóstico asimétrico legado se conserva en "
        "`quality_summary.json` → `systems.<sistema>.asymmetric_vs_spoken_ref` y "
        "`samples.<i>.metrics.asymmetric_vs_spoken_ref`."
    )
    lines.append("")

    legacy_rows: list[list[str]] = []
    for system, data in sorted(quality["systems"].items()):
        legacy = data.get("asymmetric_vs_spoken_ref", {})
        legacy_rows.append(
            [
                f"`{system}`",
                str(data.get("n_ok")),
                fmt(legacy.get("corpus_wer"), 4),
                fmt(legacy.get("corpus_cer"), 4),
                fmt(legacy.get("macro_wer"), 4),
            ]
        )
    lines.extend(
        [
            "#### Diagnóstico legado asimétrico (no usado para aceptación)",
            "",
        ]
    )
    lines.extend(
        table(
            [
                "Sistema",
                "n",
                "WER corpus legado",
                "CER corpus legado",
                "WER macro legado",
            ],
            legacy_rows,
        )
    )
    lines.append("")

    for system in (
        "rust-castilian24l-q8",
        "rust-castilian24l-q8-raw",
        "rust-castilian24l-fp32",
        "rust-spanish6l-q8",
    ):
        data = quality["systems"].get(system)
        if not data:
            continue
        lines.extend([f"#### WER/CER por frase — `{system}`", ""])
        rows: list[list[str]] = []
        orth_per_phrase = data.get("orthographic", {}).get("per_phrase", {})
        canonical_per_phrase = data.get("spoken_canonical", {}).get("per_phrase", {})
        for phrase_id in sorted(set(orth_per_phrase) | set(canonical_per_phrase)):
            orth_stats = orth_per_phrase.get(phrase_id, {})
            canonical_stats = canonical_per_phrase.get(phrase_id, {})
            rows.append(
                [
                    f"`{phrase_id}`",
                    str(orth_stats.get("n", canonical_stats.get("n"))),
                    fmt(orth_stats.get("wer"), 4),
                    fmt(orth_stats.get("cer"), 4),
                    fmt(canonical_stats.get("wer"), 4),
                    fmt(canonical_stats.get("cer"), 4),
                    fmt(canonical_stats.get("exact_match_rate"), 4),
                ]
            )
        lines.extend(
            table(
                [
                    "Frase",
                    "n",
                    "WER corpus ortográfica",
                    "CER corpus ortográfica",
                    "WER corpus canónica",
                    "CER corpus canónica",
                    "coincidencia exacta canónica",
                ],
                rows,
            )
        )
        lines.append("")

    def _comparison_section(name: str, heading: str) -> None:
        comparison = quality["comparisons"].get(name)
        if not comparison:
            return
        lines.extend(
            [
                f"### {heading}",
                "",
                f"- `system_a={comparison['system_a']}`, `system_b={comparison['system_b']}`. "
                f"{comparison['delta_definition']}.",
                "",
            ]
        )
        metrics = comparison.get("metrics", {})
        for metric_name, metric_label in (
            ("orthographic", "ortográfica no circular"),
            ("spoken_canonical", "canónica simétrica hablada"),
        ):
            detail = metrics.get(metric_name)
            if not detail:
                continue
            lines.extend(
                [
                    f"**Métrica {metric_label} (`{metric_name}`).**",
                    "",
                    f"- Diferencia pareada por frase WER: media "
                    f"`{fmt(detail['phrase_level']['wer'].get('mean_delta'), 4)}` "
                    f"IC95 `{fmt_ci(detail['phrase_level']['wer'].get('ci95'), 4)}` "
                    f"(n={detail['phrase_level']['wer'].get('n_pairs')}).",
                    f"- Diferencia pareada por frase CER: media "
                    f"`{fmt(detail['phrase_level']['cer'].get('mean_delta'), 4)}` "
                    f"IC95 `{fmt_ci(detail['phrase_level']['cer'].get('ci95'), 4)}`.",
                    f"- Diferencia a nivel de muestra WER: media "
                    f"`{fmt(detail['sample_level']['wer'].get('mean_delta'), 4)}` "
                    f"IC95 `{fmt_ci(detail['sample_level']['wer'].get('ci95'), 4)}` "
                    f"(n={detail['sample_level']['wer'].get('n_pairs')}).",
                    "",
                ]
            )
            rows: list[list[str]] = []
            for item in detail["per_phrase"]:
                rows.append(
                    [
                        f"`{item['phrase_id']}`",
                        fmt(item["wer_a"], 4),
                        fmt(item["wer_b"], 4),
                        fmt(item["delta_wer_a_minus_b"], 4),
                        fmt(item["cer_a"], 4),
                        fmt(item["cer_b"], 4),
                        fmt(item["delta_cer_a_minus_b"], 4),
                    ]
                )
            lines.extend(
                table(
                    [
                        "Frase",
                        "WER a",
                        "WER b",
                        "ΔWER (a−b)",
                        "CER a",
                        "CER b",
                        "ΔCER (a−b)",
                    ],
                    rows,
                )
            )
            lines.append("")

    _comparison_section("text_norm_off_vs_on", "5.2. `text_norm` OFF vs ON (Q-005)")
    _comparison_section("q8_vs_fp32", "5.3. Castilian 24L Q8_0 vs FP32 (Directiva #4)")
    _comparison_section(
        "spanish6l_vs_castilian24l_q8", "5.4. Spanish 6L Q8_0 vs Castilian 24L Q8_0"
    )

    legacy_text_cmp = quality["comparisons"].get("text_norm_off_vs_on", {}).get("metrics", {})
    legacy_detail = legacy_text_cmp.get("asymmetric_vs_spoken_ref", {})
    legacy_p02 = next(
        (item for item in legacy_detail.get("per_phrase", []) if item["phrase_id"] == "P02_S_TECH"),
        None,
    )
    legacy_p02_text = (
        f"OFF `{fmt(legacy_p02['wer_a'], 4)}` → ON `{fmt(legacy_p02['wer_b'], 4)}`"
        if legacy_p02
        else "no disponible"
    )
    lines.extend(
        [
            "### 5.5. Diagnóstico legado asimétrico vs `spoken_reference`",
            "",
            "La cifra antigua comparaba la salida ortográfica con ITN del ASR (p. ej. "
            "`HTTP`, `422`, `0,35`, `99,5%`) contra la `spoken_reference` expandida, lo "
            "que penalizaba artificialmente a `text_norm ON`; se conserva solo como "
            "diagnóstico de transparencia con el run anterior y no se usa para "
            "`M1-AC-06`. En `P02_S_TECH` fue WER asimétrico "
            f"{legacy_p02_text}.",
            "",
        ]
    )

    acoustic = quality.get("objective_audio_quality", {})
    lines.extend(["### 5.6. Diagnóstico acústico objetivo Q8_0 vs FP32", ""])
    acoustic_rows: list[list[str]] = []
    for item in acoustic.get("per_phrase", []):
        acoustic_rows.append(
            [
                f"`{item['phrase_id']}`",
                fmt(item["duration_s_q8"], 3),
                fmt(item["duration_s_fp32"], 3),
                fmt(item["delta_duration_s_q8_minus_fp32"], 3),
                fmt(item["mean_volume_db_q8"], 2),
                fmt(item["mean_volume_db_fp32"], 2),
                fmt(item["delta_mean_volume_db_q8_minus_fp32"], 2),
                fmt(item["max_volume_db_q8"], 2),
                fmt(item["max_volume_db_fp32"], 2),
                fmt(item["delta_max_volume_db_q8_minus_fp32"], 2),
                f"{item['clipping_samples_q8']} / {item['clipping_samples_fp32']}",
                f"{item['anomalous_silence_q8']} / {item['anomalous_silence_fp32']}",
            ]
        )
    lines.extend(
        table(
            [
                "Frase",
                "dur Q8 s",
                "dur FP32 s",
                "Δdur",
                "mean_vol Q8 dB",
                "mean_vol FP32 dB",
                "Δmean_vol",
                "max_vol Q8 dB",
                "max_vol FP32 dB",
                "Δmax_vol",
                "clipping samples Q8/FP32",
                "silencio anómalo Q8/FP32",
            ],
            acoustic_rows,
        )
    )
    acoustic_agg = acoustic.get("aggregate", {})
    lines.extend(
        [
            "",
            f"- Mediana Δduración (Q8−FP32): "
            f"`{fmt(acoustic_agg.get('median_delta_duration_s_q8_minus_fp32'), 4)} s`; "
            f"mediana Δ`mean_volume` (Q8−FP32): "
            f"`{fmt(acoustic_agg.get('median_delta_mean_volume_db_q8_minus_fp32'), 3)} dB`; "
            f"mediana Δ`max_volume` (Q8−FP32): "
            f"`{fmt(acoustic_agg.get('median_delta_max_volume_db_q8_minus_fp32'), 3)} dB`.",
            f"- Frases con clipping: Q8_0=`{acoustic_agg.get('phrases_with_clipping_q8')}`, "
            f"FP32=`{acoustic_agg.get('phrases_with_clipping_fp32')}`; muestras recortadas "
            f"totales: Q8_0=`{acoustic_agg.get('total_clipping_samples_q8')}`, "
            f"FP32=`{acoustic_agg.get('total_clipping_samples_fp32')}`.",
            f"- Frases con silencios anómalos: Q8_0="
            f"`{acoustic_agg.get('phrases_with_anomalous_silence_q8')}`, FP32="
            f"`{acoustic_agg.get('phrases_with_anomalous_silence_fp32')}`.",
            "- Este diagnóstico acústico es objetivo y complementario; la conclusión sobre "
            "inteligibilidad/naturalidad queda pendiente de escucha humana (`M1-AC-10`).",
            "",
        ]
    )

    norm = summary["normalizer"]
    lines.extend(
        [
            "## 6. Pack de escucha ciega y hoja humana",
            "",
            f"- **Estado:** `{quality.get('listening_pack', {}).get('status')}` "
            "(sin puntuaciones humanas inventadas).",
            f"- **Muestras ciegas:** `{quality['listening_pack'].get('sample_count')}` en "
            f"`{quality['listening_pack'].get('pack_dir')}/` "
            f"(`SAMPLE_01.wav`..); `{quality['listening_pack'].get('pair_count')}` pares "
            f"({', '.join(quality['listening_pack'].get('groups', []))}).",
            f"- **Clave ciega:** `{quality['listening_pack'].get('blind_key_path')}` "
            "(solo bajo `artifacts/`, nunca en `docs/`).",
            f"- **Hoja de evaluación humana:** "
            f"[`{Path(quality['listening_pack'].get('sheet_path', '')).name}`]"
            f"({Path(quality['listening_pack'].get('sheet_path', '')).name}) "
            f"(en `{quality['listening_pack'].get('sheet_path')}`).",
            f"- `spoken_reference` normalizada coincide con el normalizador en "
            f"`{norm.get('spoken_reference_matches_normalizer')}/"
            f"{norm.get('phrases_count')}` frases del corpus bajo el normalizador "
            f"`{norm.get('version')}`; normalizer del run `{norm.get('version')}`; "
            f"diccionario configurable `{norm.get('custom_dictionary_path')}` "
            f"(`{norm.get('custom_dictionary_sha256')}`).",
            f"- **Nota de trazabilidad (`12/12` vs `11/12`):** el emparejamiento "
            f"`raw_text`↔`spoken_reference` es "
            f"`{norm.get('spoken_reference_matches_normalizer')}/"
            f"{norm.get('phrases_count')}` bajo el normalizador `{norm.get('version')}` "
            "(con el que se generaron los WAV de `M1-E01` y la hoja de escucha ciega "
            "`human_listening_sheet.md`) y pasa a `11/12` bajo "
            f"`{methodology.get('spoken_canonical_normalizer_version')}` únicamente "
            "porque `P07_TECH_NET_VER` ahora expande la ruta POSIX `/datos/Voxforge` → "
            "`barra datos barra vóxforch` mediante la regla `paths`. La regla de rutas "
            "se incorporó después del run, sin regenerar los WAV ni alterar "
            "`results.jsonl`, `warmups.jsonl` ni `fingerprint.json`.",
            "",
        ]
    )

    p50_ttfa_p01 = (
        summary["systems"]
        .get("rust-castilian24l-q8", {})
        .get("per_phrase", {})
        .get("P01_S_CAST", {})
        .get("ttfa_s", {})
        .get("p50")
    )

    def _p02_metric(metric_name: str) -> dict[str, Any]:
        detail = (
            quality["comparisons"]
            .get("text_norm_off_vs_on", {})
            .get("metrics", {})
            .get(metric_name, {})
        )
        item = next(
            (entry for entry in detail.get("per_phrase", []) if entry["phrase_id"] == "P02_S_TECH"),
            None,
        )
        off = item["wer_a"] if item else None
        on = item["wer_b"] if item else None
        reduction = (off - on) / off if off and on is not None else None
        met = bool(
            off is not None
            and on is not None
            and on <= 0.30
            and reduction is not None
            and reduction >= 0.5
        )
        return {"off": off, "on": on, "reduction": reduction, "met": met}

    p02_orth = _p02_metric("orthographic")
    p02_canonical = _p02_metric("spoken_canonical")
    ac06_met = bool(p02_orth["met"] and p02_canonical["met"])
    imports_ok = bool(verification.get("imports", {}).get("ok"))
    artifacts_ok = bool(
        all(
            fingerprint["artifacts_verification"].get(key)
            for key in (
                "binary_sha256_match",
                "castilian_weights_match",
                "spanish_weights_match",
                "voice_manifest_matches_model_config_source_state",
                "voice_state_exported_specifically_for_castilian",
            )
        )
        and verification.get("repo_hygiene", {}).get("ok")
    )
    streaming_ok = bool(
        streaming.get("ok")
        and streaming.get("all_first_chunk_before_completion")
        and streaming.get("all_wav_streaming_headers_coherent")
        and slow.get("ok")
        and pcm.get("ok")
        and p50_ttfa_p01 is not None
        and p50_ttfa_p01 <= 2.0
    )
    cancel_ok = bool(cancel.get("ok") and verification.get("orphans", {}).get("ok"))
    ac05_ok = bool(
        norm.get("spoken_reference_matches_normalizer") == norm.get("phrases_count")
        and norm.get("phrases_count", 0) >= 12
    )
    ac07_ok = bool(cli.get("ok") and pcm.get("ok") and wav_validation.get("all_valid"))
    ac08_ok = bool(
        summary["protocol"].get("warmups") == 3
        and summary["protocol"].get("repetitions") == 5
        and summary["protocol"].get("seed") == 1234
        and summary["protocol"].get("bootstrap_seed") == 20261218
        and summary["protocol"].get("energy", {}).get("energy_j") is None
        and summary["protocol"].get("energy", {}).get("energy_reason") == "no_permission"
        and summary["counts"].get("errors") == 0
        and summary["counts"].get("measured_rows", 0) > 0
    )
    offline_ok = bool(
        offline.get("ok")
        and (
            offline.get("strace_available") is False or not offline.get("external_connect_attempts")
        )
    )
    ac11_ok = bool(
        q8_peak is not None
        and q8_peak <= 2048
        and eco_peak is not None
        and eco_peak <= 600
        and api_rss_max is not None
        and api_rss_max < 200
        and mem_available_min is not None
        and mem_available_min >= 1024
    )
    voice_manifest_matches = fingerprint["artifacts_verification"].get(
        "voice_manifest_matches_model_config_source_state"
    )
    ac_rows = [
        [
            "M1-AC-01",
            "Motor Rust fuera de proceso en loopback; API sin imports de motores",
            f"imports_ok={imports_ok}; engine process_kind="
            f"`{fingerprint['engine'].get('process_kind')}`; loopback="
            f"`{fingerprint['engine'].get('loopback_only')}`",
            "verde_automático" if imports_ok else "revisar",
        ],
        [
            "M1-AC-02",
            "Carga sin token con hashes fijados y voz Castilian específica",
            f"binary_match={fingerprint['artifacts_verification'].get('binary_sha256_match')}; "
            "weights_match="
            f"{fingerprint['artifacts_verification'].get('castilian_weights_match')}; "
            f"voice_manifest={voice_manifest_matches}; "
            f"repo_hygiene={verification.get('repo_hygiene', {}).get('ok')}",
            "verde_automático" if artifacts_ok else "revisar",
        ],
        [
            "M1-AC-03",
            "Streaming real, TTFA al primer PCM, cabeceras y backpressure",
            f"streaming_ok={streaming.get('ok')}; slow_reader_ok={slow.get('ok')}; "
            f"PCM_ok={pcm.get('ok')}; p50 TTFA P01(S_CAST)="
            f"{fmt_seconds(p50_ttfa_p01, 3)} (objetivo ≤ 2.0 s: "
            f"{'sí' if p50_ttfa_p01 is not None and p50_ttfa_p01 <= 2.0 else 'no'})",
            "verde_automático" if streaming_ok else "revisar/no cumple objetivo",
        ],
        [
            "M1-AC-04",
            "Cancelación por desconexión y cero procesos huérfanos",
            f"cancel_latency={fmt_seconds(cancel.get('cancel_latency_s'), 4)} "
            f"(≤ 500 ms={'sí' if (cancel.get('cancel_latency_s') or 9) <= 0.5 else 'no'}); "
            f"huérfanos={verification.get('orphans', {}).get('pids')}",
            "verde_automático" if cancel_ok else "revisar",
        ],
        [
            "M1-AC-05",
            "`text_norm` desacoplado, reglas y diccionarios; golden tests",
            f"spoken_reference={norm.get('spoken_reference_matches_normalizer')}/"
            f"{norm.get('phrases_count')}; version=`{norm.get('version')}`; "
            f"diccionario configurable=`{norm.get('custom_dictionary_path')}`; "
            "golden tests unitarios en la puerta de entrega",
            "verde_automático" if ac05_ok else "revisar",
        ],
        [
            "M1-AC-06",
            "Mejora medible en `S_TECH` con ASR auxiliar",
            "P02 WER ortográfica OFF="
            f"{fmt(p02_orth['off'], 4)}, ON={fmt(p02_orth['on'], 4)}, reducción="
            f"{fmt(p02_orth['reduction'], 3)} (≤0,30 y ≥50 %: "
            f"{'sí' if p02_orth['met'] else 'no'}); P02 WER canónica OFF="
            f"{fmt(p02_canonical['off'], 4)}, ON={fmt(p02_canonical['on'], 4)}, reducción="
            f"{fmt(p02_canonical['reduction'], 3)} (≤0,30 y ≥50 %: "
            f"{'sí' if p02_canonical['met'] else 'no'}); "
            f"objetivo auxiliar={'sí' if ac06_met else 'no'}; "
            "confirmación humana pendiente (AC-10)",
            (
                "verde_automático (auxiliar; confirmación humana pendiente)"
                if ac06_met
                else "objetivo no alcanzado (documentar)"
            ),
        ],
        [
            "M1-AC-07",
            "CLI y servicio mínimos; WAV 24 kHz mono s16le con RMS no nulo",
            f"cli_ok={cli.get('ok')}; PCM_ok={pcm.get('ok')}; WAVs válidos="
            f"{wav_validation.get('all_valid')} ({wav_validation.get('total_wavs')})",
            "verde_automático" if ac07_ok else "revisar",
        ],
        [
            "M1-AC-08",
            "Benchmark reproducible con manifiesto, fingerprint, 5 reps, "
            "frío/caliente, energía null",
            f"warmups={summary['protocol'].get('warmups')}; reps="
            f"{summary['protocol'].get('repetitions')}; seed="
            f"{summary['protocol'].get('seed')}; bootstrap_seed="
            f"{summary['protocol'].get('bootstrap_seed')}; energy="
            f"{summary['protocol'].get('energy', {}).get('energy_j')}/"
            f"{summary['protocol'].get('energy', {}).get('energy_reason')}; errores="
            f"{summary['counts'].get('errors')}",
            "verde_automático" if ac08_ok else "revisar",
        ],
        [
            "M1-AC-09",
            "Funcionamiento offline verificado con red bloqueada/`HF_HUB_OFFLINE=1`",
            f"offline_ok={offline.get('ok')}; strace={offline.get('strace_available')}; "
            f"connects externos={offline.get('external_connect_attempts')}; "
            f"proxy={offline.get('env', {}).get('HTTP_PROXY')}",
            "verde_automático" if offline_ok else "revisar",
        ],
        [
            "M1-AC-10",
            "Evaluación dual completa: ASR + escucha humana (FP32 vs Q8_0, distinción θ/s)",
            f"ASR auxiliar muestras={quality['asr'].get('samples_transcribed')}; "
            f"escucha humana={quality.get('human_listening', {}).get('status')}; "
            f"hoja=`{quality['listening_pack'].get('sheet_path')}`",
            "pendiente_escucha_humana",
        ],
        [
            "M1-AC-11",
            "Presupuesto de recursos: RSS 24L ≤2 GB, 6L ≤600 MB, API <200 MB, MemAvailable ≥1 GiB",
            f"peak 24L Q8={fmt(q8_peak, 1)} MB; peak 6L Q8 (VmHWM)="
            f"{fmt(eco_peak, 1)} MB; RSS estable 6L="
            f"{fmt(eco_steady, 1)} MB; API RSS máx={fmt(api_rss_max, 1)} MB; "
            f"MemAvailable mín={fmt(mem_available_min, 1)} MB; umbral 600 MB sin cambios",
            "verde_automático" if ac11_ok else "no cumple (documentar)",
        ],
        [
            "M1-AC-12",
            "Documentación, evidencias, higiene y revisión QA/auditoría independiente",
            "informe, fingerprint, resultados, hoja humana y scripts generados; "
            "auditoría independiente M1-T3 (GLM 5.3 Flash) PASS_WITH_MINOR_NOTES "
            "(0 CRITICAL/HIGH/MEDIUM, 5 LOW remediados en M1-T4); re-verificación "
            "M1-T5 pendiente",
            "pendiente_reverificación_M1-T5",
        ],
    ]
    lines.extend(["## 7. Criterios de aceptación M1 (M1-AC-01..M1-AC-12)", ""])
    lines.extend(table(["ID", "Criterio", "Evidencia medida (desde JSON)", "Estado"], ac_rows))
    lines.append("")

    ci_crosses_zero: list[str] = []
    for name, comparison in quality.get("comparisons", {}).items():
        for scoring_metric in ("orthographic", "spoken_canonical"):
            detail = comparison.get("metrics", {}).get(scoring_metric, {})
            for error_metric in ("wer", "cer"):
                ci = detail.get("phrase_level", {}).get(error_metric, {}).get("ci95")
                if ci and ci[0] <= 0 <= ci[1]:
                    ci_crosses_zero.append(f"{name}.{scoring_metric}.{error_metric}")
    lines.extend(
        [
            "## 8. Límites, anomalías y trabajo pendiente",
            "",
            "- **M1 sigue abierto:** `M1-AC-10` (`pendiente_escucha_humana`), re-verificación "
            "independiente `M1-T5` (GLM 5.3 Flash), decisión del propietario sobre "
            "`M1-AC-11` y aprobación final de Orchestrator (Neon) están pendientes; el "
            "implementador no se autoconcede el cierre.",
            "- No se han inventado ni rellenado puntuaciones de escucha humana; la hoja queda "
            "vacía a la espera de una persona nativa.",
            "- El ASR auxiliar no verifica la *distinción* castellana `/θ/` vs `/s/`; esa "
            "comprobación requiere escucha humana.",
            "- Comparaciones con IC95 que cruzan 0 (no se declara ganador): "
            + (
                ", ".join(f"`{item}`" for item in ci_crosses_zero) if ci_crosses_zero else "ninguna"
            ),
            "- El arranque frío se midió como `cold_uncontrolled` (caché del SO no controlada); "
            "`voice_state_time_s` en régimen `warm` es `null` porque el servidor no separa esa "
            "fase y no se estimó.",
            "- Energía CPU: `energy_j = null`, `energy_reason = no_permission` (RAPL no legible "
            "sin `sudo`); no se reporta 0 ni estimación.",
            "- La referencia Python FP32 es experimental/auxiliar (Q-003), no sustituye al "
            "runtime Rust y no debe compararse como candidato de producción.",
            "- Cualquier fallo registrado: "
            f"errores en `results.jsonl`={summary['counts'].get('errors')}; "
            f"fallos de validación WAV="
            f"{len(wav_validation.get('failures', []))}.",
            "- No se observaron procesos huérfanos tras el run: "
            f"`{verification.get('orphan_processes_after_run')}`.",
            (
                f"- `M1-AC-11` no cumple el presupuesto del perfil eco Spanish 6L Q8_0: "
                f"`VmHWM = {fmt(eco_peak, 2)} MB` > 600 MB (pico de cuantización al "
                f"arranque; RSS estable máximo en `spanish-6l` = "
                f"`{fmt(eco_steady, 2)} MB`; 24L Q8_0={fmt(q8_peak, 2)} MB; "
                f"API={fmt(api_rss_max, 2)} MB). Se documenta sin ocultar; el umbral "
                "de 600 MB no se modifica."
                if not ac11_ok
                else "- `M1-AC-11` cumple los umbrales medidos del presupuesto de recursos."
            ),
            (
                f"- `M1-AC-06` no alcanza el objetivo auxiliar en `P02_S_TECH`: WER "
                f"ortográfica OFF={fmt(p02_orth['off'], 4)} → ON={fmt(p02_orth['on'], 4)} "
                f"(reducción={fmt(p02_orth['reduction'], 3)}), canónica OFF="
                f"{fmt(p02_canonical['off'], 4)} → ON={fmt(p02_canonical['on'], 4)} "
                f"(reducción={fmt(p02_canonical['reduction'], 3)}); se documenta y "
                "requiere revisar `text_norm`/causa ASR y escucha humana."
                if not ac06_met
                else f"- `M1-AC-06` cumple el umbral auxiliar en `P02_S_TECH` tanto en "
                f"métrica ortográfica no circular (OFF={fmt(p02_orth['off'], 4)} → "
                f"ON={fmt(p02_orth['on'], 4)}, reducción="
                f"{fmt(p02_orth['reduction'], 3)}) como en canónica simétrica "
                f"(OFF={fmt(p02_canonical['off'], 4)} → "
                f"ON={fmt(p02_canonical['on'], 4)}, reducción="
                f"{fmt(p02_canonical['reduction'], 3)}); confirmación humana pendiente "
                "(`M1-AC-10`)."
            ),
            "- Regla de rutas POSIX (normalizer "
            f"`{methodology.get('spoken_canonical_normalizer_version')}`: "
            "`/datos/Voxforge` → `barra datos barra vóxforch`) incorporada después de "
            "`M1-E01`, cuyos WAV se generaron con el normalizer "
            f"`{norm.get('version')}`; no se regeneraron WAV, `results.jsonl`, "
            "`warmups.jsonl` ni `fingerprint.json`.",
            "- Metodología de scoring de `M1-E01`: la métrica principal es `orthographic` "
            "(transcripción vs `raw_text`, no circular); la complementaria es "
            "`spoken_canonical` (normalización simétrica de ambos lados); la cifra antigua "
            "`asymmetric_vs_spoken_ref` queda solo como diagnóstico legado.",
            "- La salida JSON del `fingerprint.json` redacta cualquier UUID con forma UUID y "
            "en particular `root=UUID=<REDACTED>` en `kernel_cmdline`.",
            "- Nota de trazabilidad del run: "
            + (
                f"{summary['post_run_refresh'].get('reason')} "
                f"({summary['post_run_refresh'].get('refreshed_at_utc')})"
                if summary.get("post_run_refresh")
                else "sin refrescos posteriores al run"
            )
            + ".",
            "",
            "## 9. Rutas de evidencia y comandos",
            "",
            f"- Fingerprint: [`M1-E01/{run_id}/fingerprint.json`]"
            f"(M1-E01/{run_id}/fingerprint.json).",
            f"- Resultados por ejecución: [`M1-E01/{run_id}/results.jsonl`]"
            f"(M1-E01/{run_id}/results.jsonl) y calentamientos "
            f"[`M1-E01/{run_id}/warmups.jsonl`](M1-E01/{run_id}/warmups.jsonl).",
            f"- Agregados: [`M1-E01/{run_id}/summary.json`](M1-E01/{run_id}/summary.json).",
            f"- Calidad y ASR: [`M1-E01/{run_id}/quality_summary.json`]"
            f"(M1-E01/{run_id}/quality_summary.json).",
            "- Hoja de escucha humana: [`human_listening_sheet.md`](human_listening_sheet.md).",
            f"- WAVs y pack ciego (fuera de Git): `artifacts/m1/E01/{run_id}/` y "
            "`artifacts/m1/listening_pack/` (clave solo en "
            "`artifacts/m1/listening_pack/blind_key.json`).",
            "- Scripts: `tools/bench/run_m1.py`, `tools/bench/score_m1.py`, "
            "`tools/bench/report_m1.py`; tests reales: "
            "`tests/integration/test_rust_worker_real.py`.",
            "",
        ]
    )
    args.report_path.parent.mkdir(parents=True, exist_ok=True)
    args.report_path.write_text("\n".join(lines), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
