"""Explicit, reproducible artifact installation for Voxforge.

The installer reads the versioned JSON manifests under ``deploy/models/manifests``,
reuses verified local caches when available (or downloads explicitly without
``HF_TOKEN``), verifies SHA-256 for every artifact, installs everything under the
ignored ``.voxforge/artifacts`` tree, writes fully local YAML configs (no
``hf://`` or HTTP URLs), and exports the Castilian 24L voice state with
``pocket-tts export-voice``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml

DEFAULT_MANIFESTS_DIR = Path("deploy/models/manifests")
DEFAULT_ARTIFACTS_DIR = Path(".voxforge/artifacts")
DEFAULT_BINARY_CACHE_DIR = Path("/tmp/voxforge-m0-probe/rust-bin")

CASTILIAN_MODEL_ID = "castilian-24l"
SPANISH_MODEL_ID = "spanish-6l"
CASTILIAN_MANIFEST_ID = "pocket-tts-castilian-24l"
SPANISH_MANIFEST_ID = "pocket-tts-spanish-6l"
BINARY_MANIFEST_ID = "pocket-tts-rust-3.3.0-linux-x86_64"
ALBA_VOICE_MANIFEST_ID = "voice-alba-casual"

SHA256_RE = r"^[0-9a-f]{64}$"


class ArtifactError(RuntimeError):
    """Base error for artifact installation."""


class ArtifactIntegrityError(ArtifactError):
    """An artifact failed its pinned size or SHA-256 verification."""


class ArtifactNotFoundError(ArtifactError):
    """An artifact is not in a verified cache and downloads are disabled."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_file(path: Path, *, sha256: str, size_bytes: int, label: str) -> None:
    """Fail closed when a file is missing, the wrong size or has a wrong hash."""

    if not path.exists() or not path.is_file():
        raise ArtifactIntegrityError(f"{label}: expected file is missing: {path}")
    actual_size = path.stat().st_size
    if actual_size != size_bytes:
        raise ArtifactIntegrityError(
            f"{label}: size mismatch (expected {size_bytes}, got {actual_size})"
        )
    actual_sha = sha256_file(path)
    if actual_sha != sha256:
        raise ArtifactIntegrityError(
            f"{label}: SHA-256 mismatch (expected {sha256}, got {actual_sha})"
        )


