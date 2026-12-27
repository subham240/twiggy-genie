"""Environment-backed application settings.

Relative paths are resolved from the repository structure rather than hardcoded
machine-specific directories. Database and JWT secrets must come from environment
variables or the local gitignored `.env` file.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Typed configuration loaded from environment variables and optional .env."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="Twiggy Genie Commerce API")
    app_env: str = Field(default="development")
    app_version: str = Field(default="0.3.0")
    api_host: str = Field(default="127.0.0.1")
    api_port: int = Field(default=8000)
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")

    # PostgreSQL configuration (no hardcoded credentials)
    database_url: str = Field(default="")
    test_database_url: str = Field(default="")
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_echo: bool = Field(default=False)

    # JWT authentication configuration (no hardcoded secret!)
    jwt_secret: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=60, ge=1, le=10080)

    # Deterministic ETA model parameters (configurable estimates)
    eta_detour_factor: float = Field(default=1.3, gt=0.0, le=5.0)
    eta_avg_speed_kmh: float = Field(default=24.0, gt=0.0, le=120.0)
    eta_handoff_buffer_minutes: int = Field(default=5, ge=0, le=60)

    # Order, delivery fee, and confirmation policy (development estimates)
    delivery_fee_flat_inr: int = Field(default=39, ge=0, le=500)
    free_delivery_threshold_inr: int = Field(default=499, ge=0, le=100000)
    high_value_order_threshold_inr: int = Field(default=2000, gt=0, le=1000000)
    order_confirmation_expire_minutes: int = Field(default=5, ge=1, le=60)
    max_cart_item_quantity: int = Field(default=50, ge=1, le=500)

    # Phase 5–6+ Multi-Provider Cloud AI configuration (backend-only; NEVER expose keys to frontend)
    # Priority chain: Gemini -> NVIDIA NIM -> Groq -> OpenRouter Free
    # Supported AI_PROVIDER modes: gemini (default) | remote (alias for gemini) | nvidia | groq | openrouter | mock | local
    mcp_server_url: str = Field(default="http://127.0.0.1:8001/mcp")
    ai_provider: str = Field(default="gemini")
    ai_environment: str = Field(default="development")  # "development" | "production"

    # Provider 1 — Google Gemini (Primary)
    gemini_api_key: str = Field(default="")
    gemini_base_url: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta/openai"
    )
    gemini_model: str = Field(default="gemini-3.5-flash-lite")

    # Provider 2 — NVIDIA NIM (Secondary; free Developer Program endpoints are dev/test only!)
    nvidia_api_key: str = Field(default="")
    nvidia_base_url: str = Field(default="https://integrate.api.nvidia.com/v1")
    nvidia_model: str = Field(default="nvidia/nemotron-3.5-lightning-30b-a3b")
    nvidia_production_licensed: bool = Field(default=False)

    # Provider 3 — Groq (Tertiary)
    groq_api_key: str = Field(default="")
    groq_base_url: str = Field(default="https://api.groq.com/openai/v1")
    groq_model: str = Field(default="qwen/qwen3.8-27b")

    # Provider 4 — OpenRouter Free Models (Quaternary; STRICT zero-cost only!)
    openrouter_api_key: str = Field(default="")
    openrouter_base_url: str = Field(default="https://openrouter.ai/api/v1")
    openrouter_model: str = Field(default="openrouter/free")
    openrouter_enabled: bool = Field(default=True)
    openrouter_free_only: bool = Field(default=True)

    # Legacy remote_* aliases preserved for backward compatibility
    remote_ai_base_url: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta/openai"
    )
    remote_ai_api_key: str = Field(default="")
    remote_ai_model: str = Field(default="gemini-3.5-flash-lite")
    remote_ai_timeout: int = Field(default=60, ge=5, le=600)
    remote_ai_temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    remote_ai_repetition_penalty: float | None = Field(default=None, ge=1.0, le=2.0)

    # Optional local Ollama settings (used ONLY when AI_PROVIDER=local)
    local_ai_base_url: str = Field(default="http://127.0.0.1:11434/v1")
    local_ai_model: str = Field(default="qwen2.5:7b-instruct")

    # Fallback, resilience, cache & execution limits
    ai_fallback_enabled: bool = Field(default=True)
    ai_request_timeout: int = Field(default=30, ge=5, le=300)
    ai_max_tool_rounds: int = Field(default=6, ge=1, le=12)
    ai_max_output_tokens: int = Field(default=512, ge=64, le=8192)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_context_max_messages: int = Field(default=20, ge=4, le=100)
    ai_cache_enabled: bool = Field(default=True)
    ai_cache_ttl: int = Field(default=3600, ge=10, le=86400)
    ai_circuit_breaker_threshold: int = Field(default=3, ge=1, le=20)
    ai_circuit_breaker_cooldown: int = Field(default=60, ge=5, le=600)

    @property
    def resolved_remote_api_key(self) -> str:
        """Return GEMINI_API_KEY or legacy REMOTE_AI_API_KEY when unset."""
        return (self.remote_ai_api_key or self.gemini_api_key or "").strip()

    @property
    def resolved_gemini_api_key(self) -> str:
        return (self.gemini_api_key or self.remote_ai_api_key or "").strip()

    @property
    def resolved_remote_base_url(self) -> str:
        return (
            self.gemini_base_url
            or self.remote_ai_base_url
            or "https://generativelanguage.googleapis.com/v1beta/openai"
        ).strip()

    @property
    def resolved_remote_model(self) -> str:
        return (
            self.gemini_model
            or self.remote_ai_model
            or "gemini-3.5-flash-lite"
        ).strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def raw_dataset_dir(self) -> Path:
        return PROJECT_ROOT / "data" / "raw" / "twiggy_genie_v1"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
