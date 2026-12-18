#!/usr/bin/env python3
"""Objective scoring, Voxmancer auxiliary ASR, acoustic diagnostics and blind pack."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import random
import shutil
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from m1_common import (
    BOOTSTRAP_RESAMPLES,
    BOOTSTRAP_SEED,
    CUSTOM_DICTIONARY_PATH,
    EXPERIMENT_ID,
    PHRASES_PATH,
    ROOT,
    audio_analysis,
    paired_bootstrap,
    sha256_file,
    wer_cer,
    write_json,
)

from voxforge.text_norm import NORMALIZER_VERSION, load_dictionary, normalize_spanish

METRIC_NAMES = ("orthographic", "spoken_canonical", "asymmetric_vs_spoken_ref")

READ_ONLY_CRISPASR = Path("/home/ai/voxmancer-validation/engines/crispasr-linux-x86_64/crispasr")
READ_ONLY_ASR_MODEL = Path(
    "/home/ai/models/voxmancer/cohere-nano/cohere-transcribe-2-nano-q4_k.gguf"
)
AUDIO_ANALYSIS_FIELDS = (
    "duration_s",
    "mean_volume_db",
    "max_volume_db",
    "astats_peak_level_db",
    "astats_rms_level_db",
    "astats_flat_factor",
    "astats_peak_count",
    "clipping_samples",
    "total_samples",
    "clipping_ratio",
    "clipping_detected",
    "silence_count",
    "leading_silence_s",
    "trailing_silence_s",
    "max_internal_silence_s",
    "anomalous_silence",
    "rms_nonzero",
)


def utc_now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def latest_run_dir(output_root: Path) -> Path:
    candidates = [
        path
        for path in sorted(output_root.iterdir())
        if path.is_dir() and (path / "results.jsonl").exists()
    ]
    if not candidates:
        raise SystemExit(f"no benchmark run found under {output_root}")
    return candidates[-1]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def run_crispasr(
    wav_path: Path,
    *,
    work_dir: Path,
    cache: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    wav_sha = sha256_file(wav_path)
    cached = cache.get(wav_sha)
    if cached is not None:
        return {**cached, "cache_hit": True}
    if not READ_ONLY_CRISPASR.exists() or not READ_ONLY_ASR_MODEL.exists():
        return {
            "available": False,
            "reason": "provider_error",
            "transcript": None,
            "wav_sha256": wav_sha,
            "cache_hit": False,
        }
    work_dir.mkdir(parents=True, exist_ok=True)
    prefix = work_dir / f"asr_{wav_sha[:16]}"
    json_path = prefix.with_suffix(".json")
    env = dict(os.environ)
    env.update(
        {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "TMPDIR": str(work_dir),
        }
    )
    command = [
        str(READ_ONLY_CRISPASR),
        "-m",
        str(READ_ONLY_ASR_MODEL),
        "-f",
        str(wav_path),
        "-l",
        "es",
        "-ojf",
        "-of",
        str(prefix),
        "--threads",
        "4",
    ]
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=str(work_dir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )
    elapsed = time.perf_counter() - started
    transcript: str | None = None
    payload: Any = None
    if json_path.exists():
        with contextlib.suppress(json.JSONDecodeError, OSError):
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            transcript = " ".join(
                str(segment.get("text", "")) for segment in payload.get("transcription", [])
            ).strip()
    if transcript is None:
        transcript = (completed.stdout or "").strip() or None
    result = {
        "available": completed.returncode == 0 and bool(transcript),
        "reason": None if completed.returncode == 0 else "provider_error",
        "transcript": transcript,
        "returncode": completed.returncode,
        "elapsed_s": round(elapsed, 4),
        "wav_sha256": wav_sha,
        "json_path": str(json_path.relative_to(ROOT)) if json_path.exists() else None,
        "cache_hit": False,
    }
    cache[wav_sha] = {key: value for key, value in result.items() if key != "cache_hit"}
    return result


def _compact_acoustic(analysis: dict[str, Any]) -> dict[str, Any]:
    return {field: analysis.get(field) for field in AUDIO_ANALYSIS_FIELDS}


def _phrase_system_table(
    samples: list[dict[str, Any]],
    system: str,
    phrase_id: str,
) -> list[dict[str, Any]]:
    return [
        sample
        for sample in samples
        if sample["system"] == system
        and sample["phrase_id"] == phrase_id
        and sample.get("scenario") == "benchmark"
        and sample.get("run_kind") == "warm"
        and not sample.get("reference_only")
    ]


def _summary_metric(sample: dict[str, Any], metric_name: str, field: str) -> Any:
    return sample["metrics"][metric_name][field]


def _summarize_system_samples(
    samples: list[dict[str, Any]],
    metric_name: str = "orthographic",
) -> dict[str, Any]:
    ok = [sample for sample in samples if sample.get("status") == "ok"]
    if not ok:
        return {
            "metric": metric_name,
            "n_samples": len(samples),
            "n_ok": 0,
            "corpus_wer": None,
            "corpus_cer": None,
            "macro_wer": None,
            "macro_cer": None,
            "per_phrase": {},
        }
    wer_edits = sum(int(_summary_metric(sample, metric_name, "wer_edits")) for sample in ok)
    ref_words = sum(int(_summary_metric(sample, metric_name, "reference_words")) for sample in ok)
    cer_edits = sum(int(_summary_metric(sample, metric_name, "cer_edits")) for sample in ok)
    ref_chars = sum(int(_summary_metric(sample, metric_name, "reference_chars")) for sample in ok)
    per_phrase: dict[str, Any] = {}
    for phrase_id in sorted({sample["phrase_id"] for sample in ok}):
        group = [sample for sample in ok if sample["phrase_id"] == phrase_id]
        phrase_wer_edits = sum(
            int(_summary_metric(sample, metric_name, "wer_edits")) for sample in group
        )
        phrase_ref_words = sum(
            int(_summary_metric(sample, metric_name, "reference_words")) for sample in group
        )
        phrase_cer_edits = sum(
            int(_summary_metric(sample, metric_name, "cer_edits")) for sample in group
        )
        phrase_ref_chars = sum(
            int(_summary_metric(sample, metric_name, "reference_chars")) for sample in group
        )
        per_phrase[phrase_id] = {
            "n": len(group),
            "wer": round(phrase_wer_edits / max(1, phrase_ref_words), 6),
            "cer": round(phrase_cer_edits / max(1, phrase_ref_chars), 6),
            "exact_match_rate": round(
                sum(
                    1
                    for sample in group
                    if _summary_metric(sample, metric_name, "exact_normalized_match")
                )
                / len(group),
                6,
            ),
            "mean_wer": round(
                sum(float(_summary_metric(sample, metric_name, "wer")) for sample in group)
                / len(group),
                6,
            ),
            "mean_cer": round(
                sum(float(_summary_metric(sample, metric_name, "cer")) for sample in group)
                / len(group),
                6,
            ),
        }
    macro_wer = sum(float(_summary_metric(sample, metric_name, "wer")) for sample in ok) / len(ok)
    macro_cer = sum(float(_summary_metric(sample, metric_name, "cer")) for sample in ok) / len(ok)
    return {
        "metric": metric_name,
        "n_samples": len(samples),
        "n_ok": len(ok),
        "corpus_wer": round(wer_edits / max(1, ref_words), 6),
        "corpus_cer": round(cer_edits / max(1, ref_chars), 6),
        "macro_wer": round(macro_wer, 6),
        "macro_cer": round(macro_cer, 6),
        "median_wer": round(
            sorted(float(_summary_metric(sample, metric_name, "wer")) for sample in ok)[
                len(ok) // 2
            ],
            6,
        ),
        "median_cer": round(
            sorted(float(_summary_metric(sample, metric_name, "cer")) for sample in ok)[
                len(ok) // 2
            ],
            6,
        ),
        "exact_match_rate": round(
            sum(
                1 for sample in ok if _summary_metric(sample, metric_name, "exact_normalized_match")
            )
            / len(ok),
            6,
        ),
        "per_phrase": per_phrase,
    }


def _paired_comparison(
    samples: list[dict[str, Any]],
    *,
    phrase_ids: list[str],
    system_a: str,
    system_b: str,
    label: str,
    delta_definition: str,
    metric_name: str,
) -> dict[str, Any]:
    per_phrase: list[dict[str, Any]] = []
    diffs_wer: list[float] = []
    diffs_cer: list[float] = []
    sample_diffs_wer: list[float] = []
    sample_diffs_cer: list[float] = []
    for phrase_id in phrase_ids:
        rows_a = _phrase_system_table(samples, system_a, phrase_id)
        rows_b = _phrase_system_table(samples, system_b, phrase_id)
        if not rows_a or not rows_b:
            continue
        mean_wer_a = sum(float(_summary_metric(row, metric_name, "wer")) for row in rows_a) / len(
            rows_a
        )
        mean_wer_b = sum(float(_summary_metric(row, metric_name, "wer")) for row in rows_b) / len(
            rows_b
        )
        mean_cer_a = sum(float(_summary_metric(row, metric_name, "cer")) for row in rows_a) / len(
            rows_a
        )
        mean_cer_b = sum(float(_summary_metric(row, metric_name, "cer")) for row in rows_b) / len(
            rows_b
        )
        # delta_definition describes a - b.
        diff_wer = mean_wer_a - mean_wer_b
        diff_cer = mean_cer_a - mean_cer_b
        diffs_wer.append(diff_wer)
        diffs_cer.append(diff_cer)
        per_phrase.append(
            {
                "phrase_id": phrase_id,
                "n_a": len(rows_a),
                "n_b": len(rows_b),
                "wer_a": round(mean_wer_a, 6),
                "wer_b": round(mean_wer_b, 6),
                "cer_a": round(mean_cer_a, 6),
                "cer_b": round(mean_cer_b, 6),
                "delta_wer_a_minus_b": round(diff_wer, 6),
                "delta_cer_a_minus_b": round(diff_cer, 6),
            }
        )
        by_repeat_a = {row["repeat_index"]: row for row in rows_a}
        by_repeat_b = {row["repeat_index"]: row for row in rows_b}
        for repeat_index in sorted(set(by_repeat_a) & set(by_repeat_b)):
            sample_diffs_wer.append(
                float(_summary_metric(by_repeat_a[repeat_index], metric_name, "wer"))
                - float(_summary_metric(by_repeat_b[repeat_index], metric_name, "wer"))
            )
            sample_diffs_cer.append(
                float(_summary_metric(by_repeat_a[repeat_index], metric_name, "cer"))
                - float(_summary_metric(by_repeat_b[repeat_index], metric_name, "cer"))
            )
    return {
        "metric": metric_name,
        "label": label,
        "system_a": system_a,
        "system_b": system_b,
        "delta_definition": delta_definition,
        "phrases": phrase_ids,
        "per_phrase": per_phrase,
        "phrase_level": {
            "wer": paired_bootstrap(diffs_wer, seed=BOOTSTRAP_SEED, resamples=BOOTSTRAP_RESAMPLES),
            "cer": paired_bootstrap(diffs_cer, seed=BOOTSTRAP_SEED, resamples=BOOTSTRAP_RESAMPLES),
        },
        "sample_level": {
            "wer": paired_bootstrap(
                sample_diffs_wer, seed=BOOTSTRAP_SEED, resamples=BOOTSTRAP_RESAMPLES
            ),
            "cer": paired_bootstrap(
                sample_diffs_cer, seed=BOOTSTRAP_SEED, resamples=BOOTSTRAP_RESAMPLES
            ),
        },
    }


def _paired_comparison_all_metrics(
    samples: list[dict[str, Any]],
    *,
    phrase_ids: list[str],
    system_a: str,
    system_b: str,
    label: str,
    delta_definition: str,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "label": label,
        "system_a": system_a,
        "system_b": system_b,
        "delta_definition": delta_definition,
        "phrases": phrase_ids,
        "metrics": {},
    }
    for metric_name in METRIC_NAMES:
        detail = _paired_comparison(
            samples,
            phrase_ids=phrase_ids,
            system_a=system_a,
            system_b=system_b,
            label=label,
            delta_definition=delta_definition,
            metric_name=metric_name,
        )
        result["metrics"][metric_name] = {
            "metric": metric_name,
            "per_phrase": detail["per_phrase"],
            "phrase_level": detail["phrase_level"],
            "sample_level": detail["sample_level"],
        }
    return result


def _acoustic_comparison(
    samples: list[dict[str, Any]],
    acoustic_by_wav: dict[str, dict[str, Any]],
    *,
    phrase_ids: list[str],
) -> dict[str, Any]:
    per_phrase: list[dict[str, Any]] = []
    for phrase_id in phrase_ids:
        q8_rows = _phrase_system_table(samples, "rust-castilian24l-q8", phrase_id)
        fp32_rows = _phrase_system_table(samples, "rust-castilian24l-fp32", phrase_id)
        if not q8_rows or not fp32_rows:
            continue
        q8_metrics = [
            acoustic_by_wav[row["wav_sha256"]]
            for row in q8_rows
            if row.get("wav_sha256") in acoustic_by_wav
        ]
        fp32_metrics = [
            acoustic_by_wav[row["wav_sha256"]]
            for row in fp32_rows
            if row.get("wav_sha256") in acoustic_by_wav
        ]
        if not q8_metrics or not fp32_metrics:
            continue

        def _median_field(metrics: list[dict[str, Any]], field: str) -> float | None:
            values = sorted(float(item[field]) for item in metrics if item.get(field) is not None)
            if not values:
                return None
            return values[len(values) // 2]

        q8_duration = _median_field(q8_metrics, "duration_s")
        fp32_duration = _median_field(fp32_metrics, "duration_s")
        q8_mean = _median_field(q8_metrics, "mean_volume_db")
        fp32_mean = _median_field(fp32_metrics, "mean_volume_db")
        q8_max = _median_field(q8_metrics, "max_volume_db")
        fp32_max = _median_field(fp32_metrics, "max_volume_db")
        q8_clipped = sum(int(item.get("clipping_samples") or 0) for item in q8_metrics)
        fp32_clipped = sum(int(item.get("clipping_samples") or 0) for item in fp32_metrics)
        q8_anomalies = [
            row["wav_path"]
            for row in q8_rows
            if acoustic_by_wav[row["wav_sha256"]].get("anomalous_silence")
        ]
        fp32_anomalies = [
            row["wav_path"]
            for row in fp32_rows
            if acoustic_by_wav[row["wav_sha256"]].get("anomalous_silence")
        ]
        per_phrase.append(
            {
                "phrase_id": phrase_id,
                "n_q8": len(q8_metrics),
                "n_fp32": len(fp32_metrics),
                "duration_s_q8": q8_duration,
                "duration_s_fp32": fp32_duration,
                "delta_duration_s_q8_minus_fp32": (
                    round(q8_duration - fp32_duration, 6)
                    if q8_duration is not None and fp32_duration is not None
                    else None
                ),
                "mean_volume_db_q8": q8_mean,
                "mean_volume_db_fp32": fp32_mean,
                "delta_mean_volume_db_q8_minus_fp32": (
                    round(q8_mean - fp32_mean, 4)
                    if q8_mean is not None and fp32_mean is not None
                    else None
                ),
                "max_volume_db_q8": q8_max,
                "max_volume_db_fp32": fp32_max,
                "delta_max_volume_db_q8_minus_fp32": (
                    round(q8_max - fp32_max, 4)
                    if q8_max is not None and fp32_max is not None
                    else None
                ),
                "clipping_samples_q8": q8_clipped,
                "clipping_samples_fp32": fp32_clipped,
                "clipping_detected_q8": q8_clipped > 0,
                "clipping_detected_fp32": fp32_clipped > 0,
                "anomalous_silence_q8": bool(q8_anomalies),
                "anomalous_silence_fp32": bool(fp32_anomalies),
                "anomalous_silence_paths_q8": q8_anomalies,
                "anomalous_silence_paths_fp32": fp32_anomalies,
            }
        )

    def _median_of(deltas: list[float | None]) -> float | None:
        clean = sorted(value for value in deltas if value is not None)
        if not clean:
            return None
        return round(clean[len(clean) // 2], 6)

    return {
        "systems_compared": ["rust-castilian24l-q8", "rust-castilian24l-fp32"],
        "phrases": phrase_ids,
        "per_phrase": per_phrase,
        "aggregate": {
            "n_phrases": len(per_phrase),
            "median_delta_duration_s_q8_minus_fp32": _median_of(
                [item["delta_duration_s_q8_minus_fp32"] for item in per_phrase]
            ),
            "median_delta_mean_volume_db_q8_minus_fp32": _median_of(
                [item["delta_mean_volume_db_q8_minus_fp32"] for item in per_phrase]
            ),
            "median_delta_max_volume_db_q8_minus_fp32": _median_of(
                [item["delta_max_volume_db_q8_minus_fp32"] for item in per_phrase]
            ),
            "phrases_with_clipping_q8": sum(
                1 for item in per_phrase if item["clipping_detected_q8"]
            ),
            "phrases_with_clipping_fp32": sum(
                1 for item in per_phrase if item["clipping_detected_fp32"]
            ),
            "phrases_with_anomalous_silence_q8": sum(
                1 for item in per_phrase if item["anomalous_silence_q8"]
            ),
            "phrases_with_anomalous_silence_fp32": sum(
                1 for item in per_phrase if item["anomalous_silence_fp32"]
            ),
            "total_clipping_samples_q8": sum(
                int(item["clipping_samples_q8"]) for item in per_phrase
            ),
            "total_clipping_samples_fp32": sum(
                int(item["clipping_samples_fp32"]) for item in per_phrase
            ),
        },
    }


def build_listening_pack(
    results: list[dict[str, Any]],
    phrases: dict[str, dict[str, Any]],
    *,
    run_id: str,
    pack_dir: Path,
    sheet_path: Path,
) -> dict[str, Any]:
    pair_groups: list[dict[str, Any]] = [
        {
            "group": "fp32_vs_q8_castilian24l",
            "system_a": "rust-castilian24l-q8",
            "system_b": "rust-castilian24l-fp32",
            "phrases": ["P01_S_CAST", "P03_DISTINCION", "P09_CODE_SWITCH"],
        },
        {
            "group": "castilian24l_vs_spanish6l",
            "system_a": "rust-castilian24l-q8",
            "system_b": "rust-spanish6l-q8",
            "phrases": ["P02_S_TECH", "P07_TECH_NET_VER", "P12_LONG_FORM"],
        },
        {
            "group": "text_norm_off_vs_on",
            "system_a": "rust-castilian24l-q8-raw",
            "system_b": "rust-castilian24l-q8",
            "phrases": ["P05_NUM_APOCOPE", "P06_FECHAS_HORAS_DIVISA", "P08_UNIDADES_SIGLAS"],
        },
    ]

    def _find_row(system: str, phrase_id: str) -> dict[str, Any] | None:
        candidates = [
            row
            for row in results
            if row.get("system") == system
            and row.get("phrase_id") == phrase_id
            and row.get("run_kind") == "warm"
            and row.get("scenario") == "benchmark"
            and row.get("status") == "ok"
            and row.get("wav_path")
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda row: int(row.get("repeat_index") or 0))
        return candidates[0]

    items: list[dict[str, Any]] = []
    pairs: list[dict[str, Any]] = []
    for group in pair_groups:
        for phrase_id in group["phrases"]:
            row_a = _find_row(group["system_a"], phrase_id)
            row_b = _find_row(group["system_b"], phrase_id)
            if row_a is None or row_b is None:
                continue
            pair_id = f"{group['group']}::{phrase_id}"
            for role, row in (("a", row_a), ("b", row_b)):
                wav_source = (ROOT / str(row["wav_path"])).resolve()
                items.append(
                    {
                        "pair_group": group["group"],
                        "pair_id": pair_id,
                        "role": role,
                        "phrase_id": phrase_id,
                        "system": row["system"],
                        "model": row["model"],
                        "quant": row["quant"],
                        "text_norm_enabled": row.get("text_norm_enabled"),
                        "source_wav_path": str(wav_source.relative_to(ROOT)),
                        "wav_sha256": row.get("wav_sha256"),
                    }
                )
            pairs.append(
                {
                    "pair_id": pair_id,
                    "group": group["group"],
                    "phrase_id": phrase_id,
                    "systems": [group["system_a"], group["system_b"]],
                    "item_indexes": [len(items) - 2, len(items) - 1],
                }
            )

    rng = random.Random(BOOTSTRAP_SEED)
    indexed = list(enumerate(items))
    rng.shuffle(indexed)
    if pack_dir.exists():
        for old_wav in pack_dir.glob("SAMPLE_*.wav"):
            old_wav.unlink()
    pack_dir.mkdir(parents=True, exist_ok=True)
    sample_entries: list[dict[str, Any]] = []
    id_by_item_index: dict[int, str] = {}
    for order, (original_index, item) in enumerate(indexed, start=1):
        sample_id = f"SAMPLE_{order:02d}.wav"
        destination = pack_dir / sample_id
        source = ROOT / item["source_wav_path"]
        shutil.copyfile(source, destination)
        id_by_item_index[original_index] = sample_id
        sample_entries.append(
            {
                "sample_id": sample_id,
                "pair_group": item["pair_group"],
                "pair_id": item["pair_id"],
                "role": item["role"],
                "phrase_id": item["phrase_id"],
                "system": item["system"],
                "model": item["model"],
                "quant": item["quant"],
                "text_norm_enabled": item["text_norm_enabled"],
                "source_wav_path": item["source_wav_path"],
                "wav_sha256": item["wav_sha256"],
                "pack_wav_sha256": sha256_file(destination),
            }
        )
    for pair in pairs:
        pair["sample_ids"] = [id_by_item_index[index] for index in pair.pop("item_indexes")]
    blind_key = {
        "schema_version": 1,
        "run_id": run_id,
        "created_at": utc_now_iso(),
        "shuffle_seed": BOOTSTRAP_SEED,
        "status": "pendiente_escucha_humana",
        "note": (
            "Clave ciega almacenada únicamente bajo artifacts/m1/listening_pack/; "
            "nunca debe copiarse a docs/."
        ),
        "samples": sample_entries,
        "pairs": pairs,
    }
    write_json(pack_dir / "blind_key.json", blind_key)

    lines = [
        "# Hoja de escucha ciega M1 — evaluación humana pendiente",
        "",
        f"- **Run:** `{run_id}`",
        "- **Estado:** `pendiente_escucha_humana`",
        f"- **Muestras ciegas:** `{len(sample_entries)}` (archivos `SAMPLE_01.wav`.."
        f"`SAMPLE_{len(sample_entries):02d}.wav` en `artifacts/m1/listening_pack/`).",
        "- **Clave de desenmascarado:** `artifacts/m1/listening_pack/blind_key.json` "
        "(fuera de `docs/`; no leerla antes de puntuar).",
        "- **Objetivo:** evaluar inteligibilidad, prosodia, léxico/números/siglas, "
        "naturalidad y artefactos acústicos, incluyendo la comparación FP32 vs Q8_0 y "
        "`text_norm` OFF vs ON. La retro-transcripción automática (CrispASR + Cohere "
        "Nano Q4_K) es solo auxiliar y **no** sustituye esta escucha.",
        "",
        "## Escala de puntuación (1–5)",
        "",
        "Puntúe cada dimensión de forma independiente (5 = correcto, sin defectos; "
        "4 = defecto leve; 3 = defecto perceptible; 2 = defecto grave; 1 = fallo total "
        "o ininteligible). Registre los defectos concretos usando la taxonomía de "
        "`docs/validation.md` (`D-PHON`, `D-SESEO`, `D-OMIT`, `D-HALL`, `D-TRUNC`, "
        "`D-PROSO`, `D-NUM`, `D-ACRO`, `D-CODE`, `D-VOICE`, `D-ART`).",
        "",
        "| Dimensión | Qué evalúa |",
        "|---|---|",
        "| `D-PHON` | Corrección fonética y **distinción castellana** `/θ/` vs `/s/` "
        "(caza/casa, cierra/sierra, cocer/coser, zumo/sumo); no se deduce del ASR. |",
        "| `D-PROS` | Prosodia: entonación de preguntas `¿…?` y exclamaciones `¡…!`, "
        "pausas, ritmo y continuidad entre chunks. |",
        "| `D-LEX` | Léxico y pronunciación de números, fechas, horas, moneda, unidades, "
        "siglas, términos IT, *code-switching* y diccionario configurable. |",
        "| `D-NAT` | Naturalidad global de la voz y ausencia de cortes o repeticiones. |",
        "| `D-ART` | Artefactos acústicos: clics, ruido, saturación, silencios anómalos, "
        "cortes metálicos o truncamientos. |",
        "",
        "## Datos del evaluador (rellenar por la persona oyente)",
        "",
        "- Oyente (nombre o identificador): ",
        "- Fecha: ",
        "- Lengua nativa / variante: ",
        "- Dispositivo de escucha: ",
        "",
        "## Hoja de evaluación",
        "",
        "| Muestra | Texto original | Lectura esperada (referencia hablada) | "
        "D-PHON (1–5) | D-PROS (1–5) | D-LEX (1–5) | D-NAT (1–5) | D-ART (1–5) | "
        "Defectos observados (D-*) | Notas |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for entry in sorted(sample_entries, key=lambda item: item["sample_id"]):
        phrase = phrases[entry["phrase_id"]]
        lines.append(
            "| `{}` | {} | {} |  |  |  |  |  |  |  |".format(
                entry["sample_id"],
                phrase["raw_text"].replace("|", "\\|"),
                phrase["spoken_reference"].replace("|", "\\|"),
            )
        )
    lines.extend(
        [
            "",
            "## Cierre de la evaluación",
            "",
            f"- Muestras escuchadas: ____ / {len(sample_entries)}",
            "- Defectos críticos detectados (si alguno): ",
            "- Observaciones sobre `text_norm` OFF vs ON: ",
            "- Observaciones sobre FP32 vs Q8_0: ",
            "- Observaciones sobre Castilian 24L vs Spanish 6L: ",
            "- Firma / fecha: ",
            "",
            "**Estado final:** `pendiente_escucha_humana` — no se han inventado ni "
            "rellenado puntuaciones.",
            "",
        ]
    )
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet_path.write_text("\n".join(lines), encoding="utf-8")
    return {
        "pack_dir": str(pack_dir.relative_to(ROOT)),
        "blind_key_path": str((pack_dir / "blind_key.json").relative_to(ROOT)),
        "blind_key_inside_artifacts_only": True,
        "sheet_path": str(sheet_path.relative_to(ROOT)),
        "sample_count": len(sample_entries),
        "pair_count": len(pairs),
        "groups": [group["group"] for group in pair_groups],
        "status": "pendiente_escucha_humana",
        "shuffle_seed": BOOTSTRAP_SEED,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score an M1-E01 benchmark run.")
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=ROOT / "docs" / "benchmarks" / "m1" / "M1-E01",
    )
    parser.add_argument(
        "--artifacts-root",
        type=Path,
        default=ROOT / "artifacts" / "m1" / "E01",
    )
    args = parser.parse_args(argv)
    output_root = args.output_root.resolve()
    artifacts_root = args.artifacts_root.resolve()
    run_dir = args.run_dir.resolve() if args.run_dir else latest_run_dir(output_root)
    run_id = run_dir.name
    results = load_jsonl(run_dir / "results.jsonl")
    phrases_list = json.loads(PHRASES_PATH.read_text(encoding="utf-8"))
    phrases = {item["id"]: item for item in phrases_list}
    dictionary = load_dictionary(CUSTOM_DICTIONARY_PATH)
    fingerprint_path = run_dir / "fingerprint.json"
    run_normalizer_version = None
    if fingerprint_path.exists():
        with contextlib.suppress(json.JSONDecodeError, OSError):
            fingerprint_payload = json.loads(fingerprint_path.read_text(encoding="utf-8"))
            if isinstance(fingerprint_payload, dict):
                run_normalizer_version = fingerprint_payload.get("tools", {}).get(
                    "normalizer_version"
                )
    artifact_dir = artifacts_root / run_id
    asr_work_dir = artifact_dir / "asr"
    asr_cache_path = artifact_dir / "asr_cache.json"
    asr_cache: dict[str, dict[str, Any]] = {}
    if asr_cache_path.exists():
        with contextlib.suppress(json.JSONDecodeError, OSError):
            loaded = json.loads(asr_cache_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                asr_cache = loaded

    available = READ_ONLY_CRISPASR.exists() and READ_ONLY_ASR_MODEL.exists()
    print(
        f"[score] transcribing {len(results)} result rows with CrispASR "
        f"(available={available}) ...",
        flush=True,
    )
    evaluated_samples: list[dict[str, Any]] = []
    acoustic_by_wav: dict[str, dict[str, Any]] = {}
    acoustic_cache_path = artifact_dir / "acoustic_cache.json"
    if acoustic_cache_path.exists():
        with contextlib.suppress(json.JSONDecodeError, OSError):
            loaded = json.loads(acoustic_cache_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                acoustic_by_wav = loaded

    def _acoustic_for(wav_sha: str, wav_path: Path) -> dict[str, Any]:
        if wav_sha not in acoustic_by_wav:
            acoustic_by_wav[wav_sha] = _compact_acoustic(audio_analysis(wav_path))
        return acoustic_by_wav[wav_sha]

    cache_hits = 0
    asr_runs = 0
    for row in results:
        if row.get("status") != "ok" or not row.get("wav_path"):
            continue
        wav_path = ROOT / str(row["wav_path"])
        if not wav_path.exists():
            continue
        asr = run_crispasr(wav_path, work_dir=asr_work_dir, cache=asr_cache)
        if asr.get("cache_hit"):
            cache_hits += 1
        else:
            asr_runs += 1
        phrase = phrases[row["phrase_id"]]
        transcript = asr.get("transcript") or ""
        orthographic_metrics = wer_cer(phrase["raw_text"], transcript)
        canonical_reference = normalize_spanish(
            phrase["raw_text"], dictionary=dictionary
        ).normalized_text
        canonical_hypothesis = (
            normalize_spanish(transcript, dictionary=dictionary).normalized_text
            if transcript
            else ""
        )
        spoken_canonical_metrics = wer_cer(canonical_reference, canonical_hypothesis)
        spoken_canonical_metrics["canonical_reference"] = canonical_reference
        spoken_canonical_metrics["canonical_hypothesis"] = canonical_hypothesis
        asymmetric_metrics = wer_cer(phrase["spoken_reference"], transcript)
        sample: dict[str, Any] = {
            "system": row["system"],
            "status": row.get("status"),
            "base_system": row.get("base_system"),
            "phrase_id": row["phrase_id"],
            "repeat_index": row.get("repeat_index"),
            "run_kind": row.get("run_kind"),
            "scenario": row.get("scenario"),
            "reference_only": bool(row.get("reference_only")),
            "transport": row.get("transport"),
            "text_norm_enabled": row.get("text_norm_enabled"),
            "wav_path": row.get("wav_path"),
            "wav_sha256": row.get("wav_sha256"),
            "transcript": transcript,
            "asr_available": asr.get("available"),
            "asr_reason": asr.get("reason"),
            "asr_elapsed_s": asr.get("elapsed_s"),
            "reference": phrase["spoken_reference"],
            "raw_text_reference": phrase["raw_text"],
            "metrics": {
                "orthographic": orthographic_metrics,
                "spoken_canonical": spoken_canonical_metrics,
                "asymmetric_vs_spoken_ref": asymmetric_metrics,
            },
        }
        if (
            row.get("system")
            in {
                "rust-castilian24l-q8",
                "rust-castilian24l-fp32",
            }
            and row.get("run_kind") == "warm"
        ):
            wav_sha = str(row.get("wav_sha256"))
            sample["acoustic"] = _acoustic_for(wav_sha, wav_path)
        evaluated_samples.append(sample)
    write_json(asr_cache_path, asr_cache)
    write_json(acoustic_cache_path, acoustic_by_wav)

    systems_quality: dict[str, Any] = {}
    for system in sorted({sample["system"] for sample in evaluated_samples}):
        system_samples = [
            sample
            for sample in evaluated_samples
            if sample["system"] == system
            and sample.get("scenario") == "benchmark"
            and sample.get("run_kind") == "warm"
            and not sample.get("reference_only")
        ]

        def _pack_system(summary_samples: list[dict[str, Any]]) -> dict[str, Any]:
            packed: dict[str, Any] = {
                "n_samples": len(summary_samples),
                "n_ok": sum(1 for sample in summary_samples if sample.get("status") == "ok"),
            }
            for metric_name in METRIC_NAMES:
                packed[metric_name] = _summarize_system_samples(summary_samples, metric_name)
            return packed

        if system_samples:
            systems_quality[system] = _pack_system(system_samples)
        elif system == "python-castilian24l-fp32-aux":
            ref_samples = [
                sample
                for sample in evaluated_samples
                if sample["system"] == system and sample.get("reference_only")
            ]
            systems_quality[system] = _pack_system(ref_samples)
            systems_quality[system]["reference_only"] = True

    comparisons = {
        "text_norm_off_vs_on": _paired_comparison_all_metrics(
            evaluated_samples,
            phrase_ids=[
                "P01_S_CAST",
                "P02_S_TECH",
                "P05_NUM_APOCOPE",
                "P06_FECHAS_HORAS_DIVISA",
                "P07_TECH_NET_VER",
                "P08_UNIDADES_SIGLAS",
                "P09_CODE_SWITCH",
            ],
            system_a="rust-castilian24l-q8-raw",
            system_b="rust-castilian24l-q8",
            label="text_norm OFF (system_a) vs ON (system_b)",
            delta_definition=(
                "delta = error(system_a) - error(system_b); positive delta means "
                "text_norm ON reduces WER/CER"
            ),
        ),
        "q8_vs_fp32": _paired_comparison_all_metrics(
            evaluated_samples,
            phrase_ids=[
                "P01_S_CAST",
                "P02_S_TECH",
                "P03_DISTINCION",
                "P07_TECH_NET_VER",
                "P09_CODE_SWITCH",
                "P12_LONG_FORM",
            ],
            system_a="rust-castilian24l-q8",
            system_b="rust-castilian24l-fp32",
            label="Castilian 24L Q8_0 (system_a) vs FP32 (system_b)",
            delta_definition=(
                "delta = error(Q8_0) - error(FP32); positive delta means Q8_0 has "
                "higher WER/CER than FP32"
            ),
        ),
        "spanish6l_vs_castilian24l_q8": _paired_comparison_all_metrics(
            evaluated_samples,
            phrase_ids=[
                "P01_S_CAST",
                "P02_S_TECH",
                "P03_DISTINCION",
                "P07_TECH_NET_VER",
                "P09_CODE_SWITCH",
                "P12_LONG_FORM",
            ],
            system_a="rust-spanish6l-q8",
            system_b="rust-castilian24l-q8",
            label="Spanish 6L Q8_0 eco (system_a) vs Castilian 24L Q8_0 (system_b)",
            delta_definition=(
                "delta = error(Spanish 6L) - error(Castilian 24L Q8_0); positive delta "
                "means Spanish 6L has higher WER/CER"
            ),
        ),
    }

    acoustic_comparison = _acoustic_comparison(
        evaluated_samples,
        acoustic_by_wav,
        phrase_ids=[
            "P01_S_CAST",
            "P02_S_TECH",
            "P03_DISTINCION",
            "P07_TECH_NET_VER",
            "P09_CODE_SWITCH",
            "P12_LONG_FORM",
        ],
    )
    listening_pack = build_listening_pack(
        results,
        phrases,
        run_id=run_id,
        pack_dir=ROOT / "artifacts" / "m1" / "listening_pack",
        sheet_path=ROOT / "docs" / "benchmarks" / "m1" / "human_listening_sheet.md",
    )
    quality_summary = {
        "schema_version": 1,
        "experiment_id": EXPERIMENT_ID,
        "run_id": run_id,
        "generated_at": utc_now_iso(),
        "status": "pendiente_escucha_humana",
        "asr": {
            "available": available,
            "tool": "CrispASR 0.8.57",
            "model": "Cohere Transcribe 2.0 Nano Q4_K",
            "crispasr_sha256": sha256_file(READ_ONLY_CRISPASR)
            if READ_ONLY_CRISPASR.exists()
            else None,
            "model_sha256": sha256_file(READ_ONLY_ASR_MODEL)
            if READ_ONLY_ASR_MODEL.exists()
            else None,
            "command_pattern": (
                "crispasr -m <cohere-nano-q4_k.gguf> -f <wav> -l es -ojf -of <prefix> --threads 4"
            ),
            "read_only_sources": True,
            "normalization": (
                "lowercase + NFD accent stripping + punctuation -> spaces + whitespace "
                "collapse applied after each metric's reference/hypothesis alignment; "
                "WER over whitespace tokens, CER over characters without spaces"
            ),
            "scoring_metrics": list(METRIC_NAMES),
            "caveat": (
                "Auxiliary ASR only; never replaces human listening and cannot verify "
                "Castilian /θ/ vs /s/ distinction."
            ),
            "samples_transcribed": len(evaluated_samples),
            "unique_wavs_processed_with_crispasr": asr_runs,
            "cache_hits": cache_hits,
            "asr_unavailable_samples": sum(
                1 for sample in evaluated_samples if not sample.get("asr_available")
            ),
        },
        "methodology": {
            "orthographic": (
                "Primary non-circular metric: CrispASR transcript vs corpus raw_text, both "
                "in orthographic space (numbers/acronyms preserved); text_norm is not used "
                "in this scoring path."
            ),
            "spoken_canonical": (
                "Complementary symmetric metric: normalize_spanish(..., dictionary=custom "
                "dictionary) applied to BOTH raw_text and transcript before WER/CER, "
                "resolving spoken/orthographic equivalences such as 21 <-> veintiún or "
                "99,5% <-> noventa y nueve coma cinco por ciento."
            ),
            "asymmetric_vs_spoken_ref": (
                "Legacy diagnostic retained only for transparency with the previous M1-E01 "
                "scoring: raw transcript vs expanded spoken_reference; it penalised "
                "orthographic ITN output from CrispASR and is not used for acceptance."
            ),
            "bootstrap": {
                "seed": BOOTSTRAP_SEED,
                "resamples": BOOTSTRAP_RESAMPLES,
                "metric": "paired mean delta bootstrap CI95",
            },
            "spoken_canonical_normalizer_version": NORMALIZER_VERSION,
            "run_normalizer_version": run_normalizer_version,
            "normalizer_version_note": (
                "M1-E01 WAVs were generated with normalizer 0.1; the POSIX path rule "
                "(paths: /datos/Voxforge -> barra datos barra vóxforch) was added in 0.1.1 "
                "after the benchmark run without regenerating WAVs, results or fingerprint."
            ),
        },
        "systems": systems_quality,
        "comparisons": comparisons,
        "objective_audio_quality": acoustic_comparison,
        "listening_pack": listening_pack,
        "human_listening": {
            "status": "pendiente_escucha_humana",
            "sheet": listening_pack["sheet_path"],
            "scores_filled": False,
            "note": "No se han inventado ni rellenado puntuaciones humanas.",
        },
        "samples": evaluated_samples,
    }
    write_json(run_dir / "quality_summary.json", quality_summary)
    print(
        json.dumps(
            {
                "quality_summary": str((run_dir / "quality_summary.json").relative_to(ROOT)),
                "human_listening_sheet": listening_pack["sheet_path"],
                "listening_pack": listening_pack["pack_dir"],
                "samples": len(evaluated_samples),
            },
            indent=2,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