def load_manifests(manifests_dir: Path) -> list[dict[str, Any]]:
    manifests: list[dict[str, Any]] = []
    for path in sorted(manifests_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ArtifactError(f"cannot read manifest {path.name}: {exc}") from exc
        if not isinstance(data, dict):
            raise ArtifactError(f"manifest {path.name} must contain a JSON object")
        data["_manifest_path"] = str(path)
        manifests.append(data)
    if not manifests:
        raise ArtifactError(f"no manifests found in {manifests_dir}")
    return manifests


def _manifest_by_id(manifests: Iterable[dict[str, Any]], manifest_id: str) -> dict[str, Any]:
    for manifest in manifests:
        if manifest.get("id") == manifest_id:
            return manifest
    raise ArtifactError(f"required manifest '{manifest_id}' is missing")


def _safe_destination(artifacts_dir: Path, relative: str) -> Path:
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ArtifactError(f"unsafe artifact local path: {relative!r}")
    root = artifacts_dir.resolve()
    destination = (root / rel).resolve()
    try:
        destination.relative_to(root)
    except ValueError as exc:
        raise ArtifactError(f"artifact local path escapes artifacts dir: {relative!r}") from exc
    return destination


def _hf_cache_roots() -> list[Path]:
    roots: list[Path] = []
    for env_name in ("HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE"):
        value = os.environ.get(env_name)
        if value:
            roots.append(Path(value).expanduser())
    hf_home = os.environ.get("HF_HOME")
    if hf_home:
        roots.append(Path(hf_home).expanduser() / "hub")
    roots.append(Path.home() / ".cache" / "huggingface" / "hub")
    unique: list[Path] = []
    for root in roots:
        if root not in unique:
            unique.append(root)
    return unique


def _hf_cache_candidates(spec: Mapping[str, Any]) -> list[Path]:
    repo_id = str(spec["repo_id"])
    filename = str(spec["filename"])
    revision = str(spec["revision"])
    sha = str(spec["sha256"])
    repo_dir = "models--" + repo_id.replace("/", "--")
    candidates: list[Path] = []
    for root in _hf_cache_roots():
        candidates.append(root / repo_dir / "snapshots" / revision / filename)
        candidates.append(root / repo_dir / "blobs" / sha[:2] / sha)
    return candidates


def _copy_verified(
    source: Path,
    destination: Path,
    *,
    sha256: str,
    size_bytes: int,
    label: str,
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.part")
    try:
        resolved_source = source.resolve()
        # Always make an independent copy: never hard-link cached artifacts, which
        # would share inodes with read-only caches and leak permission changes.
        shutil.copyfile(resolved_source, temp)
        verify_file(temp, sha256=sha256, size_bytes=size_bytes, label=label)
        os.replace(temp, destination)
    finally:
        if temp.exists():
            temp.unlink(missing_ok=True)


def _install_from_source(
    source: Path,
    destination: Path,
    *,
    sha256: str,
    size_bytes: int,
    label: str,
) -> bool:
    """Install one artifact; return True when it was copied this run."""

    verify_file(source, sha256=sha256, size_bytes=size_bytes, label=f"{label} source")
    if destination.exists():
        verify_file(destination, sha256=sha256, size_bytes=size_bytes, label=label)
        return False
    _copy_verified(source, destination, sha256=sha256, size_bytes=size_bytes, label=label)
    return True


def _download_to_temp(url: str, destination: Path, *, max_bytes: int) -> Path:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https":
        raise ArtifactError(f"refusing to download non-https artifact URL: {url}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.download")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "voxforge/0.1.0a0"},
        method="GET",
    )
    written = 0
    read_limit = max_bytes + 1
    try:
        with urllib.request.urlopen(request, timeout=120) as response, temp.open("wb") as out:
            while written < read_limit:
                block = response.read(min(1024 * 1024, read_limit - written))
                if not block:
                    break
                written += len(block)
                if written > max_bytes:
                    raise ArtifactIntegrityError(
                        f"download exceeded expected size of {max_bytes} bytes for {url}"
                    )
                out.write(block)
    except ArtifactIntegrityError:
        temp.unlink(missing_ok=True)
        raise
    except (urllib.error.URLError, OSError) as exc:
        temp.unlink(missing_ok=True)
        raise ArtifactError(f"download failed for {url}: {exc}") from exc
    return temp


def install_hf_file(
    spec: Mapping[str, Any],
    artifacts_dir: Path,
    *,
    offline: bool,
) -> tuple[Path, bool]:
    label = f"{spec.get('repo_id')}/{spec.get('filename')}"
    sha256 = str(spec["sha256"])
    size_bytes = int(spec["size_bytes"])
    destination = _safe_destination(artifacts_dir, str(spec["local_path"]))

    for candidate in _hf_cache_candidates(spec):
        if candidate.exists():
            if _install_from_source(
                candidate,
                destination,
                sha256=sha256,
                size_bytes=size_bytes,
                label=label,
            ):
                return destination, True
            return destination, False

    if destination.exists():
        verify_file(destination, sha256=sha256, size_bytes=size_bytes, label=label)
        return destination, False

    if offline:
        raise ArtifactNotFoundError(
            f"{label}: not found in verified local cache and --offline was requested"
        )

    temp = _download_to_temp(str(spec["url"]), destination, max_bytes=size_bytes)
    try:
        verify_file(temp, sha256=sha256, size_bytes=size_bytes, label=label)
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return destination, True


def _extract_executable(archive: Path, member_suffix: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.part")
    try:
        with tarfile.open(archive, "r:gz") as tar:
            matches = [
                member
                for member in tar.getmembers()
                if member.isfile()
                and (member.name == member_suffix or member.name.endswith("/" + member_suffix))
            ]
            if len(matches) != 1:
                raise ArtifactError(
                    f"archive {archive.name} has {len(matches)} candidates for {member_suffix}"
                )
            source = tar.extractfile(matches[0])
            if source is None:
                raise ArtifactError(f"cannot read {member_suffix} from {archive.name}")
            with temp.open("wb") as out:
                shutil.copyfileobj(source, out)
        temp.chmod(0o755)
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)


