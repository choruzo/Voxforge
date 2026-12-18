"""Contract tests for ADR 0003, streaming, TTFA and cancellation (M1-AC-03/07)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import socket
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from fastapi import FastAPI, Request, Response
from openai import APIStatusError, AsyncOpenAI, OpenAI

from voxforge.api.app import create_app
from voxforge.config import Settings
from voxforge.engines.registry import EngineRegistry
from voxforge.engines.rust_pocket import RustPocketEngine
from voxforge.voices.catalog import CASTILIAN_24L_WEIGHTS_SHA256, VoiceCatalog

FIXTURE_WORKER = Path(__file__).resolve().parents[1] / "fixtures" / "fake_pocket_worker.py"
MODELS = ("castilian-24l", "castilian-24l-q8", "castilian-24l-q8_0")


def _free_port(host: str = "127.0.0.1") -> int:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        if family == socket.AF_INET6:
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _ipv6_loopback_available() -> bool:
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            sock.bind(("::1", 0))
    except OSError:
        return False
    return True


def _write_fake_worker(tmp_path: Path) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    target = tmp_path / "fake-pocket-tts"
    if not target.exists():
        source = FIXTURE_WORKER.read_text(encoding="utf-8")
        target.write_text(f"#!{sys.executable}\n" + source, encoding="utf-8")
        target.chmod(0o755)
    return target


def _events(config_path: Path) -> list[str]:
    target = config_path.with_name("worker_events.log")
    if not target.exists():
        return []
    return target.read_text(encoding="utf-8").splitlines()


async def _wait_for_event(
    config_path: Path,
    substring: str,
    *,
    timeout_s: float = 3.0,
) -> list[str]:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        lines = _events(config_path)
        if any(substring in line for line in lines):
            return lines
        await asyncio.sleep(0.02)
    raise AssertionError(f"event {substring!r} not observed; events={_events(config_path)}")


def _make_engine(
    tmp_path: Path,
    *,
    config_overrides: dict[str, Any] | None = None,
    quant: str = "q8_0",
    drain_timeout_s: float = 5.0,
    idle_timeout_s: float = 0.0,
    voice_manifest_path: Path | None = None,
    host: str = "127.0.0.1",
) -> tuple[Settings, RustPocketEngine, Path]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    binary = _write_fake_worker(tmp_path)
    config = tmp_path / "config.json"
    defaults: dict[str, Any] = {
        "header_delay_s": 0.0,
        "pcm_delay_s": 0.05,
        "chunk_delay_s": 0.01,
        "chunks": 3,
        "chunk_size": 4800,
        "fail_after_first_chunk": False,
    }
    if config_overrides:
        defaults.update(config_overrides)
    config.write_text(json.dumps(defaults), encoding="utf-8")
    voice_state = tmp_path / "alba.safetensors"
    voice_state.write_bytes(b"fake-castilian-24l-voice-state")
    settings = Settings(
        host=host,
        artifacts_dir=tmp_path,
        default_model="castilian-24l",
        default_voice="alba",
        default_quant="q8_0",
        stream_drain_timeout_s=drain_timeout_s,
        worker_idle_timeout_s=idle_timeout_s,
        worker_start_timeout_s=5.0,
        max_input_chars=4000,
    )
    engine = RustPocketEngine(
        binary_path=binary,
        config_path=config,
        default_voice_path=voice_state,
        model_id="castilian-24l",
        quant=quant,
        voice_id="alba",
        model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
        voice_manifest_path=voice_manifest_path,
        stream_drain_timeout_s=drain_timeout_s,
        idle_timeout_s=idle_timeout_s,
        start_timeout_s=5.0,
        models=MODELS,
    )
    return settings, engine, config


@contextlib.contextmanager
def _run_app(app: FastAPI, host: str = "127.0.0.1") -> Iterator[str]:
    port = _free_port(host)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=host,
            port=port,
            log_level="warning",
            access_log=False,
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    host_for_url = f"[{host}]" if ":" in host else host
    base_url = f"http://{host_for_url}:{port}"
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        try:
            response = httpx.get(f"{base_url}/health", timeout=0.2, trust_env=False)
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
        thread.join(timeout=5.0)


@contextlib.contextmanager
def _speech_server(
    tmp_path: Path,
    *,
    config_overrides: dict[str, Any] | None = None,
    drain_timeout_s: float = 5.0,
    idle_timeout_s: float = 0.0,
) -> Iterator[tuple[str, Path, RustPocketEngine, Settings]]:
    settings, engine, config = _make_engine(
        tmp_path,
        config_overrides=config_overrides,
        drain_timeout_s=drain_timeout_s,
        idle_timeout_s=idle_timeout_s,
    )
    catalog = VoiceCatalog(
        artifacts_dir=settings.artifacts_dir,
        enable_cloning=settings.enable_voice_cloning,
    )
    registry = EngineRegistry()
    registry.register(engine, models=MODELS)
    registry.set_default_model("castilian-24l")
    app = create_app(settings, registry=registry, catalog=catalog)
    with _run_app(app) as base_url:
        yield base_url, config, engine, settings


def _speech_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": "castilian-24l-q8",
        "input": "Hola mundo",
        "voice": "alba",
    }
    payload.update(overrides)
    return payload


def _metric_value(metrics_text: str, name: str, labels: str) -> float:
    pattern = re.compile(rf"^{re.escape(name)}\{{{re.escape(labels)}\}}\s+([0-9.eE+-]+)$", re.M)
    match = pattern.search(metrics_text)
    return float(match.group(1)) if match else 0.0


def test_health_ready_metrics_and_normalize_endpoint(tmp_path: Path) -> None:
    with _speech_server(tmp_path) as (base_url, config, _engine, _settings):
        with httpx.Client(base_url=base_url, timeout=5.0) as client:
            long_number = client.post(
                "/api/v1/text/normalize",
                json={"text": "123456789012"},
            )
            assert long_number.status_code == 200, long_number.text
            assert long_number.json()["normalized_text"] == (
                "uno dos tres cuatro cinco seis siete ocho nueve cero uno dos"
            )
            health = client.get("/health")
            assert health.status_code == 200
            assert health.json() == {"status": "ok"}

            ready = client.get("/ready")
            assert ready.status_code == 200, ready.text
            ready_payload = ready.json()
            assert ready_payload["ready"] is True
            assert ready_payload["engine"] == "rust-pocket-castilian-24l-q8_0"
            assert set(ready_payload["voices"]) == {"alba", "lola"}

            metrics = client.get("/metrics")
            assert metrics.status_code == 200
            assert 'voxforge_metric_available{metric="energy_j"} 0.0' in metrics.text
            for metric_name in (
                "voxforge_requests_total",
                "voxforge_engine_errors_total",
                "voxforge_ttfa_seconds",
                "voxforge_rtf_ratio",
                "voxforge_internal_rtf_ratio",
            ):
                assert metric_name in metrics.text

            normalized = client.post(
                "/api/v1/text/normalize",
                json={"text": "El 18/12/2026 a las 7:15 cuesta 12,50 € y son 21 euros"},
            )
            assert normalized.status_code == 200, normalized.text
            payload = normalized.json()
            assert "dieciocho de diciembre de dos mil veintiséis" in payload["normalized_text"]
            assert "las siete y cuarto" in payload["normalized_text"]
            assert "doce euros con cincuenta céntimos" in payload["normalized_text"]
            assert "veintiún euros" in payload["normalized_text"]
            assert payload["version"] == "0.1.1"
            assert payload["chunks"]
            assert "currency" in payload["applied_rules"]

            disabled = client.post(
                "/api/v1/text/normalize",
                json={"text": "HTTP 422", "enabled": False},
            )
            assert disabled.status_code == 200
            assert disabled.json()["normalized_text"] == "HTTP 422"

        events = _events(config)
        assert any("started" in line for line in events)
        started = next(line for line in events if "started" in line)
        assert "RAYON_NUM_THREADS=4" in started
        assert "POCKET_TTS_SEED=1234" in started
        assert "HF_HUB_OFFLINE=1" in started
        assert "--quantize" in started
        assert "serve" in started


@pytest.mark.parametrize(
    ("payload", "status", "code", "param"),
    [
        (
            {"input": "Hola", "voice": "alba"},
            422,
            "invalid_input",
            "model",
        ),
        (
            {"model": "castilian-24l-q8", "voice": "alba"},
            422,
            "invalid_input",
            "input",
        ),
        (
            {"model": "castilian-24l-q8", "input": "Hola"},
            422,
            "invalid_input",
            "voice",
        ),
        (
            _speech_payload(model="unknown-model"),
            404,
            "model_not_found",
            "model",
        ),
        (
            _speech_payload(input="   "),
            422,
            "invalid_input",
            "input",
        ),
        (
            _speech_payload(voice="missing"),
            422,
            "unsupported_voice",
            "voice",
        ),
        (
            _speech_payload(voice="expresso"),
            422,
            "unsupported_voice",
            "voice",
        ),
        (
            _speech_payload(response_format="mp3"),
            422,
            "unsupported_response_format",
            "response_format",
        ),
        (
            _speech_payload(response_format="opus"),
            422,
            "unsupported_response_format",
            "response_format",
        ),
        (
            _speech_payload(response_format="flac"),
            422,
            "unsupported_response_format",
            "response_format",
        ),
        (
            _speech_payload(speed=1.5),
            422,
            "unsupported_parameter",
            "speed",
        ),
        (
            _speech_payload(instructions="habla más despacio"),
            422,
            "unsupported_parameter",
            "instructions",
        ),
        (
            _speech_payload(stream_format="sse"),
            422,
            "unsupported_parameter",
            "stream_format",
        ),
        (
            _speech_payload(unknown_field="x"),
            422,
            "unsupported_parameter",
            "unknown_field",
        ),
        (
            _speech_payload(language="en-US"),
            422,
            "unsupported_language",
            "language",
        ),
        (
            _speech_payload(input="x" * 4001),
            422,
            "invalid_input",
            "input",
        ),
    ],
)
def test_strict_adr0003_rejections(
    tmp_path: Path,
    payload: dict[str, Any],
    status: int,
    code: str,
    param: str,
) -> None:
    with _speech_server(tmp_path) as (base_url, _config, _engine, _settings):
        response = httpx.post(
            f"{base_url}/v1/audio/speech",
            json=payload,
            timeout=5.0,
        )
        assert response.status_code == status, response.text
        body = response.json()
        assert set(body) == {"error"}
        error = body["error"]
        assert set(error) == {"message", "type", "param", "code"}
        assert error["code"] == code
        assert error["param"] == param
        assert error["message"]
        assert "Traceback" not in response.text
        assert str(payload.get("input", ""))[:10] not in error["message"] or not payload.get(
            "input"
        )


def test_malicious_host_header_cannot_inject_voice_url(tmp_path: Path) -> None:
    from voxforge.voices.catalog import VoiceEntry

    settings, engine, config = _make_engine(
        tmp_path,
        config_overrides={"pcm_delay_s": 0.0, "chunks": 1, "chunk_size": 1200},
    )
    catalog = VoiceCatalog(
        artifacts_dir=settings.artifacts_dir,
        enable_cloning=settings.enable_voice_cloning,
    )
    catalog.add(
        VoiceEntry(
            voice_id="roberto",
            model_id="castilian-24l",
            model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
            license="CC-BY-4.0",
            source="test/second-voice.wav",
            voice_state_path=tmp_path / "roberto.safetensors",
        )
    )
    registry = EngineRegistry()
    registry.register(engine, models=MODELS)
    registry.set_default_model("castilian-24l")
    app = create_app(settings, registry=registry, catalog=catalog)
    with _run_app(app) as base_url:
        app_port = int(base_url.rsplit(":", 1)[1])
        response = httpx.post(
            f"{base_url}/v1/audio/speech",
            json=_speech_payload(voice="roberto"),
            headers={"Host": "evil.attacker.com:9999"},
            timeout=10.0,
        )
        assert response.status_code == 200, response.text
        assert response.content[:4] == b"RIFF"
    events = _events(config)
    request_lines = [line for line in events if line.startswith("request_start")]
    assert len(request_lines) == 1
    expected = f"voice_url=http://127.0.0.1:{app_port}/internal/voices/roberto.safetensors"
    assert expected in request_lines[0]
    assert "evil.attacker.com" not in request_lines[0]


@pytest.mark.skipif(not _ipv6_loopback_available(), reason="IPv6 loopback is unavailable")
@pytest.mark.parametrize("malicious_host", [None, "evil.attacker.com:9999"])
def test_ipv6_loopback_host_derives_bracketed_voice_url(
    tmp_path: Path,
    malicious_host: str | None,
) -> None:
    from voxforge.voices.catalog import VoiceEntry

    settings, engine, config = _make_engine(
        tmp_path,
        host="::1",
        config_overrides={"pcm_delay_s": 0.0, "chunks": 1, "chunk_size": 1200},
    )
    catalog = VoiceCatalog(
        artifacts_dir=settings.artifacts_dir,
        enable_cloning=settings.enable_voice_cloning,
    )
    catalog.add(
        VoiceEntry(
            voice_id="roberto",
            model_id="castilian-24l",
            model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
            license="CC-BY-4.0",
            source="test/second-voice.wav",
            voice_state_path=tmp_path / "roberto.safetensors",
        )
    )
    registry = EngineRegistry()
    registry.register(engine, models=MODELS)
    registry.set_default_model("castilian-24l")
    app = create_app(settings, registry=registry, catalog=catalog)
    with _run_app(app, host="::1") as base_url:
        app_port = int(base_url.rsplit(":", 1)[1])
        headers = {"Host": malicious_host} if malicious_host is not None else None
        response = httpx.post(
            f"{base_url}/v1/audio/speech",
            json=_speech_payload(voice="roberto"),
            headers=headers,
            timeout=10.0,
        )
        assert response.status_code == 200, response.text
        assert response.content[:4] == b"RIFF"
    events = _events(config)
    request_lines = [line for line in events if line.startswith("request_start")]
    assert len(request_lines) == 1
    expected = f"voice_url=http://[::1]:{app_port}/internal/voices/roberto.safetensors"
    assert expected in request_lines[0]
    assert "evil.attacker.com" not in request_lines[0]


@pytest.mark.parametrize("response_format", ["wav", "pcm"])
def test_streaming_headers_retained_until_first_pcm(
    tmp_path: Path,
    response_format: str,
) -> None:
    pcm_delay = 0.3
    with _speech_server(
        tmp_path,
        config_overrides={
            "pcm_delay_s": pcm_delay,
            "chunk_delay_s": 0.01,
            "chunks": 3,
            "chunk_size": 4800,
        },
    ) as (base_url, _config, _engine, _settings):
        with httpx.Client(timeout=10.0) as client:
            started = time.perf_counter()
            with client.stream(
                "POST",
                f"{base_url}/v1/audio/speech",
                json=_speech_payload(response_format=response_format),
            ) as response:
                headers_elapsed = time.perf_counter() - started
                assert response.status_code == 200
                assert headers_elapsed >= pcm_delay - 0.1
                assert response.headers["x-voxforge-engine"] == "rust-pocket-castilian-24l-q8_0"
                assert response.headers["x-voxforge-model"] == "castilian-24l-q8"
                ttfa_ms = int(response.headers["x-voxforge-ttfa-ms"])
                assert ttfa_ms >= int((pcm_delay - 0.1) * 1000)
                body = response.read()

        pcm_bytes = 3 * 4800
        if response_format == "wav":
            assert response.headers["content-type"].startswith("audio/wav")
            assert len(body) == 44 + pcm_bytes
            assert body[:4] == b"RIFF"
            assert body[4:8] == b"\xff\xff\xff\xff"
            assert body[8:12] == b"WAVE"
        else:
            assert response.headers["content-type"].startswith("audio/pcm")
            assert len(body) == pcm_bytes
            assert not body.startswith(b"RIFF")


def test_openai_sdk_and_litellm_style_proxy(tmp_path: Path) -> None:
    with _speech_server(
        tmp_path,
        config_overrides={"pcm_delay_s": 0.03, "chunks": 2, "chunk_size": 4800},
    ) as (base_url, _config, _engine, _settings):

        async def _async_sdk() -> None:
            client = AsyncOpenAI(
                api_key="test-key",
                base_url=f"{base_url}/v1",
                max_retries=0,
            )
            try:
                response = await client.audio.speech.create(
                    model="castilian-24l-q8",
                    voice="alba",
                    input="Hola mundo",
                    response_format="wav",
                )
                audio = response.content
                assert audio[:4] == b"RIFF"
                assert len(audio) == 44 + 2 * 4800

                with pytest.raises(APIStatusError) as exc_info:
                    await client.audio.speech.create(
                        model="castilian-24l-q8",
                        voice="alba",
                        input="Hola mundo",
                        speed=2.0,
                    )
                assert exc_info.value.status_code == 422
                error_body = exc_info.value.body
                assert isinstance(error_body, dict)
                inner_error = error_body["error"] if "error" in error_body else error_body
                assert inner_error["code"] == "unsupported_parameter"
                assert inner_error["param"] == "speed"
            finally:
                await client.close()

        async def _sync_sdk() -> None:
            def _call() -> bytes:
                client = OpenAI(
                    api_key="test-key",
                    base_url=f"{base_url}/v1",
                    max_retries=0,
                )
                try:
                    return client.audio.speech.create(
                        model="castilian-24l",
                        voice="alba",
                        input="Hola mundo",
                        response_format="pcm",
                    ).content
                finally:
                    client.close()

            audio = await asyncio.to_thread(_call)
            assert not audio.startswith(b"RIFF")
            assert len(audio) == 2 * 4800

        asyncio.run(_async_sdk())
        asyncio.run(_sync_sdk())

        # Local LiteLLM-style pass-through proxy (litellm itself is intentionally
        # not a dev dependency; the OpenAI provider forwards and preserves status).
        proxy = FastAPI()

        @proxy.get("/health")
        async def _proxy_health() -> dict[str, str]:
            return {"status": "ok"}

        @proxy.post("/v1/audio/speech")
        async def _proxy(request: Request) -> Response:
            body = await request.json()
            async with httpx.AsyncClient(timeout=10.0) as client:
                upstream = await client.post(
                    f"{base_url}/v1/audio/speech",
                    json=body,
                )
            return Response(
                content=upstream.content,
                status_code=upstream.status_code,
                headers={"content-type": upstream.headers.get("content-type", "application/json")},
            )

        with _run_app(proxy) as proxy_url:
            ok = httpx.post(
                f"{proxy_url}/v1/audio/speech",
                json=_speech_payload(),
                timeout=10.0,
            )
            assert ok.status_code == 200
            assert ok.content[:4] == b"RIFF"
            rejected = httpx.post(
                f"{proxy_url}/v1/audio/speech",
                json=_speech_payload(speed=2.0),
                timeout=10.0,
            )
            assert rejected.status_code == 422
            assert rejected.json()["error"]["code"] == "unsupported_parameter"


def test_intra_stream_failure_closes_stream_and_increments_metric(tmp_path: Path) -> None:
    with _speech_server(
        tmp_path,
        config_overrides={
            "pcm_delay_s": 0.02,
            "chunk_delay_s": 0.05,
            "chunks": 4,
            "chunk_size": 4800,
            "fail_after_first_chunk": True,
        },
    ) as (base_url, _config, _engine, _settings):
        metrics_before = httpx.get(f"{base_url}/metrics", timeout=5.0).text
        before = _metric_value(
            metrics_before,
            "voxforge_engine_errors_total",
            'code="engine_unavailable"',
        )
        received = bytearray()
        failure: BaseException | None = None
        with httpx.Client(timeout=10.0) as client:
            with client.stream(
                "POST",
                f"{base_url}/v1/audio/speech",
                json=_speech_payload(),
            ) as response:
                assert response.status_code == 200
                try:
                    for chunk in response.iter_bytes():
                        received.extend(chunk)
                except httpx.HTTPError as exc:
                    failure = exc
        # The chunked stream was closed abruptly after the first chunk, so the
        # client sees an incomplete body (httpx may surface a protocol error or
        # simply end early depending on the transport).
        assert failure is not None or len(received) < 44 + 4 * 4800
        assert len(received) > 44
        assert len(received) < 44 + 4 * 4800
        metrics_after = httpx.get(f"{base_url}/metrics", timeout=5.0).text
        after = _metric_value(
            metrics_after,
            "voxforge_engine_errors_total",
            'code="engine_unavailable"',
        )
        assert after == before + 1.0


def test_client_disconnect_cancels_worker_and_next_request_succeeds(tmp_path: Path) -> None:
    with _speech_server(
        tmp_path,
        config_overrides={
            "pcm_delay_s": 0.02,
            "chunk_delay_s": 0.03,
            "chunks": 40,
            "chunk_size": 32768,
        },
    ) as (base_url, config, _engine, _settings):
        with httpx.Client(timeout=10.0) as client:
            with client.stream(
                "POST",
                f"{base_url}/v1/audio/speech",
                json=_speech_payload(),
            ) as response:
                assert response.status_code == 200
                iterator = response.iter_bytes()
                first = next(iterator)
                assert len(first) > 44
            asyncio.run(_wait_for_event(config, "stopped", timeout_s=3.0))

        config.write_text(
            json.dumps(
                {
                    "pcm_delay_s": 0.0,
                    "chunk_delay_s": 0.0,
                    "chunks": 2,
                    "chunk_size": 4800,
                }
            ),
            encoding="utf-8",
        )
        follow_up = httpx.post(
            f"{base_url}/v1/audio/speech",
            json=_speech_payload(),
            timeout=10.0,
        )
        assert follow_up.status_code == 200
        assert follow_up.content[:4] == b"RIFF"
        assert len(follow_up.content) == 44 + 2 * 4800


def test_slow_reader_drain_timeout_frees_worker(tmp_path: Path) -> None:
    with _speech_server(
        tmp_path,
        drain_timeout_s=0.25,
        config_overrides={
            "pcm_delay_s": 0.02,
            "chunk_delay_s": 0.01,
            "chunks": 40,
            "chunk_size": 524288,
        },
    ) as (base_url, config, _engine, _settings):
        with httpx.Client(timeout=10.0) as client:
            request = client.build_request(
                "POST",
                f"{base_url}/v1/audio/speech",
                json=_speech_payload(),
            )
            response = client.send(request, stream=True)
            assert response.status_code == 200
            # Deliberately do not read the response body: the server-side drain
            # timeout must close the upstream connection and free the worker.
            asyncio.run(_wait_for_event(config, "stopped", timeout_s=4.0))
            with contextlib.suppress(Exception):
                response.close()

        config.write_text(
            json.dumps(
                {
                    "pcm_delay_s": 0.0,
                    "chunk_delay_s": 0.0,
                    "chunks": 2,
                    "chunk_size": 4800,
                }
            ),
            encoding="utf-8",
        )
        follow_up = httpx.post(
            f"{base_url}/v1/audio/speech",
            json=_speech_payload(),
            timeout=10.0,
        )
        assert follow_up.status_code == 200
        assert follow_up.content[:4] == b"RIFF"
        assert len(follow_up.content) == 44 + 2 * 4800
