"""Real integration tests for the Rust Pocket TTS worker and Voxforge service.

These tests require the locally installed artifacts under ``.voxforge/artifacts``
and the system ``ffprobe``/``ffmpeg`` binaries. They are marked ``integration``
and are excluded from the default test run.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import shlex
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn

from voxforge.api.app import create_app
from voxforge.config import Settings
from voxforge.engines.base import SynthesisRequest
from voxforge.engines.registry import EngineRegistry
from voxforge.engines.rust_pocket import RustPocketEngine
from voxforge.text_norm import load_dictionary
from voxforge.voices.catalog import MODEL_SPECS, VoiceCatalog

pytestmark = [pytest.mark.integration, pytest.mark.slow]

REPO_ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = REPO_ROOT / ".voxforge" / "artifacts"
BINARY = ARTIFACTS / "bin" / "pocket-tts"
INTEGRATION_DIR = REPO_ROOT / "artifacts" / "m1" / "integration"
CUSTOM_DICTIONARY = REPO_ROOT / "tools" / "bench" / "m1_custom_dictionary.json"
WAV_HEADER_SIZE = 44
WAV_HEADER_PLACEHOLDER_FF = 0xFFFFFFFF


def _assert_streaming_wav_header(body: bytes) -> None:
    assert len(body) > WAV_HEADER_SIZE
    assert body[:4] == b"RIFF"
    assert body[8:12] == b"WAVE"
    assert body[12:16] == b"fmt "
    fmt_audio_format, channels, rate, byte_rate, block_align, bits = struct.unpack(
        "<HHIIHH", body[20:36]
    )
    assert (fmt_audio_format, channels, rate, byte_rate, block_align, bits) == (
        1,
        1,
        24000,
        48000,
        2,
        16,
    )
    assert body[36:40] == b"data"
    riff_size = struct.unpack("<I", body[4:8])[0]
    data_size = struct.unpack("<I", body[40:44])[0]
    actual_data_size = len(body) - WAV_HEADER_SIZE
    if data_size == WAV_HEADER_PLACEHOLDER_FF:
        assert riff_size == WAV_HEADER_PLACEHOLDER_FF
    else:
        # The real Rust worker writes a large constant placeholder (2,000,000,000 B)
        # in its non-seekable streaming header rather than 0xFFFFFFFF.
        assert data_size > actual_data_size
        assert riff_size == data_size + 36


def _require_artifacts() -> None:
    missing = [
        path
        for path in (
            BINARY,
            ARTIFACTS / "castilian-24l.local.yaml",
            ARTIFACTS / "castilian-24l" / "model.safetensors",
            ARTIFACTS / "voices" / "alba_castilian24l.safetensors",
            ARTIFACTS / "spanish-6l.local.yaml",
            ARTIFACTS / "spanish-6l" / "model.safetensors",
            ARTIFACTS / "spanish-6l" / "lola.safetensors",
        )
        if not path.exists()
    ]
    if missing:
        pytest.skip("real artifacts are not installed: " + ", ".join(str(p) for p in missing))
    for tool in ("ffprobe", "ffmpeg"):
        if shutil.which(tool) is None:
            pytest.skip(f"{tool} is not available")


def _mem_available_mb() -> float:
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        if line.startswith("MemAvailable:"):
            parts = line.split()
            return int(parts[1]) / 1024.0
    return 0.0


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _patch_wav_header(data: bytes) -> bytes:
    if len(data) < WAV_HEADER_SIZE or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return data
    patched = bytearray(data)
    struct.pack_into("<I", patched, 4, len(patched) - 8)
    if patched[36:40] == b"data":
        struct.pack_into("<I", patched, 40, len(patched) - WAV_HEADER_SIZE)
    return bytes(patched)


def _make_engine(
    model_id: str,
    quant: str = "q8_0",
    *,
    rayon_num_threads: int = 4,
    binary_path: Path | None = None,
    stream_drain_timeout_s: float = 10.0,
    voice_manifest_path: Path | None = None,
    idle_timeout_s: float = 0.0,
) -> RustPocketEngine:
    spec = MODEL_SPECS[model_id]
    if model_id == "castilian-24l":
        voice_path = ARTIFACTS / "voices" / "alba_castilian24l.safetensors"
        manifest = voice_manifest_path
        if manifest is None:
            manifest = ARTIFACTS / "voice_manifest.json"
    else:
        voice_path = ARTIFACTS / "spanish-6l" / "lola.safetensors"
        manifest = voice_manifest_path
    return RustPocketEngine(
        binary_path=binary_path or BINARY,
        config_path=ARTIFACTS / spec.config_filename,
        default_voice_path=voice_path,
        model_id=model_id,
        quant=quant,
        voice_id=spec.default_voice_id,
        model_weights_sha256=spec.model_weights_sha256,
        voice_manifest_path=manifest,
        rayon_num_threads=rayon_num_threads,
        seed=1234,
        idle_timeout_s=idle_timeout_s,
        start_timeout_s=60.0,
        stream_drain_timeout_s=stream_drain_timeout_s,
        offline_mode=True,
        models=(spec.model_id, *spec.aliases),
    )


def _make_app(
    engine: RustPocketEngine,
    model_id: str,
    *,
    drain_timeout_s: float = 10.0,
) -> Any:
    spec = MODEL_SPECS[model_id]
    catalog = VoiceCatalog(artifacts_dir=ARTIFACTS, enable_cloning=False)
    registry = EngineRegistry()
    registry.register(engine, models=(spec.model_id, *spec.aliases))
    registry.set_default_model(spec.model_id)
    settings = Settings(
        artifacts_dir=ARTIFACTS,
        default_model=spec.model_id,
        default_voice=spec.default_voice_id,
        default_quant=engine.quant,
        worker_idle_timeout_s=0.0,
        worker_start_timeout_s=60.0,
        stream_drain_timeout_s=drain_timeout_s,
        offline_mode=True,
        max_input_chars=4000,
    )
    dictionary = load_dictionary(CUSTOM_DICTIONARY)
    return create_app(settings, registry=registry, catalog=catalog, dictionary=dictionary)


@contextlib.contextmanager
def _run_app(app: Any) -> Iterator[str]:
    port = _free_port()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            response = httpx.get(f"{base_url}/health", timeout=0.2)
            if response.status_code == 200:
                break
        except httpx.HTTPError:
            pass
        time.sleep(0.02)
    else:
        server.should_exit = True
        thread.join(timeout=5.0)
        raise RuntimeError("uvicorn test server did not start")
    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=10.0)


def _wait_ready(base_url: str, timeout_s: float = 60.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last_text = ""
    while time.monotonic() < deadline:
        response = httpx.get(f"{base_url}/ready", timeout=5.0)
        last_text = response.text
        if response.status_code == 200:
            return dict(response.json())
        time.sleep(0.1)
    raise AssertionError(f"/ready did not become ready: {last_text}")


def _ffprobe_json(path: Path, extra: list[str] | None = None) -> dict[str, Any]:
    command = ["ffprobe", "-v", "error"]
    if extra:
        command.extend(extra)
    command.extend(
        [
            "-show_entries",
            "format=duration,size,format_name:stream=codec_name,sample_rate,channels,"
            "bits_per_sample,sample_fmt",
            "-of",
            "json",
            str(path),
        ]
    )
    completed = subprocess.run(command, capture_output=True, text=True, check=False, timeout=30)
    assert completed.returncode == 0, completed.stderr
    return dict(json.loads(completed.stdout))


def _volumedetect(path: Path, extra: list[str] | None = None) -> tuple[float, float]:
    command = ["ffmpeg", "-hide_banner", "-nostats"]
    if extra:
        command.extend(extra)
    command.extend(["-i", str(path), "-filter:a", "volumedetect", "-f", "null", "-"])
    completed = subprocess.run(command, capture_output=True, text=True, check=False, timeout=60)
    assert completed.returncode == 0, completed.stderr
    mean_match = re.search(r"mean_volume:\s*(-?[\d.]+) dB", completed.stderr)
    max_match = re.search(r"max_volume:\s*(-?[\d.]+) dB", completed.stderr)
    assert mean_match is not None and max_match is not None, completed.stderr
    return float(mean_match.group(1)), float(max_match.group(1))


def _validate_wav(path: Path, *, min_duration_s: float = 0.2) -> float:
    probe = _ffprobe_json(path)
    assert probe.get("format"), probe
    assert len(probe.get("streams", [])) == 1, probe
    stream = probe["streams"][0]
    assert stream["codec_name"] == "pcm_s16le", stream
    assert int(stream["sample_rate"]) == 24000, stream
    assert int(stream["channels"]) == 1, stream
    duration = float(probe["format"]["duration"])
    assert duration >= min_duration_s, duration
    mean_db, max_db = _volumedetect(path)
    assert mean_db > -90.0, (path, mean_db)
    assert max_db > -60.0, (path, max_db)
    return duration


def _validate_pcm(path: Path, *, min_duration_s: float = 0.2) -> float:
    probe = _ffprobe_json(path, ["-f", "s16le", "-ar", "24000"])
    assert probe.get("format"), probe
    streams = probe.get("streams", [])
    assert len(streams) == 1, probe
    stream = streams[0]
    assert stream["codec_name"] == "pcm_s16le", stream
    assert int(stream["sample_rate"]) == 24000, stream
    assert int(stream["channels"]) == 1, stream
    duration = float(probe["format"]["duration"])
    assert duration >= min_duration_s, duration
    mean_db, max_db = _volumedetect(path, ["-f", "s16le", "-ar", "24000", "-ac", "1"])
    assert mean_db > -90.0, (path, mean_db)
    assert max_db > -60.0, (path, max_db)
    return duration


def _proc_cmdline(pid: int) -> str:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return ""
    return raw.replace(b"\x00", b" ").decode("utf-8", errors="replace")


def _find_pocket_processes(needle: str) -> list[int]:
    found: list[int] = []
    own_pid = os.getpid()
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == own_pid:
            continue
        if needle in _proc_cmdline(pid):
            found.append(pid)
    return found


def _wait_no_processes(needle: str, timeout_s: float = 5.0) -> list[int]:
    deadline = time.monotonic() + timeout_s
    remaining = _find_pocket_processes(needle)
    while remaining and time.monotonic() < deadline:
        time.sleep(0.05)
        remaining = _find_pocket_processes(needle)
    return remaining


def _metric_value(metrics_text: str, name: str, labels: str) -> float:
    pattern = re.compile(rf"^{re.escape(name)}\{{{re.escape(labels)}\}}\s+([0-9.eE+-]+)$", re.M)
    match = pattern.search(metrics_text)
    return float(match.group(1)) if match else 0.0


def _stream_measure(
    base_url: str,
    payload: dict[str, Any],
    *,
    timeout_s: float = 90.0,
) -> dict[str, Any]:
    started = time.perf_counter()
    first_pcm_time: float | None = None
    headers_time: float | None = None
    received = bytearray()
    response_format = str(payload.get("response_format", "wav"))
    threshold = WAV_HEADER_SIZE if response_format == "wav" else 0
    with httpx.Client(timeout=timeout_s) as client:
        with client.stream("POST", f"{base_url}/v1/audio/speech", json=payload) as response:
            headers_time = time.perf_counter()
            if response.status_code != 200:
                text = response.read().decode("utf-8", errors="replace")
                raise AssertionError(f"HTTP {response.status_code}: {text[:400]}")
            headers = dict(response.headers)
            for raw in response.iter_raw():
                if not raw:
                    continue
                received.extend(raw)
                if first_pcm_time is None and len(received) > threshold:
                    first_pcm_time = time.perf_counter()
    completed = time.perf_counter()
    assert first_pcm_time is not None
    assert headers_time is not None
    return {
        "headers": headers,
        "body": bytes(received),
        "headers_elapsed_s": headers_time - started,
        "ttfa_client_s": first_pcm_time - started,
        "gen_time_s": completed - started,
        "completed": completed,
    }


def test_cli_synth_real_models_write_valid_wav() -> None:
    _require_artifacts()
    INTEGRATION_DIR.mkdir(parents=True, exist_ok=True)
    for model_id, voice in (("castilian-24l", "alba"), ("spanish-6l", "lola")):
        output_path = INTEGRATION_DIR / f"cli_{model_id}_q8.wav"
        env = dict(os.environ)
        env.update(
            {
                "VOXFORGE_ARTIFACTS_DIR": str(ARTIFACTS),
                "VOXFORGE_DEFAULT_MODEL": model_id,
                "VOXFORGE_DEFAULT_QUANT": "q8_0",
                "VOXFORGE_DEFAULT_VOICE": voice,
                "VOXFORGE_WORKER_IDLE_TIMEOUT_S": "0",
                "VOXFORGE_WORKER_START_TIMEOUT_S": "60",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "HF_HUB_DISABLE_TELEMETRY": "1",
            }
        )
        env.pop("HF_TOKEN", None)
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; from voxforge.cli import main; raise SystemExit(main(sys.argv[1:]))",
                "synth",
                "--model",
                model_id,
                "--quant",
                "q8_0",
                "--voice",
                voice,
                "--text",
                "Hola, esta es una prueba real del sintetizador Voxforge.",
                "--output-path",
                str(output_path),
            ],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        summary = json.loads(completed.stdout)
        assert summary["engine"] == f"rust-pocket-{model_id}-q8_0"
        assert summary["model"] == model_id
        assert summary["metrics"]["ttfa_s"] is not None
        assert summary["metrics"]["internal_rtf"] is not None
        assert summary["metrics"]["internal_rtfx"] > 0
        duration = _validate_wav(output_path)
        assert abs(duration - summary["metrics"]["audio_duration_s"]) < 0.05
    assert _wait_no_processes(str(BINARY)) == []


@pytest.mark.parametrize(
    ("model_id", "quant", "voice"),
    [
        ("castilian-24l", "q8_0", "alba"),
        ("castilian-24l", "fp32", "alba"),
        ("spanish-6l", "q8_0", "lola"),
    ],
)
def test_real_worker_models_quantizations_wav_and_pcm(
    model_id: str,
    quant: str,
    voice: str,
) -> None:
    _require_artifacts()
    if quant == "fp32" and _mem_available_mb() < 3200.0:
        pytest.skip("not enough MemAvailable for 24L FP32 worker (< 3200 MB)")
    INTEGRATION_DIR.mkdir(parents=True, exist_ok=True)
    text = "Hola, esta es una prueba real del motor de síntesis en español."

    async def _run() -> None:
        engine = _make_engine(model_id, quant)
        try:
            await engine.ensure_ready()
            assert await engine.health() is True
            proc = engine._proc
            assert proc is not None
            cmdline = _proc_cmdline(proc.pid)
            assert "serve" in cmdline
            assert ("--quantize" in cmdline) is (quant == "q8_0")
            assert f"{model_id}.local.yaml" in cmdline
            assert "HF_TOKEN" not in os.environ

            wav_chunks = []
            request = SynthesisRequest(
                text=text,
                voice=voice,
                model=model_id,
                quant=quant,
                response_format="wav",
                normalize=False,
            )
            async for chunk in engine.synthesize_stream(request):
                wav_chunks.append(chunk)
            assert len(wav_chunks) >= 1
            wav_body = b"".join(chunk.data for chunk in wav_chunks)
            _assert_streaming_wav_header(wav_body)
            wav_metrics = engine.last_metrics().to_dict()
            assert wav_metrics["internal_rtf"] is not None
            assert wav_metrics["internal_rtfx"] is not None
            assert wav_metrics["internal_audio_ms_total"] > 0
            assert wav_metrics["internal_gen_ms_total"] > 0
            assert wav_metrics["threads"] is not None and wav_metrics["threads"] >= 1
            wav_path = INTEGRATION_DIR / f"worker_{model_id}_{quant}.wav"
            wav_path.write_bytes(_patch_wav_header(wav_body))
            duration = _validate_wav(wav_path)
            assert abs(duration - float(wav_metrics["audio_duration_s"])) < 0.05

            pcm_chunks = []
            pcm_request = SynthesisRequest(
                text=text,
                voice=voice,
                model=model_id,
                quant=quant,
                response_format="pcm",
                normalize=False,
            )
            async for chunk in engine.synthesize_stream(pcm_request):
                pcm_chunks.append(chunk)
            pcm_body = b"".join(chunk.data for chunk in pcm_chunks)
            assert not pcm_body.startswith(b"RIFF")
            assert len(pcm_body) > 0 and len(pcm_body) % 2 == 0
            pcm_path = INTEGRATION_DIR / f"worker_{model_id}_{quant}.pcm"
            pcm_path.write_bytes(pcm_body)
            pcm_duration = _validate_pcm(pcm_path)
            pcm_metrics = engine.last_metrics().to_dict()
            assert abs(pcm_duration - len(pcm_body) / (24000 * 2)) < 0.01
            assert pcm_metrics["internal_rtf"] is not None
            assert (
                pcm_metrics["ttfa_s"] is not None
                and pcm_metrics["ttfa_s"] < pcm_metrics["wall_time_s"]
            )
        finally:
            await engine.close()

    asyncio.run(_run())
    assert _wait_no_processes(str(BINARY)) == []


def test_real_streaming_ttfa_header_and_wav_pcm_contract() -> None:
    _require_artifacts()
    INTEGRATION_DIR.mkdir(parents=True, exist_ok=True)
    engine = _make_engine("castilian-24l", "q8_0")
    app = _make_app(engine, "castilian-24l")
    with _run_app(app) as base_url:
        ready = _wait_ready(base_url)
        assert ready["ready"] is True
        # Warm up the resident worker before timing streaming assertions.
        warmup = _stream_measure(
            base_url,
            {
                "model": "castilian-24l",
                "voice": "alba",
                "input": "Hola, calentando el motor.",
                "response_format": "wav",
            },
        )
        assert warmup["body"][:4] == b"RIFF"

        wav_measure = _stream_measure(
            base_url,
            {
                "model": "castilian-24l",
                "voice": "alba",
                "input": (
                    "Perdona, ¿me puedes decir dónde está la parada del autobús que va a la "
                    "plaza del centro a las siete y cuarto?"
                ),
                "response_format": "wav",
            },
        )
        assert wav_measure["headers"]["x-voxforge-engine"] == "rust-pocket-castilian-24l-q8_0"
        assert wav_measure["headers"]["x-voxforge-model"] == "castilian-24l"
        assert wav_measure["headers"]["content-type"].startswith("audio/wav")
        ttfa_header_ms = int(wav_measure["headers"]["x-voxforge-ttfa-ms"])
        assert ttfa_header_ms > 0
        assert wav_measure["ttfa_client_s"] < wav_measure["gen_time_s"] - 0.05
        assert abs(ttfa_header_ms / 1000.0 - wav_measure["ttfa_client_s"]) < 0.5
        body = wav_measure["body"]
        _assert_streaming_wav_header(body)
        wav_path = INTEGRATION_DIR / "streaming_api.wav"
        wav_path.write_bytes(_patch_wav_header(body))
        _validate_wav(wav_path)

        pcm_measure = _stream_measure(
            base_url,
            {
                "model": "castilian-24l",
                "voice": "alba",
                "input": (
                    "El servidor HTTP devuelve código cuatrocientos veintidós con erre te efe "
                    "de cero coma treinta y cinco."
                ),
                "response_format": "pcm",
            },
        )
        assert pcm_measure["headers"]["content-type"].startswith("audio/pcm")
        assert int(pcm_measure["headers"]["x-voxforge-ttfa-ms"]) > 0
        assert pcm_measure["ttfa_client_s"] < pcm_measure["gen_time_s"] - 0.05
        pcm_body = pcm_measure["body"]
        assert not pcm_body.startswith(b"RIFF")
        assert len(pcm_body) > 0 and len(pcm_body) % 2 == 0
        pcm_path = INTEGRATION_DIR / "streaming_api.pcm"
        pcm_path.write_bytes(pcm_body)
        _validate_pcm(pcm_path)

    assert _wait_no_processes(str(BINARY)) == []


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


def _recv_until_headers(sock: socket.socket, timeout_s: float = 20.0) -> bytes:
    sock.settimeout(timeout_s)
    data = bytearray()
    while b"\r\n\r\n" not in data:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data.extend(chunk)
    return bytes(data)


def test_real_slow_reader_drain_timeout_frees_worker_for_next_request() -> None:
    _require_artifacts()
    engine = _make_engine("castilian-24l", "q8_0", stream_drain_timeout_s=0.5)
    app = _make_app(engine, "castilian-24l", drain_timeout_s=0.5)
    with _run_app(app) as base_url:
        _wait_ready(base_url)
        warmup_response = httpx.post(
            f"{base_url}/v1/audio/speech",
            json={
                "model": "castilian-24l",
                "voice": "alba",
                "input": "Hola, calentando el motor.",
            },
            timeout=60.0,
        )
        assert warmup_response.status_code == 200
        phrases = json.loads((REPO_ROOT / "tools" / "bench" / "phrases_m1.json").read_text("utf-8"))
        duration_text = next(p["raw_text"] for p in phrases if p["id"] == "P12_LONG_FORM")
        repetitions = max(1, 3800 // (len(duration_text) + 1))
        long_text = " ".join([duration_text] * repetitions)
        payload = {
            "model": "castilian-24l",
            "voice": "alba",
            "input": long_text,
            "response_format": "wav",
        }
        pid_before = engine._proc.pid if engine._proc is not None else None
        metrics_before = httpx.get(f"{base_url}/metrics", timeout=5.0).text
        timeouts_before = _metric_value(
            metrics_before,
            "voxforge_engine_errors_total",
            'code="engine_timeout"',
        )
        sock = _raw_socket_post(base_url, payload)
        try:
            received = _recv_until_headers(sock)
            assert b" 200 " in received.split(b"\r\n", 1)[0], received[:200]
            # Deliberately stop reading: the server-side drain timeout must fire and
            # close the upstream worker connection, freeing the generation mutex.
            deadline = time.monotonic() + 50.0
            timeouts_after = timeouts_before
            while time.monotonic() < deadline:
                metrics_text = httpx.get(f"{base_url}/metrics", timeout=5.0).text
                timeouts_after = _metric_value(
                    metrics_text,
                    "voxforge_engine_errors_total",
                    'code="engine_timeout"',
                )
                if timeouts_after > timeouts_before:
                    break
                time.sleep(0.1)
            assert timeouts_after == timeouts_before + 1.0, (
                f"drain timeout was not observed: {timeouts_before} -> {timeouts_after}"
            )

            follow_up = httpx.post(
                f"{base_url}/v1/audio/speech",
                json={
                    "model": "castilian-24l",
                    "voice": "alba",
                    "input": "Hola, la siguiente petición funciona sin bloqueo.",
                },
                timeout=60.0,
            )
            assert follow_up.status_code == 200, follow_up.text
            assert follow_up.content[:4] == b"RIFF"
            wav_path = INTEGRATION_DIR / "slow_reader_followup.wav"
            wav_path.write_bytes(_patch_wav_header(follow_up.content))
            _validate_wav(wav_path)
            assert engine._proc is not None and engine._proc.pid == pid_before
            assert engine._proc.returncode is None
            assert httpx.get(f"{base_url}/ready", timeout=5.0).status_code == 200
        finally:
            with contextlib.suppress(Exception):
                sock.close()
    assert _wait_no_processes(str(BINARY)) == []


def test_real_client_disconnect_cancels_generation_without_orphans() -> None:
    _require_artifacts()
    INTEGRATION_DIR.mkdir(parents=True, exist_ok=True)
    engine = _make_engine("castilian-24l", "q8_0")
    app = _make_app(engine, "castilian-24l")
    with _run_app(app) as base_url:
        _wait_ready(base_url)
        pid_before = engine._proc.pid if engine._proc is not None else None
        long_text = (
            "El equipo de Voxforge prepara una demo del prototipo de síntesis de voz para "
            "español peninsular que corre en la CPU, revisa la versión dos punto catorce "
            "punto tres, comprueba que el servidor hache te te pe responde en catorce "
            "milisegundos, mide un noventa y nueve coma cinco por ciento de disponibilidad "
            "con cuatro coma cinco gibibytes de memoria, prueba el estriming, la a pe i y "
            "un bénchmark con cinco repeticiones, y verifica la cancelación al desconectar "
            "un cliente y el cierre limpio del runtime."
        )
        payload = {
            "model": "castilian-24l",
            "voice": "alba",
            "input": long_text * 2,
            "response_format": "wav",
        }
        sock = _raw_socket_post(base_url, payload)
        received = _recv_until_headers(sock)
        assert b" 200 " in received.split(b"\r\n", 1)[0], received[:200]
        # Read only the beginning of the body, then disconnect mid-stream.
        sock.settimeout(20.0)
        while len(received) <= WAV_HEADER_SIZE + 4096:
            chunk = sock.recv(4096)
            if not chunk:
                break
            received += chunk
        assert len(received) > WAV_HEADER_SIZE
        closed_at = time.perf_counter()
        sock.close()
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and engine._active_requests > 0:
            time.sleep(0.005)
        cancel_latency_s = time.perf_counter() - closed_at
        assert engine._active_requests == 0, "worker generation was not cancelled"
        assert cancel_latency_s <= 0.5, cancel_latency_s

        follow_up_started = time.perf_counter()
        follow_up = httpx.post(
            f"{base_url}/v1/audio/speech",
            json={
                "model": "castilian-24l",
                "voice": "alba",
                "input": "Hola, seguimos después de cancelar.",
            },
            timeout=60.0,
        )
        follow_up_elapsed = time.perf_counter() - follow_up_started
        assert follow_up.status_code == 200, follow_up.text
        assert follow_up.content[:4] == b"RIFF"
        assert follow_up_elapsed < 15.0
        wav_path = INTEGRATION_DIR / "cancel_followup.wav"
        wav_path.write_bytes(_patch_wav_header(follow_up.content))
        _validate_wav(wav_path)
        assert engine._proc is not None and engine._proc.pid == pid_before
        assert engine._proc.returncode is None
    remaining = _wait_no_processes(str(BINARY))
    assert remaining == [], f"orphan pocket-tts processes: {remaining}"
    assert _find_pocket_processes(str(BINARY)) == []


def test_real_offline_worker_has_no_external_network_connections() -> None:
    _require_artifacts()
    INTEGRATION_DIR.mkdir(parents=True, exist_ok=True)
    strace_path = shutil.which("strace")
    if strace_path is None:
        pytest.skip(
            "strace is not available on this host; offline env synthesis is still exercised"
        )
    trace_path = INTEGRATION_DIR / "offline_network.trace"
    trace_path.unlink(missing_ok=True)
    wrapper_path = INTEGRATION_DIR / "worker_offline_strace.sh"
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
        f'{shlex.quote(str(trace_path))} {shlex.quote(str(BINARY))} "$@"\n',
        encoding="utf-8",
    )
    wrapper_path.chmod(0o755)
    engine = _make_engine("castilian-24l", "q8_0", binary_path=wrapper_path)

    async def _run() -> bytes:
        try:
            await engine.ensure_ready()
            chunks = []
            request = SynthesisRequest(
                text="Hola, esto funciona sin red externa ni proxy.",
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
    assert body[:4] == b"RIFF"
    wav_path = INTEGRATION_DIR / "offline_worker.wav"
    wav_path.write_bytes(_patch_wav_header(body))
    _validate_wav(wav_path)
    assert _wait_no_processes(str(wrapper_path)) == []
    assert _wait_no_processes(str(BINARY)) == []

    assert trace_path.exists(), "strace did not write a trace file"
    external: list[str] = []
    loopback_connects: list[str] = []
    all_connects: list[str] = []
    for line in trace_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "connect(" not in line:
            continue
        all_connects.append(line)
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
    assert external == [], f"unexpected non-loopback connect() calls: {external}"
    assert isinstance(all_connects, list)
    assert isinstance(loopback_connects, list)