def install_binary(
    manifest: Mapping[str, Any],
    artifacts_dir: Path,
    *,
    offline: bool,
    binary_cache_dir: Path = DEFAULT_BINARY_CACHE_DIR,
) -> tuple[Path, bool]:
    archive_spec = {
        "repo_id": "kyutai-labs/pocket-tts",
        "filename": manifest["archive_filename"],
        "revision": manifest["release"],
        "url": manifest["url"],
        "size_bytes": manifest["size_bytes"],
        "sha256": manifest["sha256"],
        "local_path": manifest.get("local_archive_path", f"bin/{manifest['archive_filename']}"),
    }
    archive_destination = _safe_destination(artifacts_dir, str(archive_spec["local_path"]))
    executable_spec = manifest["executable"]
    executable_destination = _safe_destination(artifacts_dir, str(executable_spec["local_path"]))
    executable_suffix = str(executable_spec["path"])
    executable_sha = str(executable_spec["sha256"])
    executable_size = int(executable_spec["size_bytes"])

    cache_archive = binary_cache_dir / str(manifest["archive_filename"])
    cache_executable = binary_cache_dir / "extracted" / executable_suffix

    changed = False
    archive_ready = False
    if cache_archive.exists():
        if not archive_destination.exists():
            changed = (
                _install_from_source(
                    cache_archive,
                    archive_destination,
                    sha256=str(manifest["sha256"]),
                    size_bytes=int(manifest["size_bytes"]),
                    label=str(manifest["archive_filename"]),
                )
                or changed
            )
        else:
            verify_file(
                archive_destination,
                sha256=str(manifest["sha256"]),
                size_bytes=int(manifest["size_bytes"]),
                label=str(manifest["archive_filename"]),
            )
        archive_ready = True

    if cache_executable.exists():
        verify_file(
            cache_executable,
            sha256=executable_sha,
            size_bytes=executable_size,
            label="pocket-tts binary",
        )
        if not executable_destination.exists():
            _copy_verified(
                cache_executable,
                executable_destination,
                sha256=executable_sha,
                size_bytes=executable_size,
                label="pocket-tts binary",
            )
            executable_destination.chmod(0o755)
            changed = True
        else:
            verify_file(
                executable_destination,
                sha256=executable_sha,
                size_bytes=executable_size,
                label="pocket-tts binary",
            )
    else:
        if not archive_ready:
            if archive_destination.exists():
                verify_file(
                    archive_destination,
                    sha256=str(manifest["sha256"]),
                    size_bytes=int(manifest["size_bytes"]),
                    label=str(manifest["archive_filename"]),
                )
            elif offline:
                raise ArtifactNotFoundError(
                    "pocket-tts binary: not found in verified local cache and "
                    "--offline was requested"
                )
            else:
                temp = _download_to_temp(
                    str(manifest["url"]),
                    archive_destination,
                    max_bytes=int(manifest["size_bytes"]),
                )
                try:
                    verify_file(
                        temp,
                        sha256=str(manifest["sha256"]),
                        size_bytes=int(manifest["size_bytes"]),
                        label=str(manifest["archive_filename"]),
                    )
                    os.replace(temp, archive_destination)
                finally:
                    temp.unlink(missing_ok=True)
                changed = True
        if not executable_destination.exists():
            _extract_executable(
                archive_destination,
                executable_suffix,
                executable_destination,
            )
            verify_file(
                executable_destination,
                sha256=executable_sha,
                size_bytes=executable_size,
                label="pocket-tts binary",
            )
            changed = True
        else:
            verify_file(
                executable_destination,
                sha256=executable_sha,
                size_bytes=executable_size,
                label="pocket-tts binary",
            )

    return executable_destination, changed


def _assert_local_only_yaml(payload: Mapping[str, Any], label: str) -> str:
    rendered = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)
    lowered = rendered.lower()
    for forbidden in ("hf://", "http://", "https://"):
        if forbidden in lowered:
            raise ArtifactIntegrityError(
                f"{label}: generated local config still contains a remote URL ({forbidden})"
            )
    return rendered


