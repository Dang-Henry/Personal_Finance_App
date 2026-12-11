from fastapi import FastAPI

from app.api import transactions, users

app = FastAPI(title="Personal Finance App")
app.include_router(users.router)
app.include_router(transactions.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
