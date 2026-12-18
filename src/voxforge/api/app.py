"""FastAPI application for Voxforge's M1 prototype."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from voxforge import __version__
from voxforge.api.errors import APIError, error_response, install_error_handlers
from voxforge.config import Settings
from voxforge.engines.base import (
    EngineTimeoutError,
    SynthesisCancelledError,
    SynthesisChunk,
    SynthesisRequest,
    Synthesizer,
    VoxforgeError,
    aclose_stream,
)
from voxforge.engines.registry import EngineNotFound, EngineRegistry, build_registry
from voxforge.observability.metrics import (
    observe_engine_error,
    observe_request,
    render_metrics,
)
from voxforge.synthesis.service import SynthesisService
from voxforge.text_norm import (
    PronunciationDictionary,
    load_dictionary,
    normalize_spanish,
)
from voxforge.voices.catalog import (
    VoiceCatalog,
    VoiceNotAllowedError,
    resolve_model_spec,
)

COUNTED_ROUTES = {
    "/health",
    "/ready",
    "/metrics",
    "/api/v1/text/normalize",
    "/v1/audio/speech",
}


class SpeechRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str
    input: str
    voice: str
    response_format: str = "wav"
    speed: float = 1.0
    instructions: str | None = None
    stream_format: str | None = "audio"
    language: str | None = None


class NormalizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    enabled: bool = True


class AudioStreamingResponse(Response):
    """Streaming chunked audio response with headers sent only after first PCM.

    Once HTTP 200 headers are sent, a failure cannot become a JSON error: the
    ASGI call raises without sending the terminating chunk, so the server closes
    the connection abruptly; the caller records the Prometheus error metric.
    """

    def __init__(
        self,
        *,
        first_chunk: SynthesisChunk,
        stream: AsyncIterator[SynthesisChunk],
        headers: dict[str, str],
        media_type: str,
        drain_timeout_s: float,
    ) -> None:
        super().__init__(content=b"", status_code=200, headers=headers, media_type=media_type)
        # A streaming chunked response must not advertise a Content-Length.
        self.raw_headers = [
            (key, value) for key, value in self.raw_headers if key.lower() != b"content-length"
        ]
        self.first_chunk = first_chunk
        self.stream = stream
        self.drain_timeout_s = drain_timeout_s

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        await send(
            {
                "type": "http.response.start",
                "status": self.status_code,
                "headers": self.raw_headers,
            }
        )
        disconnected = asyncio.Event()

        async def _listen_for_disconnect() -> None:
            try:
                while True:
                    message = await receive()
                    if message.get("type") == "http.disconnect":
                        disconnected.set()
                        return
            except (asyncio.CancelledError, Exception):
                return

        listener = asyncio.create_task(_listen_for_disconnect())

        async def _send_with_drain(body: bytes, *, more_body: bool) -> None:
            try:
                await asyncio.wait_for(
                    send(
                        {
                            "type": "http.response.body",
                            "body": body,
                            "more_body": more_body,
                        }
                    ),
                    timeout=self.drain_timeout_s,
                )
            except TimeoutError as exc:
                raise EngineTimeoutError(
                    "stream drain timeout expired for slow reader",
                    code="engine_timeout",
                ) from exc

        try:
            await _send_with_drain(self.first_chunk.data, more_body=True)
            async for chunk in self.stream:
                if disconnected.is_set():
                    raise SynthesisCancelledError("client disconnected", code="cancelled")
                await _send_with_drain(chunk.data, more_body=True)
            await _send_with_drain(b"", more_body=False)
        except SynthesisCancelledError:
            raise
        except VoxforgeError as exc:
            observe_engine_error(exc.code)
            raise
        except asyncio.CancelledError:
            raise
        except Exception:
            if not disconnected.is_set():
                observe_engine_error("internal_error")
            raise
        finally:
            listener.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await listener
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await aclose_stream(self.stream)


def _route_label(path: str) -> str:
    if path in COUNTED_ROUTES:
        return path
    if path.startswith("/internal/voices/"):
        return "/internal/voices/{name}"
    return "other"


def create_app(
    settings: Settings | None = None,
    *,
    registry: EngineRegistry | None = None,
    engine: Synthesizer | None = None,
    catalog: VoiceCatalog | None = None,
    dictionary: PronunciationDictionary | None = None,
) -> FastAPI:
    cfg = settings or Settings()
    artifacts_dir = cfg.artifacts_dir.expanduser()
    active_catalog = catalog or VoiceCatalog(
        artifacts_dir=artifacts_dir,
        enable_cloning=cfg.enable_voice_cloning,
    )

    if registry is None:
        if engine is not None:
            registry = EngineRegistry()
            models = engine.capabilities.models or (
                cfg.default_model,
                cfg.default_model + "-q8",
            )
            registry.register(engine, models=models)
            if registry.contains(cfg.default_model):
                registry.set_default_model(cfg.default_model)
            else:
                registry.set_default_model(models[0])
        else:
            registry = build_registry(cfg, active_catalog)

    normalizer_dictionary = (
        dictionary if dictionary is not None else load_dictionary(cfg.custom_dictionary_path)
    )

    services: dict[str, SynthesisService] = {}

    def service_for(active_engine: Synthesizer) -> SynthesisService:
        service = services.get(active_engine.id)
        if service is None:
            service = SynthesisService(
                cfg,
                active_engine,
                active_catalog,
                dictionary=normalizer_dictionary,
            )
            services[active_engine.id] = service
        return service

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await registry.close()

    app = FastAPI(
        title="Voxforge",
        version=__version__,
        description=(
            "Local CPU-first European Spanish text-to-speech. "
            "POST /v1/audio/speech implements a strict subset of the OpenAI speech contract."
        ),
        docs_url="/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.catalog = active_catalog
    app.state.registry = registry
    app.state.dictionary = normalizer_dictionary
    app.state.services = services
    install_error_handlers(app)

    @app.middleware("http")
    async def _count_requests(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        observe_request(_route_label(request.url.path), response.status_code)
        return response

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    async def ready() -> JSONResponse:
        active_engine: Synthesizer | None = None
        reason: str | None = None
        message: str | None = None
        ok = False
        try:
            spec = resolve_model_spec(cfg.default_model)
            active_catalog.validate_voice(
                cfg.default_voice,
                model_id=spec.model_id,
                model_weights_sha256=spec.model_weights_sha256,
            )
            active_engine = registry.get(cfg.default_model)
            ensure_ready = getattr(active_engine, "ensure_ready", None)
            if ensure_ready is not None:
                await ensure_ready()
            health_ok = await active_engine.health()
            if not health_ok:
                reason = "engine_unavailable"
                message = "Engine health check failed"
            else:
                ok = True
        except KeyError:
            reason = "model_not_found"
            message = "Default model is not configured"
        except VoxforgeError as exc:
            reason = exc.code
            message = exc.message
        except Exception:
            reason = "engine_unavailable"
            message = "Readiness check failed"
        payload: dict[str, Any] = {
            "ready": ok,
            "model": cfg.default_model,
            "engine": active_engine.id if active_engine is not None else None,
            "voices": list(active_catalog.ids()),
        }
        if reason is not None:
            payload["reason"] = reason
            payload["message"] = message
        return JSONResponse(status_code=200 if ok else 503, content=payload)

    @app.get("/metrics")
    async def metrics() -> Response:
        payload, content_type = render_metrics()
        return Response(content=payload, media_type=content_type)

    @app.post("/api/v1/text/normalize")
    async def text_normalize(payload: NormalizeRequest) -> dict[str, Any]:
        result = normalize_spanish(
            payload.text,
            dictionary=normalizer_dictionary,
            enabled=payload.enabled,
        )
        return {
            "normalized_text": result.normalized_text,
            "applied_rules": result.applied_rules,
            "version": result.version,
            "warnings": result.warnings,
            "chunks": result.chunks,
        }

    @app.post("/v1/audio/speech")
    async def speech(payload: SpeechRequest, request: Request) -> Response:
        started = time.perf_counter()
        if not registry.contains(payload.model):
            raise APIError(
                404,
                "model_not_found",
                f"Unknown model '{payload.model}'",
                param="model",
            )
        if payload.response_format not in {"wav", "pcm"}:
            raise APIError(
                422,
                "unsupported_response_format",
                "response_format must be 'wav' or 'pcm'",
                param="response_format",
            )
        if payload.speed != 1.0:
            raise APIError(
                422,
                "unsupported_parameter",
                "speed must be 1.0 in this version",
                param="speed",
            )
        if payload.instructions is not None and payload.instructions.strip():
            raise APIError(
                422,
                "unsupported_parameter",
                "instructions are not supported in this version",
                param="instructions",
            )
        if payload.stream_format not in {None, "audio"}:
            raise APIError(
                422,
                "unsupported_parameter",
                "stream_format must be 'audio' or omitted",
                param="stream_format",
            )
        if payload.language is not None and payload.language != "es-ES":
            raise APIError(
                422,
                "unsupported_language",
                "only es-ES is supported",
                param="language",
            )
        if not payload.input.strip():
            raise APIError(
                422,
                "invalid_input",
                "input must be a non-empty string",
                param="input",
            )
        if len(payload.input) > cfg.max_input_chars:
            raise APIError(
                422,
                "invalid_input",
                "input exceeds the configured maximum length",
                param="input",
            )

        active_engine = registry.get(payload.model)
        service = service_for(active_engine)
        synthesis_request = SynthesisRequest(
            text=payload.input,
            voice=payload.voice,
            model=payload.model,
            quant=getattr(active_engine, "quant", cfg.default_quant),
            response_format="wav" if payload.response_format == "wav" else "pcm",
            started_at=started,
        )
        # Never derive the internal voice URL from the client-supplied Host header:
        # that would allow SSRF against an arbitrary host. Always use local loopback
        # and the bound server port when the server is listening on loopback.
        server = request.scope.get("server")
        server_port = cfg.port
        server_host = ""
        if server is not None and len(server) >= 2:
            server_host = str(server[0]).strip("[]")
            if server_host in {"127.0.0.1", "localhost", "::1"} and isinstance(server[1], int):
                server_port = int(server[1])
        cfg_host = cfg.host.strip("[]")
        voice_host = "[::1]" if server_host == "::1" or cfg_host == "::1" else "127.0.0.1"
        voice_url_base = f"http://{voice_host}:{server_port}"
        stream = service.stream(synthesis_request, voice_url_base=voice_url_base)
        try:
            first_chunk = await anext(stream)
        except StopAsyncIteration as exc:
            raise APIError(
                503,
                "engine_unavailable",
                "Engine produced no audio",
            ) from exc
        except VoxforgeError:
            with contextlib.suppress(Exception):
                await aclose_stream(stream)
            raise
        ttfa_ms = max(0, int(round((time.perf_counter() - started) * 1000)))
        headers = {
            "X-Voxforge-Engine": active_engine.id,
            "X-Voxforge-Model": payload.model,
            "X-Voxforge-TTFA-Ms": str(ttfa_ms),
            "Cache-Control": "no-store",
        }
        media_type = "audio/wav" if payload.response_format == "wav" else "audio/pcm"
        return AudioStreamingResponse(
            first_chunk=first_chunk,
            stream=stream,
            headers=headers,
            media_type=media_type,
            drain_timeout_s=cfg.stream_drain_timeout_s,
        )

    @app.get("/internal/voices/{name}")
    async def internal_voice(name: str, request: Request) -> Response:
        client_host = request.client.host if request.client is not None else ""
        allowed_hosts = {"127.0.0.1", "::1", "localhost", "testclient"}
        if not cfg.is_loopback or client_host not in allowed_hosts:
            raise APIError(
                403,
                "forbidden",
                "internal voice endpoint is restricted to loopback clients",
            )
        if not name.endswith(".safetensors") or "/" in name or "\\" in name or ".." in name:
            raise APIError(404, "unsupported_voice", "Unknown voice state")
        voice_id = name[: -len(".safetensors")]
        try:
            entry = active_catalog.get(voice_id)
        except VoiceNotAllowedError as exc:
            raise APIError(404, "unsupported_voice", "Unknown voice state") from exc
        if entry.voice_state_path is None or not entry.voice_state_path.exists():
            raise APIError(404, "unsupported_voice", "Voice state is not installed")
        root = artifacts_dir.resolve()
        candidate = entry.voice_state_path.resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise APIError(403, "forbidden", "Voice state path is outside artifacts") from exc
        return FileResponse(candidate, media_type="application/octet-stream")

    return app


__all__ = [
    "AudioStreamingResponse",
    "SpeechRequest",
    "create_app",
    "error_response",
    "EngineNotFound",
]
