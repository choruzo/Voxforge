"""Configurable Spanish pronunciation dictionary.

The built-in dictionary covers Spanish IT acronyms, product names and common
Spanish/English code-switching terms. Additional entries can be loaded from JSON
or YAML without touching code.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

# Phonetic choices are intentionally explicit and reviewable: they are passed to
# the TTS engine as plain Spanish text so a human can validate each term.
DEFAULT_PRONUNCIATIONS: dict[str, str] = {
    "HTTP": "hache te te pe",
    "HTTPS": "hache te te pe ese",
    "API": "a pe i",
    "REST": "rest",
    "CPU": "ce pe ú",
    "GPU": "ge pe ú",
    "RAM": "ram",
    "VRAM": "uve erre a eme",
    "RTF": "erre te efe",
    "RTFx": "erre te efe equis",
    "TTFA": "te te efe a",
    "TTS": "te te ese",
    "STT": "ese te te",
    "ASR": "a ese erre",
    "WER": "uve doble e erre",
    "CER": "ce e erre",
    "LLM": "ele ele eme",
    "JSON": "jota ese o ene",
    "YAML": "i griega a eme ele",
    "SQL": "ese cu ele",
    "SSH": "ese ese hache",
    "URL": "u erre ele",
    "CLI": "ce ele i",
    "WAV": "uave",
    "PCM": "pe ce eme",
    "GGUF": "ge ge u efe",
    "ONNX": "o ene ene equis",
    "AVX2": "a uve equis dos",
    "SHA-256": "ese hache a doscientos cincuenta y seis",
    "UUID": "u u i de",
    "FFmpeg": "efe efe eme peg",
    "Docker": "dóker",
    "Voxforge": "vóxforch",
    "Ryzen": "raizen",
    "Linux": "linucs",
    "Python": "paiton",
    "Rust": "rust",
    "GitHub": "guitjab",
    "PyTorch": "paitorch",
    "FastAPI": "fast a pe i",
    "Prometheus": "prometeus",
    "Grafana": "grafana",
    "streaming": "estriming",
    "benchmark": "bénchmark",
    "fine-tune": "fáin tun",
    "Q8_0": "cu ocho cero",
    "Q4_K_M": "cu cuatro ka eme",
    "Q4_K": "cu cuatro ka",
    "Q8": "cu ocho",
}


@dataclass(frozen=True)
class DictionaryEntry:
    term: str
    pronunciation: str
    case_sensitive: bool = False


class PronunciationDictionary:
    """Immutable collection of pronunciation substitutions."""

    def __init__(
        self,
        entries: Mapping[str, str | Mapping[str, Any]] | None = None,
        *,
        include_defaults: bool = True,
        case_sensitive: bool = False,
    ) -> None:
        merged: dict[str, DictionaryEntry] = {}
        if include_defaults:
            for term, pronunciation in DEFAULT_PRONUNCIATIONS.items():
                merged[term] = DictionaryEntry(term, pronunciation, case_sensitive)
        for term, raw_value in (entries or {}).items():
            entry = _parse_entry(term, raw_value, default_case_sensitive=case_sensitive)
            # Custom entries replace an existing built-in term regardless of case.
            for existing in [key for key in merged if key.lower() == entry.term.lower()]:
                del merged[existing]
            merged[entry.term] = entry
        # Longest terms first so "RTFx" wins over "RTF" and "Q4_K_M" over "Q4".
        self._entries = tuple(
            sorted(merged.values(), key=lambda item: (-len(item.term), item.term.lower()))
        )

    @property
    def entries(self) -> tuple[DictionaryEntry, ...]:
        return self._entries

    @property
    def replacements(self) -> dict[str, str]:
        return {entry.term: entry.pronunciation for entry in self._entries}

    @classmethod
    def from_file(
        cls,
        path: Path,
        *,
        include_defaults: bool = True,
        case_sensitive: bool = False,
    ) -> PronunciationDictionary:
        raw = path.read_text(encoding="utf-8")
        suffix = path.suffix.lower()
        if suffix == ".json":
            payload: Any = json.loads(raw)
        elif suffix in {".yaml", ".yml"}:
            payload = yaml.safe_load(raw)
        else:
            raise ValueError(f"unsupported dictionary format: {path.suffix}")
        entries = _extract_entries(payload)
        return cls(entries, include_defaults=include_defaults, case_sensitive=case_sensitive)

    def apply(self, text: str) -> tuple[str, int]:
        """Apply every entry once, longest first. Returns ``(text, replacements)``."""

        result = text
        total = 0
        for entry in self._entries:
            flags = 0 if entry.case_sensitive else re.IGNORECASE
            pattern = re.compile(
                rf"(?<!\w){re.escape(entry.term)}(?!\w)",
                flags,
            )

            def _replace(_match: re.Match[str], pronunciation: str = entry.pronunciation) -> str:
                return pronunciation

            result, count = pattern.subn(_replace, result)
            total += count
        return result, total


def _parse_entry(
    term: str,
    raw_value: str | Mapping[str, Any],
    *,
    default_case_sensitive: bool,
) -> DictionaryEntry:
    if not isinstance(term, str) or not term.strip():
        raise ValueError("dictionary terms must be non-empty strings")
    if isinstance(raw_value, str):
        pronunciation = raw_value
        case_sensitive = default_case_sensitive
    elif isinstance(raw_value, Mapping):
        value = (
            raw_value.get("pronunciation")
            if "pronunciation" in raw_value
            else raw_value.get("spoken", raw_value.get("value"))
        )
        if not isinstance(value, str):
            raise ValueError(f"dictionary entry {term!r} has no string pronunciation")
        pronunciation = value
        case_sensitive = bool(raw_value.get("case_sensitive", default_case_sensitive))
    else:
        raise ValueError(f"dictionary entry {term!r} has an invalid value")
    if not pronunciation.strip():
        raise ValueError(f"dictionary entry {term!r} has an empty pronunciation")
    return DictionaryEntry(term.strip(), pronunciation.strip(), case_sensitive)


def _extract_entries(payload: Any) -> dict[str, str | Mapping[str, Any]]:
    if isinstance(payload, Mapping):
        for wrapper_key in ("entries", "pronunciations", "dictionary"):
            if wrapper_key in payload and isinstance(payload[wrapper_key], Mapping):
                payload = payload[wrapper_key]
                break
        if isinstance(payload, list):
            return _entries_from_list(payload)
        if not isinstance(payload, Mapping):
            raise ValueError("dictionary mapping expected")
        result: dict[str, str | Mapping[str, Any]] = {}
        for key, value in payload.items():
            if not isinstance(key, str):
                raise ValueError("dictionary keys must be strings")
            if isinstance(value, (str, Mapping)):
                result[key] = value if isinstance(value, str) else dict(value)
            elif isinstance(value, list) and all(isinstance(item, str) for item in value):
                result[key] = " ".join(value)
            else:
                raise ValueError(f"invalid dictionary value for {key!r}")
        return result
    if isinstance(payload, list):
        return _entries_from_list(payload)
    raise ValueError("dictionary file must contain a mapping or list")


def _entries_from_list(payload: list[Any]) -> dict[str, str | Mapping[str, Any]]:
    result: dict[str, str | Mapping[str, Any]] = {}
    for item in payload:
        if not isinstance(item, Mapping):
            raise ValueError("dictionary list items must be objects")
        term = item.get("term") or item.get("key") or item.get("text")
        pronunciation = item.get("pronunciation") or item.get("spoken") or item.get("value")
        if not isinstance(term, str) or not isinstance(pronunciation, str):
            raise ValueError("dictionary list items need string term and pronunciation")
        entry: dict[str, Any] = {"pronunciation": pronunciation}
        if "case_sensitive" in item:
            entry["case_sensitive"] = bool(item["case_sensitive"])
        result[term] = entry
    return result


_DEFAULT_DICTIONARY: PronunciationDictionary | None = None


def default_dictionary() -> PronunciationDictionary:
    global _DEFAULT_DICTIONARY
    if _DEFAULT_DICTIONARY is None:
        _DEFAULT_DICTIONARY = PronunciationDictionary()
    return _DEFAULT_DICTIONARY


def load_dictionary(
    path: Path | None,
    *,
    include_defaults: bool = True,
) -> PronunciationDictionary:
    if path is None:
        return default_dictionary()
    return PronunciationDictionary.from_file(path, include_defaults=include_defaults)
