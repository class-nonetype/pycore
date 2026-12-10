from functools import lru_cache
from typing import Literal, Self

from pydantic import PostgresDsn, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "pycore"
    app_version: str = "0.0.1"
    environment: Literal["local", "staging", "production"] = "local"
    database_url: PostgresDsn

    cors_origins: list[str] = []
    allowed_hosts: list[str] = ["localhost", "127.0.0.1"]

    rate_limit_storage_uri: str = "async+memory://"

    # lo ejecuta despues de leer el .env
    # si ENVIROMENT=production y no hay Redis configurado,
    # la app se niega a arrancar con un mensaje claro
    @model_validator(mode="after")
    def _require_redis_in_production(self) -> Self:
        if (
            self.environment == "production"
            and not self.rate_limit_storage_uri.startswith("async+redis")
        ):
            raise ValueError("RATE_LIMIT_STORAGE_URI must use Redis in production")
        return self

    @property
    def is_local(self) -> bool:
        return self.environment == "local"

    @property
    def docs_enabled(self) -> bool:
        return self.environment != "production"


# hace que la configuración se lea una sola vez
# y se almacene en caché para su reutilización
@lru_cache
def get_settings() -> Settings:
    return Settings()
