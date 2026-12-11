from fastapi import FastAPI

from app.api import users

app = FastAPI(title="Personal Finance App")
app.include_router(users.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
