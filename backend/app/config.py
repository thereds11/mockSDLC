from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    REDIS_URL: str = "redis://127.0.0.1:6379/0"

    # Optional: declare DB keys so they don't count as "extra"
    DATABASE_URL: Optional[str] = None   # typical all-caps
    database_url: Optional[str] = None   # some projects use lowercase

    model_config = SettingsConfigDict(
        env_file="../.env",            # relative to backend/app
        env_file_encoding="utf-8",
        extra="ignore",                # <-- key line: ignore unknown keys
        case_sensitive=False,          # lets DATABASE_URL / database_url map
    )

settings = Settings()
