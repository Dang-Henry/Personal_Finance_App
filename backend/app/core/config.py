from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://pfa:pfa@localhost:5432/pfa"
    # SecretStr: không bao giờ in key ra repr/log/traceback.
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_ms: int = 10_000
    parser_confidence_threshold: float = 0.8


settings = Settings()
