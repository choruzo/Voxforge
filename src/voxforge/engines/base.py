"""Engine protocol, capabilities, request/response models and stable errors.

Engines always run out of process. Business code depends only on the
``Synthesizer`` protocol and must never branch on a concrete engine id.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Protocol


class VoxforgeError(Exception):
    """Base error with a stable machine-readable code."""

    default_code = "internal_error"
    default_status = 500

    def __init__(
        self,
        message: str = "",
        *,
        code: str | None = None,
        param: str | None = None,
        status_code: int | None = None,
    ) -> None:
        self.code = code or self.default_code
        self.message = message or self.code
        self.param = param
        self.status_code = status_code if status_code is not None else self.default_status
        super().__init__(self.message)


class EngineUnavailableError(VoxforgeError):
    default_code = "engine_unavailable"
    default_status = 503


class EngineTimeoutError(VoxforgeError):
    default_code = "engine_timeout"
    default_status = 504


class SynthesisCancelledError(VoxforgeError):
    default_code = "cancelled"
    default_status = 499


class ValidationError(VoxforgeError):
    default_code = "invalid_input"
    default_status = 422


@dataclass(frozen=True)
class EngineCapabilities:
    supports_streaming: bool
    supports_voice_cloning: bool
    supports_quantization: bool
    sample_rate: int
    max_concurrency_per_worker: int
    supports_cancel: bool
    supported_languages: tuple[str, ...]
    models: tuple[str, ...] = ()
    device: str = "cpu"


@dataclass(frozen=True)
class SynthesisRequest:
    text: str
    voice: str = "alba"
    model: str = "castilian-24l"
    quant: str = "q8_0"
    response_format: Literal["wav", "pcm"] = "wav"
    request_id: str = ""
    normalize: bool = True
    voice_url: str | None = None
    started_at: float | None = None


@dataclass(frozen=True)
class SynthesisChunk:
    data: bytes
    sequence: int = 0
    contains_audio: bool = True
    ttfa_s: float | None = None


@dataclass
class EngineRunMetrics:
    internal_audio_ms_total: int | None = None
    internal_gen_ms_total: int | None = None
    internal_rtf: float | None = None
    internal_rtfx: float | None = None
    wall_time_s: float | None = None
    ttfa_s: float | None = None
    audio_duration_s: float | None = None
    rss_peak_mb: float | None = None
    rss_steady_mb: float | None = None
    threads: int | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Synthesizer(Protocol):
    id: str
    capabilities: EngineCapabilities

    async def health(self) -> bool:
        """Return True when the worker is currently healthy."""

    async def ensure_ready(self) -> None:
        """Start the worker if needed and verify readiness or raise a stable error."""

    def synthesize_stream(self, request: SynthesisRequest) -> AsyncIterator[SynthesisChunk]:
        """Stream audio chunks for one request."""

    async def cancel(self, request_id: str | None = None) -> None:
        """Request cancellation of the active generation, if any."""

    def last_metrics(self) -> EngineRunMetrics:
        """Return metrics of the most recent request."""

    async def close(self) -> None:
        """Stop the worker and release all resources."""


async def aclose_stream(stream: AsyncIterator[SynthesisChunk]) -> None:
    """Close an async iterator/generator when it supports ``aclose``."""

    aclose = getattr(stream, "aclose", None)
    if aclose is not None:
        await aclose()
