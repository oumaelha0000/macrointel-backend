"""
Application configuration loaded from environment variables.

Uses pydantic-settings for typed, validated config with .env file support.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── App ──────────────────────────────────────────────────────────
    APP_NAME: str = "MacroIntel"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # ── Database ─────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./macrointel.db"

    # ── External API Keys ────────────────────────────────────────────
    FRED_API_KEY: str = ""

    # ── Risk Regime Tuning ───────────────────────────────────────────
    # Rolling window in trading days for trend calculation
    REGIME_ROLLING_WINDOW: int = 30
    # Lookback period: how many trading days of raw data to fetch
    REGIME_LOOKBACK_DAYS: int = 90
    # Composite score weights (must sum to 1.0)
    WEIGHT_DXY: float = 0.30
    WEIGHT_VIX: float = 0.40
    WEIGHT_US10Y: float = 0.30
    # Regime thresholds on the [-1, 1] composite score
    REGIME_RISK_ON_THRESHOLD: float = -0.33
    REGIME_RISK_OFF_THRESHOLD: float = 0.33


@lru_cache
def get_settings() -> Settings:
    """Return a cached singleton of the application settings."""
    return Settings()
