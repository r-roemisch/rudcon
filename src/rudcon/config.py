"""Settings, read from the environment and from the .env file (see .env.example)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# The repository: where the frontend and the docs live.
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # extra="ignore": a .env carried over from the first Rudcon holds names this one does
    # not know, and those must not stop it from starting.
    model_config = SettingsConfigDict(
        env_prefix="RUDCON_", env_file_encoding="utf-8", extra="ignore"
    )

    data_dir: Path = Path("data")
    # Where backups go. Empty means data/backups; a folder your cloud storage copies is safer.
    backup_dir: Path | None = None
    port: int = Field(8000, ge=1, le=65535)
    # Rudcon listens on this machine only. Anything else is refused at start (rudcon.cli).
    host: str = "127.0.0.1"
    # For working on Rudcon itself: reload on code changes and accept the Vite dev server.
    dev: bool = False

    openrouter_api_key: SecretStr = SecretStr("")
    spending_cap_usd: float = Field(25.0, ge=0)
    # The Model catalogue. Empty means models.toml in the repository.
    models_file: Path | None = None

    # Limits on what the Knowledge base takes in.
    fetch_max_bytes: int = 25_000_000
    fetch_timeout: float = 20.0
    fetch_max_redirects: int = 5
    upload_max_bytes: int = 25_000_000
    document_max_chars: int = 2_000_000

    # The chat's answers are read while they are written, so the Author sees them come
    # (docs/SPEC.md, section 6.4). Off, each answer arrives whole, as before 16 December
    # 2026: for a Model or provider that will not stream its answers.
    chat_stream: bool = True

    # Two optional steps around every search (rudcon.knowledge.helper): the question
    # reworded and translated, and the passages found put in order, each by one call to a
    # small language Model. Off unless switched on; the Evaluation measures what they gain.
    search_reword: bool = False
    search_reorder: bool = False
    search_helper_model: str = "anthropic/claude-haiku-5.5"

    # The YouTube Connection: a Google sign-in client of the kind "Desktop app"
    # (docs/USER_GUIDE.md, "Connecting YouTube").
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    # The X Connection: the four OAuth 1.0a credentials of the Author's own X app, read
    # access (docs/USER_GUIDE.md, "The X Connection").
    x_consumer_key: SecretStr = SecretStr("")
    x_consumer_secret: SecretStr = SecretStr("")
    x_access_token: SecretStr = SecretStr("")
    x_access_token_secret: SecretStr = SecretStr("")
    # Tracing to Langfuse, optional and off unless both keys are set (docs/SPEC.md, 12).
    langfuse_public_key: SecretStr = SecretStr("")
    langfuse_secret_key: SecretStr = SecretStr("")
    langfuse_host: str = "https://cloud.langfuse.com"
    # Once a day while Rudcon runs: read the Connections' numbers, and make a backup. Only
    # the tests switch this off.
    background_jobs: bool = True

    # The built screens. Empty means frontend/dist in the repository.
    frontend_dist: Path | None = None

    # Demo mode (docs/SPEC.md, section 5): while the flag file exists, Rudcon opens the
    # sample data in data/demo instead of the Author's own. The log stays where it is.
    @property
    def demo_flag(self) -> Path:
        return self.data_dir / "demo.on"

    @property
    def demo_on(self) -> bool:
        return self.demo_flag.exists()

    @property
    def demo_dir(self) -> Path:
        return self.data_dir / "demo"

    @property
    def active_dir(self) -> Path:
        """Where the data in use is kept: the Author's own, or Demo mode's samples."""
        return self.demo_dir if self.demo_on else self.data_dir

    @property
    def db_path(self) -> Path:
        return self.active_dir / "rudcon.db"

    @property
    def real_db_path(self) -> Path:
        """The Author's own database, whatever mode Rudcon is in."""
        return self.data_dir / "rudcon.db"

    @property
    def log_path(self) -> Path:
        return self.data_dir / "logs" / "rudcon.log"

    @property
    def dist_dir(self) -> Path:
        return self.frontend_dist or PROJECT_ROOT / "frontend" / "dist"

    @property
    def documents_dir(self) -> Path:
        """Where the original files of Knowledge base documents are kept."""
        return self.active_dir / "documents"

    @property
    def connections_dir(self) -> Path:
        """Where sign-ins to the platforms are kept, readable by the Author only."""
        return self.active_dir / "connections"

    @property
    def google_configured(self) -> bool:
        return bool(
            self.google_client_id.strip() and self.google_client_secret.get_secret_value().strip()
        )

    @property
    def x_configured(self) -> bool:
        return all(
            getattr(self, name).get_secret_value().strip()
            for name in ("x_consumer_key", "x_consumer_secret", "x_access_token",
                         "x_access_token_secret")
        )  # fmt: skip

    @property
    def openrouter_key(self) -> str:
        return self.openrouter_api_key.get_secret_value().strip()

    def secret_values(self) -> list[str]:
        """Every secret this installation holds, so the log can leave them out."""
        values = []
        for name in type(self).model_fields:
            value = getattr(self, name)
            if isinstance(value, SecretStr) and value.get_secret_value().strip():
                values.append(value.get_secret_value().strip())
        return values


@lru_cache
def get_settings() -> Settings:
    # RUDCON_ENV_FILE lets the tests point away from the Author's real .env.
    return Settings(_env_file=os.environ.get("RUDCON_ENV_FILE", ".env"))
