"""Central configuration, loaded from environment (.env).

Everything has a safe default so the app boots with zero config in demo mode.
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: str = "development"
    database_url: str = "sqlite:///./mandi_saathi.db"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Sarvam AI
    sarvam_api_key: str = ""
    # Current Sarvam model IDs (verified against docs.sarvam.ai, 2026-12-08).
    sarvam_chat_model: str = "sarvam-105b"      # sarvam-m is deprecated
    sarvam_vision_model: str = "gemma4"
    sarvam_stt_model: str = "saaras:v4"         # Saaras STT
    sarvam_tts_model: str = "bulbul:v3"         # Bulbul TTS
    sarvam_base_url: str = "https://api.sarvam.ai"

    # Government data
    data_gov_in_api_key: str = ""
    agmarknet_resource_id: str = "9ef84268-d588-465a-a308-a864a43d0070"

    # Routing
    osrm_base_url: str = "https://router.project-osrm.org"

    # Telegram bot (kept backend-only; the bot runs as its own process)
    telegram_bot_token: str = ""
    telegram_api_base: str = "https://api.telegram.org"
    # Shared only with the authenticated website service when it can issue link assertions.
    website_link_signing_key: str = ""
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    telegram_bot_username: str = "Mandi_saathi_bot"

    # OpenAI — reasoning/orchestration brain (phrases in any language, but gets
    # every number from the deterministic backend via tool calls).
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Cost assumptions (INR)
    freight_rate_per_q_per_km: float = 0.9
    mandi_charge_pct: float = 2.5
    risk_buffer_per_q: float = 10.0

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def sarvam_enabled(self) -> bool:
        return bool(self.sarvam_api_key.strip())

    @property
    def agmarknet_enabled(self) -> bool:
        return bool(self.data_gov_in_api_key.strip())

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token.strip())

    @property
    def openai_enabled(self) -> bool:
        return bool(self.openai_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
