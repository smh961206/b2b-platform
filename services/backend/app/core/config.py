from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "AI B2B 供应链智能交易平台"
    env: str = Field(default="development", alias="B2B_ENV")
    api_v1_prefix: str = Field(default="/api/v1", alias="B2B_API_V1_PREFIX")
    database_url: str = Field(default="sqlite:///./b2b-platform.db", alias="DATABASE_URL")
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    rabbitmq_url: str = Field(
        default="amqp://b2b:b2b_local_only@localhost:5672/", alias="RABBITMQ_URL"
    )
    secret_key: str = Field(
        default="change-me-local-development-secret-key-at-least-32-bytes",
        alias="B2B_SECRET_KEY",
    )
    access_token_minutes: int = Field(default=30, alias="B2B_ACCESS_TOKEN_MINUTES")
    cookie_secure: bool = Field(default=False, alias="B2B_COOKIE_SECURE")
    cors_origins: str = Field(
        default="http://localhost:5173,http://localhost:5174,http://localhost:5175",
        alias="B2B_CORS_ORIGINS",
    )
    allow_real_side_effects: bool = Field(
        default=False, alias="B2B_ALLOW_REAL_SIDE_EFFECTS"
    )
    wxauto_enabled: bool = Field(default=False, alias="WXAUTO_ENABLED")
    wxauto_mode: str = Field(default="mock", alias="WXAUTO_MODE")
    storage_backend: str = Field(default="local", alias="STORAGE_BACKEND")
    local_storage_path: str = Field(default="./var/storage", alias="LOCAL_STORAGE_PATH")
    s3_endpoint_url: str = Field(default="http://localhost:9000", alias="S3_ENDPOINT_URL")
    s3_access_key: str = Field(default="minio_local", alias="S3_ACCESS_KEY")
    s3_secret_key: str = Field(default="minio_local_only", alias="S3_SECRET_KEY")
    s3_bucket: str = Field(default="b2b-platform", alias="S3_BUCKET")
    s3_region: str = Field(default="us-east-1", alias="S3_REGION")

    @field_validator("env")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        allowed = {"development", "test", "staging", "production"}
        if value not in allowed:
            raise ValueError(f"B2B_ENV 必须是 {sorted(allowed)} 之一")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def is_testing(self) -> bool:
        return self.env == "test"

    def assert_side_effects_allowed(self) -> None:
        if not self.allow_real_side_effects:
            raise RuntimeError("真实外部副作用已禁用；当前环境只允许 Mock Adapter")
        if self.env != "production":
            raise RuntimeError("只有 production 环境允许真实外部副作用")


@lru_cache
def get_settings() -> Settings:
    return Settings()

