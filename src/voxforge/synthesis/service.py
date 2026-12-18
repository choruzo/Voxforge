"""Synthesis use case: voice validation → text_norm → engine → metrics."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from dataclasses import replace

from voxforge.config import Settings
from voxforge.engines.base import (
    SynthesisChunk,
    SynthesisRequest,
    Synthesizer,
    ValidationError,
    aclose_stream,
)
from voxforge.observability.metrics import observe_rtf, observe_ttfa
from voxforge.text_norm import (
    NormalizationResult,
    PronunciationDictionary,
    load_dictionary,
    normalize_spanish,
)
from voxforge.voices.catalog import (
    MODEL_SPECS,
    VoiceCatalog,
    VoiceEntry,
    resolve_model_spec,
)


class SynthesisService:
    def __init__(
        self,
        settings: Settings,
        engine: Synthesizer,
        catalog: VoiceCatalog,
        *,
        dictionary: PronunciationDictionary | None = None,
    ) -> None:
        self.settings = settings
        self.engine = engine
        self.catalog = catalog
        self.dictionary = (
            dictionary
            if dictionary is not None
            else load_dictionary(settings.custom_dictionary_path)
        )

    def normalize_text(self, text: str, *, enabled: bool = True) -> NormalizationResult:
        return normalize_spanish(text, dictionary=self.dictionary, enabled=enabled)

    def validate_request(self, request: SynthesisRequest) -> VoiceEntry:
        if not request.text or not request.text.strip():
            raise ValidationError(
                "input must be a non-empty string",
                code="invalid_input",
                param="input",
            )
        if len(request.text) > self.settings.max_input_chars:
            raise ValidationError(
                "input exceeds the configured maximum length",
                code="invalid_input",
                param="input",
            )
        try:
            spec = resolve_model_spec(request.model)
            canonical_model = spec.model_id
            expected_hash: str | None = spec.model_weights_sha256
        except KeyError:
            canonical_model = request.model
            expected_hash = None
        engine_hash = getattr(self.engine, "model_weights_sha256", None)
        if isinstance(engine_hash, str) and engine_hash:
            expected_hash = engine_hash
        capabilities = self.engine.capabilities
        if capabilities.supported_languages and "es-ES" not in capabilities.supported_languages:
            raise ValidationError(
                "language is not supported",
                code="unsupported_language",
                param="language",
            )
        return self.catalog.validate_voice(
            request.voice,
            model_id=canonical_model,
            model_weights_sha256=expected_hash,
        )

    async def stream(
        self,
        request: SynthesisRequest,
        *,
        voice_url_base: str | None = None,
    ) -> AsyncIterator[SynthesisChunk]:
        entry = self.validate_request(request)
        normalized = self.normalize_text(request.text, enabled=request.normalize)
        if not normalized.normalized_text.strip():
            raise ValidationError(
                "input must contain speakable text",
                code="invalid_input",
                param="input",
            )
        canonical_model = request.model
        if canonical_model in MODEL_SPECS:
            canonical_model = MODEL_SPECS[canonical_model].model_id
        else:
            try:
                canonical_model = resolve_model_spec(request.model).model_id
            except KeyError:
                pass
        voice_url = request.voice_url
        default_voice = getattr(self.engine, "default_voice_id", None)
        if (
            voice_url is None
            and voice_url_base is not None
            and default_voice is not None
            and request.voice != default_voice
        ):
            voice_url = f"{voice_url_base.rstrip('/')}/internal/voices/{entry.voice_id}.safetensors"
        started = request.started_at if request.started_at is not None else time.perf_counter()
        engine_request = replace(
            request,
            model=canonical_model,
            text=normalized.normalized_text,
            voice_url=voice_url,
            started_at=started,
        )
        chunks = self.engine.synthesize_stream(engine_request)
        try:
            async for chunk in chunks:
                if chunk.ttfa_s is not None and chunk.sequence == 0:
                    observe_ttfa(chunk.ttfa_s)
                yield chunk
        finally:
            await aclose_stream(chunks)
        metrics = self.engine.last_metrics()
        wall = metrics.wall_time_s
        audio = metrics.audio_duration_s
        rtf = wall / audio if wall is not None and audio is not None and audio > 0 else None
        observe_rtf(rtf, metrics.internal_rtf)
