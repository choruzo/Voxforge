"""Settings, manifest syntax and strict voice catalog tests (Q-007, F-01)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError as PydanticValidationError

from voxforge.config import Settings
from voxforge.voices.catalog import (
    CASTILIAN_24L_WEIGHTS_SHA256,
    SPANISH_6L_WEIGHTS_SHA256,
    VoiceCatalog,
    VoiceCompatibilityError,
    VoiceEntry,
    VoiceNotAllowedError,
    is_excluded_voice,
    resolve_model_spec,
    validate_voice_manifest,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFESTS_DIR = REPO_ROOT / "deploy" / "models" / "manifests"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def test_settings_defaults_are_safe_and_offline_first(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(__import__("os").environ):
        if key.startswith("VOXFORGE_"):
            monkeypatch.delenv(key, raising=False)
    settings = Settings()
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.artifacts_dir == Path(".voxforge/artifacts")
    assert settings.default_model == "castilian-24l"
    assert settings.default_quant == "q8_0"
    assert settings.default_voice == "alba"
    assert settings.rayon_num_threads == 4
    assert settings.seed == 1234
    assert settings.worker_idle_timeout_s == 300.0
    assert settings.worker_start_timeout_s == 30.0
    assert settings.stream_drain_timeout_s == 10.0
    assert settings.max_input_chars == 4000
    assert settings.custom_dictionary_path is None
    assert settings.enable_voice_cloning is False
    assert settings.offline_mode is True


def test_settings_env_prefix(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    dictionary = tmp_path / "dict.yaml"
    env = {
        "VOXFORGE_HOST": "127.0.0.1",
        "VOXFORGE_PORT": "9001",
        "VOXFORGE_ARTIFACTS_DIR": str(tmp_path / "artifacts"),
        "VOXFORGE_DEFAULT_MODEL": "spanish-6l",
        "VOXFORGE_DEFAULT_QUANT": "fp32",
        "VOXFORGE_DEFAULT_VOICE": "lola",
        "VOXFORGE_RAYON_NUM_THREADS": "2",
        "VOXFORGE_SEED": "42",
        "VOXFORGE_WORKER_IDLE_TIMEOUT_S": "12.5",
        "VOXFORGE_WORKER_START_TIMEOUT_S": "3.5",
        "VOXFORGE_STREAM_DRAIN_TIMEOUT_S": "1.25",
        "VOXFORGE_MAX_INPUT_CHARS": "123",
        "VOXFORGE_CUSTOM_DICTIONARY_PATH": str(dictionary),
        "VOXFORGE_ENABLE_VOICE_CLONING": "true",
        "VOXFORGE_OFFLINE_MODE": "false",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    settings = Settings()
    assert settings.port == 9001
    assert settings.artifacts_dir == tmp_path / "artifacts"
    assert settings.default_model == "spanish-6l"
    assert settings.default_quant == "fp32"
    assert settings.default_voice == "lola"
    assert settings.rayon_num_threads == 2
    assert settings.seed == 42
    assert settings.worker_idle_timeout_s == 12.5
    assert settings.worker_start_timeout_s == 3.5
    assert settings.stream_drain_timeout_s == 1.25
    assert settings.max_input_chars == 123
    assert settings.custom_dictionary_path == dictionary
    assert settings.enable_voice_cloning is True
    assert settings.offline_mode is False


def test_settings_validation_rejects_invalid_values() -> None:
    with pytest.raises(PydanticValidationError):
        Settings(port=70000)
    with pytest.raises(PydanticValidationError):
        Settings(default_quant="int4")  # type: ignore[arg-type]
    with pytest.raises(PydanticValidationError):
        Settings(worker_start_timeout_s=0)


def test_catalog_initial_entries_and_model_resolution(tmp_path: Path) -> None:
    catalog = VoiceCatalog(artifacts_dir=tmp_path)
    assert set(catalog.ids()) == {"alba", "lola"}
    alba = catalog.validate_voice(
        "alba",
        model_id="castilian-24l",
        model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
    )
    assert alba.license == "CC-BY-4.0"
    lola = catalog.validate_voice(
        "lola",
        model_id="spanish-6l",
        model_weights_sha256=SPANISH_6L_WEIGHTS_SHA256,
    )
    assert "Prohibited use" in lola.license
    assert resolve_model_spec("castilian-24l-q8").model_id == "castilian-24l"
    assert resolve_model_spec("es-6l-q8").model_id == "spanish-6l"
    with pytest.raises(KeyError):
        resolve_model_spec("does-not-exist")


@pytest.mark.parametrize("voice_id", ["expresso", "ears", "ex04_narration_longform_00001"])
def test_catalog_rejects_cc_by_nc_voices(tmp_path: Path, voice_id: str) -> None:
    catalog = VoiceCatalog(artifacts_dir=tmp_path)
    assert is_excluded_voice(voice_id)
    with pytest.raises(VoiceNotAllowedError):
        catalog.get(voice_id)
    with pytest.raises(VoiceNotAllowedError):
        catalog.add(
            VoiceEntry(
                voice_id=voice_id,
                model_id="castilian-24l",
                model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
                license="CC-BY-4.0",
                source="kyutai/tts-voices",
            )
        )


def test_catalog_rejects_nc_license_even_with_allowed_id(tmp_path: Path) -> None:
    catalog = VoiceCatalog(artifacts_dir=tmp_path)
    assert is_excluded_voice("alba", license_name="CC-BY-NC-4.0")
    with pytest.raises(VoiceNotAllowedError):
        catalog.add(
            VoiceEntry(
                voice_id="alba-nc",
                model_id="castilian-24l",
                model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
                license="CC-BY-NC-4.0",
                source="somewhere",
            )
        )


def test_catalog_rejects_voice_weights_mismatch(tmp_path: Path) -> None:
    catalog = VoiceCatalog(artifacts_dir=tmp_path)
    with pytest.raises(VoiceCompatibilityError):
        catalog.validate_voice(
            "alba",
            model_id="castilian-24l",
            model_weights_sha256="0" * 64,
        )
    with pytest.raises(VoiceCompatibilityError):
        catalog.validate_voice("alba", model_id="spanish-6l")
    with pytest.raises(VoiceNotAllowedError):
        catalog.validate_voice("missing-voice")


def test_catalog_cloning_is_disabled_by_default(tmp_path: Path) -> None:
    cloning_entry = VoiceEntry(
        voice_id="cloned-demo",
        model_id="castilian-24l",
        model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
        license="CC-BY-4.0",
        source="consented-audio",
        cloning=True,
    )
    with pytest.raises(VoiceNotAllowedError):
        VoiceCatalog([cloning_entry], artifacts_dir=tmp_path)
    enabled = VoiceCatalog(
        [cloning_entry],
        artifacts_dir=tmp_path,
        enable_cloning=True,
    )
    assert enabled.validate_voice("cloned-demo").cloning is True


def test_voice_manifest_validation_checks_required_fields_and_hash() -> None:
    manifest: dict[str, Any] = {
        "voice_id": "alba",
        "model_id": "castilian-24l",
        "model_weights_sha256": CASTILIAN_24L_WEIGHTS_SHA256,
        "config_sha256": "a" * 64,
        "source_audio_sha256": "b" * 64,
        "voice_state_sha256": "c" * 64,
        "license": "CC-BY-4.0",
    }
    validate_voice_manifest(
        manifest,
        expected_model_weights_sha256=CASTILIAN_24L_WEIGHTS_SHA256,
        expected_voice_id="alba",
        expected_model_id="castilian-24l",
    )
    with pytest.raises(VoiceCompatibilityError):
        validate_voice_manifest(
            manifest,
            expected_model_weights_sha256=SPANISH_6L_WEIGHTS_SHA256,
        )
    broken = dict(manifest)
    del broken["config_sha256"]
    with pytest.raises(VoiceCompatibilityError):
        validate_voice_manifest(broken)
    excluded = dict(manifest, voice_id="expresso", license="CC-BY-NC-4.0")
    with pytest.raises(VoiceNotAllowedError):
        validate_voice_manifest(excluded)


def _load_manifests() -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for path in sorted(MANIFESTS_DIR.glob("*.json")):
        result[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return result


def test_all_manifests_are_syntactically_valid() -> None:
    manifests = _load_manifests()
    assert set(manifests) == {
        "pocket-tts-rust-3.3.0-linux-x86_64",
        "pocket-tts-castilian-24l",
        "pocket-tts-spanish-6l",
        "voice-alba-casual",
    }
    for name, manifest in manifests.items():
        assert manifest["schema_version"] == 1
        assert manifest["id"] == name
        assert manifest["kind"] in {"binary", "model", "voice"}
        assert manifest["license"]
        if manifest["kind"] == "binary":
            assert SHA256_RE.match(manifest["sha256"])
            assert manifest["size_bytes"] > 0
            assert manifest["url"].startswith("https://github.com/")
            assert SHA256_RE.match(manifest["executable"]["sha256"])
            assert manifest["executable"]["size_bytes"] > 0
            assert manifest["executable"]["local_path"] == "bin/pocket-tts"
        else:
            assert manifest["gated"] is False
            assert manifest["files"]
            for entry in manifest["files"]:
                assert entry["url"].startswith("https://huggingface.co/")
                assert SHA256_RE.match(entry["sha256"])
                assert entry["size_bytes"] > 0
                assert entry["revision"]
                assert entry["repo_id"]
                assert not Path(entry["local_path"]).is_absolute()
                assert ".." not in Path(entry["local_path"]).parts


def test_model_manifests_pin_expected_weights_and_local_paths() -> None:
    manifests = _load_manifests()
    castilian = manifests["pocket-tts-castilian-24l"]
    assert castilian["gated"] is False
    assert castilian["license"] == "CC-BY-4.0 + Prohibited use"
    assert castilian["config_output"] == "castilian-24l.local.yaml"
    castilian_files = {entry["role"]: entry for entry in castilian["files"]}
    assert castilian_files["weights"]["sha256"] == CASTILIAN_24L_WEIGHTS_SHA256
    assert castilian_files["config"]["sha256"] == (
        "4a750e2156aac45825a1c2015f24376dfbe4ed7471ebe64cf729abca86fb4402"
    )
    assert castilian_files["tokenizer"]["revision"].startswith("4e1e0a3e")
    assert castilian_files["tokenizer"]["filename"] == "languages/spanish_24l/tokenizer.json"

    spanish = manifests["pocket-tts-spanish-6l"]
    assert spanish["gated"] is False
    assert spanish["config_output"] == "spanish-6l.local.yaml"
    spanish_files = {entry["role"]: entry for entry in spanish["files"]}
    assert spanish_files["weights"]["sha256"] == SPANISH_6L_WEIGHTS_SHA256
    assert spanish_files["weights"]["filename"] == "languages/spanish/model.safetensors"
    assert spanish_files["tokenizer"]["filename"] == "languages/spanish/tokenizer.json"
    assert spanish_files["voice"]["filename"] == "languages/spanish/embeddings/lola.safetensors"
    assert spanish_files["voice"]["voice_id"] == "lola"

    alba = manifests["voice-alba-casual"]
    assert alba["license"] == "CC-BY-4.0"
    audio = alba["files"][0]
    assert audio["filename"] == "alba-mackenna/casual.wav"
    assert audio["sha256"] == ("46264e83cb99115c3d210260e029117566d9c64f20266d10daa78107759ede3e")
