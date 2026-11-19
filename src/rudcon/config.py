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
    port: int = Field(8000, ge=1, le=65535)
    # Rudcon listens on this machine only. Anything else is refused at start (rudcon.cli).
    host: str = "127.0.0.1"
    # For working on Rudcon itself: reload on code changes and accept the Vite dev server.
    dev: bool = False

    openrouter_api_key: SecretStr = SecretStr("")
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    spending_cap_usd: float = Field(25.0, ge=0)

    # Search by meaning. The price is used only when OpenRouter reports no cost for a call.
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_price_per_mtok: float = Field(0.02, ge=0)

    # Limits on what the Knowledge base takes in.
    fetch_max_bytes: int = 25_000_000
    fetch_timeout: float = 20.0
    fetch_max_redirects: int = 5
    upload_max_bytes: int = 25_000_000
    document_max_chars: int = 2_000_000

    # The built screens. Empty means frontend/dist in the repository.
    frontend_dist: Path | None = None

    @property
    def db_path(self) -> Path:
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
        return self.data_dir / "documents"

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
