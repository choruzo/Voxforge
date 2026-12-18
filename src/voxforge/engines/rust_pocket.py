"""Out-of-process adapter for the official Rust ``pocket-tts serve`` worker."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import signal
import socket
import time
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from voxforge.engines.base import (
    EngineCapabilities,
    EngineRunMetrics,
    EngineTimeoutError,
    EngineUnavailableError,
    SynthesisCancelledError,
    SynthesisChunk,
    SynthesisRequest,
    ValidationError,
    VoxforgeError,
)
from voxforge.voices.catalog import (
    MODEL_SPECS,
    VoiceCompatibilityError,
    is_excluded_voice,
    sha256_file,
    validate_voice_manifest,
)

GENERATED_RE = re.compile(r"Generated:\s*(\d+)\s*ms of audio in\s*(\d+)\s*ms")
WAV_HEADER_SIZE = 44
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def validate_internal_voice_url(voice_url: str) -> None:
    """Fail closed unless ``voice_url`` targets our own loopback voice endpoint."""

    try:
        parsed = urlsplit(voice_url)
    except ValueError as exc:
        raise ValidationError(
            "voice_url must be a local /internal/voices/*.safetensors URL",
            code="invalid_voice_url",
            param="voice",
        ) from exc
    path = parsed.path
    prefix = "/internal/voices/"
    invalid = (
        parsed.scheme != "http"
        or parsed.hostname not in LOOPBACK_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query != ""
        or parsed.fragment != ""
        or ".." in voice_url
        or "\\" in voice_url
        or not path.startswith(prefix)
        or not path.endswith(".safetensors")
        or path.count("/") != 3
    )
    filename = path[len(prefix) :] if path.startswith(prefix) else ""
    if (
        invalid
        or not filename
        or filename in {".safetensors"}
        or "/" in filename
        or "\\" in filename
        or ".." in filename
    ):
        raise ValidationError(
            "voice_url must be a local /internal/voices/*.safetensors URL",
            code="invalid_voice_url",
            param="voice",
        )


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def read_proc_status(pid: int) -> dict[str, float | int]:
    """Read VmHWM, VmRSS and Threads from ``/proc/<pid>/status`` when available."""

    result: dict[str, float | int] = {}
    try:
        text = Path(f"/proc/{pid}/status").read_text(encoding="utf-8")
    except OSError:
        return result
    for line in text.splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        if key == "VmHWM":
            parts = value.split()
            if parts and parts[0].isdigit():
                result["rss_peak_mb"] = int(parts[0]) / 1024.0
        elif key == "VmRSS":
            parts = value.split()
            if parts and parts[0].isdigit():
                result["rss_steady_mb"] = int(parts[0]) / 1024.0
        elif key == "Threads":
            parts = value.split()
            if parts and parts[0].isdigit():
                result["threads"] = int(parts[0])
    return result


class RustPocketEngine:
    """Manage one resident ``pocket-tts serve`` child process and its HTTP API."""

    def __init__(
        self,
        *,
        binary_path: Path,
        config_path: Path,
        default_voice_path: Path,
        model_id: str = "castilian-24l",
        quant: str = "q8_0",
        voice_id: str | None = None,
        model_weights_sha256: str | None = None,
        voice_manifest_path: Path | None = None,
        rayon_num_threads: int = 4,
        seed: int = 1234,
        idle_timeout_s: float = 300.0,
        start_timeout_s: float = 30.0,
        stream_drain_timeout_s: float = 10.0,
        offline_mode: bool = True,
        models: Sequence[str] | None = None,
        host: str = "127.0.0.1",
        sample_rate: int = 24000,
    ) -> None:
        if quant not in {"q8_0", "fp32"}:
            raise ValidationError(
                "unsupported quantization; expected 'q8_0' or 'fp32'",
                code="unsupported_parameter",
                param="quant",
            )
        if host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValidationError(
                "the Rust worker must bind to loopback", code="unsupported_parameter"
            )
        self.binary_path = binary_path
        self.config_path = config_path
        self.default_voice_path = default_voice_path
        self.model_id = model_id
        self.quant = quant
        if voice_id is not None:
            self.default_voice_id = voice_id
        elif model_id in MODEL_SPECS:
            self.default_voice_id = MODEL_SPECS[model_id].default_voice_id
        else:
            self.default_voice_id = "alba"
        self.voice_id = self.default_voice_id
        self.model_weights_sha256 = model_weights_sha256
        self.voice_manifest_path = voice_manifest_path
        self.rayon_num_threads = rayon_num_threads
        self.seed = seed
        self.idle_timeout_s = idle_timeout_s
        self.start_timeout_s = start_timeout_s
        self.stream_drain_timeout_s = stream_drain_timeout_s
        self.offline_mode = offline_mode
        self.host = host
        self.sample_rate = sample_rate
        spec_models: tuple[str, ...]
        if models is not None:
            spec_models = tuple(models)
        elif model_id in MODEL_SPECS:
            spec = MODEL_SPECS[model_id]
            spec_models = (spec.model_id, *spec.aliases)
        else:
            spec_models = (model_id,)
        self._models = spec_models
        self.id = f"rust-pocket-{model_id}-{quant}"
        self.capabilities = EngineCapabilities(
            supports_streaming=True,
            supports_voice_cloning=False,
            supports_quantization=True,
            sample_rate=sample_rate,
            max_concurrency_per_worker=1,
            supports_cancel=True,
            supported_languages=("es-ES",),
            models=spec_models,
            device="cpu",
        )

        self._proc: asyncio.subprocess.Process | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._idle_task: asyncio.Task[None] | None = None
        self._port: int | None = None
        self._generation_lock = asyncio.Lock()
        self._active_requests = 0
        self._last_used = 0.0
        self._active_gen_lines: list[tuple[int, int]] | None = None
        self._active_response: httpx.Response | None = None
        self._active_client: httpx.AsyncClient | None = None
        self._cancel_requested = False
        self._last_metrics = EngineRunMetrics()

    @property
    def worker_url(self) -> str | None:
        if self._port is None:
            return None
        return f"http://127.0.0.1:{self._port}"

    def last_metrics(self) -> EngineRunMetrics:
        return self._last_metrics

    def verify_voice_compatibility(self) -> None:
        """Verify F-01: voice state must match the loaded model weights and config."""

        if self.voice_manifest_path is not None:
            if not self.voice_manifest_path.exists():
                raise VoiceCompatibilityError(
                    "voice manifest is required to verify voice/model compatibility"
                )
            try:
                manifest = json.loads(self.voice_manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise VoiceCompatibilityError(f"invalid voice manifest: {exc}") from exc
            if not isinstance(manifest, dict):
                raise VoiceCompatibilityError("invalid voice manifest: object expected")
            state_path = self.default_voice_path
            validate_voice_manifest(
                manifest,
                expected_model_weights_sha256=self.model_weights_sha256,
                expected_voice_id=self.default_voice_id,
                expected_model_id=self.model_id,
                voice_state_path=state_path,
            )
            expected_local_config_sha = manifest.get("local_config_sha256")
            if expected_local_config_sha is not None and self.config_path.exists():
                if sha256_file(self.config_path) != str(expected_local_config_sha):
                    raise VoiceCompatibilityError(
                        "local engine config SHA-256 does not match the voice manifest"
                    )
        if is_excluded_voice(self.default_voice_id):
            raise VoiceCompatibilityError("default voice is excluded by licence policy")

    def _validate_local_artifacts(self) -> None:
        if not self.binary_path.exists() or not os.access(self.binary_path, os.X_OK):
            raise EngineUnavailableError("pocket-tts binary is not installed")
        if not self.config_path.exists():
            raise EngineUnavailableError("engine config is not installed")
        if not self.default_voice_path.exists():
            raise EngineUnavailableError("default voice state is not installed")
        try:
            config_text = self.config_path.read_text(encoding="utf-8").lower()
        except OSError as exc:
            raise EngineUnavailableError("engine config cannot be read") from exc
        for marker in ("hf://", "http://", "https://"):
            if marker in config_text:
                raise EngineUnavailableError(
                    "engine config must be fully local and offline", code="engine_unavailable"
                )

    def _build_command(self, port: int) -> list[str]:
        command = [
            str(self.binary_path),
            "serve",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--config",
            str(self.config_path),
            "--default-voice",
            str(self.default_voice_path),
        ]
        if self.quant == "q8_0":
            command.append("--quantize")
        return command

    def _worker_env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["RAYON_NUM_THREADS"] = str(self.rayon_num_threads)
        env["POCKET_TTS_SEED"] = str(self.seed)
        if self.offline_mode:
            env["HF_HUB_OFFLINE"] = "1"
            env["TRANSFORMERS_OFFLINE"] = "1"
            env["HF_HUB_DISABLE_TELEMETRY"] = "1"
        env.pop("HF_TOKEN", None)
        env.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
        return env

    async def _read_stderr(self, stream: asyncio.StreamReader | None) -> None:
        if stream is None:
            return
        while True:
            try:
                raw = await stream.readline()
            except (asyncio.CancelledError, ValueError):
                return
            if not raw:
                return
            line = raw.decode("utf-8", errors="replace")
            match = GENERATED_RE.search(line)
            if match:
                audio_ms = int(match.group(1))
                gen_ms = int(match.group(2))
                if self._active_gen_lines is not None:
                    self._active_gen_lines.append((audio_ms, gen_ms))

    async def _start_worker_locked(self) -> None:
        self.verify_voice_compatibility()
        self._validate_local_artifacts()
        port = _find_free_port()
        command = self._build_command(port)
        try:
            proc = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
                env=self._worker_env(),
                start_new_session=True,
            )
        except OSError as exc:
            raise EngineUnavailableError("cannot start the pocket-tts worker") from exc
        self._proc = proc
        self._port = port
        self._stderr_task = asyncio.create_task(self._read_stderr(proc.stderr))
        deadline = time.monotonic() + self.start_timeout_s
        health_url = f"http://127.0.0.1:{port}/health"
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(connect=0.5, read=0.5, write=0.5, pool=0.5),
                trust_env=False,
            ) as client:
                while time.monotonic() < deadline:
                    if proc.returncode is not None:
                        await self._stop_worker_locked()
                        raise EngineUnavailableError("pocket-tts worker exited during startup")
                    try:
                        response = await client.get(health_url)
                        if response.status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    await asyncio.sleep(0.05)
                else:
                    await self._stop_worker_locked()
                    raise EngineTimeoutError("pocket-tts worker did not become healthy in time")
        except EngineTimeoutError:
            raise
        except EngineUnavailableError:
            raise
        except Exception:
            await self._stop_worker_locked()
            raise
        self._last_used = time.monotonic()
        self._schedule_idle_shutdown()

    async def _ensure_started_locked(self) -> None:
        if self._proc is not None and self._proc.returncode is None:
            return
        if self._proc is not None:
            # Substitute a dead worker before the next request.
            await self._stop_worker_locked()
        await self._start_worker_locked()

    async def _stop_worker_locked(self) -> None:
        if (
            self._idle_task is not None
            and self._idle_task is not asyncio.current_task()
            and not self._idle_task.done()
        ):
            self._idle_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._idle_task
        self._idle_task = None
        proc = self._proc
        self._proc = None
        self._port = None
        self._active_response = None
        self._active_client = None
        if proc is not None:
            if proc.returncode is None:
                with contextlib.suppress(ProcessLookupError, OSError):
                    os.killpg(proc.pid, signal.SIGTERM)
                try:
                    await asyncio.wait_for(proc.wait(), timeout=5.0)
                except TimeoutError:
                    with contextlib.suppress(ProcessLookupError, OSError):
                        os.killpg(proc.pid, signal.SIGKILL)
                    with contextlib.suppress(Exception):
                        await asyncio.wait_for(proc.wait(), timeout=5.0)
            else:
                with contextlib.suppress(Exception):
                    await proc.wait()
        stderr_task = self._stderr_task
        self._stderr_task = None
        if stderr_task is not None:
            stderr_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await stderr_task
        if proc is not None and proc.stderr is not None:
            with contextlib.suppress(Exception):
                proc.stderr.feed_eof()

    def _schedule_idle_shutdown(self) -> None:
        if self.idle_timeout_s <= 0 or self._proc is None:
            return
        if self._idle_task is not None and not self._idle_task.done():
            self._idle_task.cancel()
        self._idle_task = asyncio.create_task(self._idle_reaper())

    async def _idle_reaper(self) -> None:
        try:
            await asyncio.sleep(self.idle_timeout_s)
            async with self._generation_lock:
                if (
                    self._active_requests == 0
                    and time.monotonic() - self._last_used >= self.idle_timeout_s * 0.9
                ):
                    await self._stop_worker_locked()
        except asyncio.CancelledError:
            return

    async def ensure_ready(self) -> None:
        async with self._generation_lock:
            await self._ensure_started_locked()
            await self._probe_health_locked()
            self._refresh_proc_metrics(None)

    async def _probe_health_locked(self) -> bool:
        if self._proc is None or self._proc.returncode is not None or self._port is None:
            return False
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(connect=0.5, read=1.0, write=0.5, pool=0.5),
                trust_env=False,
            ) as client:
                response = await client.get(f"http://127.0.0.1:{self._port}/health")
            return response.status_code == 200
        except httpx.HTTPError:
            return False

    async def health(self) -> bool:
        return await self._probe_health_locked()

    def _refresh_proc_metrics(self, metrics: EngineRunMetrics | None) -> None:
        proc = self._proc
        if proc is None or proc.returncode is not None:
            return
        status = read_proc_status(proc.pid)
        if metrics is None:
            metrics = self._last_metrics
        peak = status.get("rss_peak_mb")
        steady = status.get("rss_steady_mb")
        threads = status.get("threads")
        if isinstance(peak, float):
            metrics.rss_peak_mb = peak
        if isinstance(steady, float):
            metrics.rss_steady_mb = steady
        if isinstance(threads, int):
            metrics.threads = threads

    async def cancel(self, request_id: str | None = None) -> None:
        _ = request_id
        self._cancel_requested = True
        resp = self._active_response
        client = self._active_client
        if resp is not None:
            with contextlib.suppress(Exception):
                await resp.aclose()
        if client is not None:
            with contextlib.suppress(Exception):
                await client.aclose()

    def _map_stream_error(self, exc: BaseException, *, drained: bool) -> VoxforgeError:
        if drained:
            return EngineTimeoutError(
                "stream drain timeout expired; upstream worker connection closed",
                code="engine_timeout",
            )
        if self._cancel_requested:
            return SynthesisCancelledError("synthesis cancelled", code="cancelled")
        if isinstance(exc, asyncio.CancelledError):
            return SynthesisCancelledError("synthesis cancelled", code="cancelled")
        return EngineUnavailableError("worker stream failed", code="engine_unavailable")

    async def synthesize_stream(self, request: SynthesisRequest) -> AsyncIterator[SynthesisChunk]:
        if request.response_format not in {"wav", "pcm"}:
            raise ValidationError(
                "unsupported response format",
                code="unsupported_response_format",
                param="response_format",
            )
        if request.voice_url:
            validate_internal_voice_url(request.voice_url)
        async with self._generation_lock:
            await self._ensure_started_locked()
            if self._idle_task is not None and not self._idle_task.done():
                self._idle_task.cancel()
            self._active_requests += 1
            self._cancel_requested = False
            if request.started_at is not None:
                started = request.started_at
            else:
                started = time.perf_counter()
            metrics = EngineRunMetrics()
            self._active_gen_lines = []
            self._last_used = time.monotonic()
            self._refresh_proc_metrics(metrics)
            failed: VoxforgeError | None = None
            try:
                async for chunk in self._stream_from_worker(request, metrics, started):
                    yield chunk
                # Give the stderr reader a chance to drain the last metrics line.
                await asyncio.sleep(0.02)
            except VoxforgeError as exc:
                failed = exc
                raise
            finally:
                self._active_requests -= 1
                self._last_used = time.monotonic()
                self._active_response = None
                self._active_client = None
                lines = list(self._active_gen_lines or [])
                self._active_gen_lines = None
                if lines:
                    audio_total = sum(audio for audio, _gen in lines)
                    gen_total = sum(gen for _audio, gen in lines)
                    metrics.internal_audio_ms_total = audio_total
                    metrics.internal_gen_ms_total = gen_total
                    if audio_total > 0 and gen_total > 0:
                        metrics.internal_rtf = gen_total / audio_total
                        metrics.internal_rtfx = audio_total / gen_total
                metrics.wall_time_s = time.perf_counter() - started
                self._refresh_proc_metrics(metrics)
                if failed is not None:
                    metrics.extra["error_code"] = failed.code
                self._last_metrics = metrics
                self._schedule_idle_shutdown()

    async def _stream_from_worker(
        self,
        request: SynthesisRequest,
        metrics: EngineRunMetrics,
        started: float,
    ) -> AsyncIterator[SynthesisChunk]:
        if self._port is None:
            raise EngineUnavailableError("worker is not started")
        url = f"http://127.0.0.1:{self._port}/tts"
        form: dict[str, str] = {"text": request.text}
        if request.voice_url:
            validate_internal_voice_url(request.voice_url)
            form["voice_url"] = request.voice_url
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=5.0, read=None, write=10.0, pool=5.0),
            trust_env=False,
        )
        self._active_client = client
        response: httpx.Response | None = None
        state: dict[str, Any] = {
            "awaiting_pull": False,
            "yield_time": 0.0,
            "drain_expired": False,
            "closed": False,
            "last_progress": time.monotonic(),
        }
        watchdog: asyncio.Task[None] | None = None

        async def _abort_upstream() -> None:
            nonlocal response
            if response is not None:
                with contextlib.suppress(Exception):
                    await response.aclose()
            with contextlib.suppress(Exception):
                await client.aclose()

        async def _watchdog() -> None:
            interval = max(0.01, min(0.05, self.stream_drain_timeout_s / 4))
            while not state["closed"]:
                await asyncio.sleep(interval)
                if state["closed"]:
                    break
                now = time.monotonic()
                stalled_consumer = (
                    state["awaiting_pull"]
                    and now - float(state["yield_time"]) > self.stream_drain_timeout_s
                )
                stalled_worker = now - float(state["last_progress"]) > self.stream_drain_timeout_s
                if stalled_consumer or stalled_worker:
                    state["drain_expired"] = True
                    await _abort_upstream()
                    break

        header = bytearray()
        header_complete = False
        header_bytes = b""
        pcm_seen = False
        pcm_bytes = 0
        sequence = 0
        try:
            response = await client.send(
                client.build_request("POST", url, data=form),
                stream=True,
            )
            self._active_response = response
            if response.status_code != 200:
                with contextlib.suppress(Exception):
                    await response.aread()
                raise EngineUnavailableError(
                    f"worker returned HTTP {response.status_code}",
                    code="engine_unavailable",
                )
            watchdog = asyncio.create_task(_watchdog())
            try:
                async for raw in response.aiter_raw():
                    if not raw:
                        continue
                    state["last_progress"] = time.monotonic()
                    data = raw
                    if not header_complete:
                        header.extend(data)
                        if len(header) < WAV_HEADER_SIZE:
                            continue
                        header_bytes = bytes(header[:WAV_HEADER_SIZE])
                        data = bytes(header[WAV_HEADER_SIZE:])
                        header_complete = True
                        if not data:
                            continue
                    pcm_bytes += len(data)
                    now = time.perf_counter()
                    if not pcm_seen:
                        pcm_seen = True
                        metrics.ttfa_s = now - started
                        metrics.audio_duration_s = pcm_bytes / (self.sample_rate * 2)
                        self._refresh_proc_metrics(metrics)
                        output = header_bytes + data if request.response_format == "wav" else data
                        state["awaiting_pull"] = True
                        state["yield_time"] = time.monotonic()
                        yield SynthesisChunk(
                            data=output,
                            sequence=sequence,
                            contains_audio=True,
                            ttfa_s=metrics.ttfa_s,
                        )
                        state["awaiting_pull"] = False
                        sequence += 1
                        self._refresh_proc_metrics(metrics)
                    else:
                        metrics.audio_duration_s = pcm_bytes / (self.sample_rate * 2)
                        state["awaiting_pull"] = True
                        state["yield_time"] = time.monotonic()
                        yield SynthesisChunk(
                            data=data,
                            sequence=sequence,
                            contains_audio=True,
                            ttfa_s=metrics.ttfa_s,
                        )
                        state["awaiting_pull"] = False
                        sequence += 1
                        self._refresh_proc_metrics(metrics)
            except (httpx.HTTPError, RuntimeError, OSError) as exc:
                raise self._map_stream_error(exc, drained=bool(state["drain_expired"])) from exc
            if state["drain_expired"]:
                raise EngineTimeoutError(
                    "stream drain timeout expired; upstream worker connection closed",
                    code="engine_timeout",
                )
            if self._cancel_requested:
                raise SynthesisCancelledError("synthesis cancelled", code="cancelled")
            if not pcm_seen:
                raise EngineUnavailableError("worker produced no PCM audio")
        except (httpx.HTTPError, OSError) as exc:
            raise self._map_stream_error(exc, drained=bool(state["drain_expired"])) from exc
        except asyncio.CancelledError:
            raise SynthesisCancelledError("synthesis cancelled", code="cancelled") from None
        finally:
            state["closed"] = True
            if watchdog is not None:
                watchdog.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await watchdog
            await _abort_upstream()

    async def close(self) -> None:
        async with self._generation_lock:
            await self._stop_worker_locked()
