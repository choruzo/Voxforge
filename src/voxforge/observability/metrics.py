"""Prometheus metrics with low-cardinality labels only.

No user text, audio path, voice name or secret ever becomes a label.
"""

from __future__ import annotations

import time

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

REQUESTS_TOTAL = Counter(
    "voxforge_requests_total",
    "HTTP requests handled by Voxforge",
    ["route", "status"],
)
ENGINE_ERRORS_TOTAL = Counter(
    "voxforge_engine_errors_total",
    "Engine failures by stable code",
    ["code"],
)
TTFA_SECONDS = Histogram(
    "voxforge_ttfa_seconds",
    "Time to first real PCM audio sample",
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0),
)
RTF_RATIO = Histogram(
    "voxforge_rtf_ratio",
    "End-to-end wall RTF (generation seconds / audio seconds)",
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0),
)
INTERNAL_RTF_RATIO = Histogram(
    "voxforge_internal_rtf_ratio",
    "Engine-reported internal RTF (generation seconds / audio seconds)",
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0),
)
METRIC_AVAILABLE = Gauge(
    "voxforge_metric_available",
    "1 when the metric source is available, 0 otherwise",
    ["metric"],
)

# RAPL is not readable without privileges on the reference host (validation.md).
METRIC_AVAILABLE.labels(metric="energy_j").set(0)


def observe_request(route: str, status: int | str) -> None:
    REQUESTS_TOTAL.labels(route=route, status=str(status)).inc()


def observe_engine_error(code: str) -> None:
    ENGINE_ERRORS_TOTAL.labels(code=code).inc()


def observe_ttfa(seconds: float) -> None:
    if seconds >= 0:
        TTFA_SECONDS.observe(seconds)


def observe_rtf(rtf: float | None, internal_rtf: float | None = None) -> None:
    if rtf is not None and rtf >= 0:
        RTF_RATIO.observe(rtf)
    if internal_rtf is not None and internal_rtf >= 0:
        INTERNAL_RTF_RATIO.observe(internal_rtf)


def mark_metric_unavailable(metric: str) -> None:
    METRIC_AVAILABLE.labels(metric=metric).set(0)


def render_metrics() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST


def elapsed(start: float) -> float:
    return max(0.0, time.perf_counter() - start)
