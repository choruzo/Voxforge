"""Strict voice catalog, model specs and voice-state compatibility checks."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voxforge.engines.base import ValidationError

# Licences that must never enter the catalog, tests or evaluations (Q-007).
EXCLUDED_VOICE_PATTERNS = (
    "expresso",
    "ears",
    "ex04",
    "unmute-prod-website",
    "cc-by-nc",
    "cc by nc",
)
EXCLUDED_LICENCE_FRAGMENTS = ("cc-by-nc", "cc by nc", "noncommercial", "non-commercial")

CASTILIAN_24L_WEIGHTS_SHA256 = "c40496bfc6357a56dccfd836d698b7f420f5d9eaa1072efde40bde049d7d690d"
SPANISH_6L_WEIGHTS_SHA256 = "c4988ff376692f2ab1e85b17350755b08f16e49c0b5f0de8b271efa9abd71de7"


class VoiceNotAllowedError(ValidationError):
    default_code = "unsupported_voice"


class VoiceCompatibilityError(ValidationError):
    default_code = "voice_incompatible"


def _normalise(value: str) -> str:
    return value.strip().lower()


def is_excluded_voice(
    voice_id: str,
    *,
    source: str = "",
    license_name: str = "",
) -> bool:
    haystacks = [_normalise(voice_id), _normalise(source)]
    for pattern in EXCLUDED_VOICE_PATTERNS:
        if any(pattern in item for item in haystacks):
            return True
    licence = _normalise(license_name)
    if any(fragment in licence for fragment in EXCLUDED_LICENCE_FRAGMENTS):
        return True
    return False


@dataclass(frozen=True)
class VoiceEntry:
    voice_id: str
    model_id: str
    model_weights_sha256: str
    license: str
    source: str
    voice_state_path: Path | None = None
    cloning: bool = False
    attribution: str | None = None


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    manifest_id: str
    aliases: tuple[str, ...]
    config_filename: str
    default_voice_id: str
    model_weights_sha256: str
    voice_manifest_filename: str | None = None


MODEL_SPECS: dict[str, ModelSpec] = {
    "castilian-24l": ModelSpec(
        model_id="castilian-24l",
        manifest_id="pocket-tts-castilian-24l",
        aliases=("castilian-24l-q8", "castilian-24l-q8_0"),
        config_filename="castilian-24l.local.yaml",
        default_voice_id="alba",
        model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
        voice_manifest_filename="voice_manifest.json",
    ),
    "spanish-6l": ModelSpec(
        model_id="spanish-6l",
        manifest_id="pocket-tts-spanish-6l",
        aliases=("es-6l", "es-6l-q8", "spanish-6l-q8"),
        config_filename="spanish-6l.local.yaml",
        default_voice_id="lola",
        model_weights_sha256=SPANISH_6L_WEIGHTS_SHA256,
    ),
}

_MODEL_ALIASES: dict[str, str] = {}
for _spec in MODEL_SPECS.values():
    _MODEL_ALIASES[_spec.model_id] = _spec.model_id
    for _alias in _spec.aliases:
        _MODEL_ALIASES[_alias] = _spec.model_id


def resolve_model_spec(model: str) -> ModelSpec:
    canonical = _MODEL_ALIASES.get(model)
    if canonical is None:
        raise KeyError(model)
    return MODEL_SPECS[canonical]


def known_model_names() -> tuple[str, ...]:
    return tuple(_MODEL_ALIASES)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_voice_manifest(
    manifest: Mapping[str, Any],
    *,
    expected_model_weights_sha256: str | None = None,
    expected_voice_id: str | None = None,
    expected_model_id: str | None = None,
    voice_state_path: Path | None = None,
) -> None:
    required_fields = (
        "voice_id",
        "model_id",
        "model_weights_sha256",
        "config_sha256",
        "source_audio_sha256",
        "voice_state_sha256",
        "license",
    )
    missing = [field for field in required_fields if not manifest.get(field)]
    if missing:
        raise VoiceCompatibilityError(
            "voice manifest is missing required fields: " + ", ".join(missing)
        )
    manifest_weights = str(manifest["model_weights_sha256"])
    if (
        expected_model_weights_sha256 is not None
        and manifest_weights != expected_model_weights_sha256
    ):
        raise VoiceCompatibilityError("voice state was exported for a different model weights hash")
    if expected_voice_id is not None and str(manifest["voice_id"]) != expected_voice_id:
        raise VoiceCompatibilityError("voice manifest does not match the requested voice")
    if expected_model_id is not None and str(manifest["model_id"]) != expected_model_id:
        raise VoiceCompatibilityError("voice manifest was exported for a different model")
    if is_excluded_voice(
        str(manifest["voice_id"]),
        license_name=str(manifest["license"]),
    ):
        raise VoiceNotAllowedError("voice licence or identity is not allowed in the catalog")
    state_path = voice_state_path
    if state_path is not None and state_path.exists():
        actual = sha256_file(state_path)
        if actual != str(manifest["voice_state_sha256"]):
            raise VoiceCompatibilityError("voice state SHA-256 does not match its manifest")


class VoiceCatalog:
    """Allow-list catalog of voices; rejects CC-BY-NC and incompatible states."""

    def __init__(
        self,
        entries: list[VoiceEntry] | None = None,
        *,
        artifacts_dir: Path | None = None,
        enable_cloning: bool = False,
    ) -> None:
        self.artifacts_dir = artifacts_dir
        self.enable_cloning = enable_cloning
        self._entries: dict[str, VoiceEntry] = {}
        if entries is None:
            self._load_defaults()
        else:
            for entry in entries:
                self.add(entry)

    def _load_defaults(self) -> None:
        root = self.artifacts_dir
        castilian_state = (
            root / "voices" / "alba_castilian24l.safetensors" if root is not None else None
        )
        spanish_state = root / "spanish-6l" / "lola.safetensors" if root is not None else None
        entries = [
            VoiceEntry(
                voice_id="alba",
                model_id="castilian-24l",
                model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
                license="CC-BY-4.0",
                source="kyutai/tts-voices/alba-mackenna/casual.wav",
                voice_state_path=castilian_state,
                attribution="Alba Mackenna (kyutai/tts-voices, CC-BY-4.0)",
            ),
            VoiceEntry(
                voice_id="lola",
                model_id="spanish-6l",
                model_weights_sha256=SPANISH_6L_WEIGHTS_SHA256,
                license="CC-BY-4.0 + Prohibited use",
                source=(
                    "kyutai/pocket-tts-without-voice-cloning/"
                    "languages/spanish/embeddings/lola.safetensors"
                ),
                voice_state_path=spanish_state,
                attribution="Kyutai Pocket TTS Spanish embeddings",
            ),
        ]
        for entry in entries:
            self.add(entry)
        if root is not None:
            manifest_path = root / "voice_manifest.json"
            if manifest_path.exists():
                self._apply_voice_manifest(manifest_path)

    def _apply_voice_manifest(self, manifest_path: Path) -> None:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise VoiceCompatibilityError(f"invalid voice manifest: {exc}") from exc
        if not isinstance(manifest, dict):
            raise VoiceCompatibilityError("invalid voice manifest: object expected")
        spec = MODEL_SPECS["castilian-24l"]
        if self.artifacts_dir is None:
            raise VoiceCompatibilityError("artifacts directory is required for voice manifest")
        state_path = self.artifacts_dir / "voices" / "alba_castilian24l.safetensors"
        validate_voice_manifest(
            manifest,
            expected_model_weights_sha256=spec.model_weights_sha256,
            expected_voice_id=spec.default_voice_id,
            expected_model_id=spec.model_id,
            voice_state_path=state_path,
        )
        existing = self._entries.get(str(manifest["voice_id"]))
        if existing is not None:
            self._entries[str(manifest["voice_id"])] = VoiceEntry(
                voice_id=existing.voice_id,
                model_id=existing.model_id,
                model_weights_sha256=str(manifest["model_weights_sha256"]),
                license=existing.license,
                source=existing.source,
                voice_state_path=state_path,
                cloning=existing.cloning,
                attribution=existing.attribution,
            )

    def add(self, entry: VoiceEntry) -> None:
        if is_excluded_voice(
            entry.voice_id,
            source=entry.source,
            license_name=entry.license,
        ):
            raise VoiceNotAllowedError(f"voice '{entry.voice_id}' is excluded by licence policy")
        if entry.cloning and not self.enable_cloning:
            raise VoiceNotAllowedError("voice cloning is disabled by default (Q-007)")
        self._entries[entry.voice_id] = entry

    def ids(self) -> tuple[str, ...]:
        return tuple(self._entries)

    def get(self, voice_id: str) -> VoiceEntry:
        if is_excluded_voice(voice_id):
            raise VoiceNotAllowedError(f"voice '{voice_id}' is excluded by licence policy")
        try:
            entry = self._entries[voice_id]
        except KeyError as exc:
            raise VoiceNotAllowedError(f"unknown voice '{voice_id}'") from exc
        if entry.cloning and not self.enable_cloning:
            raise VoiceNotAllowedError("voice cloning is disabled by default (Q-007)")
        return entry

    def validate_voice(
        self,
        voice_id: str,
        *,
        model_id: str | None = None,
        model_weights_sha256: str | None = None,
    ) -> VoiceEntry:
        entry = self.get(voice_id)
        if model_id is not None and entry.model_id != model_id:
            raise VoiceCompatibilityError(
                f"voice '{voice_id}' is not compatible with model '{model_id}'"
            )
        if model_weights_sha256 is not None and entry.model_weights_sha256 != model_weights_sha256:
            raise VoiceCompatibilityError(
                f"voice '{voice_id}' was exported for a different model weights hash"
            )
        return entry
