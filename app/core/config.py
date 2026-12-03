from functools import lru_cache
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Desafio"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str

    api_key: SecretStr

    gateway_base_url: str = "https://www.juntosefaz.com.br/gateway/api/v1"
    gateway_token: SecretStr
    gateway_timeout_seconds: float = 10.0

    webhook_secret: SecretStr

@lru_cache
def get_settings() -> Settings:
    return Settings()