from fastapi import FastAPI

from app.api import budget, categories, transactions, users

app = FastAPI(title="Personal Finance App")
app.include_router(users.router)
app.include_router(transactions.router)
app.include_router(budget.router)
app.include_router(categories.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
