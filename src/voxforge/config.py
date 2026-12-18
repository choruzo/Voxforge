"""Runtime configuration for Voxforge.

All settings use the ``VOXFORGE_`` environment prefix and are validated at
startup by Pydantic Settings v2. Secrets never live in the repository; there are
no credentials required by default because model downloads are explicit and
anonymous.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated runtime settings."""

    model_config = SettingsConfigDict(
        env_prefix="VOXFORGE_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)

    artifacts_dir: Path = Path(".voxforge/artifacts")
    binary_path: Path | None = None

    default_model: str = "castilian-24l"
    default_quant: Literal["q8_0", "fp32"] = "q8_0"
    default_voice: str = "alba"

    rayon_num_threads: int = Field(default=4, ge=1, le=64)
    seed: int = 1234

    worker_idle_timeout_s: float = Field(default=300.0, ge=0.0)
    worker_start_timeout_s: float = Field(default=30.0, gt=0.0)
    stream_drain_timeout_s: float = Field(default=10.0, gt=0.0)

    max_input_chars: int = Field(default=4000, ge=1)
    custom_dictionary_path: Path | None = None

    enable_voice_cloning: bool = False
    offline_mode: bool = True

    @field_validator("host")
    @classmethod
    def _host_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("host must not be empty")
        return stripped

    @property
    def is_loopback(self) -> bool:
        return self.host in {"127.0.0.1", "localhost", "::1"}


def load_settings() -> Settings:
    """Build settings from the current environment."""

    return Settings()
