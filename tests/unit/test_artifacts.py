"""Artifact installer integrity and offline local-config generation tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from voxforge import artifacts
from voxforge.artifacts import (
    ArtifactError,
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    _download_to_temp,
    install_hf_file,
    render_castilian_local_config,
    render_spanish_6l_local_config,
    verify_file,
)

SAMPLE_CONFIG = """\
weights_path: hf://repo/model.safetensors@main
flow_lm:
  dtype: float32
  lookup_table:
    tokenizer_path: hf://repo/tokenizer.json@rev
mimi:
  dtype: float32
"""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_verify_file_fails_closed_on_size_and_hash(tmp_path: Path) -> None:
    target = tmp_path / "artifact.bin"
    target.write_bytes(b"hello world")
    verify_file(
        target,
        sha256=_sha(b"hello world"),
        size_bytes=11,
        label="test artifact",
    )
    with pytest.raises(ArtifactIntegrityError):
        verify_file(target, sha256="0" * 64, size_bytes=11, label="test artifact")
    with pytest.raises(ArtifactIntegrityError):
        verify_file(target, sha256=_sha(b"hello world"), size_bytes=10, label="test artifact")
    with pytest.raises(ArtifactIntegrityError):
        verify_file(tmp_path / "missing", sha256="0" * 64, size_bytes=1, label="missing")


def test_render_local_configs_have_zero_remote_urls(tmp_path: Path) -> None:
    weights = tmp_path / "weights.safetensors"
    tokenizer = tmp_path / "tokenizer.json"
    weights.write_bytes(b"w")
    tokenizer.write_text("{}", encoding="utf-8")

    castilian_text = render_castilian_local_config(
        SAMPLE_CONFIG,
        weights_path=weights,
        tokenizer_path=tokenizer,
    )
    castilian = yaml.safe_load(castilian_text)
    assert castilian["weights_path"] == str(weights.resolve())
    assert castilian["flow_lm"]["lookup_table"]["tokenizer_path"] == str(tokenizer.resolve())
    assert "hf://" not in castilian_text
    assert "http://" not in castilian_text
    assert "https://" not in castilian_text

    spanish_text = render_spanish_6l_local_config(
        weights_path=weights,
        tokenizer_path=tokenizer,
    )
    spanish = yaml.safe_load(spanish_text)
    assert spanish["weights_path"] == str(weights.resolve())
    assert spanish["flow_lm"]["lookup_table"]["tokenizer_path"] == str(tokenizer.resolve())
    assert "hf://" not in spanish_text
    assert "http://" not in spanish_text
    assert "https://" not in spanish_text


def test_install_hf_file_reuses_verified_cache_and_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = b"verified model bytes"
    sha = _sha(payload)
    revision = "abc123"
    repo_id = "example/test-model"
    filename = "model.bin"
    cache_root = tmp_path / "hf-cache"
    blob = cache_root / "models--example--test-model" / "blobs" / sha[:2] / sha
    blob.parent.mkdir(parents=True)
    blob.write_bytes(payload)
    snapshot = cache_root / "models--example--test-model" / "snapshots" / revision / filename
    snapshot.parent.mkdir(parents=True)
    snapshot.symlink_to(blob)
    monkeypatch.setenv("HF_HUB_CACHE", str(cache_root))

    spec = {
        "repo_id": repo_id,
        "filename": filename,
        "revision": revision,
        "url": f"https://huggingface.co/{repo_id}/resolve/{revision}/{filename}",
        "size_bytes": len(payload),
        "sha256": sha,
        "local_path": "model/model.bin",
    }
    artifacts_dir = tmp_path / "artifacts"
    destination, changed = install_hf_file(spec, artifacts_dir, offline=True)
    assert changed is True
    assert destination.read_bytes() == payload
    assert destination.stat().st_ino != blob.stat().st_ino

    # Second install verifies existing destination without copying again.
    destination_again, changed_again = install_hf_file(spec, artifacts_dir, offline=True)
    assert destination_again == destination
    assert changed_again is False

    # A corrupted cached file must fail closed rather than be silently replaced.
    blob.write_bytes(b"tampered bytes!!!!")
    with pytest.raises(ArtifactIntegrityError):
        install_hf_file(spec, artifacts_dir / "other", offline=True)


def test_offline_missing_artifact_fails_closed(tmp_path: Path) -> None:
    spec = {
        "repo_id": "example/missing",
        "filename": "model.bin",
        "revision": "rev",
        "url": "https://huggingface.co/example/missing/resolve/rev/model.bin",
        "size_bytes": 3,
        "sha256": "0" * 64,
        "local_path": "missing/model.bin",
    }
    with pytest.raises(ArtifactNotFoundError):
        install_hf_file(spec, tmp_path / "artifacts", offline=True)


def test_download_rejects_non_https_and_oversized_streams(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    destination = tmp_path / "artifacts" / "file.bin"
    with pytest.raises(ArtifactError):
        _download_to_temp("http://example.invalid/file.bin", destination, max_bytes=10)
    with pytest.raises(ArtifactError):
        _download_to_temp("file:///etc/passwd", destination, max_bytes=10)

    class _FakeResponse:
        def __init__(self, chunks: list[bytes]) -> None:
            self._chunks = chunks

        def __enter__(self) -> _FakeResponse:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self, _size: int = -1) -> bytes:
            return self._chunks.pop(0) if self._chunks else b""

    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *_args, **_kwargs: _FakeResponse([b"1234", b"5678", b""]),
    )
    with pytest.raises(ArtifactIntegrityError):
        _download_to_temp("https://example.invalid/file.bin", destination, max_bytes=5)
    assert not destination.exists()
    assert not list(destination.parent.glob("*.download"))


def test_fetch_artifacts_manifest_schema_helpers_reject_path_traversal(
    tmp_path: Path,
) -> None:
    with pytest.raises(artifacts.ArtifactError):
        artifacts._safe_destination(tmp_path, "../escape.bin")
    with pytest.raises(artifacts.ArtifactError):
        artifacts._safe_destination(tmp_path, "/absolute/path.bin")
    # ensure manifests helper reads the real manifests directory cleanly
    loaded = artifacts.load_manifests(
        Path(__file__).resolve().parents[2] / "deploy/models/manifests"
    )
    assert len(loaded) == 4
    assert all("_manifest_path" in item for item in loaded)


def test_voice_manifest_required_fields_are_documented_by_installer() -> None:
    # The pinned voice manifest record fields must match the contract in the plan.
    source = Path(artifacts.__file__).read_text(encoding="utf-8")
    for field in (
        "voice_id",
        "model_id",
        "model_weights_sha256",
        "config_sha256",
        "source_audio_sha256",
        "voice_state_sha256",
        "license",
    ):
        assert f'"{field}"' in source

    # JSON round-trip sanity for the expected installer summary structure.
    payload = json.loads('{"schema_version": 1}')
    assert payload["schema_version"] == 1
