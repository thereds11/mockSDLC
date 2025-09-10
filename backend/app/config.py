# config.py
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    REDIS_URL: str = "redis://127.0.0.1:6379/0"

    # Ollama
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    PM_MODEL: str = "llama3.1:8b"
    ARCH_MODEL: str = "qwen2.5:7b-instruct"
    DESIGNER_MODEL: str = "llama3.1:8b"
    DEV_MODEL: str = "deepseek-coder:6.7b"
    QA_MODEL: str = "qwen2.5-coder:7b"

    # Optional DB aliasing so extras don't crash:
    DATABASE_URL: Optional[str] = None
    database_url: Optional[str] = None

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

settings = Settings()
