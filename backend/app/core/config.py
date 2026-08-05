from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GROUND_RCA_",
        env_file=".env",
        extra="ignore",
    )

    app_name: str = "GROUND//RCA API"
    database_url: str = "sqlite:///./ground_rca.db"
    seed_demo_data: bool = True
    cors_origins: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()
