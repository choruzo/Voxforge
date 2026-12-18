"""CLI unit and fast fake-worker smoke tests."""

from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
import wave
from pathlib import Path

from voxforge.cli import _finalize_wav_header, main
from voxforge.text_norm import NORMALIZER_VERSION

FIXTURE_WORKER = Path(__file__).resolve().parents[1] / "fixtures" / "fake_pocket_worker.py"


def test_normalize_cli_emits_json(capsys: object) -> None:
    assert main(["normalize", "--text", "El 18/12/2026 a las 7:15"]) == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    payload = json.loads(captured.out)
    assert payload["normalized_text"] == (
        "El dieciocho de diciembre de dos mil veintiséis a las siete y cuarto"
    )
    assert "dates" in payload["applied_rules"]
    assert payload["version"] == NORMALIZER_VERSION


def test_serve_refuses_non_loopback_host_fail_closed(capsys: object) -> None:
    assert main(["serve", "--host", "0.0.0.0"]) == 2
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "refusing to expose the API outside loopback" in captured.err
    assert captured.out == ""


def test_finalize_wav_header_patches_streaming_placeholder() -> None:
    header = (
        b"RIFF"
        + struct.pack("<I", 0xFFFFFFFF)
        + b"WAVE"
        + b"fmt "
        + struct.pack("<IHHIIHH", 16, 1, 1, 24000, 48000, 2, 16)
        + b"data"
        + struct.pack("<I", 0xFFFFFFFF)
    )
    data = header + b"\x01\x02" * 100
    patched = _finalize_wav_header(data)
    assert struct.unpack("<I", patched[4:8])[0] == len(data) - 8
    assert struct.unpack("<I", patched[40:44])[0] == len(data) - 44


def test_synth_cli_with_fake_worker_writes_valid_wav(tmp_path: Path) -> None:
    artifacts_dir = tmp_path / "artifacts"
    (artifacts_dir / "bin").mkdir(parents=True)
    (artifacts_dir / "voices").mkdir(parents=True)
    worker = artifacts_dir / "bin" / "pocket-tts"
    worker.write_text(
        f"#!{sys.executable}\n" + FIXTURE_WORKER.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    worker.chmod(0o755)
    config = artifacts_dir / "castilian-24l.local.yaml"
    config.write_text(
        json.dumps(
            {
                "pcm_delay_s": 0.0,
                "chunk_delay_s": 0.0,
                "chunks": 2,
                "chunk_size": 4800,
            }
        ),
        encoding="utf-8",
    )
    voice_state = artifacts_dir / "voices" / "alba_castilian24l.safetensors"
    voice_state.write_bytes(b"voice")
    (artifacts_dir / "voice_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "voice_id": "alba",
                "model_id": "castilian-24l",
                "model_weights_sha256": (
                    "c40496bfc6357a56dccfd836d698b7f420f5d9eaa1072efde40bde049d7d690d"
                ),
                "config_sha256": (
                    "4a750e2156aac45825a1c2015f24376dfbe4ed7471ebe64cf729abca86fb4402"
                ),
                "source_audio_sha256": (
                    "46264e83cb99115c3d210260e029117566d9c64f20266d10daa78107759ede3e"
                ),
                "voice_state_sha256": hashlib.sha256(b"voice").hexdigest(),
                "license": "CC-BY-4.0",
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "out.wav"
    env = dict(os.environ)
    env.update(
        {
            "VOXFORGE_ARTIFACTS_DIR": str(artifacts_dir),
            "VOXFORGE_DEFAULT_MODEL": "castilian-24l",
            "VOXFORGE_DEFAULT_QUANT": "q8_0",
            "VOXFORGE_DEFAULT_VOICE": "alba",
            "VOXFORGE_WORKER_IDLE_TIMEOUT_S": "0",
            "VOXFORGE_WORKER_START_TIMEOUT_S": "5",
            "VOXFORGE_OFFLINE_MODE": "true",
        }
    )
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; from voxforge.cli import main; raise SystemExit(main(sys.argv[1:]))",
            "synth",
            "--text",
            "El servidor HTTP devuelve 422 con 0,35 y 12,50 €.",
            "--output-path",
            str(output),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    summary = json.loads(completed.stdout)
    assert summary["engine"] == "rust-pocket-castilian-24l-q8_0"
    assert summary["output_path"] == str(output.resolve())
    with wave.open(str(output), "rb") as wav:
        assert wav.getnchannels() == 1
        assert wav.getframerate() == 24000
        assert wav.getsampwidth() == 2
        assert wav.getnframes() == 2 * 4800 // 2
    events = (config.with_name("worker_events.log")).read_text(encoding="utf-8")
    assert "--quantize" in events
    assert "started" in events
