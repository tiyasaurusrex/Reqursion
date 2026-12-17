from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Reqursion API"
    database_url: str = "postgresql+psycopg://reqursion:reqursion@localhost:5432/reqursion"
    jwt_secret: str = "local-only-change-before-deploying-reqursion"
    jwt_expire_minutes: int = 60
    cors_origins: str = "http://localhost:3000"
    max_recording_bytes: int = 1_000_000
    agent_job_lease_seconds: int = Field(default=120, gt=0, le=3600)
    agent_job_max_attempts: int = Field(default=3, gt=0, le=10)

    model_config = SettingsConfigDict(env_file="backend/.env", env_file_encoding="utf-8", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
