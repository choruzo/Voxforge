#!/usr/bin/env python3
"""Auxiliary Python FP32 reference (Q-003) for the M1 benchmark.

This script is executed with the read-only M0 Python virtualenv
(``/tmp/voxforge-m0-probe/venv-py/bin/python``). It is an experimental
reference only and is never part of the Voxforge runtime.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HTTP_PROXY", "http://127.0.0.1:9")
os.environ.setdefault("HTTPS_PROXY", "http://127.0.0.1:9")
os.environ.pop("HF_TOKEN", None)


def _status() -> dict[str, Any]:
    result: dict[str, Any] = {}
    try:
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition(":")
            if key in {"VmHWM", "VmRSS", "Threads"}:
                parts = value.strip().split()
                if parts and parts[0].isdigit():
                    result[key] = int(parts[0])
    except OSError:
        pass
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--voice-state", required=True)
    parser.add_argument("--phrase-id", required=True)
    parser.add_argument("--inputs-json", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--result-json", required=True)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    inputs = json.loads(Path(args.inputs_json).read_text(encoding="utf-8"))
    phrase = next(item for item in inputs if item["id"] == args.phrase_id)
    text = phrase["spoken_reference"]

    import importlib.metadata as importlib_metadata

    import pocket_tts
    import soundfile as sf
    import torch
    from pocket_tts import TTSModel

    torch_num_threads = torch.get_num_threads()
    load_start = time.perf_counter()
    model = TTSModel.load_model(config=args.config, quantize=False)
    load_time_s = time.perf_counter() - load_start

    voice_start = time.perf_counter()
    voice_state = model.get_state_for_audio_prompt(args.voice_state)
    voice_state_time_s = time.perf_counter() - voice_start

    rows: list[dict[str, Any]] = []
    for repetition in range(1, args.repetitions + 1):
        torch.manual_seed(1234)
        started = time.perf_counter()
        first_chunk_time: float | None = None
        chunks = []
        for chunk in model.generate_audio_stream(model_state=voice_state, text_to_generate=text):
            if first_chunk_time is None:
                first_chunk_time = time.perf_counter()
            chunks.append(chunk.detach().cpu().float().reshape(-1))
        gen_time_s = time.perf_counter() - started
        if chunks:
            audio = torch.cat(chunks)
        else:
            audio = torch.zeros(0)
        num_samples = int(audio.numel())
        duration_s = num_samples / float(model.sample_rate)
        ttfa_s = (first_chunk_time - started) if first_chunk_time is not None else None
        wav_name = f"python-ref-castilian24l-fp32-aux__{args.phrase_id}__r{repetition:02d}.wav"
        wav_path = out_dir / wav_name
        sf.write(str(wav_path), audio.numpy(), model.sample_rate, subtype="PCM_16")
        digest = hashlib.sha256(wav_path.read_bytes()).hexdigest()
        peak = float(audio.abs().max().item()) if num_samples else 0.0
        rms = float(torch.sqrt(torch.mean(audio * audio)).item()) if num_samples else 0.0
        status = _status()
        rows.append(
            {
                "phrase_id": args.phrase_id,
                "repeat_index": repetition,
                "seed": 1234,
                "model": "castilian-24l",
                "quant": "fp32",
                "engine": "python-pocket-tts-ref",
                "engine_version": getattr(pocket_tts, "__version__", None)
                or importlib_metadata.version("pocket-tts"),
                "torch_version": torch.__version__,
                "torch_num_threads": torch_num_threads,
                "load_time_s": round(load_time_s, 6),
                "voice_state_time_s": round(voice_state_time_s, 6),
                "ttfa_s": round(ttfa_s, 6) if ttfa_s is not None else None,
                "gen_time_s": round(gen_time_s, 6),
                "audio_duration_s": round(duration_s, 6),
                "num_samples": num_samples,
                "num_chunks": len(chunks),
                "internal_audio_ms_total": None,
                "internal_gen_ms_total": None,
                "internal_rtf": None,
                "internal_rtfx": None,
                "internal_rtf_reason": "not_supported",
                "wall_rtf": round(gen_time_s / duration_s, 6) if duration_s > 0 else None,
                "wall_rtfx": round(duration_s / gen_time_s, 6) if gen_time_s > 0 else None,
                "peak_abs": peak,
                "rms_linear": rms,
                "rms_dbfs": round(20 * math.log10(rms), 3) if rms > 0 else None,
                "peak_dbfs": round(20 * math.log10(peak), 3) if peak > 0 else None,
                "peak_rss_mb": round(status.get("VmHWM", 0) / 1024.0, 3),
                "rss_steady_mb": round(status.get("VmRSS", 0) / 1024.0, 3),
                "threads": status.get("Threads"),
                "wav_path": str(wav_path),
                "wav_sha256": digest,
                "wav_size_bytes": wav_path.stat().st_size,
                "status": "ok",
            }
        )

    Path(args.result_json).write_text(
        json.dumps(
            {
                "phrase_id": args.phrase_id,
                "config": args.config,
                "voice_state": args.voice_state,
                "rows": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
