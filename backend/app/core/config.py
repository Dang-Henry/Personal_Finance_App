from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://pfa:pfa@localhost:5432/pfa"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-latest"
    parser_confidence_threshold: float = 0.8


settings = Settings()
