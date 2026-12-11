from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import budget, categories, transactions, users
from app.core.config import settings


def create_app(cors_origin_regex: str | None = settings.cors_origin_regex) -> FastAPI:
    app = FastAPI(title="Personal Finance App")
    # App mobile gọi API trực tiếp, không qua trình duyệt, nên mặc định không bật CORS.
    # Chỉ bật khi dev chạy Flutter web (đặt CORS_ORIGIN_REGEX trong backend/.env).
    if cors_origin_regex:
        app.add_middleware(
            CORSMiddleware,
            allow_origin_regex=cors_origin_regex,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Content-Type", "X-Device-ID"],
        )
    app.include_router(users.router)
    app.include_router(transactions.router)
    app.include_router(budget.router)
    app.include_router(categories.router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
