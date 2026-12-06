from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_api_key: str

    gemini_api_key: str
    gemini_model: str = "gemini-3.8-flash"
    gemini_thinking_level: str = "low"

    llm_timeout_seconds: float = 25.0
    rate_limit_retry_after_seconds: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
