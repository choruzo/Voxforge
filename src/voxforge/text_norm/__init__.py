"""Spanish text normalisation, decoupled from any inference engine (Q-005)."""

from __future__ import annotations

from voxforge.text_norm.dictionary import (
    DictionaryEntry,
    PronunciationDictionary,
    default_dictionary,
    load_dictionary,
)
from voxforge.text_norm.normalizer import (
    MAX_TOKEN_PER_CHUNK,
    NORMALIZER_VERSION,
    NormalizationResult,
    normalize_spanish,
)

__all__ = [
    "DictionaryEntry",
    "MAX_TOKEN_PER_CHUNK",
    "NORMALIZER_VERSION",
    "NormalizationResult",
    "PronunciationDictionary",
    "default_dictionary",
    "load_dictionary",
    "normalize_spanish",
]
