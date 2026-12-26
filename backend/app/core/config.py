from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_REPO_DIR / ".env", _BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="forbid",
    )

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["debug", "info", "warning", "error"] = "info"

    frontend_url: str = "http://127.0.0.1:3000"
    backend_url: str = "http://127.0.0.1:8000"
    api_prefix: str = "/api/v1"
    session_cookie_name: str = "pd_session"
    # "lax" for same-site local dev; "none" when the frontend is on another site
    # (e.g. Vercel frontend + Render/Railway backend). "none" always sets Secure.
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    storage_path: str = Field(
        default="./storage",
        validation_alias=AliasChoices("STORAGE_PATH", "STORAGE_ROOT", "storage_path"),
    )
    max_playlist_size: int = Field(default=150, ge=1, le=500)
    max_track_duration_seconds: int = Field(default=1200, ge=1)
    max_job_duration_seconds: int = Field(default=14400, ge=1)
    max_concurrent_jobs: int = Field(default=2, ge=1)
    max_concurrent_track_downloads: int = Field(default=2, ge=1)
    max_job_storage_bytes: int = Field(default=3_221_225_472, ge=1)
    max_job_output_bytes: int = Field(default=1_073_741_824, ge=1)
    max_global_storage_bytes: int = Field(default=8_589_934_592, ge=1)
    file_expiration_seconds: int = Field(default=1800, ge=60)
    failed_job_retention_seconds: int = Field(default=900, ge=60)
    cancelled_job_retention_seconds: int = Field(default=300, ge=30)
    quarantine_ttl_seconds: int = Field(default=900, ge=60)
    cleanup_interval_seconds: int = Field(default=30, ge=5)
    download_lease_seconds: int = Field(default=600, ge=60)
    download_lease_max_extension_seconds: int = Field(default=600, ge=0)

    allowed_origins: str = "http://127.0.0.1:3000,http://localhost:3000"

    rate_limit_resolve_per_minute: int = Field(default=10, ge=1)
    rate_limit_job_create_per_minute: int = Field(default=5, ge=1)
    rate_limit_sse_per_session: int = Field(default=2, ge=1)
    rate_limit_download_per_minute: int = Field(default=30, ge=1)
    max_sessions: int = Field(default=10_000, ge=1)
    max_rate_limit_keys: int = Field(default=50_000, ge=1)
    playlist_ref_ttl_seconds: int = Field(default=900, ge=60)
    playlist_cache_ttl_seconds: int = Field(default=300, ge=0)
    playlist_cache_max_entries: int = Field(default=128, ge=0)
    max_job_retries: int = Field(default=3, ge=1, le=20)
    ffmpeg_threads: int = Field(default=2, ge=1, le=16)

    worker_task_timeout_seconds: int = Field(default=14400, ge=1)
    worker_heartbeat_seconds: int = Field(default=30, ge=5)
    playlist_resolve_timeout_seconds: int = Field(default=25, ge=1)
    playlist_resolve_max_concurrent: int = Field(default=2, ge=1)

    ffmpeg_path: str = Field(
        default="",
        validation_alias=AliasChoices("FFMPEG_PATH", "ffmpeg_path"),
    )
    ffprobe_path: str = Field(
        default="", validation_alias=AliasChoices("FFPROBE_PATH", "ffprobe_path")
    )
    deno_path: str = Field(default="", validation_alias=AliasChoices("DENO_PATH", "deno_path"))

    # Optional YouTube auth for yt-dlp when the host IP is bot-checked (e.g. Render).
    # YTDLP_COOKIES_FILE: path to a Netscape cookies.txt (Render Secret File:
    # /etc/secrets/youtube-cookies.txt). YTDLP_PO_TOKEN: e.g. "web+..." / "mweb+...".
    # Never log the cookie file contents or the PO token value.
    ytdlp_cookies_file: str = Field(
        default="",
        validation_alias=AliasChoices("YTDLP_COOKIES_FILE", "ytdlp_cookies_file"),
    )
    ytdlp_po_token: str = Field(
        default="",
        validation_alias=AliasChoices("YTDLP_PO_TOKEN", "ytdlp_po_token"),
    )
    ytdlp_proxy: str = Field(
        default="",
        validation_alias=AliasChoices("YTDLP_PROXY", "ytdlp_proxy"),
    )
    ytdlp_pot_provider_url: str = Field(
        default="",
        validation_alias=AliasChoices("YTDLP_POT_PROVIDER_URL", "ytdlp_pot_provider_url"),
    )
    public_backend_url: str = Field(
        default="",
        validation_alias=AliasChoices("PUBLIC_BACKEND_URL", "public_backend_url"),
    )

    @field_validator("session_cookie_samesite", mode="before")
    @classmethod
    def normalize_samesite(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("api_prefix")
    @classmethod
    def prefix_must_start_with_slash(cls, value: str) -> str:
        if not value.startswith("/"):
            raise ValueError("API_PREFIX must start with /")
        return value.rstrip("/") or "/api/v1"

    @property
    def allowed_origin_list(self) -> list[str]:
        origins = [
            item.strip().rstrip("/") for item in self.allowed_origins.split(",") if item.strip()
        ]
        # Always trust the configured frontend origin so setting FRONTEND_URL alone
        # is enough for a cross-site production frontend.
        frontend = self.frontend_url.strip().rstrip("/")
        if frontend and frontend not in origins:
            origins.append(frontend)
        return origins

    @property
    def session_cookie_secure(self) -> bool:
        # SameSite=None cookies are rejected by browsers unless Secure is set.
        return (
            self.frontend_url.startswith("https://")
            or self.app_env == "production"
            or self.session_cookie_samesite == "none"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
