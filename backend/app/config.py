from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "MLOps Control Plane"
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./mlops.db"
    auto_create_schema: bool = True
    auto_seed: bool = False
    seed_data_dir: str = "../data"
    worker_poll_seconds: float = 1.0
    reconciliation_age_seconds: int = 30
    default_tenant_id: str = "industrial-demo"
    cors_origins: str = "http://localhost:4200,http://localhost:8080"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
