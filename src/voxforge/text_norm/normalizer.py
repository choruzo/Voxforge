"""Public entry point for decoupled Spanish text normalisation."""

from __future__ import annotations

from dataclasses import dataclass, field

from voxforge.text_norm.dictionary import PronunciationDictionary, default_dictionary
from voxforge.text_norm.rules import apply_rules, chunk_text

NORMALIZER_VERSION = "0.1.1"
MAX_TOKEN_PER_CHUNK = 50


@dataclass(frozen=True)
class NormalizationResult:
    normalized_text: str
    applied_rules: list[str] = field(default_factory=list)
    version: str = NORMALIZER_VERSION
    warnings: list[str] = field(default_factory=list)
    chunks: list[str] = field(default_factory=list)


def normalize_spanish(
    text: str,
    *,
    dictionary: PronunciationDictionary | None = None,
    enabled: bool = True,
) -> NormalizationResult:
    """Normalise European Spanish text for synthesis.

    The function is deliberately independent from engines, API and inference
    libraries: it can be imported, tested and evaluated on its own.
    """

    if not enabled:
        chunks = chunk_text(text, max_tokens=MAX_TOKEN_PER_CHUNK) if text.strip() else []
        return NormalizationResult(
            normalized_text=text,
            applied_rules=[],
            version=NORMALIZER_VERSION,
            warnings=[],
            chunks=chunks,
        )
    if not text or not text.strip():
        return NormalizationResult(
            normalized_text="",
            applied_rules=[],
            version=NORMALIZER_VERSION,
            warnings=[],
            chunks=[],
        )

    active_dictionary = dictionary if dictionary is not None else default_dictionary()
    normalized, applied_rules, warnings = apply_rules(text, dictionary=active_dictionary)
    chunks = chunk_text(normalized, max_tokens=MAX_TOKEN_PER_CHUNK)
    if len(chunks) > 1:
        applied_rules = [*applied_rules, "chunking"]
    return NormalizationResult(
        normalized_text=normalized,
        applied_rules=applied_rules,
        version=NORMALIZER_VERSION,
        warnings=warnings,
        chunks=chunks,
    )


__all__ = [
    "MAX_TOKEN_PER_CHUNK",
    "NORMALIZER_VERSION",
    "NormalizationResult",
    "PronunciationDictionary",
    "normalize_spanish",
]
