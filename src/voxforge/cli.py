"""Voxforge command-line interface."""

from __future__ import annotations

import argparse
import asyncio
import json
import struct
import sys
from pathlib import Path
from typing import Any

import uvicorn

from voxforge import __version__
from voxforge.api.app import create_app
from voxforge.artifacts import DEFAULT_MANIFESTS_DIR, ArtifactError, fetch_artifacts
from voxforge.config import Settings
from voxforge.engines.base import SynthesisRequest, VoxforgeError
from voxforge.engines.registry import build_registry
from voxforge.synthesis.service import SynthesisService
from voxforge.text_norm import load_dictionary, normalize_spanish
from voxforge.voices.catalog import VoiceCatalog, resolve_model_spec


def _finalize_wav_header(data: bytes) -> bytes:
    """Patch streaming placeholder sizes into a valid seekable WAV header."""

    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return data
    patched = bytearray(data)
    struct.pack_into("<I", patched, 4, len(patched) - 8)
    if patched[36:40] == b"data":
        struct.pack_into("<I", patched, 40, len(patched) - 44)
    return bytes(patched)


async def _synthesize_to_file(
    settings: Settings,
    *,
    model: str,
    quant: str,
    voice: str,
    text: str,
    output_path: Path,
    normalize: bool,
    dictionary_path: Path | None,
) -> dict[str, Any]:
    canonical = resolve_model_spec(model).model_id
    cfg = settings.model_copy(
        update={
            "default_model": canonical,
            "default_quant": quant,
            "default_voice": voice,
        }
    )
    artifacts_dir = cfg.artifacts_dir.expanduser()
    catalog = VoiceCatalog(
        artifacts_dir=artifacts_dir,
        enable_cloning=cfg.enable_voice_cloning,
    )
    registry = build_registry(cfg, catalog)
    engine = registry.get(canonical)
    dictionary = load_dictionary(dictionary_path or cfg.custom_dictionary_path)
    service = SynthesisService(cfg, engine, catalog, dictionary=dictionary)
    request = SynthesisRequest(
        text=text,
        voice=voice,
        model=canonical,
        quant=quant,
        response_format="wav",
        normalize=normalize,
    )
    chunks: list[bytes] = []
    try:
        async for chunk in service.stream(request):
            chunks.append(chunk.data)
    finally:
        await registry.close()
    payload = _finalize_wav_header(b"".join(chunks))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(payload)
    metrics = engine.last_metrics()
    return {
        "output_path": str(output_path.resolve()),
        "bytes": len(payload),
        "engine": engine.id,
        "model": canonical,
        "quant": quant,
        "voice": voice,
        "normalized": normalize,
        "metrics": metrics.to_dict(),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="voxforge", description="Voxforge TTS")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    synth = sub.add_parser("synth", help="synthesize text to a WAV file")
    synth.add_argument("--model", default=None, help="model id or alias")
    synth.add_argument("--quant", default=None, choices=["q8_0", "fp32"])
    synth.add_argument("--voice", default=None, help="catalog voice id")
    synth.add_argument("--text", default=None, help="text to synthesize ('-' reads stdin)")
    synth.add_argument(
        "--output-path",
        type=Path,
        default=Path("tts_output.wav"),
        help="output WAV path",
    )
    synth.add_argument(
        "--no-normalize",
        action="store_true",
        help="disable Spanish text normalization (diagnostics)",
    )
    synth.add_argument(
        "--dictionary",
        type=Path,
        default=None,
        help="custom pronunciation dictionary (JSON or YAML)",
    )

    normalize_cmd = sub.add_parser("normalize", help="inspect Spanish text normalization")
    normalize_cmd.add_argument("text_args", nargs="?", default=None, help="optional text")
    normalize_cmd.add_argument("--text", default=None, help="text to normalize")
    normalize_cmd.add_argument("--dictionary", type=Path, default=None)
    normalize_cmd.add_argument(
        "--no-normalize",
        action="store_true",
        help="return text unchanged (diagnostics)",
    )

    serve = sub.add_parser("serve", help="run the local HTTP API")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)

    fetch = sub.add_parser(
        "fetch-artifacts",
        help="install pinned model/binary/voice artifacts with SHA-256 verification",
    )
    fetch.add_argument("--manifests-dir", type=Path, default=DEFAULT_MANIFESTS_DIR)
    fetch.add_argument("--artifacts-dir", type=Path, default=None)
    fetch.add_argument("--offline", action="store_true")
    fetch.add_argument("--no-export-voice", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    settings = Settings()

    if args.command == "normalize":
        text = args.text if args.text is not None else args.text_args
        if text is None:
            print("error: provide text as argument or with --text", file=sys.stderr)
            return 2
        try:
            dictionary = load_dictionary(args.dictionary or settings.custom_dictionary_path)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        result = normalize_spanish(
            text,
            dictionary=dictionary,
            enabled=not bool(args.no_normalize),
        )
        print(
            json.dumps(
                {
                    "normalized_text": result.normalized_text,
                    "applied_rules": result.applied_rules,
                    "version": result.version,
                    "warnings": result.warnings,
                    "chunks": result.chunks,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "fetch-artifacts":
        artifacts_dir = args.artifacts_dir or settings.artifacts_dir
        try:
            summary = fetch_artifacts(
                manifests_dir=args.manifests_dir,
                artifacts_dir=artifacts_dir,
                offline=bool(args.offline),
                export_voice=not bool(args.no_export_voice),
            )
        except ArtifactError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.command == "serve":
        cfg = settings.model_copy(
            update={
                **({"host": args.host} if args.host is not None else {}),
                **({"port": args.port} if args.port is not None else {}),
            }
        )
        if not cfg.is_loopback:
            print(
                "error: refusing to expose the API outside loopback without authentication "
                "(M1 supports only 127.0.0.1, localhost or ::1)",
                file=sys.stderr,
            )
            return 2
        app = create_app(cfg)
        uvicorn.run(app, host=cfg.host, port=cfg.port, log_level="info")
        return 0

    if args.command == "synth":
        text = args.text
        if text is None:
            if not sys.stdin.isatty():
                text = sys.stdin.read()
            else:
                print("error: --text is required", file=sys.stderr)
                return 2
        elif text == "-":
            text = sys.stdin.read()
        if not text or not text.strip():
            print("error: text must not be empty", file=sys.stderr)
            return 2
        try:
            summary = asyncio.run(
                _synthesize_to_file(
                    settings,
                    model=args.model or settings.default_model,
                    quant=args.quant or settings.default_quant,
                    voice=args.voice or settings.default_voice,
                    text=text,
                    output_path=args.output_path,
                    normalize=not bool(args.no_normalize),
                    dictionary_path=args.dictionary,
                )
            )
        except VoxforgeError as exc:
            print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
            return 3
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    return 2


__all__ = ["main", "create_app"]
