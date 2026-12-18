#!/usr/bin/env python3
"""Reproducible M1 benchmark runner (schema per docs/validation.md)."""

from __future__ import annotations

import argparse
import ast
import asyncio
import contextlib
import json
import os
import re
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import uvicorn
from m1_common import (
    ARTIFACTS_DIR,
    BOOTSTRAP_RESAMPLES,
    BOOTSTRAP_SEED,
    CUSTOM_DICTIONARY_PATH,
    EXPERIMENT_ID,
    PHRASES_PATH,
    REPETITIONS,
    ROOT,
    SEED,
    WARMUP_COUNT,
    aggregate,
    audio_analysis,
    energy_fields,
    host_fingerprint,
    mem_available_mb,
    rapl_available,
    read_pcm_duration,
    read_proc_status,
    redact_uuids_in_obj,
    self_rss_mb,
    sha256_bytes,
    sha256_file,
    write_json,
)

from voxforge.engines.base import SynthesisRequest, VoxforgeError
from voxforge.engines.registry import EngineRegistry
from voxforge.engines.rust_pocket import RustPocketEngine
from voxforge.synthesis.service import SynthesisService
from voxforge.text_norm import NORMALIZER_VERSION, load_dictionary, normalize_spanish
from voxforge.voices.catalog import MODEL_SPECS, VoiceCatalog

GENERATED_RE = re.compile(r"Generated:\s*(\d+)\s*ms of audio in\s*(\d+)\s*ms")
WAV_HEADER_SIZE = 44

CORE_PHRASES = [
    "P01_S_CAST",
    "P02_S_TECH",
    "P03_DISTINCION",
    "P07_TECH_NET_VER",
    "P09_CODE_SWITCH",
    "P12_LONG_FORM",
]
AB_PHRASES = [
    "P01_S_CAST",
    "P02_S_TECH",
    "P05_NUM_APOCOPE",
    "P06_FECHAS_HORAS_DIVISA",
    "P07_TECH_NET_VER",
    "P08_UNIDADES_SIGLAS",
    "P09_CODE_SWITCH",
]
THREAD_PHRASES = ["P01_S_CAST", "P02_S_TECH", "P12_LONG_FORM"]
PYTHON_REF_PHRASES = ["P01_S_CAST", "P02_S_TECH"]
PYTHON_REF_REPETITIONS = 3
READ_ONLY_PYTHON = Path("/tmp/voxforge-m0-probe/venv-py/bin/python")
READ_ONLY_CRISPASR = Path("/home/ai/voxmancer-validation/engines/crispasr-linux-x86_64/crispasr")
READ_ONLY_ASR_MODEL = Path(
    "/home/ai/models/voxmancer/cohere-nano/cohere-transcribe-2-nano-q4_k.gguf"
)


def utc_now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_run_id() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def patch_wav_header(data: bytes) -> bytes:
    if len(data) < WAV_HEADER_SIZE or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return data
    patched = bytearray(data)
    struct.pack_into("<I", patched, 4, len(patched) - 8)
    if patched[36:40] == b"data":
        struct.pack_into("<I", patched, 40, len(patched) - WAV_HEADER_SIZE)
    return bytes(patched)


def wav_streaming_header_checks(body: bytes) -> dict[str, Any]:
    if len(body) <= WAV_HEADER_SIZE:
        return {"ok": False, "reason": "too_short"}
    riff = body[:4] == b"RIFF"
    wave = body[8:12] == b"WAVE"
    fmt = body[12:16] == b"fmt "
    fmt_values = struct.unpack("<HHIIHH", body[20:36])
    fmt_ok = fmt and fmt_values == (1, 1, 24000, 48000, 2, 16)
    data_marker = body[36:40] == b"data"
    riff_size = struct.unpack("<I", body[4:8])[0]
    data_size = struct.unpack("<I", body[40:44])[0]
    actual_data = len(body) - WAV_HEADER_SIZE
    if data_size == 0xFFFFFFFF:
        coherent = riff_size == 0xFFFFFFFF
        streaming_placeholder = True
    else:
        coherent = riff_size == data_size + 36
        streaming_placeholder = data_size > actual_data
    ok = riff and wave and fmt_ok and data_marker and coherent and streaming_placeholder
    return {
        "ok": ok,
        "riff": riff,
        "wave": wave,
        "fmt_ok": fmt_ok,
        "data_marker": data_marker,
        "riff_size": riff_size,
        "data_size": data_size,
        "actual_data_size": actual_data,
        "streaming_placeholder": streaming_placeholder,
        "riff_coherent": coherent,
    }


def engine_artifact_paths(model_id: str) -> tuple[Path, Path, Path, Path | None]:
    spec = MODEL_SPECS[model_id]
    config_path = ARTIFACTS_DIR / spec.config_filename
    if model_id == "castilian-24l":
        voice_path = ARTIFACTS_DIR / "voices" / "alba_castilian24l.safetensors"
        manifest_path: Path | None = ARTIFACTS_DIR / "voice_manifest.json"
    else:
        voice_path = ARTIFACTS_DIR / "spanish-6l" / "lola.safetensors"
        manifest_path = None
    weights_path = ARTIFACTS_DIR / model_id / "model.safetensors"
    return (
        config_path.resolve(),
        voice_path.resolve(),
        weights_path.resolve(),
        (manifest_path.resolve() if manifest_path is not None else None),
    )


def make_engine(
    model_id: str,
    quant: str,
    *,
    rayon_num_threads: int = 4,
    drain_timeout_s: float = 10.0,
    binary_path: Path | None = None,
    idle_timeout_s: float = 0.0,
) -> RustPocketEngine:
    spec = MODEL_SPECS[model_id]
    config_path, voice_path, _weights, manifest_path = engine_artifact_paths(model_id)
    return RustPocketEngine(
        binary_path=binary_path or (ARTIFACTS_DIR / "bin" / "pocket-tts"),
        config_path=config_path,
        default_voice_path=voice_path,
        model_id=model_id,
        quant=quant,
        voice_id=spec.default_voice_id,
        model_weights_sha256=spec.model_weights_sha256,
        voice_manifest_path=manifest_path,
        rayon_num_threads=rayon_num_threads,
        seed=SEED,
        idle_timeout_s=idle_timeout_s,
        start_timeout_s=60.0,
        stream_drain_timeout_s=drain_timeout_s,
        offline_mode=True,
        models=(spec.model_id, *spec.aliases),
    )


def make_app(engine: RustPocketEngine, model_id: str, *, drain_timeout_s: float = 10.0) -> Any:
    from voxforge.api.app import create_app
    from voxforge.config import Settings

    spec = MODEL_SPECS[model_id]
    catalog = VoiceCatalog(artifacts_dir=ARTIFACTS_DIR, enable_cloning=False)
    registry = EngineRegistry()
    registry.register(engine, models=(spec.model_id, *spec.aliases))
    registry.set_default_model(spec.model_id)
    settings = Settings(
        artifacts_dir=ARTIFACTS_DIR,
        default_model=spec.model_id,
        default_voice=spec.default_voice_id,
        default_quant=engine.quant,
        worker_idle_timeout_s=0.0,
        worker_start_timeout_s=60.0,
        stream_drain_timeout_s=drain_timeout_s,
        offline_mode=True,
        max_input_chars=4000,
    )
    dictionary = load_dictionary(CUSTOM_DICTIONARY_PATH)
    return create_app(settings, registry=registry, catalog=catalog, dictionary=dictionary)


class ApiSession:
    def __init__(
        self,
        model_id: str,
        quant: str,
        rayon_num_threads: int = 4,
        *,
        drain_timeout_s: float = 10.0,
        binary_path: Path | None = None,
    ) -> None:
        self.model_id = model_id
        self.engine = make_engine(
            model_id,
            quant,
            rayon_num_threads=rayon_num_threads,
            drain_timeout_s=drain_timeout_s,
            binary_path=binary_path,
        )
        self.app = make_app(self.engine, model_id, drain_timeout_s=drain_timeout_s)
        self.base_url = ""
        self.server: uvicorn.Server | None = None
        self.thread: threading.Thread | None = None
        self.startup_time_s: float | None = None
        self.ready_payload: dict[str, Any] | None = None

    def __enter__(self) -> ApiSession:
        port = free_port()
        self.server = uvicorn.Server(
            uvicorn.Config(
                self.app,
                host="127.0.0.1",
                port=port,
                log_level="error",
                access_log=False,
                timeout_graceful_shutdown=10,
            )
        )
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                response = httpx.get(f"{self.base_url}/health", timeout=0.2)
                if response.status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.02)
        else:
            raise RuntimeError("benchmark API server did not start")
        started = time.perf_counter()
        last_text = ""
        deadline = time.monotonic() + 120.0
        while time.monotonic() < deadline:
            response = httpx.get(f"{self.base_url}/ready", timeout=130.0)
            last_text = response.text
            if response.status_code == 200:
                self.ready_payload = dict(response.json())
                self.startup_time_s = time.perf_counter() - started
                return self
            time.sleep(0.1)
        raise RuntimeError(f"worker did not become ready: {last_text}")

    def __exit__(self, *exc_info: object) -> None:
        if self.server is not None:
            self.server.should_exit = True
        if self.thread is not None:
            self.thread.join(timeout=15.0)
        time.sleep(0.05)


class ServiceSession:
    """Async SynthesisService session for the diagnostic text_norm=OFF A/B config."""

    def __init__(self, model_id: str, quant: str, rayon_num_threads: int = 4) -> None:
        from voxforge.config import Settings

        spec = MODEL_SPECS[model_id]
        self.model_id = model_id
        self.engine = make_engine(model_id, quant, rayon_num_threads=rayon_num_threads)
        self.catalog = VoiceCatalog(artifacts_dir=ARTIFACTS_DIR, enable_cloning=False)
        self.dictionary = load_dictionary(CUSTOM_DICTIONARY_PATH)
        self.settings = Settings(
            artifacts_dir=ARTIFACTS_DIR,
            default_model=spec.model_id,
            default_voice=spec.default_voice_id,
            default_quant=quant,
            worker_idle_timeout_s=0.0,
            offline_mode=True,
            max_input_chars=4000,
        )
        self.service = SynthesisService(
            self.settings,
            self.engine,
            self.catalog,
            dictionary=self.dictionary,
        )
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.startup_time_s: float | None = None

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def __enter__(self) -> ServiceSession:
        self.thread.start()
        started = time.perf_counter()
        future = asyncio.run_coroutine_threadsafe(self.engine.ensure_ready(), self.loop)
        future.result(timeout=120.0)
        self.startup_time_s = time.perf_counter() - started
        return self

    def __exit__(self, *exc_info: object) -> None:
        future = asyncio.run_coroutine_threadsafe(self.engine.close(), self.loop)
        future.result(timeout=30.0)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(timeout=10.0)
        self.loop.close()

    def synth_raw(self, text: str, voice: str) -> dict[str, Any]:
        async def _do() -> dict[str, Any]:
            started = time.perf_counter()
            request = SynthesisRequest(
                text=text,
                voice=voice,
                model=self.model_id,
                quant=self.engine.quant,
                response_format="wav",
                normalize=False,
                started_at=started,
            )
            stream = self.service.stream(request)
            chunks: list[bytes] = []
            cumulative = 0
            first_pcm_time: float | None = None
            try:
                async for chunk in stream:
                    chunks.append(chunk.data)
                    cumulative += len(chunk.data)
                    if first_pcm_time is None and cumulative > WAV_HEADER_SIZE:
                        first_pcm_time = time.perf_counter()
            finally:
                await stream.aclose()
            completed = time.perf_counter()
            metrics = self.engine.last_metrics().to_dict()
            return {
                "body": b"".join(chunks),
                "ttfa_s": (first_pcm_time - started) if first_pcm_time else None,
                "gen_time_s": completed - started,
                "metrics": metrics,
            }

        future = asyncio.run_coroutine_threadsafe(_do(), self.loop)
        try:
            return future.result(timeout=300.0)
        except VoxforgeError as exc:
            return {"error_code": exc.code, "error_message": exc.message}


