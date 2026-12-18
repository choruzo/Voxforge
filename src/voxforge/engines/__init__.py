"""Out-of-process synthesis engines."""

from __future__ import annotations

from typing import Any

from voxforge.engines.base import (
    EngineCapabilities,
    EngineRunMetrics,
    EngineTimeoutError,
    EngineUnavailableError,
    SynthesisCancelledError,
    SynthesisChunk,
    SynthesisRequest,
    Synthesizer,
    ValidationError,
    VoxforgeError,
)

__all__ = [
    "EngineCapabilities",
    "EngineNotFound",
    "EngineRegistry",
    "EngineRunMetrics",
    "EngineTimeoutError",
    "EngineUnavailableError",
    "RustPocketEngine",
    "SynthesisCancelledError",
    "SynthesisChunk",
    "SynthesisRequest",
    "Synthesizer",
    "ValidationError",
    "VoxforgeError",
    "build_registry",
    "create_adapter",
    "register_adapter",
]


def __getattr__(name: str) -> Any:
    if name in {
        "EngineRegistry",
        "EngineNotFound",
        "build_registry",
        "create_adapter",
        "register_adapter",
    }:
        from voxforge.engines import registry as _registry

        return getattr(_registry, name)
    if name == "RustPocketEngine":
        from voxforge.engines.rust_pocket import RustPocketEngine

        return RustPocketEngine
    raise AttributeError(name)
