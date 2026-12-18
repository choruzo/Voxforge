"""Shared helpers for the M1 benchmark, scoring and reporting scripts."""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import unicodedata
import wave
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS_DIR = ROOT / ".voxforge" / "artifacts"
BENCH_DIR = ROOT / "tools" / "bench"
PHRASES_PATH = BENCH_DIR / "phrases_m1.json"
CUSTOM_DICTIONARY_PATH = BENCH_DIR / "m1_custom_dictionary.json"
EXPERIMENT_ID = "M1-E01"
SEED = 1234
BOOTSTRAP_SEED = 20261218
BOOTSTRAP_RESAMPLES = 1000
WARMUP_COUNT = 3
REPETITIONS = 5
WAV_HEADER_SIZE = 44

UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
ROOT_UUID_RE = re.compile(r"root=UUID=[0-9a-fA-F-]+")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sanitize_kernel_cmdline(text: str) -> str:
    return ROOT_UUID_RE.sub("root=UUID=<REDACTED>", text)


def redact_uuids_in_obj(value: Any) -> Any:
    """Recursively redact UUID-shaped strings (e.g. root partition UUIDs)."""

    if isinstance(value, str):
        return UUID_RE.sub("<UUID_REDACTED>", value)
    if isinstance(value, list):
        return [redact_uuids_in_obj(item) for item in value]
    if isinstance(value, dict):
        return {key: redact_uuids_in_obj(item) for key, item in value.items()}
    return value


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sanitized = redact_uuids_in_obj(payload)
    path.write_text(
        json.dumps(sanitized, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def mem_available_mb() -> float:
    try:
        text = Path("/proc/meminfo").read_text(encoding="utf-8")
    except OSError:
        return 0.0
    for line in text.splitlines():
        if line.startswith("MemAvailable:"):
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                return int(parts[1]) / 1024.0
    return 0.0


def read_proc_status(pid: int) -> dict[str, float | int]:
    result: dict[str, float | int] = {}
    try:
        text = Path(f"/proc/{pid}/status").read_text(encoding="utf-8")
    except OSError:
        return result
    for line in text.splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        if key == "VmHWM":
            parts = value.split()
            if parts and parts[0].isdigit():
                result["peak_rss_mb"] = int(parts[0]) / 1024.0
        elif key == "VmRSS":
            parts = value.split()
            if parts and parts[0].isdigit():
                result["rss_steady_mb"] = int(parts[0]) / 1024.0
        elif key == "Threads":
            parts = value.split()
            if parts and parts[0].isdigit():
                result["threads"] = int(parts[0])
    return result


def self_rss_mb() -> float:
    return float(read_proc_status(os.getpid()).get("rss_steady_mb", 0.0))


def _read_text(path: Path, default: str | None = None) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return default


def host_fingerprint() -> dict[str, Any]:
    cpu_model = None
    flags: list[str] = []
    physical_cores: set[tuple[str, str]] = set()
    logical = 0
    try:
        text = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    except OSError:
        text = ""
    current_physical = ""
    current_core = ""
    for block in text.strip().split("\n\n") if text.strip() else []:
        values: dict[str, str] = {}
        for line in block.splitlines():
            key, _, value = line.partition(":")
            values[key.strip()] = value.strip()
        if not values:
            continue
        logical += 1
        cpu_model = cpu_model or values.get("model name")
        if not flags and values.get("flags"):
            flags = values["flags"].split()
        current_physical = values.get("physical id", "0")
        current_core = values.get("core id", str(logical))
        physical_cores.add((current_physical, current_core))
    ram_total = 0
    meminfo = _read_text(Path("/proc/meminfo"), "") or ""
    for line in meminfo.splitlines():
        if line.startswith("MemTotal:"):
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                ram_total = int(parts[1]) * 1024
            break
    os_name = _read_text(Path("/etc/os-release"), "unknown") or "unknown"
    for line in os_name.splitlines():
        if line.startswith("PRETTY_NAME="):
            os_name = line.split("=", 1)[1].strip().strip('"')
            break
    governor = _read_text(Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"))
    loadavg = list(os.getloadavg())
    cpu_max = _read_text(Path("/sys/fs/cgroup/cpu.max"))
    memory_max = _read_text(Path("/sys/fs/cgroup/memory.max"))
    cgroup = {
        "cpu_quota": cpu_max,
        "memory_max_bytes": int(memory_max) if memory_max and memory_max.isdigit() else None,
    }
    cmdline = sanitize_kernel_cmdline(_read_text(Path("/proc/cmdline"), "") or "")
    return {
        "hostname": os.uname().nodename,
        "os": os_name,
        "kernel": os.uname().release,
        "cpu": cpu_model or "unknown",
        "physical_cores": len(physical_cores) or (os.cpu_count() or 0),
        "cores": len(physical_cores) or (os.cpu_count() or 0),
        "threads": logical or (os.cpu_count() or 0),
        "ram_total_bytes": ram_total,
        "governor": governor,
        "cpu_flags": flags,
        "avx512": any(flag.startswith("avx512") for flag in flags),
        "loadavg_start": loadavg,
        "loadavg_end": list(loadavg),
        "cgroup_limits": cgroup,
        "kernel_cmdline": cmdline,
    }


def rapl_available() -> bool:
    path = Path("/sys/class/powercap/intel-rapl:0/energy_uj")
    try:
        with path.open("r", encoding="utf-8") as handle:
            handle.read(1)
    except PermissionError:
        return False
    except OSError:
        return False
    return True


def energy_fields(*, rapl_readable: bool = False) -> dict[str, Any]:
    if rapl_readable:
        # This host does not expose readable RAPL without privileges; if it ever
        # does, callers should implement integration instead of estimating.
        return {"energy_j": None, "energy_reason": "not_supported"}
    return {"energy_j": None, "energy_reason": "no_permission"}


def quantile(values: Iterable[float], q: float) -> float | None:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return None
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * q
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def _bootstrap_ci(
    values: list[float],
    statistic: Callable[[list[float]], float],
    *,
    seed: int,
    resamples: int,
) -> list[float] | None:
    if not values:
        return None
    rng = random.Random(seed)
    estimates: list[float] = []
    n = len(values)
    for _ in range(resamples):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        estimates.append(statistic(sample))
    estimates.sort()
    low_index = int(0.025 * (len(estimates) - 1))
    high_index = int(0.975 * (len(estimates) - 1))
    return [round(estimates[low_index], 6), round(estimates[high_index], 6)]


def _median_of(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _mean_of(values: list[float]) -> float:
    return sum(values) / len(values)


def aggregate(
    values: Iterable[float | None],
    *,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> dict[str, Any]:
    clean = [float(value) for value in values if value is not None]
    if not clean:
        return {
            "n": 0,
            "median": None,
            "iqr": None,
            "p50": None,
            "p95": None,
            "min": None,
            "max": None,
            "mean": None,
            "bootstrap_ci95": None,
            "bootstrap_ci95_mean": None,
            "bootstrap_seed": seed,
            "bootstrap_resamples": resamples,
            "bootstrap_statistic": "median",
        }
    q1 = quantile(clean, 0.25)
    q3 = quantile(clean, 0.75)
    median = quantile(clean, 0.5)
    return {
        "n": len(clean),
        "median": round(median, 6) if median is not None else None,
        "iqr": round((q3 - q1), 6) if q1 is not None and q3 is not None else None,
        "p50": round(median, 6) if median is not None else None,
        "p95": round(quantile(clean, 0.95), 6) if quantile(clean, 0.95) is not None else None,
        "min": round(min(clean), 6),
        "max": round(max(clean), 6),
        "mean": round(_mean_of(clean), 6),
        "bootstrap_ci95": _bootstrap_ci(clean, _median_of, seed=seed, resamples=resamples),
        "bootstrap_ci95_mean": _bootstrap_ci(clean, _mean_of, seed=seed, resamples=resamples),
        "bootstrap_seed": seed,
        "bootstrap_resamples": resamples,
        "bootstrap_statistic": "median",
    }


def paired_bootstrap(
    differences: list[float],
    *,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> dict[str, Any]:
    if not differences:
        return {
            "n_pairs": 0,
            "mean_delta": None,
            "ci95": None,
            "bootstrap_seed": seed,
            "bootstrap_resamples": resamples,
        }
    cleaned = [float(value) for value in differences]
    ci = _bootstrap_ci(cleaned, _mean_of, seed=seed, resamples=resamples)
    return {
        "n_pairs": len(cleaned),
        "mean_delta": round(_mean_of(cleaned), 6),
        "ci95": ci,
        "bootstrap_seed": seed,
        "bootstrap_resamples": resamples,
        "per_pair_deltas": [round(value, 6) for value in cleaned],
    }


def normalize_for_eval(text: str) -> str:
    lowered = text.lower()
    decomposed = unicodedata.normalize("NFD", lowered)
    stripped = "".join(char for char in decomposed if unicodedata.category(char) != "Mn")
    spaced = re.sub(r"[^\w\s]", " ", stripped, flags=re.UNICODE)
    spaced = spaced.replace("_", " ")
    return re.sub(r"\s+", " ", spaced).strip()


def edit_distance(first: list[str], second: list[str]) -> int:
    if not first:
        return len(second)
    if not second:
        return len(first)
    previous = list(range(len(second) + 1))
    for i, left in enumerate(first, start=1):
        current = [i] + [0] * len(second)
        for j, right in enumerate(second, start=1):
            current[j] = min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + (left != right),
            )
        previous = current
    return previous[len(second)]


def wer_cer(reference: str, hypothesis: str) -> dict[str, Any]:
    ref_norm = normalize_for_eval(reference)
    hyp_norm = normalize_for_eval(hypothesis)
    ref_words = ref_norm.split()
    hyp_words = hyp_norm.split()
    word_edits = edit_distance(ref_words, hyp_words)
    ref_chars = ref_norm.replace(" ", "")
    hyp_chars = hyp_norm.replace(" ", "")
    char_edits = edit_distance(list(ref_chars), list(hyp_chars))
    return {
        "normalized_reference": ref_norm,
        "normalized_hypothesis": hyp_norm,
        "wer_edits": word_edits,
        "reference_words": len(ref_words),
        "wer": round(word_edits / max(1, len(ref_words)), 6),
        "cer_edits": char_edits,
        "reference_chars": len(ref_chars),
        "cer": round(char_edits / max(1, len(ref_chars)), 6),
        "exact_normalized_match": ref_norm == hyp_norm,
    }


def _run_ffmpeg(args: list[str], timeout_s: int = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout_s,
    )


def ffprobe_audio(path: Path) -> dict[str, Any]:
    completed = _run_ffmpeg(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size,format_name:stream=codec_name,sample_rate,channels,"
            "bits_per_sample,sample_fmt",
            "-of",
            "json",
            str(path),
        ]
    )
    if completed.returncode != 0:
        return {"error": completed.stderr.strip()}
    try:
        return dict(json.loads(completed.stdout))
    except json.JSONDecodeError as exc:
        return {"error": str(exc)}


def audio_analysis(path: Path) -> dict[str, Any]:
    probe = ffprobe_audio(path)
    volume = _run_ffmpeg(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-filter:a",
            "volumedetect",
            "-f",
            "null",
            "-",
        ]
    )
    mean_match = re.search(r"mean_volume:\s*(-?[\d.]+) dB", volume.stderr)
    max_match = re.search(r"max_volume:\s*(-?[\d.]+) dB", volume.stderr)
    samples_match = re.search(r"n_samples:\s*(\d+)", volume.stderr)

    astats = _run_ffmpeg(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-filter:a",
            "astats=metadata=1:reset=0",
            "-f",
            "null",
            "-",
        ]
    )
    peak_levels = re.findall(r"Peak level dB:\s*(-?[\d.]+)", astats.stderr)
    rms_levels = re.findall(r"RMS level dB:\s*(-?[\d.]+)", astats.stderr)
    flat_factors = re.findall(r"Flat factor:\s*([\d.]+)", astats.stderr)
    peak_counts = re.findall(r"Peak count:\s*(\d+)", astats.stderr)

    silence = _run_ffmpeg(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-filter:a",
            "silencedetect=noise=-45dB:d=0.4",
            "-f",
            "null",
            "-",
        ]
    )
    silence_segments: list[dict[str, float]] = []
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", silence.stderr)]
    ends_durations = re.findall(
        r"silence_end:\s*([\d.]+)\s*\|\s*silence_duration:\s*([\d.]+)", silence.stderr
    )
    for index, start in enumerate(starts):
        if index < len(ends_durations):
            end, duration = (float(v) for v in ends_durations[index])
        else:
            end, duration = start, 0.0
        silence_segments.append(
            {"start_s": round(start, 4), "end_s": round(end, 4), "duration_s": round(duration, 4)}
        )

    duration_s = None
    try:
        duration_s = float(probe["format"]["duration"])
    except (KeyError, TypeError, ValueError):
        pass
    clipping_count = 0
    sample_count = 0
    try:
        with wave.open(str(path), "rb") as wav_file:
            sample_width = wav_file.getsampwidth()
            frame_count = wav_file.getnframes()
            channels = wav_file.getnchannels()
            if sample_width == 2:
                import array

                frames = wav_file.readframes(frame_count)
                samples = array.array("h")
                samples.frombytes(frames)
                if sys.byteorder != "little":
                    samples.byteswap()
                sample_count = len(samples)
                clipping_count = sum(1 for sample in samples if sample >= 32767 or sample <= -32768)
            else:
                sample_count = frame_count * channels
    except Exception:
        sample_count = 0

    leading_silence = silence_segments[0]["duration_s"] if silence_segments else 0.0
    trailing_silence = 0.0
    if silence_segments and duration_s is not None:
        last = silence_segments[-1]
        if abs(last["end_s"] - duration_s) < 0.1 or last["end_s"] <= last["start_s"]:
            trailing_silence = max(0.0, duration_s - last["start_s"])
    max_internal_silence = 0.0
    for segment in silence_segments:
        if segment["start_s"] > 0.1 and (duration_s is None or segment["end_s"] < duration_s - 0.1):
            max_internal_silence = max(max_internal_silence, segment["duration_s"])

    return {
        "ffprobe": probe,
        "duration_s": round(duration_s, 6) if duration_s is not None else None,
        "mean_volume_db": float(mean_match.group(1)) if mean_match else None,
        "max_volume_db": float(max_match.group(1)) if max_match else None,
        "volumedetect_samples": int(samples_match.group(1)) if samples_match else None,
        "astats_peak_level_db": float(peak_levels[-1]) if peak_levels else None,
        "astats_rms_level_db": float(rms_levels[-1]) if rms_levels else None,
        "astats_flat_factor": float(flat_factors[-1]) if flat_factors else None,
        "astats_peak_count": int(peak_counts[-1]) if peak_counts else None,
        "clipping_samples": clipping_count,
        "total_samples": sample_count,
        "clipping_ratio": (round(clipping_count / sample_count, 8) if sample_count > 0 else None),
        "clipping_detected": bool(clipping_count > 0),
        "silence_segments": silence_segments,
        "silence_count": len(silence_segments),
        "leading_silence_s": round(leading_silence, 4),
        "trailing_silence_s": round(trailing_silence, 4),
        "max_internal_silence_s": round(max_internal_silence, 4),
        "anomalous_silence": bool(
            leading_silence > 1.5 or trailing_silence > 1.5 or max_internal_silence > 2.0
        ),
        "rms_nonzero": bool(
            mean_match is not None
            and float(mean_match.group(1)) > -90.0
            and max_match is not None
            and float(max_match.group(1)) > -60.0
        ),
    }


def read_pcm_duration(path: Path) -> dict[str, Any]:
    probe = _run_ffmpeg(
        [
            "ffprobe",
            "-v",
            "error",
            "-f",
            "s16le",
            "-ar",
            "24000",
            "-show_entries",
            "format=duration,size:stream=codec_name,sample_rate,channels",
            "-of",
            "json",
            str(path),
        ]
    )
    if probe.returncode != 0:
        return {"error": probe.stderr.strip()}
    parsed = json.loads(probe.stdout)
    volume = _run_ffmpeg(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-f",
            "s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            "-i",
            str(path),
            "-filter:a",
            "volumedetect",
            "-f",
            "null",
            "-",
        ]
    )
    mean_match = re.search(r"mean_volume:\s*(-?[\d.]+) dB", volume.stderr)
    max_match = re.search(r"max_volume:\s*(-?[\d.]+) dB", volume.stderr)
    return {
        "ffprobe": parsed,
        "mean_volume_db": float(mean_match.group(1)) if mean_match else None,
        "max_volume_db": float(max_match.group(1)) if max_match else None,
    }