def measure_http_request(base_url: str, payload: dict[str, Any]) -> dict[str, Any]:
    started = time.perf_counter()
    received = bytearray()
    first_pcm_time: float | None = None
    headers: dict[str, str] = {}
    try:
        with httpx.Client(timeout=240.0) as client:
            with client.stream(
                "POST",
                f"{base_url}/v1/audio/speech",
                json=payload,
            ) as response:
                headers = dict(response.headers)
                if response.status_code != 200:
                    try:
                        error_text = response.read().decode("utf-8", errors="replace")
                        parsed = json.loads(error_text)
                        error_code = str(parsed.get("error", {}).get("code", "http_error"))
                    except Exception:
                        error_code = f"http_{response.status_code}"
                    return {
                        "ok": False,
                        "error_code": error_code,
                        "status_code": response.status_code,
                        "gen_time_s": time.perf_counter() - started,
                    }
                headers_elapsed = time.perf_counter() - started
                for raw in response.iter_raw():
                    if not raw:
                        continue
                    received.extend(raw)
                    if first_pcm_time is None and len(received) > WAV_HEADER_SIZE:
                        first_pcm_time = time.perf_counter()
        completed = time.perf_counter()
        if first_pcm_time is None:
            return {"ok": False, "error_code": "no_pcm_audio", "gen_time_s": completed - started}
        return {
            "ok": True,
            "body": bytes(received),
            "headers": headers,
            "headers_elapsed_s": headers_elapsed,
            "ttfa_s": first_pcm_time - started,
            "gen_time_s": completed - started,
            "ttfa_header_ms": (
                int(headers["x-voxforge-ttfa-ms"]) if "x-voxforge-ttfa-ms" in headers else None
            ),
        }
    except Exception as exc:
        return {
            "ok": False,
            "error_code": type(exc).__name__,
            "gen_time_s": time.perf_counter() - started,
        }


def save_wav_bytes(body: bytes, destination: Path) -> tuple[Path, str, int]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    patched = patch_wav_header(body)
    destination.write_bytes(patched)
    return destination, sha256_file(destination), destination.stat().st_size


def build_result_row(
    *,
    run_id: str,
    system: str,
    base_system: str,
    cfg: dict[str, Any],
    phrase: dict[str, Any],
    repeat_index: int,
    phase: str,
    run_kind: str,
    scenario: str,
    transport: str,
    text_norm_enabled: bool,
    text_normalized: str,
    measure: dict[str, Any],
    engine_metrics: dict[str, Any],
    load_time_s: float | None,
    load_time_reason: str | None,
    voice_state_time_s: float | None,
    voice_state_time_reason: str | None,
    wav_path: Path | None,
    wav_sha256: str | None,
    raw_body_sha256: str | None,
    wav_size_bytes: int | None,
    binary_sha256: str,
    weights_sha256: str,
    config_sha256: str,
    dictionary_sha256: str,
    energy: dict[str, Any],
) -> dict[str, Any]:
    ok = bool(measure.get("ok"))
    gen_time_s = measure.get("gen_time_s")
    ttfa_s = measure.get("ttfa_s")
    body = measure.get("body")
    if body is not None:
        audio_duration_s = max(0, len(body) - WAV_HEADER_SIZE) / (24000 * 2)
        header_checks = wav_streaming_header_checks(body)
    else:
        audio_duration_s = engine_metrics.get("audio_duration_s")
        header_checks = None
    wall_rtf = (
        gen_time_s / audio_duration_s
        if gen_time_s is not None and audio_duration_s and audio_duration_s > 0
        else None
    )
    wall_rtfx = (1.0 / wall_rtf) if wall_rtf else None
    first_before_completion = (
        bool(ttfa_s is not None and gen_time_s is not None and ttfa_s < gen_time_s - 0.01)
        if ok
        else None
    )
    relative_wav = str(wav_path.relative_to(ROOT)) if wav_path is not None else None
    row: dict[str, Any] = {
        "schema_version": 1,
        "experiment_id": EXPERIMENT_ID,
        "run_id": run_id,
        "system": system,
        "base_system": base_system,
        "engine": cfg.get("engine", "rust-pocket-tts"),
        "engine_version": cfg.get("engine_version", "3.3.0"),
        "binary_sha256": binary_sha256,
        "model": cfg["model"],
        "weights_sha256": weights_sha256,
        "config_sha256": config_sha256,
        "quant": cfg["quant"],
        "phrase_id": phrase["id"],
        "category": phrase["category"],
        "subset": phrase["subset"],
        "run_kind": run_kind,
        "process_kind": cfg.get("process_kind", "resident_server"),
        "scenario": scenario,
        "phase": phase,
        "repeat_index": repeat_index,
        "seed": SEED,
        "rayon_num_threads": cfg.get("rayon_num_threads", 4),
        "threads": engine_metrics.get("threads"),
        "concurrency": 1,
        "transport": transport,
        "text_norm_enabled": text_norm_enabled,
        "normalizer_version": NORMALIZER_VERSION,
        "text_normalized": text_normalized,
        "dictionary_sha256": dictionary_sha256,
        "load_time_s": round(load_time_s, 6) if load_time_s is not None else None,
        "load_time_reason": load_time_reason,
        "voice_state_time_s": (
            round(voice_state_time_s, 6) if voice_state_time_s is not None else None
        ),
        "voice_state_time_reason": voice_state_time_reason,
        "ttfa_s": round(ttfa_s, 6) if ttfa_s is not None else None,
        "ttfa_header_ms": measure.get("ttfa_header_ms"),
        "headers_elapsed_s": (
            round(measure["headers_elapsed_s"], 6)
            if measure.get("headers_elapsed_s") is not None
            else None
        ),
        "first_chunk_before_completion": first_before_completion,
        "wav_header": header_checks,
        "wav_header_ok": bool(header_checks and header_checks.get("ok")),
        "gen_time_s": round(gen_time_s, 6) if gen_time_s is not None else None,
        "audio_duration_s": round(audio_duration_s, 6) if audio_duration_s is not None else None,
        "internal_audio_ms_total": engine_metrics.get("internal_audio_ms_total"),
        "internal_gen_ms_total": engine_metrics.get("internal_gen_ms_total"),
        "internal_rtf": engine_metrics.get("internal_rtf"),
        "internal_rtfx": engine_metrics.get("internal_rtfx"),
        "internal_rtf_reason": (
            engine_metrics.get("internal_rtf_reason")
            if engine_metrics.get("internal_rtf") is None
            else None
        ),
        "wall_rtf": round(wall_rtf, 6) if wall_rtf is not None else None,
        "wall_rtfx": round(wall_rtfx, 6) if wall_rtfx is not None else None,
        "rtf": round(wall_rtf, 6) if wall_rtf is not None else None,
        "rtfx": round(wall_rtfx, 6) if wall_rtfx is not None else None,
        "weighted_rtf": None,
        "peak_rss_mb": engine_metrics.get("rss_peak_mb"),
        "rss_steady_mb": engine_metrics.get("rss_steady_mb"),
        "api_rss_mb": round(self_rss_mb(), 3),
        "mem_available_mb": round(mem_available_mb(), 3),
        "energy_j": energy.get("energy_j"),
        "energy_reason": energy.get("energy_reason"),
        "status": "ok" if ok and measure.get("error_code") is None else "error",
        "error_code": measure.get("error_code"),
        "wav_path": relative_wav,
        "wav_sha256": wav_sha256,
        "raw_body_sha256": raw_body_sha256,
        "wav_size_bytes": wav_size_bytes,
    }
    if cfg.get("reference_only"):
        row["reference_only"] = True
        row["reference_note"] = "experimental_auxiliary_reference_Q-003"
    return row


def collect_hashes(model_id: str) -> tuple[str, str]:
    _config, _voice, weights_path, _manifest = engine_artifact_paths(model_id)
    return sha256_file(ARTIFACTS_DIR / "bin" / "pocket-tts"), sha256_file(weights_path)


def engine_config_sha256(model_id: str) -> str:
    config_path, _voice, _weights, _manifest = engine_artifact_paths(model_id)
    return sha256_file(config_path)


