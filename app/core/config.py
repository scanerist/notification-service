from __future__ import annotations

from functools import lru_cache

from pydantic import BaseModel, Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseModel):
    name: str = "notification-service"
    env: str = "local"
    debug: bool = False
    testing: bool = False
    log_level: str = "INFO"


class PostgresConfig(BaseModel):
    host: str = "db"
    port: int = 5432
    user: str = "postgres"
    password: str = "postgres"
    database: str = "notifications"

    @computed_field
    @property
    def async_dsn(self) -> str:
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


class RedisConfig(BaseModel):
    host: str = "redis"
    port: int = 6379
    db: int = 0
    result_db: int = 1

    @computed_field
    @property
    def broker_url(self) -> str:
        return f"redis://{self.host}:{self.port}/{self.db}"

    @computed_field
    @property
    def result_backend_url(self) -> str:
        return f"redis://{self.host}:{self.port}/{self.result_db}"


class CeleryConfig(BaseModel):
    task_always_eager: bool = False
    task_eager_propagates: bool = True
    worker_prefetch_multiplier: int = 1
    task_time_limit: int = 60
    task_soft_time_limit: int = 30


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    app: AppConfig = Field(default_factory=AppConfig)
    postgres: PostgresConfig = Field(default_factory=PostgresConfig)
    redis: RedisConfig = Field(default_factory=RedisConfig)
    celery: CeleryConfig = Field(default_factory=CeleryConfig)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