def render_castilian_local_config(
    original_config_text: str,
    *,
    weights_path: Path,
    tokenizer_path: Path,
) -> str:
    data = yaml.safe_load(original_config_text)
    if not isinstance(data, dict):
        raise ArtifactError("Castilian config.yaml did not parse to a mapping")
    config: dict[str, Any] = dict(data)
    config["weights_path"] = str(weights_path.resolve())
    if "weights_path_without_voice_cloning" in config:
        config["weights_path_without_voice_cloning"] = str(weights_path.resolve())
    flow_lm = config.get("flow_lm")
    if not isinstance(flow_lm, dict):
        raise ArtifactError("Castilian config.yaml is missing flow_lm")
    lookup = flow_lm.get("lookup_table")
    if not isinstance(lookup, dict):
        raise ArtifactError("Castilian config.yaml is missing flow_lm.lookup_table")
    lookup = dict(lookup)
    lookup["tokenizer_path"] = str(tokenizer_path.resolve())
    flow_lm = dict(flow_lm)
    flow_lm["lookup_table"] = lookup
    config["flow_lm"] = flow_lm
    return _assert_local_only_yaml(config, "castilian-24l.local.yaml")


def render_spanish_6l_local_config(*, weights_path: Path, tokenizer_path: Path) -> str:
    config: dict[str, Any] = {
        "weights_path": str(weights_path.resolve()),
        "replace_characters": {
            '"': "",
            "“": "",
            "”": "",
            "„": "",
            "«": "",
            "»": "",
            "’": "'",
            "‘": "'",
            "(": "",
            ")": "",
            "[": "",
            "]": "",
            "¡": "",
            "¿": "",
            "–": ",",
        },
        "flow_lm": {
            "insert_bos_before_voice": True,
            "dtype": "float32",
            "flow": {"depth": 6, "dim": 512},
            "transformer": {
                "d_model": 1024,
                "hidden_scale": 4,
                "max_period": 10000,
                "num_heads": 16,
                "num_layers": 6,
            },
            "lookup_table": {
                "dim": 1024,
                "n_bins": 4000,
                "tokenizer": "tokenizers",
                "tokenizer_path": str(tokenizer_path.resolve()),
            },
        },
        "mimi": {
            "dtype": "float32",
            "sample_rate": 24000,
            "inner_dim": 32,
            "outer_dim": 512,
            "channels": 1,
            "frame_rate": 12.5,
            "seanet": {
                "dimension": 512,
                "channels": 1,
                "n_filters": 64,
                "n_residual_layers": 1,
                "ratios": [6, 5, 4],
                "kernel_size": 7,
                "residual_kernel_size": 3,
                "last_kernel_size": 3,
                "dilation_base": 2,
                "pad_mode": "constant",
                "compress": 2,
            },
            "transformer": {
                "d_model": 512,
                "num_heads": 8,
                "num_layers": 2,
                "layer_scale": 0.01,
                "context": 250,
                "dim_feedforward": 2048,
                "input_dimension": 512,
                "output_dimensions": [512],
            },
            "quantizer": {"dimension": 32, "output_dimension": 512},
        },
    }
    return _assert_local_only_yaml(config, "spanish-6l.local.yaml")


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.part")
    try:
        temp.write_text(text, encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _write_json_atomic(path: Path, payload: Mapping[str, Any]) -> None:
    _write_text_atomic(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _select_files(manifest: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    files = manifest.get("files")
    if not isinstance(files, list):
        raise ArtifactError(f"manifest {manifest.get('id')} has no files list")
    result: dict[str, dict[str, Any]] = {}
    for entry in files:
        if not isinstance(entry, dict):
            raise ArtifactError(f"manifest {manifest.get('id')} has an invalid file entry")
        role = str(entry.get("role", ""))
        if not role:
            raise ArtifactError(f"manifest {manifest.get('id')} file entry lacks a role")
        result[role] = entry
    return result


def export_castilian_voice(
    *,
    binary_path: Path,
    local_config_path: Path,
    source_audio_path: Path,
    output_path: Path,
    manifest: Mapping[str, Any],
    voice_manifest: Mapping[str, Any],
    model_weights_sha256: str,
    source_config_sha256: str,
    license_name: str,
) -> dict[str, Any]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("HF_TOKEN", None)
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    env.setdefault("RAYON_NUM_THREADS", "4")
    temp = output_path.with_name(f".{output_path.name}.{uuid.uuid4().hex}.tmp")
    temp.unlink(missing_ok=True)
    command = [
        str(binary_path),
        "export-voice",
        "--config",
        str(local_config_path.resolve()),
        str(source_audio_path.resolve()),
        str(temp),
    ]
    try:
        completed = subprocess.run(
            command,
            env=env,
            cwd=str(output_path.parent),
            capture_output=True,
            text=True,
            check=False,
            timeout=1800,
        )
        if completed.returncode != 0:
            tail = (completed.stderr or completed.stdout or "").strip()[-400:]
            raise ArtifactError(
                f"pocket-tts export-voice failed with exit {completed.returncode}: {tail}"
            )
        if not temp.exists() or temp.stat().st_size == 0:
            raise ArtifactError("pocket-tts export-voice did not produce a voice state")
        os.replace(temp, output_path)
    finally:
        temp.unlink(missing_ok=True)

    voice_state_sha256 = sha256_file(output_path)
    local_config_sha256 = sha256_file(local_config_path)
    record: dict[str, Any] = {
        "schema_version": 1,
        "voice_id": str(voice_manifest.get("voice_id", "alba")),
        "model_id": CASTILIAN_MODEL_ID,
        "model_manifest_id": str(manifest.get("id", CASTILIAN_MANIFEST_ID)),
        "model_weights_sha256": model_weights_sha256,
        "config_sha256": source_config_sha256,
        "local_config_sha256": local_config_sha256,
        "source_audio_sha256": sha256_file(source_audio_path),
        "voice_state_sha256": voice_state_sha256,
        "license": license_name,
        "voice_state_path": str(output_path.resolve()),
        "local_config_path": str(local_config_path.resolve()),
        "source_audio_path": str(source_audio_path.resolve()),
        "size_bytes": output_path.stat().st_size,
    }
    return record


def fetch_artifacts(
    *,
    manifests_dir: Path = DEFAULT_MANIFESTS_DIR,
    artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR,
    offline: bool = False,
    export_voice: bool = True,
    binary_cache_dir: Path = DEFAULT_BINARY_CACHE_DIR,
) -> dict[str, Any]:
    """Install and verify every manifest artifact, then build local configs and voice state."""

    manifests_dir = manifests_dir.resolve()
    artifacts_dir = artifacts_dir.resolve()
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    manifests = load_manifests(manifests_dir)

    binary_manifest = _manifest_by_id(manifests, BINARY_MANIFEST_ID)
    castilian_manifest = _manifest_by_id(manifests, CASTILIAN_MANIFEST_ID)
    spanish_manifest = _manifest_by_id(manifests, SPANISH_MANIFEST_ID)
    alba_manifest = _manifest_by_id(manifests, ALBA_VOICE_MANIFEST_ID)

    installed: dict[str, dict[str, Any]] = {}
    changed = 0

    binary_path, binary_changed = install_binary(
        binary_manifest,
        artifacts_dir,
        offline=offline,
        binary_cache_dir=binary_cache_dir.expanduser(),
    )
    changed += int(binary_changed)
    executable_spec = binary_manifest["executable"]
    installed[str(executable_spec["local_path"])] = {
        "sha256": sha256_file(binary_path),
        "size_bytes": binary_path.stat().st_size,
    }

    def _install_model_files(manifest: Mapping[str, Any]) -> dict[str, Path]:
        nonlocal changed
        local_paths: dict[str, Path] = {}
        for role, spec in _select_files(manifest).items():
            path, was_changed = install_hf_file(spec, artifacts_dir, offline=offline)
            changed += int(was_changed)
            local_paths[role] = path
            installed[str(spec["local_path"])] = {
                "sha256": sha256_file(path),
                "size_bytes": path.stat().st_size,
            }
        return local_paths

    castilian_files = _install_model_files(castilian_manifest)
    spanish_files = _install_model_files(spanish_manifest)
    alba_files = _install_model_files(alba_manifest)

    castilian_config_path = _safe_destination(
        artifacts_dir, str(castilian_manifest["config_output"])
    )
    castilian_source_config = castilian_files["config"]
    castilian_weights = castilian_files["weights"]
    castilian_tokenizer = castilian_files["tokenizer"]
    castilian_yaml = render_castilian_local_config(
        castilian_source_config.read_text(encoding="utf-8"),
        weights_path=castilian_weights,
        tokenizer_path=castilian_tokenizer,
    )
    if (
        not castilian_config_path.exists()
        or castilian_config_path.read_text(encoding="utf-8") != castilian_yaml
    ):
        _write_text_atomic(castilian_config_path, castilian_yaml)
        changed += 1

    spanish_config_path = _safe_destination(artifacts_dir, str(spanish_manifest["config_output"]))
    spanish_yaml = render_spanish_6l_local_config(
        weights_path=spanish_files["weights"],
        tokenizer_path=spanish_files["tokenizer"],
    )
    if (
        not spanish_config_path.exists()
        or spanish_config_path.read_text(encoding="utf-8") != spanish_yaml
    ):
        _write_text_atomic(spanish_config_path, spanish_yaml)
        changed += 1

    voice_manifest_path = artifacts_dir / "voice_manifest.json"
    voice_state_path = _safe_destination(artifacts_dir, "voices/alba_castilian24l.safetensors")
    castilian_file_specs = {str(v["role"]): v for v in _select_files(castilian_manifest).values()}
    alba_file_specs = {str(v["role"]): v for v in _select_files(alba_manifest).values()}
    source_config_sha = str(castilian_file_specs["config"]["sha256"])
    weights_sha = str(castilian_file_specs["weights"]["sha256"])

    if export_voice:
        record = export_castilian_voice(
            binary_path=binary_path,
            local_config_path=castilian_config_path,
            source_audio_path=alba_files["audio"],
            output_path=voice_state_path,
            manifest=castilian_manifest,
            voice_manifest=alba_manifest,
            model_weights_sha256=weights_sha,
            source_config_sha256=source_config_sha,
            license_name=str(alba_manifest.get("license", "CC-BY-4.0")),
        )
        _write_json_atomic(voice_manifest_path, record)
        installed["voices/alba_castilian24l.safetensors"] = {
            "sha256": record["voice_state_sha256"],
            "size_bytes": record["size_bytes"],
        }
    else:
        record = None

    # Surface the expected source hash of Alba audio for callers/tests.
    _ = alba_file_specs

    return {
        "artifacts_dir": str(artifacts_dir),
        "changed": changed,
        "files": installed,
        "configs": {
            CASTILIAN_MODEL_ID: str(castilian_config_path),
            SPANISH_MODEL_ID: str(spanish_config_path),
        },
        "config_sha256": {
            CASTILIAN_MODEL_ID: sha256_file(castilian_config_path),
            SPANISH_MODEL_ID: sha256_file(spanish_config_path),
        },
        "voice_manifest": str(voice_manifest_path) if record is not None else None,
        "voice_manifest_record": record,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voxforge fetch-artifacts",
        description=(
            "Install pinned Voxforge artifacts into .voxforge/artifacts with mandatory "
            "SHA-256 verification."
        ),
    )
    parser.add_argument(
        "--manifests-dir",
        type=Path,
        default=DEFAULT_MANIFESTS_DIR,
        help="directory containing artifact manifests",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=DEFAULT_ARTIFACTS_DIR,
        help="destination directory (ignored by Git)",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="only reuse verified local caches; never download",
    )
    parser.add_argument(
        "--no-export-voice",
        action="store_true",
        help="skip the Castilian 24L export-voice step",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = fetch_artifacts(
            manifests_dir=args.manifests_dir,
            artifacts_dir=args.artifacts_dir,
            offline=bool(args.offline),
            export_voice=not bool(args.no_export_voice),
        )
    except ArtifactError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover - module entry point
    raise SystemExit(main())