def check_no_forbidden_imports() -> dict[str, Any]:
    forbidden = {"torch", "transformers", "onnxruntime", "torchao", "pocket_tts"}
    offenders: list[str] = []
    source_root = ROOT / "src" / "voxforge"
    for path in sorted(source_root.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as exc:
            offenders.append(f"{path}: syntax: {exc}")
            continue
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            for module in modules:
                if module.split(".")[0] in forbidden:
                    offenders.append(f"{path.relative_to(source_root)}: {module}")
    return {"ok": not offenders, "offenders": offenders, "forbidden": sorted(forbidden)}


def check_repo_hygiene() -> dict[str, Any]:
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    files = [item for item in completed.stdout.split("\0") if item]
    banned_ext = {".wav", ".mp3", ".flac", ".pcm", ".safetensors", ".onnx", ".gguf", ".pt"}
    binaries = [item for item in files if Path(item).suffix.lower() in banned_ext]
    ignored_dirs = [
        item for item in files if item.startswith((".voxforge/", "artifacts/", ".venv/", ".venv"))
    ]
    env_files = [item for item in files if Path(item).name in {".env"} or item.startswith(".env.")]
    return {
        "ok": not (binaries or ignored_dirs or env_files),
        "tracked_files": len(files),
        "tracked_binaries": binaries,
        "tracked_ignored_dirs": ignored_dirs,
        "tracked_env_files": env_files,
        "git_ls_files_returncode": completed.returncode,
    }


def build_fingerprint(run_id: str) -> dict[str, Any]:
    host = host_fingerprint()
    manifests_dir = ROOT / "deploy" / "models" / "manifests"
    manifests: dict[str, Any] = {}
    for path in sorted(manifests_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        manifests[str(payload.get("id", path.stem))] = payload
    castilian_manifest = manifests["pocket-tts-castilian-24l"]
    spanish_manifest = manifests["pocket-tts-spanish-6l"]
    binary_manifest = manifests["pocket-tts-rust-3.3.0-linux-x86_64"]
    alba_manifest = manifests["voice-alba-casual"]

    binary_path = ARTIFACTS_DIR / "bin" / "pocket-tts"
    binary_sha = sha256_file(binary_path)
    binary_version_result = subprocess.run(
        [str(binary_path), "--version"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    binary_version = (binary_version_result.stdout or binary_version_result.stderr).strip()
    engine_version = binary_version.replace("pocket-tts", "").strip() or "3.3.0"

    def _model_record(manifest: dict[str, Any], model_id: str, quant: str) -> dict[str, Any]:
        files = {entry["role"]: entry for entry in manifest["files"]}
        weights = files["weights"]
        config = files["config"] if "config" in files else None
        tokenizer = files["tokenizer"]
        weights_path = ARTIFACTS_DIR / model_id / "model.safetensors"
        config_path, voice_path, _w, _m = engine_artifact_paths(model_id)
        actual_weights_sha = sha256_file(weights_path)
        record: dict[str, Any] = {
            "model_id": model_id,
            "manifest_id": manifest["id"],
            "repo": weights["repo_id"],
            "revision": weights["revision"],
            "file": weights["filename"],
            "sha256": actual_weights_sha,
            "expected_sha256": weights["sha256"],
            "sha256_match": actual_weights_sha == weights["sha256"],
            "size_bytes": weights_path.stat().st_size,
            "quant": quant,
            "license": manifest.get("license"),
            "config_sha256": sha256_file(config_path),
            "tokenizer": {
                "repo": tokenizer["repo_id"],
                "revision": tokenizer["revision"],
                "file": tokenizer["filename"],
                "sha256": sha256_file(ARTIFACTS_DIR / model_id / "tokenizer.json"),
                "expected_sha256": tokenizer["sha256"],
            },
        }
        if config is not None:
            source_config = ARTIFACTS_DIR / model_id / "config.yaml"
            record["source_config_sha256"] = sha256_file(source_config)
            record["source_config_expected_sha256"] = config["sha256"]
        record["voice"] = {
            "voice_id": MODEL_SPECS[model_id].default_voice_id,
            "state_sha256": sha256_file(voice_path),
            "state_size_bytes": voice_path.stat().st_size,
        }
        return record

    model_castilian = _model_record(castilian_manifest, "castilian-24l", "q8_0/fp32")
    model_spanish = _model_record(spanish_manifest, "spanish-6l", "q8_0")
    voice_manifest_path = ARTIFACTS_DIR / "voice_manifest.json"
    voice_manifest = json.loads(voice_manifest_path.read_text(encoding="utf-8"))
    alba_voice_expected = next(
        entry["sha256"] for entry in alba_manifest["files"] if entry["role"] == "audio"
    )
    voice_state_path = ARTIFACTS_DIR / "voices" / "alba_castilian24l.safetensors"
    voice_state_actual = sha256_file(voice_state_path)
    voice_checks = {
        "voice_manifest_sha256": sha256_file(voice_manifest_path),
        "manifest_path": "artifacts/voice_manifest.json",
        "voice_id": voice_manifest.get("voice_id"),
        "model_id": voice_manifest.get("model_id"),
        "model_weights_sha256": voice_manifest.get("model_weights_sha256"),
        "model_weights_match": (
            voice_manifest.get("model_weights_sha256") == castilian_manifest["files"][0]["sha256"]
        ),
        "config_sha256": voice_manifest.get("config_sha256"),
        "config_match": (
            voice_manifest.get("config_sha256")
            == next(e["sha256"] for e in castilian_manifest["files"] if e["role"] == "config")
        ),
        "source_audio_sha256": voice_manifest.get("source_audio_sha256"),
        "source_audio_match": voice_manifest.get("source_audio_sha256") == alba_voice_expected,
        "voice_state_sha256": voice_state_actual,
        "voice_state_manifest_match": voice_state_actual
        == voice_manifest.get("voice_state_sha256"),
        "license": voice_manifest.get("license"),
        "source_audio": voice_manifest.get("source_audio_path"),
        "attribution": "Alba Mackenna (kyutai/tts-voices, CC-BY-4.0)",
    }

    def _tool_version(command: list[str]) -> str | None:
        try:
            completed = subprocess.run(
                command, capture_output=True, text=True, check=False, timeout=30
            )
        except OSError:
            return None
        output = (completed.stdout or completed.stderr).strip().splitlines()
        return output[0] if output else None

    crispasr_version = None
    crispasr_sha = None
    if READ_ONLY_CRISPASR.exists():
        crispasr_version = _tool_version([str(READ_ONLY_CRISPASR), "--version"])
        crispasr_sha = sha256_file(READ_ONLY_CRISPASR)
    asr_model_sha = sha256_file(READ_ONLY_ASR_MODEL) if READ_ONLY_ASR_MODEL.exists() else None
    python_ref_versions: dict[str, Any] = {}
    if READ_ONLY_PYTHON.exists():
        probe = subprocess.run(
            [
                str(READ_ONLY_PYTHON),
                "-c",
                (
                    "import importlib.metadata as m, json, platform;"
                    "print(json.dumps({'python': platform.python_version(),"
                    "'pocket_tts': m.version('pocket-tts'),"
                    "'torch': m.version('torch'),"
                    "'tokenizers': m.version('tokenizers')}))"
                ),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if probe.returncode == 0:
            with contextlib.suppress(json.JSONDecodeError):
                python_ref_versions = json.loads(probe.stdout)

    artifacts_verified = {
        "binary_sha256": binary_sha,
        "binary_expected_sha256": binary_manifest["executable"]["sha256"],
        "binary_sha256_match": binary_sha == binary_manifest["executable"]["sha256"],
        "castilian_weights_match": model_castilian["sha256_match"],
        "spanish_weights_match": model_spanish["sha256_match"],
        "voice_manifest_matches_model_config_source_state": all(
            [
                voice_checks["model_weights_match"],
                voice_checks["config_match"],
                voice_checks["source_audio_match"],
                voice_checks["voice_state_manifest_match"],
            ]
        ),
        "voice_state_exported_specifically_for_castilian": (
            voice_checks["model_weights_match"] and voice_checks["config_match"]
        ),
    }
    energy_ok = rapl_available()
    fingerprint: dict[str, Any] = {
        "schema_version": 1,
        "experiment_id": EXPERIMENT_ID,
        "run_id": run_id,
        "created_at": utc_now_iso(),
        "host": host,
        "gpu": [{"available": False, "reason": "not_configured"}],
        "energy": {
            "rapl_available": energy_ok,
            "turbostat_available": shutil.which("turbostat") is not None,
            "reason": "no_permission" if not energy_ok else None,
            "energy_j": None,
            "energy_reason": "no_permission" if not energy_ok else "not_supported",
        },
        "engine": {
            "id": "rust-pocket-tts",
            "version": engine_version,
            "version_output": binary_version,
            "binary_sha256": binary_sha,
            "expected_binary_sha256": binary_manifest["executable"]["sha256"],
            "binary_match": binary_sha == binary_manifest["executable"]["sha256"],
            "flags": ["serve", "--quantize"],
            "flags_fp32": ["serve"],
            "process_kind": "resident_server",
            "loopback_only": True,
        },
        "models": {
            "castilian-24l": model_castilian,
            "spanish-6l": model_spanish,
        },
        "tokenizer": {
            "repo": castilian_manifest["files"][2]["repo_id"],
            "file": castilian_manifest["files"][2]["filename"],
            "sha256": model_castilian["tokenizer"]["sha256"],
            "expected_sha256": model_castilian["tokenizer"]["expected_sha256"],
        },
        "voice": voice_checks,
        "artifacts_verification": artifacts_verified,
        "runtime": {
            "python": platform_python_version(),
            "torch": None,
            "transformers": None,
            "onnxruntime": None,
            "torchao": None,
            "pocket_tts": None,
            "python_reference": python_ref_versions,
            "ffmpeg": _tool_version(["ffmpeg", "-version"]),
            "ffprobe": _tool_version(["ffprobe", "-version"]),
            "strace": _tool_version(["strace", "-V"]),
        },
        "tools": {
            "phrases_m1_sha256": sha256_file(PHRASES_PATH),
            "custom_dictionary_sha256": sha256_file(CUSTOM_DICTIONARY_PATH),
            "normalizer_version": NORMALIZER_VERSION,
            "crispasr": {
                "sha256": crispasr_sha,
                "version": crispasr_version,
                "read_only": True,
            },
            "cohere_nano_q4_k": {
                "sha256": asr_model_sha,
                "read_only": True,
            },
        },
        "protocol": {
            "experiment_id": EXPERIMENT_ID,
            "seed": SEED,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
            "warmups": WARMUP_COUNT,
            "repetitions": REPETITIONS,
            "run_kind_warm": "warm",
            "run_kind_cold": "cold_uncontrolled",
            "concurrency": 1,
            "thread_sweep": [1, 2, 4],
            "configurations": [
                "rust-castilian24l-q8",
                "rust-castilian24l-q8-raw",
                "rust-castilian24l-fp32",
                "rust-spanish6l-q8",
                "rust-castilian24l-q8-t1",
                "rust-castilian24l-q8-t2",
                "rust-castilian24l-q8-t4",
                "cold_start",
                "python-ref-castilian24l-fp32-aux",
            ],
            "hf_token_env_present": bool(os.environ.get("HF_TOKEN")),
            "text_norm_off_transport_note": (
                "diagnostic synthesis_service without HTTP transport; text_norm disabled"
            ),
        },
    }
    return fingerprint


def platform_python_version() -> str:
    import platform

    return platform.python_version()


def _records_by_system(
    results: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in results:
        grouped.setdefault(row["system"], {"warm": [], "cold": [], "ref": []})
        if row.get("reference_only"):
            grouped[row["system"]]["ref"].append(row)
        elif row.get("scenario") == "cold_start":
            grouped[row["system"]]["cold"].append(row)
        else:
            grouped[row["system"]]["warm"].append(row)
    summary: dict[str, dict[str, Any]] = {}
    for system, groups in grouped.items():
        rows = groups["warm"] or groups["ref"]
        if not rows:
            continue
        ok_rows = [row for row in rows if row.get("status") == "ok"]
        metrics = [
            "wall_rtf",
            "wall_rtfx",
            "rtf",
            "rtfx",
            "internal_rtf",
            "internal_rtfx",
            "ttfa_s",
            "gen_time_s",
            "audio_duration_s",
            "peak_rss_mb",
            "rss_steady_mb",
            "api_rss_mb",
            "mem_available_mb",
            "threads",
            "load_time_s",
        ]
        aggregated = {metric: aggregate(row.get(metric) for row in ok_rows) for metric in metrics}
        sum_gen = sum(float(row["gen_time_s"]) for row in ok_rows if row.get("gen_time_s"))
        sum_audio = sum(
            float(row["audio_duration_s"]) for row in ok_rows if row.get("audio_duration_s")
        )
        sum_internal_gen = sum(
            int(row["internal_gen_ms_total"])
            for row in ok_rows
            if row.get("internal_gen_ms_total") is not None
        )
        sum_internal_audio = sum(
            int(row["internal_audio_ms_total"])
            for row in ok_rows
            if row.get("internal_audio_ms_total") is not None
        )
        per_phrase: dict[str, Any] = {}
        for phrase_id in sorted({row["phrase_id"] for row in ok_rows}):
            phrase_rows = [row for row in ok_rows if row["phrase_id"] == phrase_id]
            phrase_audio = sum(float(row["audio_duration_s"]) for row in phrase_rows)
            phrase_gen = sum(float(row["gen_time_s"]) for row in phrase_rows)
            per_phrase[phrase_id] = {
                "n": len(phrase_rows),
                "wall_rtf": aggregate(row.get("wall_rtf") for row in phrase_rows),
                "wall_rtfx": aggregate(row.get("wall_rtfx") for row in phrase_rows),
                "internal_rtf": aggregate(row.get("internal_rtf") for row in phrase_rows),
                "internal_rtfx": aggregate(row.get("internal_rtfx") for row in phrase_rows),
                "ttfa_s": aggregate(row.get("ttfa_s") for row in phrase_rows),
                "audio_duration_s": aggregate(row.get("audio_duration_s") for row in phrase_rows),
                "gen_time_s": aggregate(row.get("gen_time_s") for row in phrase_rows),
                "weighted_rtf": round(phrase_gen / phrase_audio, 6) if phrase_audio > 0 else None,
            }
        summary[system] = {
            "n": len(rows),
            "n_ok": len(ok_rows),
            "n_errors": len(rows) - len(ok_rows),
            "preliminary": len(ok_rows) < 3,
            "reference_only": bool(rows[0].get("reference_only")),
            "model": rows[0]["model"],
            "quant": rows[0]["quant"],
            "rayon_num_threads": rows[0].get("rayon_num_threads"),
            "run_kind": rows[0].get("run_kind"),
            "transport": rows[0].get("transport"),
            "text_norm_enabled": rows[0].get("text_norm_enabled"),
            "threads_measured": sorted(
                {int(row["threads"]) for row in ok_rows if row.get("threads") is not None}
            ),
            "phrases": sorted({row["phrase_id"] for row in rows}),
            "metrics": aggregated,
            "weighted_rtf": round(sum_gen / sum_audio, 6) if sum_audio > 0 else None,
            "weighted_rtfx": round(sum_audio / sum_gen, 6) if sum_gen > 0 else None,
            "weighted_internal_rtf": (
                round(sum_internal_gen / sum_internal_audio, 6) if sum_internal_audio > 0 else None
            ),
            "weighted_internal_rtfx": (
                round(sum_internal_audio / sum_internal_gen, 6) if sum_internal_gen > 0 else None
            ),
            "per_phrase": per_phrase,
        }
    return summary


def _cold_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    cold_rows = [row for row in results if row.get("scenario") == "cold_start"]
    by_system: dict[str, list[dict[str, Any]]] = {}
    for row in cold_rows:
        by_system.setdefault(row["system"], []).append(row)
    out: dict[str, Any] = {}
    for system, rows in sorted(by_system.items()):
        ok_rows = [row for row in rows if row.get("status") == "ok"]
        out[system] = {
            "n": len(rows),
            "n_ok": len(ok_rows),
            "preliminary": len(ok_rows) < 3,
            "run_kind": "cold_uncontrolled",
            "note": (
                "3 fresh worker processes; OS caches not dropped; startup phases measured "
                "with strace openat timestamps"
            ),
            "load_time_s": aggregate(row.get("load_time_s") for row in ok_rows),
            "voice_state_time_s": aggregate(row.get("voice_state_time_s") for row in ok_rows),
            "ttfa_s": aggregate(row.get("ttfa_s") for row in ok_rows),
            "wall_rtf": aggregate(row.get("wall_rtf") for row in ok_rows),
            "gen_time_s": aggregate(row.get("gen_time_s") for row in ok_rows),
            "rows": rows,
        }
    return out


class ColdStartDriver:
    def __init__(
        self,
        model_id: str,
        artifact_dir: Path,
        phrases: dict[str, dict[str, Any]],
        binary_sha: str,
        weights_sha: str,
        config_sha: str,
        dictionary_sha: str,
        engine_version: str = "3.3.0",
    ) -> None:
        self.model_id = model_id
        self.engine_version = engine_version
        self.artifact_dir = artifact_dir
        self.phrases = phrases
        self.binary_sha = binary_sha
        self.weights_sha = weights_sha
        self.config_sha = config_sha
        self.dictionary_sha = dictionary_sha
        self.binary_path = (ARTIFACTS_DIR / "bin" / "pocket-tts").resolve()
        self.strace_path = shutil.which("strace")

    def run(self, repeat_index: int) -> dict[str, Any]:
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        config_path, voice_path, weights_path, _manifest = engine_artifact_paths(self.model_id)
        port = free_port()
        command = [
            str(self.binary_path),
            "serve",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--config",
            str(config_path),
            "--default-voice",
            str(voice_path),
            "--quantize",
        ]
        env = dict(os.environ)
        env.update(
            {
                "RAYON_NUM_THREADS": "4",
                "POCKET_TTS_SEED": str(SEED),
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "HF_HUB_DISABLE_TELEMETRY": "1",
                "HTTP_PROXY": "http://127.0.0.1:9",
                "HTTPS_PROXY": "http://127.0.0.1:9",
                "http_proxy": "http://127.0.0.1:9",
                "https_proxy": "http://127.0.0.1:9",
            }
        )
        env.pop("HF_TOKEN", None)
        trace_path = self.artifact_dir / f"cold_trace_{self.model_id}_{repeat_index}.txt"
        trace_path.unlink(missing_ok=True)
        if self.strace_path is not None:
            launcher = [
                self.strace_path,
                "-f",
                "-ttt",
                "-e",
                "trace=openat",
                "-o",
                str(trace_path),
                *command,
            ]
        else:
            launcher = command
        spawn_epoch = time.time()
        process = subprocess.Popen(
            launcher,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
            start_new_session=True,
        )
        stderr_lines: list[tuple[float, str]] = []

        def _read_stderr() -> None:
            assert process.stderr is not None
            for line in process.stderr:
                stderr_lines.append((time.time(), line.rstrip()))

        reader = threading.Thread(target=_read_stderr, daemon=True)
        reader.start()
        health_epoch: float | None = None
        proc_status: dict[str, float | int] = {}
        try:
            deadline = time.monotonic() + 60.0
            with httpx.Client(
                timeout=httpx.Timeout(connect=0.2, read=0.5, write=0.2, pool=0.2)
            ) as client:
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError(f"cold worker exited early with {process.returncode}")
                    try:
                        response = client.get(f"http://127.0.0.1:{port}/health")
                        if response.status_code == 200:
                            health_epoch = time.time()
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.01)
            if health_epoch is None:
                raise RuntimeError("cold worker did not become healthy")
            phrase = self.phrases["P01_S_CAST"]
            text = phrase["spoken_reference"]
            synth_start = time.perf_counter()
            received = bytearray()
            first_pcm_perf: float | None = None
            with httpx.Client(timeout=120.0) as client:
                with client.stream(
                    "POST",
                    f"http://127.0.0.1:{port}/tts",
                    data={"text": text},
                ) as response:
                    if response.status_code != 200:
                        raise RuntimeError(f"cold worker /tts returned {response.status_code}")
                    for raw in response.iter_raw():
                        if not raw:
                            continue
                        received.extend(raw)
                        if first_pcm_perf is None and len(received) > WAV_HEADER_SIZE:
                            first_pcm_perf = time.perf_counter()
            completed = time.perf_counter()
            ttfa_s = (first_pcm_perf - synth_start) if first_pcm_perf is not None else None
            gen_time_s = completed - synth_start
            children = _child_pids(process.pid)
            worker_pid = children[0] if children else process.pid
            proc_status = read_proc_status(worker_pid)
            time.sleep(0.05)
            stderr_snapshot = list(stderr_lines)
            body = bytes(received)
        finally:
            if process.poll() is None:
                with contextlib.suppress(ProcessLookupError, OSError):
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError, OSError):
                        os.killpg(process.pid, signal.SIGKILL)
                    with contextlib.suppress(Exception):
                        process.wait(timeout=5.0)
            reader.join(timeout=2.0)
            if process.stderr is not None:
                with contextlib.suppress(Exception):
                    process.stderr.close()
        server_running = next(
            (timestamp for timestamp, line in stderr_snapshot if "Server running on" in line),
            None,
        )
        voice_first: float | None = None
        voice_last: float | None = None
        model_first: float | None = None
        if self.strace_path is not None and trace_path.exists():
            trace_re = re.compile(r'^\d+\s+([0-9]+\.[0-9]+)\s+openat\([^,]+, "([^"]+)"')
            for line in trace_path.read_text(encoding="utf-8", errors="replace").splitlines():
                match = trace_re.match(line)
                if not match:
                    continue
                timestamp = float(match.group(1))
                path = match.group(2)
                if path == str(weights_path) or path.endswith(
                    f"/{self.model_id}/model.safetensors"
                ):
                    model_first = timestamp if model_first is None else min(model_first, timestamp)
                if path == str(voice_path) or path.endswith(f"/{voice_path.name}"):
                    voice_first = timestamp if voice_first is None else min(voice_first, timestamp)
                    voice_last = timestamp if voice_last is None else max(voice_last, timestamp)
        server_ready_epoch = server_running or health_epoch
        load_time_s = None
        load_reason = None
        if voice_first is not None:
            load_time_s = max(0.0, voice_first - spawn_epoch)
        elif server_ready_epoch is not None:
            load_time_s = max(0.0, server_ready_epoch - spawn_epoch)
        voice_state_time_s = None
        voice_reason = None
        if voice_first is not None and server_ready_epoch is not None:
            voice_state_time_s = max(0.0, server_ready_epoch - voice_first)
        else:
            voice_reason = "strace_unavailable" if self.strace_path is None else "not_measured"
        body_path = self.artifact_dir / f"cold__{self.model_id}__q8__r{repeat_index:02d}.wav"
        body_path, wav_sha, wav_size = save_wav_bytes(body, body_path)
        generated_audio_ms = 0
        generated_gen_ms = 0
        for _timestamp, line in stderr_snapshot:
            match = GENERATED_RE.search(line)
            if match:
                generated_audio_ms += int(match.group(1))
                generated_gen_ms += int(match.group(2))
        audio_duration_s = max(0, len(body) - WAV_HEADER_SIZE) / (24000 * 2)
        wall_rtf = gen_time_s / audio_duration_s if audio_duration_s > 0 else None
        row: dict[str, Any] = {
            "schema_version": 1,
            "experiment_id": EXPERIMENT_ID,
            "run_id": "",
            "system": f"rust-{self.model_id.replace('-', '')}-q8"
            if self.model_id == "spanish-6l"
            else "rust-castilian24l-q8",
            "base_system": "rust-spanish6l-q8"
            if self.model_id == "spanish-6l"
            else "rust-castilian24l-q8",
            "engine": "rust-pocket-tts",
            "engine_version": self.engine_version,
            "binary_sha256": self.binary_sha,
            "model": self.model_id,
            "weights_sha256": self.weights_sha,
            "config_sha256": self.config_sha,
            "quant": "q8_0",
            "phrase_id": "P01_S_CAST",
            "category": self.phrases["P01_S_CAST"]["category"],
            "subset": self.phrases["P01_S_CAST"]["subset"],
            "run_kind": "cold_uncontrolled",
            "process_kind": "resident_server",
            "scenario": "cold_start",
            "phase": "cold",
            "repeat_index": repeat_index,
            "seed": SEED,
            "rayon_num_threads": 4,
            "threads": proc_status.get("threads"),
            "concurrency": 1,
            "transport": "worker_http_cold_start",
            "text_norm_enabled": False,
            "normalizer_version": NORMALIZER_VERSION,
            "text_normalized": phrase["spoken_reference"],
            "dictionary_sha256": self.dictionary_sha,
            "load_time_s": round(load_time_s, 6) if load_time_s is not None else None,
            "load_time_reason": load_reason,
            "voice_state_time_s": (
                round(voice_state_time_s, 6) if voice_state_time_s is not None else None
            ),
            "voice_state_time_reason": voice_reason,
            "ttfa_s": round(ttfa_s, 6) if ttfa_s is not None else None,
            "ttfa_header_ms": None,
            "headers_elapsed_s": None,
            "first_chunk_before_completion": bool(ttfa_s is not None and ttfa_s < gen_time_s),
            "wav_header": wav_streaming_header_checks(body),
            "wav_header_ok": bool(wav_streaming_header_checks(body).get("ok")),
            "gen_time_s": round(gen_time_s, 6),
            "audio_duration_s": round(audio_duration_s, 6),
            "internal_audio_ms_total": generated_audio_ms or None,
            "internal_gen_ms_total": generated_gen_ms or None,
            "internal_rtf": (
                round(generated_gen_ms / generated_audio_ms, 6)
                if generated_audio_ms and generated_gen_ms
                else None
            ),
            "internal_rtfx": (
                round(generated_audio_ms / generated_gen_ms, 6)
                if generated_audio_ms and generated_gen_ms
                else None
            ),
            "internal_rtf_reason": None if generated_audio_ms else "not_reported",
            "wall_rtf": round(wall_rtf, 6) if wall_rtf is not None else None,
            "wall_rtfx": round(1.0 / wall_rtf, 6) if wall_rtf else None,
            "rtf": round(wall_rtf, 6) if wall_rtf is not None else None,
            "rtfx": round(1.0 / wall_rtf, 6) if wall_rtf else None,
            "weighted_rtf": None,
            "peak_rss_mb": proc_status.get("peak_rss_mb"),
            "rss_steady_mb": proc_status.get("rss_steady_mb"),
            "api_rss_mb": round(self_rss_mb(), 3),
            "mem_available_mb": round(mem_available_mb(), 3),
            "energy_j": None,
            "energy_reason": "no_permission",
            "status": "ok",
            "error_code": None,
            "wav_path": str(body_path.relative_to(ROOT)),
            "wav_sha256": wav_sha,
            "raw_body_sha256": sha256_bytes(body),
            "wav_size_bytes": wav_size,
            "cold_start_method": {
                "server_running_epoch": server_running,
                "health_ready_epoch": health_epoch,
                "model_first_open_epoch": model_first,
                "voice_first_open_epoch": voice_first,
                "voice_last_open_epoch": voice_last,
                "spawn_epoch": spawn_epoch,
            },
        }
        return row


def run_cli_probe(artifact_dir: Path) -> dict[str, Any]:
    artifact_dir = artifact_dir.resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    output_path = artifact_dir / "cli_probe.wav"
    env = dict(os.environ)
    env.update(
        {
            "VOXFORGE_ARTIFACTS_DIR": str(ARTIFACTS_DIR),
            "VOXFORGE_DEFAULT_MODEL": "castilian-24l",
            "VOXFORGE_DEFAULT_QUANT": "q8_0",
            "VOXFORGE_DEFAULT_VOICE": "alba",
            "VOXFORGE_WORKER_IDLE_TIMEOUT_S": "0",
            "VOXFORGE_WORKER_START_TIMEOUT_S": "60",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "HTTP_PROXY": "http://127.0.0.1:9",
            "HTTPS_PROXY": "http://127.0.0.1:9",
        }
    )
    env.pop("HF_TOKEN", None)
    started = time.perf_counter()
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; from voxforge.cli import main; raise SystemExit(main(sys.argv[1:]))",
            "synth",
            "--model",
            "castilian-24l",
            "--quant",
            "q8_0",
            "--voice",
            "alba",
            "--text",
            "Hola, prueba de línea de comandos para Voxforge.",
            "--output-path",
            str(output_path),
        ],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    elapsed = time.perf_counter() - started
    summary: dict[str, Any] = {}
    if completed.returncode == 0:
        with contextlib.suppress(json.JSONDecodeError):
            summary = json.loads(completed.stdout)
    analysis = audio_analysis(output_path) if output_path.exists() else {}
    return {
        "ok": bool(
            completed.returncode == 0
            and analysis.get("duration_s", 0) is not None
            and (analysis.get("duration_s") or 0) > 0.2
            and analysis.get("rms_nonzero")
            and analysis.get("ffprobe", {}).get("streams")
        ),
        "returncode": completed.returncode,
        "elapsed_s": round(elapsed, 4),
        "engine": summary.get("engine"),
        "model": summary.get("model"),
        "wav_path": str(output_path.relative_to(ROOT)),
        "wav_sha256": sha256_file(output_path) if output_path.exists() else None,
        "ffprobe_ok": bool(analysis.get("ffprobe", {}).get("format")),
        "duration_s": analysis.get("duration_s"),
        "mean_volume_db": analysis.get("mean_volume_db"),
        "max_volume_db": analysis.get("max_volume_db"),
        "rms_nonzero": analysis.get("rms_nonzero"),
        "stderr_tail": completed.stderr[-400:] if completed.returncode != 0 else "",
    }


def run_pcm_probe(artifact_dir: Path, phrases: dict[str, dict[str, Any]]) -> dict[str, Any]:
    artifact_dir = artifact_dir.resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    with ApiSession("castilian-24l", "q8_0") as session:
        warmup = {
            "model": "castilian-24l",
            "voice": "alba",
            "input": "Hola.",
            "response_format": "wav",
        }
        measure_http_request(session.base_url, warmup)
        text = phrases["P01_S_CAST"]["spoken_reference"]
        started = time.perf_counter()
        received = bytearray()
        first_pcm_time: float | None = None
        headers: dict[str, str] = {}
        with httpx.Client(timeout=180.0) as client:
            with client.stream(
                "POST",
                f"{session.base_url}/v1/audio/speech",
                json={
                    "model": "castilian-24l",
                    "voice": "alba",
                    "input": text,
                    "response_format": "pcm",
                },
            ) as response:
                headers = dict(response.headers)
                for raw in response.iter_raw():
                    if not raw:
                        continue
                    received.extend(raw)
                    if first_pcm_time is None and len(received) > 0:
                        first_pcm_time = time.perf_counter()
        completed = time.perf_counter()
        pcm_path = artifact_dir / "pcm_probe.pcm"
        pcm_path.write_bytes(bytes(received))
        analysis = read_pcm_duration(pcm_path)
        mean_db = analysis.get("mean_volume_db")
        max_db = analysis.get("max_volume_db")
        rms_nonzero = bool(
            mean_db is not None
            and float(mean_db) > -90.0
            and max_db is not None
            and float(max_db) > -60.0
        )
        return {
            "ok": bool(
                headers.get("content-type", "").startswith("audio/pcm")
                and first_pcm_time is not None
                and first_pcm_time - started < completed - started - 0.01
                and rms_nonzero
                and not bytes(received).startswith(b"RIFF")
            ),
            "rms_nonzero": rms_nonzero,
            "response_format": "pcm",
            "ttfa_s": round(first_pcm_time - started, 6) if first_pcm_time else None,
            "gen_time_s": round(completed - started, 6),
            "ttfa_header_ms": (
                int(headers["x-voxforge-ttfa-ms"]) if "x-voxforge-ttfa-ms" in headers else None
            ),
            "content_type": headers.get("content-type"),
            "pcm_bytes": len(received),
            "pcm_even_bytes": len(received) % 2 == 0,
            "pcm_path": str(pcm_path.relative_to(ROOT)),
            "pcm_sha256": sha256_bytes(bytes(received)),
            "ffprobe": analysis.get("ffprobe"),
            "mean_volume_db": analysis.get("mean_volume_db"),
            "max_volume_db": analysis.get("max_volume_db"),
            "starts_with_riff": bytes(received).startswith(b"RIFF"),
        }


def run_offline_probe(artifact_dir: Path) -> dict[str, Any]:
    artifact_dir = artifact_dir.resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    strace_path = shutil.which("strace")
    trace_path = artifact_dir / "offline_network.trace"
    trace_path.unlink(missing_ok=True)
    wrapper_path = artifact_dir / "worker_offline_strace.sh"
    binary = (ARTIFACTS_DIR / "bin" / "pocket-tts").resolve()
    if strace_path is not None:
        wrapper_path.write_text(
            "#!/bin/sh\n"
            "export HF_HUB_OFFLINE=1\n"
            "export TRANSFORMERS_OFFLINE=1\n"
            "export HF_HUB_DISABLE_TELEMETRY=1\n"
            "export HTTP_PROXY=http://127.0.0.1:9\n"
            "export HTTPS_PROXY=http://127.0.0.1:9\n"
            "export http_proxy=http://127.0.0.1:9\n"
            "export https_proxy=http://127.0.0.1:9\n"
            f"exec {shlex.quote(strace_path)} -f -e trace=network -o "
            f'{shlex.quote(str(trace_path))} {shlex.quote(str(binary))} "$@"\n',
            encoding="utf-8",
        )
    else:
        wrapper_path.write_text(
            "#!/bin/sh\n"
            "export HF_HUB_OFFLINE=1\n"
            "export TRANSFORMERS_OFFLINE=1\n"
            "export HF_HUB_DISABLE_TELEMETRY=1\n"
            "export HTTP_PROXY=http://127.0.0.1:9\n"
            "export HTTPS_PROXY=http://127.0.0.1:9\n"
            f'exec {shlex.quote(str(binary))} "$@"\n',
            encoding="utf-8",
        )
    wrapper_path.chmod(0o755)
    engine = make_engine("castilian-24l", "q8_0", binary_path=wrapper_path)
    wav_path = artifact_dir / "offline_probe.wav"
    started = time.perf_counter()

    async def _run() -> bytes:
        try:
            await engine.ensure_ready()
            chunks: list[bytes] = []
            request = SynthesisRequest(
                text="Prueba sin red externa ni proxy.",
                voice="alba",
                model="castilian-24l",
                quant="q8_0",
                response_format="wav",
                normalize=False,
            )
            async for chunk in engine.synthesize_stream(request):
                chunks.append(chunk.data)
            return b"".join(chunks)
        finally:
            await engine.close()

    body = asyncio.run(_run())
    elapsed = time.perf_counter() - started
    wav_path, wav_sha, _size = save_wav_bytes(body, wav_path)
    analysis = audio_analysis(wav_path)
    external: list[str] = []
    loopback_connects: list[str] = []
    all_connect_lines: list[str] = []
    if trace_path.exists():
        for line in trace_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "connect(" not in line:
                continue
            all_connect_lines.append(line)
            if "AF_UNIX" in line or "AF_NETLINK" in line:
                continue
            ipv4 = re.search(r'inet_addr\("([^"]+)"\)', line)
            ipv6 = re.search(r'inet_pton\(AF_INET6,\s*"([^"]+)"', line)
            target = ipv4.group(1) if ipv4 else (ipv6.group(1) if ipv6 else None)
            if target is None:
                external.append(line)
            elif target in {"127.0.0.1", "::1"}:
                loopback_connects.append(target)
            else:
                external.append(line)
    ok = bool(
        body[:4] == b"RIFF"
        and analysis.get("rms_nonzero")
        and (strace_path is None or (trace_path.exists() and not external))
    )
    return {
        "ok": ok,
        "strace_available": strace_path is not None,
        "fallback": None if strace_path is not None else "env_offline_invalid_proxy",
        "env": {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "HTTP_PROXY": "http://127.0.0.1:9",
            "HTTPS_PROXY": "http://127.0.0.1:9",
        },
        "python_worker_env_offline_mode": True,
        "connect_lines_total": len(all_connect_lines),
        "external_connect_attempts": external,
        "loopback_connect_targets": loopback_connects,
        "trace_path": str(trace_path.relative_to(ROOT)) if trace_path.exists() else None,
        "wav_path": str(wav_path.relative_to(ROOT)),
        "wav_sha256": wav_sha,
        "duration_s": analysis.get("duration_s"),
        "mean_volume_db": analysis.get("mean_volume_db"),
        "max_volume_db": analysis.get("max_volume_db"),
        "elapsed_s": round(elapsed, 4),
    }


def _raw_socket_post(base_url: str, payload: dict[str, Any]) -> socket.socket:
    host_port = base_url.replace("http://", "")
    host, port_text = host_port.split(":")
    body = json.dumps(payload).encode("utf-8")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    sock.settimeout(10.0)
    sock.connect((host, int(port_text)))
    request = (
        f"POST /v1/audio/speech HTTP/1.1\r\n"
        f"Host: {host}:{port_text}\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode("ascii") + body
    sock.sendall(request)
    return sock


def _recv_until_headers(sock: socket.socket, timeout_s: float = 30.0) -> bytes:
    sock.settimeout(timeout_s)
    data = bytearray()
    while b"\r\n\r\n" not in data:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data.extend(chunk)
    return bytes(data)


def _metric_value(metrics_text: str, name: str, labels: str) -> float:
    pattern = re.compile(rf"^{re.escape(name)}\{{{re.escape(labels)}\}}\s+([0-9.eE+-]+)$", re.M)
    match = pattern.search(metrics_text)
    return float(match.group(1)) if match else 0.0


def run_cancel_probe(artifact_dir: Path, phrases: dict[str, dict[str, Any]]) -> dict[str, Any]:
    artifact_dir = artifact_dir.resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    with ApiSession("castilian-24l", "q8_0") as session:
        pid_before = session.engine._proc.pid if session.engine._proc is not None else None
        long_text = " ".join([phrases["P12_LONG_FORM"]["raw_text"]] * 2)
        payload = {
            "model": "castilian-24l",
            "voice": "alba",
            "input": long_text,
            "response_format": "wav",
        }
        sock = _raw_socket_post(session.base_url, payload)
        try:
            received = _recv_until_headers(sock)
            if b" 200 " not in received.split(b"\r\n", 1)[0]:
                return {"ok": False, "reason": "request_failed"}
            sock.settimeout(30.0)
            while len(received) <= WAV_HEADER_SIZE + 4096:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                received += chunk
            closed_at = time.perf_counter()
            sock.close()
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and session.engine._active_requests > 0:
                time.sleep(0.005)
            cancel_latency_s = time.perf_counter() - closed_at
            active_cleared = session.engine._active_requests == 0
            follow_started = time.perf_counter()
            follow_up = httpx.post(
                f"{session.base_url}/v1/audio/speech",
                json={
                    "model": "castilian-24l",
                    "voice": "alba",
                    "input": "Hola, seguimos después de cancelar.",
                },
                timeout=60.0,
            )
            follow_elapsed = time.perf_counter() - follow_started
            wav_path = artifact_dir / "cancel_probe_followup.wav"
            follow_ok = False
            if follow_up.status_code == 200:
                wav_path, _sha, _size = save_wav_bytes(follow_up.content, wav_path)
                analysis = audio_analysis(wav_path)
                follow_ok = bool(analysis.get("rms_nonzero"))
            pid_same = (
                session.engine._proc is not None
                and session.engine._proc.pid == pid_before
                and session.engine._proc.returncode is None
            )
            return {
                "ok": bool(active_cleared and cancel_latency_s <= 0.5 and follow_ok and pid_same),
                "cancel_latency_s": round(cancel_latency_s, 6),
                "active_requests_cleared": active_cleared,
                "follow_up_status": follow_up.status_code,
                "follow_up_elapsed_s": round(follow_elapsed, 6),
                "follow_up_ok": follow_ok,
                "worker_pid_unchanged": pid_same,
                "bytes_before_disconnect": len(received),
                "wav_path": str(wav_path.relative_to(ROOT)) if wav_path.exists() else None,
            }
        finally:
            with contextlib.suppress(Exception):
                sock.close()


def run_slow_reader_probe(
    artifact_dir: Path,
    phrases: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    artifact_dir = artifact_dir.resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    with ApiSession("castilian-24l", "q8_0", drain_timeout_s=0.5) as session:
        warmup = httpx.post(
            f"{session.base_url}/v1/audio/speech",
            json={
                "model": "castilian-24l",
                "voice": "alba",
                "input": "Hola, calentando el motor.",
            },
            timeout=60.0,
        )
        if warmup.status_code != 200:
            return {"ok": False, "reason": "warmup_failed"}
        pid_before = session.engine._proc.pid if session.engine._proc is not None else None
        duration_text = phrases["P12_LONG_FORM"]["raw_text"]
        repetitions = max(1, 3800 // (len(duration_text) + 1))
        long_text = " ".join([duration_text] * repetitions)
        payload = {
            "model": "castilian-24l",
            "voice": "alba",
            "input": long_text,
            "response_format": "wav",
        }
        metrics_before = httpx.get(f"{session.base_url}/metrics", timeout=5.0).text
        timeouts_before = _metric_value(
            metrics_before,
            "voxforge_engine_errors_total",
            'code="engine_timeout"',
        )
        started = time.perf_counter()
        sock = _raw_socket_post(session.base_url, payload)
        try:
            received = _recv_until_headers(sock)
            if b" 200 " not in received.split(b"\r\n", 1)[0]:
                return {"ok": False, "reason": "request_failed"}
            deadline = time.monotonic() + 60.0
            timeouts_after = timeouts_before
            timeout_observed = False
            while time.monotonic() < deadline:
                metrics_text = httpx.get(f"{session.base_url}/metrics", timeout=5.0).text
                timeouts_after = _metric_value(
                    metrics_text,
                    "voxforge_engine_errors_total",
                    'code="engine_timeout"',
                )
                if timeouts_after > timeouts_before:
                    timeout_observed = True
                    break
                time.sleep(0.2)
            timeout_elapsed = time.perf_counter() - started
            follow_started = time.perf_counter()
            follow_up = httpx.post(
                f"{session.base_url}/v1/audio/speech",
                json={
                    "model": "castilian-24l",
                    "voice": "alba",
                    "input": "Hola, la siguiente petición funciona sin bloqueo.",
                },
                timeout=60.0,
            )
            follow_elapsed = time.perf_counter() - follow_started
            wav_path = artifact_dir / "slow_reader_followup.wav"
            follow_ok = False
            if follow_up.status_code == 200:
                wav_path, _sha, _size = save_wav_bytes(follow_up.content, wav_path)
                follow_ok = bool(audio_analysis(wav_path).get("rms_nonzero"))
            pid_same = (
                session.engine._proc is not None
                and session.engine._proc.pid == pid_before
                and session.engine._proc.returncode is None
            )
            return {
                "ok": bool(timeout_observed and timeout_elapsed <= 60.0 and follow_ok and pid_same),
                "drain_timeout_s": 0.5,
                "timeout_observed": timeout_observed,
                "timeout_latency_s": round(timeout_elapsed, 4),
                "engine_timeout_metric_delta": timeouts_after - timeouts_before,
                "follow_up_status": follow_up.status_code,
                "follow_up_elapsed_s": round(follow_elapsed, 6),
                "follow_up_ok": follow_ok,
                "worker_pid_unchanged": pid_same,
                "wav_path": str(wav_path.relative_to(ROOT)) if wav_path.exists() else None,
            }
        finally:
            with contextlib.suppress(Exception):
                sock.close()


def validate_wav_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = 0
    failures: list[dict[str, Any]] = []
    mean_volumes: list[float] = []
    max_volumes: list[float] = []
    durations: list[float] = []
    for row in rows:
        wav_path = row.get("wav_path")
        if not wav_path:
            continue
        path = ROOT / wav_path
        total += 1
        analysis = audio_analysis(path)
        probe = analysis.get("ffprobe", {})
        stream = (probe.get("streams") or [{}])[0]
        duration_s = analysis.get("duration_s")
        ok = bool(
            probe.get("format")
            and stream.get("codec_name") == "pcm_s16le"
            and int(stream.get("sample_rate", 0)) == 24000
            and int(stream.get("channels", 0)) == 1
            and duration_s is not None
            and duration_s > 0.2
            and analysis.get("rms_nonzero")
        )
        row["audio_validation_ok"] = ok
        row["audio_duration_ffprobe_s"] = duration_s
        row["mean_volume_db"] = analysis.get("mean_volume_db")
        row["max_volume_db"] = analysis.get("max_volume_db")
        if not ok:
            failures.append({"wav_path": wav_path, "row": row.get("system")})
        if analysis.get("mean_volume_db") is not None:
            mean_volumes.append(float(analysis["mean_volume_db"]))
        if analysis.get("max_volume_db") is not None:
            max_volumes.append(float(analysis["max_volume_db"]))
        if duration_s is not None:
            durations.append(float(duration_s))
    return {
        "total_wavs": total,
        "all_valid": not failures,
        "failures": failures,
        "all_24khz_mono_s16le": not failures,
        "all_rms_nonzero": not failures,
        "mean_volume_db_min": min(mean_volumes) if mean_volumes else None,
        "mean_volume_db_max": max(mean_volumes) if mean_volumes else None,
        "max_volume_db_max": max(max_volumes) if max_volumes else None,
        "duration_s_max": max(durations) if durations else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the reproducible M1-E01 benchmark.")
    parser.add_argument("--run-id", default=None)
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
    if not ARTIFACTS_DIR.exists() or not (ARTIFACTS_DIR / "bin" / "pocket-tts").exists():
        raise SystemExit("artifacts are not installed under .voxforge/artifacts")
    run_id = args.run_id or new_run_id()
    run_dir = args.output_root.resolve() / run_id
    artifact_dir = args.artifacts_root.resolve() / run_id
    if run_dir.exists():
        raise SystemExit(f"run directory already exists: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    started_at = utc_now_iso()
    started_wall = time.perf_counter()

    phrases_list = json.loads(PHRASES_PATH.read_text(encoding="utf-8"))
    phrases = {item["id"]: item for item in phrases_list}
    dictionary = load_dictionary(CUSTOM_DICTIONARY_PATH)
    dictionary_sha = sha256_file(CUSTOM_DICTIONARY_PATH)
    reference_mismatches: list[str] = []
    for phrase in phrases_list:
        normalized = normalize_spanish(phrase["raw_text"], dictionary=dictionary)
        if normalized.normalized_text != phrase["spoken_reference"]:
            reference_mismatches.append(phrase["id"])
    if reference_mismatches:
        raise SystemExit(
            "spoken_reference does not match normalizer output for: "
            + ", ".join(reference_mismatches)
        )
    if len(phrases_list) != 12:
        raise SystemExit(f"expected 12 phrases, got {len(phrases_list)}")

    fingerprint = build_fingerprint(run_id)
    write_json(run_dir / "fingerprint.json", fingerprint)
    binary_sha = fingerprint["engine"]["binary_sha256"]
    engine_version = fingerprint["engine"]["version"]
    dictionary_sha = dictionary_sha
    energy = energy_fields(rapl_readable=rapl_available())

    configs: list[dict[str, Any]] = [
        {
            "system": "rust-castilian24l-q8",
            "base_system": "rust-castilian24l-q8",
            "model": "castilian-24l",
            "quant": "q8_0",
            "voice": "alba",
            "rayon_num_threads": 4,
            "phrases": [item["id"] for item in phrases_list],
            "normalize": True,
            "transport": "http_api",
            "engine_version": engine_version,
        },
        {
            "system": "rust-castilian24l-q8-raw",
            "base_system": "rust-castilian24l-q8",
            "model": "castilian-24l",
            "quant": "q8_0",
            "voice": "alba",
            "rayon_num_threads": 4,
            "phrases": AB_PHRASES,
            "normalize": False,
            "transport": "synthesis_service",
            "engine_version": engine_version,
        },
        {
            "system": "rust-castilian24l-fp32",
            "base_system": "rust-castilian24l-fp32",
            "model": "castilian-24l",
            "quant": "fp32",
            "voice": "alba",
            "rayon_num_threads": 4,
            "phrases": CORE_PHRASES,
            "normalize": True,
            "transport": "http_api",
            "engine_version": engine_version,
        },
        {
            "system": "rust-spanish6l-q8",
            "base_system": "rust-spanish6l-q8",
            "model": "spanish-6l",
            "quant": "q8_0",
            "voice": "lola",
            "rayon_num_threads": 4,
            "phrases": CORE_PHRASES,
            "normalize": True,
            "transport": "http_api",
            "engine_version": engine_version,
        },
    ]
    for threads in (1, 2, 4):
        configs.append(
            {
                "system": f"rust-castilian24l-q8-t{threads}",
                "base_system": "rust-castilian24l-q8",
                "model": "castilian-24l",
                "quant": "q8_0",
                "voice": "alba",
                "rayon_num_threads": threads,
                "phrases": THREAD_PHRASES,
                "normalize": True,
                "transport": "http_api",
                "thread_sweep": True,
                "engine_version": engine_version,
            }
        )

    results: list[dict[str, Any]] = []
    warmups: list[dict[str, Any]] = []

    def _check_memory() -> None:
        available = mem_available_mb()
        if available < 1024.0:
            raise RuntimeError(f"MemAvailable below 1 GiB floor: {available:.1f} MB")

    for cfg in configs:
        _check_memory()
        print(f"[bench] config {cfg['system']} ...", flush=True)
        model_id = cfg["model"]
        quant = cfg["quant"]
        voice = cfg["voice"]
        weights_sha = sha256_file(ARTIFACTS_DIR / model_id / "model.safetensors")
        config_sha = engine_config_sha256(model_id)
        phrase_ids = list(cfg["phrases"])
        warmup_phrase_id = "P01_S_CAST" if "P01_S_CAST" in phrase_ids else phrase_ids[0]
        warmup_phrase = phrases[warmup_phrase_id]
        if cfg["normalize"]:
            session_cm = ApiSession(
                model_id,
                quant,
                cfg["rayon_num_threads"],
                drain_timeout_s=10.0,
            )
        else:
            session_cm = ServiceSession(model_id, quant, cfg["rayon_num_threads"])
        with session_cm as session:
            startup_time = session.startup_time_s
            for warmup_index in range(1, WARMUP_COUNT + 1):
                _check_memory()
                phrase = warmup_phrase
                if cfg["normalize"]:
                    payload = {
                        "model": model_id,
                        "voice": voice,
                        "input": phrase["raw_text"],
                        "response_format": "wav",
                    }
                    measure = measure_http_request(session.base_url, payload)
                    metrics = session.engine.last_metrics().to_dict()
                    text_normalized = normalize_spanish(
                        phrase["raw_text"], dictionary=dictionary
                    ).normalized_text
                else:
                    text_normalized = phrase["raw_text"]
                    raw_measure = session.synth_raw(phrase["raw_text"], voice)
                    if "error_code" in raw_measure:
                        measure = {
                            "ok": False,
                            "error_code": raw_measure["error_code"],
                            "gen_time_s": None,
                        }
                        metrics = {}
                    else:
                        measure = {
                            "ok": True,
                            "body": raw_measure["body"],
                            "ttfa_s": raw_measure["ttfa_s"],
                            "gen_time_s": raw_measure["gen_time_s"],
                            "headers": {},
                            "ttfa_header_ms": None,
                            "headers_elapsed_s": None,
                        }
                        metrics = raw_measure["metrics"]
                wav_path = None
                wav_sha = None
                raw_sha = None
                wav_size = None
                if measure.get("ok") and measure.get("body") is not None:
                    raw_body = measure["body"]
                    raw_sha = sha256_bytes(raw_body)
                    destination = (
                        artifact_dir
                        / "warmup"
                        / f"{cfg['system']}__{phrase['id']}__w{warmup_index:02d}.wav"
                    )
                    wav_path, wav_sha, wav_size = save_wav_bytes(raw_body, destination)
                row = build_result_row(
                    run_id=run_id,
                    system=cfg["system"],
                    base_system=cfg["base_system"],
                    cfg=cfg,
                    phrase=phrase,
                    repeat_index=warmup_index,
                    phase="warmup",
                    run_kind="warm",
                    scenario="warmup",
                    transport=cfg["transport"],
                    text_norm_enabled=cfg["normalize"],
                    text_normalized=text_normalized,
                    measure=measure,
                    engine_metrics=metrics,
                    load_time_s=startup_time,
                    load_time_reason=None,
                    voice_state_time_s=None,
                    voice_state_time_reason="not_separated_in_serve",
                    wav_path=wav_path,
                    wav_sha256=wav_sha,
                    raw_body_sha256=raw_sha,
                    wav_size_bytes=wav_size,
                    binary_sha256=binary_sha,
                    weights_sha256=weights_sha,
                    config_sha256=config_sha,
                    dictionary_sha256=dictionary_sha,
                    energy=energy,
                )
                warmups.append(row)

            for phrase_id in phrase_ids:
                phrase = phrases[phrase_id]
                for repetition in range(1, REPETITIONS + 1):
                    _check_memory()
                    if cfg["normalize"]:
                        payload = {
                            "model": model_id,
                            "voice": voice,
                            "input": phrase["raw_text"],
                            "response_format": "wav",
                        }
                        measure = measure_http_request(session.base_url, payload)
                        metrics = session.engine.last_metrics().to_dict()
                        text_normalized = normalize_spanish(
                            phrase["raw_text"], dictionary=dictionary
                        ).normalized_text
                    else:
                        text_normalized = phrase["raw_text"]
                        raw_measure = session.synth_raw(phrase["raw_text"], voice)
                        if "error_code" in raw_measure:
                            measure = {
                                "ok": False,
                                "error_code": raw_measure["error_code"],
                                "gen_time_s": None,
                            }
                            metrics = {}
                        else:
                            measure = {
                                "ok": True,
                                "body": raw_measure["body"],
                                "ttfa_s": raw_measure["ttfa_s"],
                                "gen_time_s": raw_measure["gen_time_s"],
                                "headers": {},
                                "ttfa_header_ms": None,
                                "headers_elapsed_s": None,
                            }
                            metrics = raw_measure["metrics"]
                    wav_path = None
                    wav_sha = None
                    raw_sha = None
                    wav_size = None
                    if measure.get("ok") and measure.get("body") is not None:
                        raw_body = measure["body"]
                        raw_sha = sha256_bytes(raw_body)
                        destination = (
                            artifact_dir
                            / cfg["system"]
                            / f"{cfg['system']}__{phrase['id']}__r{repetition:02d}.wav"
                        )
                        wav_path, wav_sha, wav_size = save_wav_bytes(raw_body, destination)
                    row = build_result_row(
                        run_id=run_id,
                        system=cfg["system"],
                        base_system=cfg["base_system"],
                        cfg=cfg,
                        phrase=phrase,
                        repeat_index=repetition,
                        phase="measured",
                        run_kind="warm",
                        scenario="benchmark",
                        transport=cfg["transport"],
                        text_norm_enabled=cfg["normalize"],
                        text_normalized=text_normalized,
                        measure=measure,
                        engine_metrics=metrics,
                        load_time_s=startup_time,
                        load_time_reason=None,
                        voice_state_time_s=None,
                        voice_state_time_reason="not_separated_in_serve",
                        wav_path=wav_path,
                        wav_sha256=wav_sha,
                        raw_body_sha256=raw_sha,
                        wav_size_bytes=wav_size,
                        binary_sha256=binary_sha,
                        weights_sha256=weights_sha,
                        config_sha256=config_sha,
                        dictionary_sha256=dictionary_sha,
                        energy=energy,
                    )
                    results.append(row)
                rep_count = len(
                    [
                        r
                        for r in results
                        if r["system"] == cfg["system"] and r["phrase_id"] == phrase_id
                    ]
                )
                print(
                    f"[bench] {cfg['system']} {phrase_id}: {rep_count} reps",
                    flush=True,
                )
        time.sleep(0.2)

    # Cold start: 3 fresh worker processes per model/quant configuration.
    print("[bench] cold-start measurements ...", flush=True)
    for model_id in ("castilian-24l", "spanish-6l"):
        weights_sha = sha256_file(ARTIFACTS_DIR / model_id / "model.safetensors")
        config_sha = engine_config_sha256(model_id)
        driver = ColdStartDriver(
            model_id,
            artifact_dir / "cold",
            phrases,
            binary_sha,
            weights_sha,
            config_sha,
            dictionary_sha,
            engine_version=engine_version,
        )
        for repeat_index in range(1, 4):
            _check_memory()
            row = driver.run(repeat_index)
            row["run_id"] = run_id
            results.append(row)
            print(
                f"[bench] cold {model_id} r{repeat_index}: "
                f"load={row['load_time_s']} voice={row['voice_state_time_s']} "
                f"ttfa={row['ttfa_s']} wall_rtf={row['wall_rtf']}",
                flush=True,
            )

    # Auxiliary Python FP32 reference (Q-003).
    print("[bench] auxiliary Python FP32 reference ...", flush=True)
    python_ref_rows: list[dict[str, Any]] = []
    if READ_ONLY_PYTHON.exists():
        inputs_path = artifact_dir / "python_ref_inputs.json"
        write_json(
            inputs_path,
            [
                {
                    "id": item["id"],
                    "raw_text": item["raw_text"],
                    "spoken_reference": item["spoken_reference"],
                }
                for item in phrases_list
            ],
        )
        config_path, voice_path, weights_path, _manifest = engine_artifact_paths("castilian-24l")
        for phrase_id in PYTHON_REF_PHRASES:
            _check_memory()
            result_path = artifact_dir / f"python_ref_{phrase_id}.json"
            env = dict(os.environ)
            env.update(
                {
                    "HF_HUB_OFFLINE": "1",
                    "TRANSFORMERS_OFFLINE": "1",
                    "HF_HUB_DISABLE_TELEMETRY": "1",
                    "HTTP_PROXY": "http://127.0.0.1:9",
                    "HTTPS_PROXY": "http://127.0.0.1:9",
                    "http_proxy": "http://127.0.0.1:9",
                    "https_proxy": "http://127.0.0.1:9",
                }
            )
            env.pop("HF_TOKEN", None)
            completed = subprocess.run(
                [
                    str(READ_ONLY_PYTHON),
                    str(Path(__file__).with_name("python_ref_m1.py")),
                    "--config",
                    str(config_path),
                    "--voice-state",
                    str(voice_path),
                    "--phrase-id",
                    phrase_id,
                    "--inputs-json",
                    str(inputs_path),
                    "--out-dir",
                    str(artifact_dir),
                    "--result-json",
                    str(result_path),
                    "--repetitions",
                    str(PYTHON_REF_REPETITIONS),
                ],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=900,
            )
            if completed.returncode != 0:
                print(
                    f"[bench] python ref {phrase_id} failed: {completed.stderr[-500:]}",
                    flush=True,
                )
                continue
            payload = json.loads(result_path.read_text(encoding="utf-8"))
            phrase = phrases[phrase_id]
            cfg_ref = {
                "model": "castilian-24l",
                "quant": "fp32",
                "engine": "python-pocket-tts-ref",
                "process_kind": "cli_per_job",
                "reference_only": True,
                "engine_version": payload.get("engine_version")
                or fingerprint["runtime"]["python_reference"].get("pocket_tts"),
                "rayon_num_threads": 1,
            }
            for item in payload["rows"]:
                wav_path = Path(item["wav_path"])
                row = build_result_row(
                    run_id=run_id,
                    system="python-castilian24l-fp32-aux",
                    base_system="python-castilian24l-fp32-aux",
                    cfg=cfg_ref,
                    phrase=phrase,
                    repeat_index=int(item["repeat_index"]),
                    phase="measured",
                    run_kind="cold_uncontrolled",
                    scenario="benchmark",
                    transport="python_reference_in_process",
                    text_norm_enabled=True,
                    text_normalized=phrase["spoken_reference"],
                    measure={
                        "ok": True,
                        "body": b"",
                        "ttfa_s": item.get("ttfa_s"),
                        "gen_time_s": item.get("gen_time_s"),
                        "ttfa_header_ms": None,
                        "headers_elapsed_s": None,
                    },
                    engine_metrics={
                        "internal_audio_ms_total": None,
                        "internal_gen_ms_total": None,
                        "internal_rtf": None,
                        "internal_rtfx": None,
                        "internal_rtf_reason": "not_supported",
                        "threads": item.get("threads"),
                        "rss_peak_mb": item.get("peak_rss_mb"),
                        "rss_steady_mb": item.get("rss_steady_mb"),
                    },
                    load_time_s=item.get("load_time_s"),
                    load_time_reason=None,
                    voice_state_time_s=item.get("voice_state_time_s"),
                    voice_state_time_reason=None,
                    wav_path=wav_path,
                    wav_sha256=item.get("wav_sha256"),
                    raw_body_sha256=item.get("wav_sha256"),
                    wav_size_bytes=item.get("wav_size_bytes"),
                    binary_sha256=binary_sha,
                    weights_sha256=weights_sha,
                    config_sha256=config_sha,
                    dictionary_sha256=dictionary_sha,
                    energy=energy,
                )
                row["engine_version"] = str(cfg_ref["engine_version"])
                row["torch_num_threads"] = item.get("torch_num_threads")
                row["torch_version"] = item.get("torch_version")
                row["wav_path"] = str(wav_path.relative_to(ROOT))
                row["audio_duration_s"] = round(float(item["audio_duration_s"]), 6)
                wall_rtf = (
                    float(item["gen_time_s"]) / float(item["audio_duration_s"])
                    if item["audio_duration_s"]
                    else None
                )
                row["wall_rtf"] = round(wall_rtf, 6) if wall_rtf else None
                row["wall_rtfx"] = round(1.0 / wall_rtf, 6) if wall_rtf else None
                row["rtf"] = row["wall_rtf"]
                row["rtfx"] = row["wall_rtfx"]
                row["wav_header_ok"] = True
                row["first_chunk_before_completion"] = bool(
                    item.get("ttfa_s") is not None
                    and item.get("ttfa_s") < item.get("gen_time_s", 0) - 0.01
                )
                results.append(row)
                python_ref_rows.append(row)
        # remove the dummy zero-byte body derived fields for Python ref rows
        for row in python_ref_rows:
            row.pop("wav_header", None)
        print(f"[bench] python ref rows: {len(python_ref_rows)}", flush=True)

    # Verification probes (real runtime behaviour, recorded in JSON evidence).
    print("[bench] verification probes ...", flush=True)
    verification_dir = artifact_dir / "verification"
    verification: dict[str, Any] = {}
    verification["imports"] = check_no_forbidden_imports()
    verification["repo_hygiene"] = check_repo_hygiene()
    verification["artifact_integrity"] = fingerprint["artifacts_verification"]
    verification["voice_manifest_integrity"] = {
        "model_weights_match": fingerprint["voice"]["model_weights_match"],
        "config_match": fingerprint["voice"]["config_match"],
        "source_audio_match": fingerprint["voice"]["source_audio_match"],
        "voice_state_manifest_match": fingerprint["voice"]["voice_state_manifest_match"],
        "voice_state_exported_specifically_for_castilian": (
            fingerprint["artifacts_verification"]["voice_state_exported_specifically_for_castilian"]
        ),
    }
    verification["cli"] = run_cli_probe(verification_dir)
    verification["pcm_streaming"] = run_pcm_probe(verification_dir, phrases)
    verification["cancel"] = run_cancel_probe(verification_dir, phrases)
    verification["slow_reader"] = run_slow_reader_probe(verification_dir, phrases)
    verification["offline"] = run_offline_probe(verification_dir)
    http_rows = [
        row
        for row in results
        if row.get("transport") == "http_api"
        and row.get("run_kind") == "warm"
        and row.get("status") == "ok"
    ]
    header_deltas = [
        abs(float(row["ttfa_header_ms"]) / 1000.0 - float(row["ttfa_s"]))
        for row in http_rows
        if row.get("ttfa_header_ms") is not None and row.get("ttfa_s") is not None
    ]
    verification["streaming_api"] = {
        "ok": bool(
            http_rows
            and all(row.get("first_chunk_before_completion") for row in http_rows)
            and all(row.get("wav_header_ok") for row in http_rows)
            and all(row.get("ttfa_header_ms") is not None for row in http_rows)
        ),
        "samples": len(http_rows),
        "all_first_chunk_before_completion": all(
            bool(row.get("first_chunk_before_completion")) for row in http_rows
        ),
        "all_wav_streaming_headers_coherent": all(
            bool(row.get("wav_header_ok")) for row in http_rows
        ),
        "all_ttfa_headers_present": all(row.get("ttfa_header_ms") is not None for row in http_rows),
        "max_abs_ttfa_header_delta_s": round(max(header_deltas), 6) if header_deltas else None,
        "median_abs_ttfa_header_delta_s": (
            round(sorted(header_deltas)[len(header_deltas) // 2], 6) if header_deltas else None
        ),
    }

    # Validate all saved WAVs via ffprobe/ffmpeg volumedetect.
    print("[bench] validating saved WAV files ...", flush=True)
    wav_validation_rows = [row for row in results if row.get("scenario") != "warmup"]
    wav_validation_rows.extend(warmups)
    verification["wav_validation"] = validate_wav_rows(wav_validation_rows)
    orphan_processes = _wait_no_pocket_processes(5.0)
    verification["orphan_processes_after_run"] = orphan_processes
    verification["orphans"] = {"ok": not orphan_processes, "pids": orphan_processes}

    if not verification["wav_validation"]["all_valid"]:
        raise SystemExit("WAV validation failed for one or more generated files")

    summary = {
        "schema_version": 1,
        "experiment_id": EXPERIMENT_ID,
        "run_id": run_id,
        "created_at": utc_now_iso(),
        "started_at": started_at,
        "elapsed_s": round(time.perf_counter() - started_wall, 3),
        "protocol": {
            "warmups": WARMUP_COUNT,
            "repetitions": REPETITIONS,
            "seed": SEED,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
            "warmup_rows_file": "warmups.jsonl",
            "measured_rows_file": "results.jsonl",
            "warmups_excluded_from_statistics": True,
            "energy": energy,
        },
        "systems": _records_by_system(results),
        "cold_start": _cold_summary(results),
        "auxiliary_reference": {
            "python_fp32": {
                "label": "experimental_auxiliary_reference_Q-003",
                "n": len(python_ref_rows),
                "rows": python_ref_rows,
                "note": (
                    "Python pocket-tts 4.0.1 FP32 in the read-only M0 venv; not a runtime "
                    "candidate for M1; included only as an auxiliary reference."
                ),
            }
        },
        "verification": verification,
        "counts": {
            "measured_rows": len(results),
            "warmup_rows": len(warmups),
            "http_api_rows": len(http_rows),
            "cold_start_rows": len([r for r in results if r.get("scenario") == "cold_start"]),
            "python_ref_rows": len(python_ref_rows),
            "errors": len([r for r in results if r.get("status") != "ok"]),
        },
        "normalizer": {
            "version": NORMALIZER_VERSION,
            "phrases_path": str(PHRASES_PATH.relative_to(ROOT)),
            "phrases_sha256": fingerprint["tools"]["phrases_m1_sha256"],
            "custom_dictionary_path": str(CUSTOM_DICTIONARY_PATH.relative_to(ROOT)),
            "custom_dictionary_sha256": dictionary_sha,
            "spoken_reference_matches_normalizer": 12,
            "phrases_count": len(phrases_list),
        },
    }
    fingerprint["host"]["loadavg_end"] = list(os.getloadavg())
    fingerprint["completed_at"] = utc_now_iso()
    write_json(run_dir / "fingerprint.json", fingerprint)
    write_json(run_dir / "summary.json", summary)
    for filename, rows in (("results.jsonl", results), ("warmups.jsonl", warmups)):
        lines = []
        for row in rows:
            sanitized = redact_uuids_in_obj(row)
            lines.append(json.dumps(sanitized, ensure_ascii=False))
        (run_dir / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "run_id": run_id,
                "run_dir": str(run_dir),
                "artifact_dir": str(artifact_dir),
                "measured_rows": len(results),
                "warmup_rows": len(warmups),
                "elapsed_s": summary["elapsed_s"],
            },
            indent=2,
        ),
        flush=True,
    )
    return 0


def _wait_no_pocket_processes(timeout_s: float) -> list[int]:
    binary = str((ARTIFACTS_DIR / "bin" / "pocket-tts").resolve())
    deadline = time.monotonic() + timeout_s
    remaining: list[int] = []
    while True:
        remaining = _find_processes_containing(binary)
        if not remaining or time.monotonic() >= deadline:
            return remaining
        time.sleep(0.05)


def _child_pids(pid: int) -> list[int]:
    try:
        raw = Path(f"/proc/{pid}/task/{pid}/children").read_text(encoding="utf-8").strip()
    except OSError:
        return []
    children: list[int] = []
    for token in raw.split():
        if token.isdigit():
            children.append(int(token))
    return children


def _find_processes_containing(needle: str) -> list[int]:
    found: list[int] = []
    own = os.getpid()
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == own:
            continue
        try:
            raw = Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            continue
        if needle.encode("utf-8") in raw:
            found.append(pid)
    return found


if __name__ == "__main__":
    raise SystemExit(main())
