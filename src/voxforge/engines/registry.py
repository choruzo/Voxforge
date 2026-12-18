"""Engine adapter registry and runtime engine lookup.

No business module outside ``engines`` branches on a concrete engine id.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from voxforge.config import Settings
from voxforge.engines.base import Synthesizer, VoxforgeError
from voxforge.engines.rust_pocket import RustPocketEngine
from voxforge.voices.catalog import MODEL_SPECS, VoiceCatalog

AdapterFactory = Callable[..., Synthesizer]

ADAPTER_FACTORIES: dict[str, AdapterFactory] = {
    "rust-pocket": RustPocketEngine,
}


class EngineNotFound(LookupError):
    """Requested model/engine is not present in the registry."""

    code = "model_not_found"

    def __init__(self, model: str) -> None:
        self.model = model
        super().__init__(f"unknown model '{model}'")


class EngineRegistry:
    def __init__(self) -> None:
        self._engines: dict[str, Synthesizer] = {}
        self._model_map: dict[str, Synthesizer] = {}
        self._default_model: str | None = None

    def register(self, engine: Synthesizer, *, models: Sequence[str] | None = None) -> None:
        names = tuple(models) if models is not None else tuple(engine.capabilities.models)
        if engine.id not in self._engines:
            self._engines[engine.id] = engine
        for name in names:
            self._model_map[name] = engine
            if self._default_model is None:
                self._default_model = name

    def register_alias(self, name: str, engine: Synthesizer) -> None:
        self._engines.setdefault(engine.id, engine)
        self._model_map[name] = engine
        if self._default_model is None:
            self._default_model = name

    def set_default_model(self, model: str) -> None:
        if model not in self._model_map:
            raise EngineNotFound(model)
        self._default_model = model

    def get(self, model: str | None = None) -> Synthesizer:
        key = model if model is not None else self._default_model
        if key is None:
            raise EngineNotFound("<default>")
        try:
            return self._model_map[key]
        except KeyError as exc:
            raise EngineNotFound(key) from exc

    def contains(self, model: str) -> bool:
        return model in self._model_map

    def models(self) -> tuple[str, ...]:
        return tuple(self._model_map)

    def ids(self) -> tuple[str, ...]:
        return tuple(self._engines)

    def capabilities(self) -> list[Any]:
        return [engine.capabilities for engine in self._engines.values()]

    async def close(self) -> None:
        errors: list[str] = []
        for engine in self._engines.values():
            try:
                await engine.close()
            except Exception as exc:  # pragma: no cover - defensive shutdown
                errors.append(f"{engine.id}: {exc}")
        if errors:
            raise VoxforgeError("errors closing engines: " + "; ".join(errors))


def register_adapter(name: str, factory: AdapterFactory) -> None:
    ADAPTER_FACTORIES[name] = factory


def create_adapter(name: str, **kwargs: Any) -> Synthesizer:
    try:
        factory = ADAPTER_FACTORIES[name]
    except KeyError as exc:
        raise ValidationLikeError(f"unknown engine adapter '{name}'") from exc
    return factory(**kwargs)


class ValidationLikeError(ValueError):
    """Raised for an unknown adapter name."""


def build_registry(
    settings: Settings,
    catalog: VoiceCatalog | None = None,
) -> EngineRegistry:
    artifacts_dir = settings.artifacts_dir.expanduser()
    active_catalog = catalog or VoiceCatalog(
        artifacts_dir=artifacts_dir,
        enable_cloning=settings.enable_voice_cloning,
    )
    binary_path = settings.binary_path or artifacts_dir / "bin" / "pocket-tts"
    registry = EngineRegistry()
    for spec in MODEL_SPECS.values():
        entry = active_catalog.get(spec.default_voice_id)
        default_voice_path = (
            entry.voice_state_path
            if entry.voice_state_path is not None
            else artifacts_dir / "voices" / f"{spec.default_voice_id}_state.safetensors"
        )
        voice_manifest_path: Path | None = None
        if spec.voice_manifest_filename:
            voice_manifest_path = artifacts_dir / spec.voice_manifest_filename
        engine = create_adapter(
            "rust-pocket",
            binary_path=binary_path,
            config_path=artifacts_dir / spec.config_filename,
            default_voice_path=default_voice_path,
            model_id=spec.model_id,
            quant=settings.default_quant,
            voice_id=spec.default_voice_id,
            model_weights_sha256=spec.model_weights_sha256,
            voice_manifest_path=voice_manifest_path,
            rayon_num_threads=settings.rayon_num_threads,
            seed=settings.seed,
            idle_timeout_s=settings.worker_idle_timeout_s,
            start_timeout_s=settings.worker_start_timeout_s,
            stream_drain_timeout_s=settings.stream_drain_timeout_s,
            offline_mode=settings.offline_mode,
            models=(spec.model_id, *spec.aliases),
        )
        registry.register(engine, models=(spec.model_id, *spec.aliases))
    registry.set_default_model(settings.default_model)
    return registry
