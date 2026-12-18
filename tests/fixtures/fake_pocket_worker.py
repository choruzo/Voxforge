"""Stdlib-only fake ``pocket-tts serve`` HTTP worker for contract tests.

It reproduces the server behaviours of the real Rust worker that Voxforge must
handle: an early 44-byte WAV header with ``0xFFFFFFFF`` placeholder sizes,
delayed PCM chunks, chunked HTTP framing, stderr ``Generated: X ms of audio in
Y ms`` lines, abrupt intra-stream failure, and client-disconnect stop detection.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

WAV_HEADER = (
    b"RIFF"
    + struct.pack("<I", 0xFFFFFFFF)
    + b"WAVE"
    + b"fmt "
    + struct.pack("<IHHIIHH", 16, 1, 1, 24000, 48000, 2, 16)
    + b"data"
    + struct.pack("<I", 0xFFFFFFFF)
)
assert len(WAV_HEADER) == 44


def _option(name: str, default: str | None = None) -> str | None:
    for index, token in enumerate(sys.argv):
        if token == name and index + 1 < len(sys.argv):
            return sys.argv[index + 1]
    return default


def _config_path() -> Path:
    value = _option("--config")
    if value is None:
        raise RuntimeError("--config is required")
    return Path(value)


def _load_config(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _log(config_path: Path, event: str) -> None:
    target = config_path.with_name("worker_events.log")
    with target.open("a", encoding="utf-8") as handle:
        handle.write(event + "\n")
        handle.flush()


async def _send_chunk(
    writer: asyncio.StreamWriter,
    payload: bytes,
) -> None:
    writer.write(f"{len(payload):X}\r\n".encode("ascii") + payload + b"\r\n")
    await writer.drain()


def _pcm_payload(chunk_size: int, index: int) -> bytes:
    seed = bytes([(index % 200) + 1, 0x50, 0x43, 0x4D])
    return (seed * ((chunk_size // len(seed)) + 1))[:chunk_size]


async def _handle_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    config_path: Path,
) -> None:
    try:
        request_line = await reader.readline()
        if not request_line:
            return
        parts = request_line.decode("ascii", errors="replace").split()
        if len(parts) < 2:
            return
        method, target = parts[0], parts[1]
        headers: dict[str, str] = {}
        while True:
            line = await reader.readline()
            if line in (b"\r\n", b"\n", b""):
                break
            key, _, value = line.decode("latin-1").partition(":")
            headers[key.strip().lower()] = value.strip()
        body = b""
        if "content-length" in headers:
            length = int(headers["content-length"])
            if length > 0:
                body = await reader.readexactly(length)

        if method == "GET" and target == "/health":
            payload = b'{"status":"healthy"}'
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                + f"Content-Length: {len(payload)}\r\n".encode("ascii")
                + b"Connection: close\r\n\r\n"
                + payload
            )
            await writer.drain()
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()
            return

        if method == "POST" and target == "/tts":
            config = _load_config(config_path)
            params = parse_qs(body.decode("utf-8", errors="replace"))
            _ = params.get("text", [""])[0]
            voice_url = params.get("voice_url", [""])[0]
            _log(config_path, f"request_start voice_url={voice_url}")
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: audio/wav\r\n"
                b"Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n"
            )
            await writer.drain()
            header_delay = float(config.get("header_delay_s", 0.0))
            pcm_delay = float(config.get("pcm_delay_s", 0.15))
            chunk_delay = float(config.get("chunk_delay_s", 0.02))
            chunks = int(config.get("chunks", 3))
            chunk_size = int(config.get("chunk_size", 4800))
            fail_after_first = bool(config.get("fail_after_first_chunk", False))
            try:
                if header_delay > 0:
                    await asyncio.sleep(header_delay)
                await _send_chunk(writer, WAV_HEADER)
                if pcm_delay > 0:
                    await asyncio.sleep(pcm_delay)
                for index in range(chunks):
                    if index > 0 and chunk_delay > 0:
                        await asyncio.sleep(chunk_delay)
                    if fail_after_first and index == 1:
                        await asyncio.sleep(0.05)
                        _log(config_path, "failed")
                        writer.close()
                        with contextlib.suppress(Exception):
                            await writer.wait_closed()
                        return
                    sys.stderr.write(
                        "INFO: Generated: 500 ms of audio in 125 ms "
                        "so 4.00x faster than real-time\n"
                    )
                    sys.stderr.flush()
                    await _send_chunk(writer, _pcm_payload(chunk_size, index))
                    _log(config_path, f"pcm_sent {index}")
                writer.write(b"0\r\n\r\n")
                await writer.drain()
                _log(config_path, "request_done")
            except (ConnectionError, BrokenPipeError, OSError, RuntimeError):
                _log(config_path, "stopped")
            finally:
                writer.close()
                with contextlib.suppress(Exception):
                    await writer.wait_closed()
            return

        payload = b'{"detail":"not found"}'
        writer.write(
            b"HTTP/1.1 404 Not Found\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(payload)}\r\n".encode("ascii")
            + b"Connection: close\r\n\r\n"
            + payload
        )
        await writer.drain()
        writer.close()
    except (asyncio.IncompleteReadError, ConnectionError, OSError):
        with contextlib.suppress(Exception):
            writer.close()


async def main() -> None:
    config_path = _config_path()
    host = _option("--host", "127.0.0.1") or "127.0.0.1"
    port = int(_option("--port", "0") or "0")
    server = await asyncio.start_server(
        lambda r, w: _handle_client(r, w, config_path),
        host=host,
        port=port,
    )
    _log(
        config_path,
        "started "
        f"pid={os.getpid()} "
        f"args={' '.join(sys.argv[1:])} "
        f"RAYON_NUM_THREADS={os.environ.get('RAYON_NUM_THREADS')} "
        f"POCKET_TTS_SEED={os.environ.get('POCKET_TTS_SEED')} "
        f"HF_HUB_OFFLINE={os.environ.get('HF_HUB_OFFLINE')}",
    )
    try:
        async with server:
            await server.serve_forever()
    except asyncio.CancelledError:
        return


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
