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
    # Số lượt gọi Gemini tối đa mỗi user mỗi ngày (giờ VN), tính cả lượt lỗi.
    ai_daily_limit_per_user: int = 10
    # Origin trình duyệt được gọi API. Mặc định tắt (production); dev Flutter web thì đặt
    # CORS_ORIGIN_REGEX trong .env, xem .env.example.
    cors_origin_regex: str | None = None


settings = Settings()
