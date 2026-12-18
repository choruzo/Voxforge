"""Contract tests for RustPocketEngine against the fake worker process."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import signal
import sys
import time
from pathlib import Path

import pytest

from tests.contract.test_speech_api import (
    MODELS,
    _events,
    _make_engine,
    _speech_server,
    _wait_for_event,
)
from voxforge.engines.base import (
    EngineTimeoutError,
    EngineUnavailableError,
    SynthesisChunk,
    SynthesisRequest,
    ValidationError,
)
from voxforge.engines.rust_pocket import RustPocketEngine, validate_internal_voice_url
from voxforge.voices.catalog import (
    CASTILIAN_24L_WEIGHTS_SHA256,
    VoiceCompatibilityError,
)


def _request(**overrides: object) -> SynthesisRequest:
    defaults: dict[str, object] = {
        "text": "Hola mundo",
        "voice": "alba",
        "model": "castilian-24l",
        "quant": "q8_0",
        "response_format": "wav",
    }
    defaults.update(overrides)
    return SynthesisRequest(**defaults)  # type: ignore[arg-type]


async def _collect(engine: RustPocketEngine, request: SynthesisRequest) -> list[SynthesisChunk]:
    chunks: list[SynthesisChunk] = []
    async for chunk in engine.synthesize_stream(request):
        chunks.append(chunk)
    return chunks


def test_engine_capabilities_and_voice_manifest_verification(tmp_path: Path) -> None:
    settings, engine, config = _make_engine(tmp_path)
    caps = engine.capabilities
    assert caps.supports_streaming is True
    assert caps.supports_cancel is True
    assert caps.supports_voice_cloning is False
    assert caps.supports_quantization is True
    assert caps.sample_rate == 24000
    assert caps.max_concurrency_per_worker == 1
    assert "es-ES" in caps.supported_languages
    assert "castilian-24l-q8" in caps.models

    voice_state = tmp_path / "alba.safetensors"
    state_sha = hashlib.sha256(voice_state.read_bytes()).hexdigest()
    good_manifest = {
        "schema_version": 1,
        "voice_id": "alba",
        "model_id": "castilian-24l",
        "model_weights_sha256": CASTILIAN_24L_WEIGHTS_SHA256,
        "config_sha256": "4a750e2156aac45825a1c2015f24376dfbe4ed7471ebe64cf729abca86fb4402",
        "source_audio_sha256": ("46264e83cb99115c3d210260e029117566d9c64f20266d10daa78107759ede3e"),
        "voice_state_sha256": state_sha,
        "license": "CC-BY-4.0",
    }
    good_path = tmp_path / "good_voice_manifest.json"
    good_path.write_text(json.dumps(good_manifest), encoding="utf-8")

    bad_manifest = dict(good_manifest, model_weights_sha256="0" * 64)
    bad_path = tmp_path / "bad_voice_manifest.json"
    bad_path.write_text(json.dumps(bad_manifest), encoding="utf-8")

    _settings_bad, bad_engine, config_bad = _make_engine(
        tmp_path / "bad",
        voice_manifest_path=bad_path,
    )
    _settings_good, good_engine, config_good = _make_engine(
        tmp_path / "good",
        voice_manifest_path=good_path,
    )

    async def _verify() -> None:
        with pytest.raises(VoiceCompatibilityError):
            await bad_engine.ensure_ready()
        assert not _events(config_bad), "worker must not start with incompatible voice state"
        await bad_engine.close()
        await good_engine.ensure_ready()
        assert any("started" in line for line in _events(config_good))
        await good_engine.close()

    asyncio.run(_verify())
    _ = settings, engine, config


def test_config_with_remote_url_is_rejected_before_start(tmp_path: Path) -> None:
    binary = tmp_path / "fake-pocket-tts"
    source = (Path(__file__).resolve().parents[1] / "fixtures" / "fake_pocket_worker.py").read_text(
        encoding="utf-8"
    )
    binary.write_text(f"#!{sys.executable}\n" + source, encoding="utf-8")
    binary.chmod(0o755)
    config = tmp_path / "remote.yaml"
    config.write_text("weights_path: hf://repo/model.safetensors@main\n", encoding="utf-8")
    voice = tmp_path / "voice.safetensors"
    voice.write_bytes(b"x")
    engine = RustPocketEngine(
        binary_path=binary,
        config_path=config,
        default_voice_path=voice,
        model_id="castilian-24l",
        model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
        models=MODELS,
    )
    with pytest.raises(EngineUnavailableError):
        asyncio.run(engine.ensure_ready())


def test_engine_stream_metrics_quant_flags_and_pcm_strip(tmp_path: Path) -> None:
    settings, engine, config = _make_engine(
        tmp_path,
        config_overrides={"pcm_delay_s": 0.05, "chunks": 2, "chunk_size": 4800},
    )

    async def _run() -> None:
        await engine.ensure_ready()
        assert await engine.health() is True
        chunks = await _collect(engine, _request(response_format="wav"))
        assert len(chunks) == 2
        assert chunks[0].data[:4] == b"RIFF"
        assert chunks[0].data[4:8] == b"\xff\xff\xff\xff"
        assert len(chunks[0].data) + len(chunks[1].data) == 44 + 2 * 4800
        metrics = engine.last_metrics()
        assert metrics.internal_audio_ms_total == 1000
        assert metrics.internal_gen_ms_total == 250
        assert metrics.internal_rtf == pytest.approx(0.25)
        assert metrics.internal_rtfx == pytest.approx(4.0)
        assert metrics.ttfa_s is not None and metrics.ttfa_s >= 0.04
        assert metrics.wall_time_s is not None and metrics.wall_time_s > 0
        assert metrics.audio_duration_s == pytest.approx(2 * 4800 / (24000 * 2))
        assert metrics.rss_peak_mb is not None and metrics.rss_peak_mb >= 0
        assert metrics.threads is not None and metrics.threads >= 1

        pcm_chunks = await _collect(engine, _request(response_format="pcm"))
        pcm = b"".join(chunk.data for chunk in pcm_chunks)
        assert len(pcm) == 2 * 4800
        assert not pcm.startswith(b"RIFF")

        # A client-side stall triggers the drain watchdog and closes upstream.
        config.write_text(
            json.dumps(
                {
                    "pcm_delay_s": 0.02,
                    "chunk_delay_s": 0.1,
                    "chunks": 10,
                    "chunk_size": 4800,
                }
            ),
            encoding="utf-8",
        )
        engine.stream_drain_timeout_s = 0.25
        stream = engine.synthesize_stream(_request())
        first = await anext(stream)
        assert first.data[:4] == b"RIFF"
        await asyncio.sleep(0.6)
        with pytest.raises(EngineTimeoutError):
            await anext(stream)
        await stream.aclose()
        await _wait_for_event(config, "stopped")
        assert await engine.health() is True
        await engine.close()
        assert await engine.health() is False

    asyncio.run(_run())
    started = next(line for line in _events(config) if "started" in line)
    assert "--quantize" in started
    assert "RAYON_NUM_THREADS=4" in started
    assert "POCKET_TTS_SEED=1234" in started
    assert "HF_HUB_OFFLINE=1" in started
    _ = settings


def test_fp32_omits_quantize_flag_and_worker_restarts_after_death(tmp_path: Path) -> None:
    settings, engine, config = _make_engine(
        tmp_path,
        quant="fp32",
        config_overrides={"pcm_delay_s": 0.01, "chunks": 1, "chunk_size": 2400},
    )

    async def _run() -> None:
        await engine.ensure_ready()
        started_lines = [line for line in _events(config) if "started" in line]
        assert len(started_lines) == 1
        assert "--quantize" not in started_lines[0]
        pid = int(started_lines[0].split("pid=")[1].split()[0])
        os.kill(pid, signal.SIGKILL)
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and await engine.health():
            await asyncio.sleep(0.02)
        assert await engine.health() is False
        chunks = await _collect(engine, _request())
        assert chunks and chunks[0].data[:4] == b"RIFF"
        await _wait_for_event(config, "started")
        started_lines = [line for line in _events(config) if "started" in line]
        assert len(started_lines) == 2
        await engine.close()

    asyncio.run(_run())
    _ = settings


def test_idle_timeout_stops_worker_cleanly(tmp_path: Path) -> None:
    settings, engine, _config = _make_engine(
        tmp_path,
        idle_timeout_s=0.25,
        config_overrides={"pcm_delay_s": 0.01, "chunks": 1, "chunk_size": 1200},
    )

    async def _run() -> None:
        await engine.ensure_ready()
        assert await engine.health() is True
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and await engine.health():
            await asyncio.sleep(0.05)
        assert engine.worker_url is None
        assert await engine.health() is False
        await engine.close()

    asyncio.run(_run())
    _ = settings


@pytest.mark.parametrize(
    "voice_url",
    [
        "https://evil.example/a.safetensors",
        "http://169.254.169.254/internal/voices/a.safetensors",
        "http://[2001:db8::1]:1234/internal/voices/a.safetensors",
        "http://user:pass@127.0.0.1:1234/internal/voices/a.safetensors",
        "http://user@[::1]:1234/internal/voices/a.safetensors",
        "http://127.0.0.1:1234/internal/voices/../evil.safetensors",
        "http://[::1]:1234/internal/voices/../evil.safetensors",
        "http://127.0.0.1:1234/internal/voices/sub/a.safetensors",
        "http://127.0.0.1:1234/internal/voices/a.txt",
        "http://127.0.0.1:1234/other/a.safetensors",
        "http://127.0.0.1:1234/internal/voices/a.safetensors?x=1",
        "http://127.0.0.1:1234/internal/voices/a.safetensors#frag",
        "http://[::1]:1234/internal/voices/a.safetensors?x=1",
        "http://[::1]:1234/internal/voices/a.safetensors#frag",
    ],
)
def test_engine_rejects_untrusted_voice_url(tmp_path: Path, voice_url: str) -> None:
    _settings, engine, config = _make_engine(tmp_path)

    async def _run() -> None:
        with pytest.raises(ValidationError) as exc_info:
            await _collect(engine, _request(voice_url=voice_url))
        assert exc_info.value.code == "invalid_voice_url"
        assert exc_info.value.param == "voice"
        await engine.close()

    asyncio.run(_run())
    assert not _events(config), "invalid voice_url must be rejected before requesting the worker"


@pytest.mark.parametrize(
    "voice_url",
    [
        "http://127.0.0.1:1234/internal/voices/a.safetensors",
        "http://localhost:1234/internal/voices/a.safetensors",
        "http://[::1]:1234/internal/voices/a.safetensors",
    ],
)
def test_validate_internal_voice_url_accepts_loopback_variants(voice_url: str) -> None:
    validate_internal_voice_url(voice_url)


def test_engine_accepts_ipv6_loopback_voice_url(tmp_path: Path) -> None:
    _settings, engine, config = _make_engine(
        tmp_path,
        config_overrides={"pcm_delay_s": 0.0, "chunks": 1, "chunk_size": 1200},
    )
    ipv6_voice_url = "http://[::1]:1234/internal/voices/alba.safetensors"

    async def _run() -> None:
        chunks = await _collect(engine, _request(voice_url=ipv6_voice_url))
        assert chunks and chunks[0].data[:4] == b"RIFF"
        await engine.close()

    asyncio.run(_run())
    request_lines = [line for line in _events(config) if line.startswith("request_start")]
    assert len(request_lines) == 1
    assert f"voice_url={ipv6_voice_url}" in request_lines[0]


def test_engine_clients_ignore_environment_proxy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("ALL_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("NO_PROXY", "")
    _settings, engine, _config = _make_engine(
        tmp_path,
        config_overrides={"pcm_delay_s": 0.0, "chunks": 1, "chunk_size": 1200},
    )

    async def _run() -> None:
        await engine.ensure_ready()
        assert await engine.health() is True
        chunks = await _collect(engine, _request())
        assert chunks and chunks[0].data[:4] == b"RIFF"
        await engine.close()

    asyncio.run(_run())


def test_voice_manifest_missing_fails_start(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist.json"
    _settings, engine, _config = _make_engine(tmp_path, voice_manifest_path=missing)

    async def _run_missing() -> None:
        with pytest.raises(VoiceCompatibilityError):
            await engine.ensure_ready()
        await engine.close()

    asyncio.run(_run_missing())


def test_api_level_capabilities_smoke_with_fake_worker(tmp_path: Path) -> None:
    # Sanity: the shared fixture still produces a working ADR-compliant server.
    with _speech_server(tmp_path) as (base_url, _config, _engine, _settings):
        assert base_url.startswith("http://127.0.0.1:")
