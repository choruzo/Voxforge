"""Voice catalog and compatibility rules."""

from __future__ import annotations

from voxforge.voices.catalog import (
    EXCLUDED_VOICE_PATTERNS,
    MODEL_SPECS,
    VoiceCatalog,
    VoiceCompatibilityError,
    VoiceEntry,
    VoiceNotAllowedError,
    is_excluded_voice,
    validate_voice_manifest,
)

__all__ = [
    "EXCLUDED_VOICE_PATTERNS",
    "MODEL_SPECS",
    "VoiceCatalog",
    "VoiceCompatibilityError",
    "VoiceEntry",
    "VoiceNotAllowedError",
    "is_excluded_voice",
    "validate_voice_manifest",
]
